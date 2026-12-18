"""Evaluate the categorizer, then fit on the full training corpus unless --evaluate-only."""

import argparse
import os
from pathlib import Path
import sys
import tempfile

import joblib
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, f1_score
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import Pipeline
from threadpoolctl import threadpool_limits

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from app.ml.categorizer import CONFIDENCE_THRESHOLD, DEFAULT_MODEL_PATH
from app.ml.financial_events import financial_event
from app.ml.normalize import normalize_merchant
from app.ml.rules import _CATEGORY_TO_ROLE, match_rule


DATA_DIR = Path(__file__).resolve().parents[1] / "data"
DATA_PATH = DATA_DIR / "sample_transactions.csv"
HOLDOUT_PATH = DATA_DIR / "categorizer_holdout.csv"
MODEL_PATH = Path(DEFAULT_MODEL_PATH)
FOLDS = 5
REVIEW_LABELS = {"Transfer", "Uncategorized"}


def load_data(training_path=DATA_PATH, holdout_path=HOLDOUT_PATH):
    training = pd.read_csv(training_path, keep_default_na=False)
    holdout = pd.read_csv(holdout_path, keep_default_na=False)
    for frame in (training, holdout):
        unknown = set(frame["category"]) - _CATEGORY_TO_ROLE.keys()
        if unknown:
            raise ValueError(f"Unsupported categories: {sorted(unknown)}")
        frame["normalized"] = frame["description"].map(normalize_merchant)
        if frame["normalized"].eq("").any():
            raise ValueError("Empty normalized description")
        frame["rule"] = [
            financial_event(raw) or match_rule(norm)
            for raw, norm in zip(frame["description"], frame["normalized"])
        ]

    # Prevent near duplicates differing only in references or card endings.
    descriptions = pd.concat([training, holdout], ignore_index=True)["normalized"]
    fingerprints = descriptions.str.replace(r"\d+", "#", regex=True)
    if fingerprints.duplicated().any():
        raise ValueError("Duplicate normalized narration in training or holdout data")
    if training["group"].str.strip().eq("").any():
        raise ValueError("Every training example needs an evaluation group")
    if training.groupby("group")["category"].nunique().max() > 1:
        raise ValueError("A training group spans multiple labels")
    if training.groupby("category")["group"].nunique().min() < FOLDS:
        raise ValueError(f"Each category needs at least {FOLDS} distinct groups")
    return training, holdout


def build_pipeline():
    return Pipeline([
        ("tfidf", TfidfVectorizer(ngram_range=(1, 2), min_df=1)),
        ("clf", LogisticRegression(max_iter=1000, class_weight="balanced")),
    ])


def grouped_splits(training):
    """Stratify whole families to represent every category in each test fold."""
    groups = training.drop_duplicates("group")
    folds = StratifiedKFold(n_splits=FOLDS, shuffle=True, random_state=42)
    for _, test in folds.split(groups, groups["category"]):
        held_out = training["group"].isin(groups.iloc[test]["group"])
        yield training.index[~held_out], training.index[held_out]


def predictions(model, frame):
    probabilities = model.predict_proba(frame["normalized"])
    return pd.DataFrame({
        "prediction": model.classes_[probabilities.argmax(axis=1)],
        "confidence": probabilities.max(axis=1),
    }, index=frame.index)


def evaluate(frame, predicted, title, *, per_category=False):
    """Measure ML alone and rule-first decisions before transfer and LLM handling."""
    result = frame.join(predicted)
    actual = result["category"]
    guesses = result["prediction"]
    misses = result["rule"].isna()
    accepted = misses & result["confidence"].ge(CONFIDENCE_THRESHOLD)
    decisions = result["rule"].fillna(guesses.where(accepted))
    automatic = decisions.notna() & ~decisions.isin(REVIEW_LABELS)
    ambiguous = actual.isin(REVIEW_LABELS)
    filled = accepted & automatic
    correct = decisions.eq(actual)
    precision = f"{correct[automatic].mean():.1%}" if automatic.any() else "n/a"
    print(f"\n{title} ({len(result)} rows)")
    print(f"ML top-1 accuracy {accuracy_score(actual, guesses):.1%}, "
          f"macro F1 {f1_score(actual, guesses, average='macro', zero_division=0):.3f}")
    if per_category:
        print(classification_report(actual, guesses, zero_division=0, digits=3))
    print(f"Rule misses: {misses.sum()}, ML top-1 correct on misses: "
          f"{(misses & guesses.eq(actual)).sum()}, threshold: {CONFIDENCE_THRESHOLD}")
    print(f"ML automatic decisions on rule misses: {filled.sum()}, "
          f"correct: {(filled & correct).sum()}, review labels: {(accepted & ~automatic).sum()}, "
          f"below threshold: {(misses & ~accepted).sum()}")
    print(f"Rules + ML automatic coverage: {automatic.mean():.1%}, "
          f"precision: {precision}, "
          f"ambiguous rows automatically categorized: {(ambiguous & automatic).sum()}/{ambiguous.sum()}")
    errors = result.loc[automatic & ~correct, ["category"]].copy()
    if not errors.empty:
        errors["assigned"] = decisions.loc[errors.index]
        print("Most frequent automatic errors (expected, assigned, count)")
        print(errors.value_counts().head(5).to_string())
    return result.assign(decision=decisions, automatic=automatic)


def train(evaluate_only=False):
    training, holdout = load_data()
    print(f"Synthetic training data: {len(training)} rows, "
          f"{training['category'].nunique()} categories, {training['group'].nunique()} groups")
    out_of_fold = []
    for train_idx, test_idx in grouped_splits(training):
        fold = training.loc[train_idx]
        model = build_pipeline().fit(fold["normalized"], fold["category"])
        out_of_fold.append(predictions(model, training.loc[test_idx]))
    evaluate(training, pd.concat(out_of_fold), "Grouped cross-validation", per_category=True)

    model = build_pipeline().fit(training["normalized"], training["category"])
    evaluate(holdout, predictions(model, holdout), "Hand-written synthetic validation cases")
    if evaluate_only:
        return

    # Replace only a complete artifact so a concurrent upload can still load it.
    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=MODEL_PATH.parent, delete=False) as tmp:
        path = Path(tmp.name)
    try:
        joblib.dump(model, path)
        os.replace(path, MODEL_PATH)
    finally:
        path.unlink(missing_ok=True)
    print(f"Model saved to {MODEL_PATH}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evaluate-only", action="store_true", help="Run both evaluations without saving")
    args = parser.parse_args()
    # Tiny sparse operations are faster without a large BLAS worker pool.
    with threadpool_limits(limits=1, user_api="blas"):
        train(evaluate_only=args.evaluate_only)

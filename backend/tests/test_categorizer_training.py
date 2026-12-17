"""Regression checks for data leakage and the rule-first evaluation."""

import joblib
import pandas as pd
import pytest
from threadpoolctl import threadpool_limits

from app.ml.categorizer import CONFIDENCE_THRESHOLD, ExpenseCategorizer
from app.ml.data.generate_sample_data import generate_rows
from app.ml.train.train_categorizer import (
    DATA_PATH, REVIEW_LABELS, build_pipeline, evaluate, grouped_splits, load_data, predictions,
)


def test_generated_corpus_and_grouped_folds():
    training, _ = load_data()
    generated = pd.DataFrame(generate_rows())
    generated["amount"] = generated["amount"].astype(float)
    pd.testing.assert_frame_equal(training[generated.columns], generated)
    assert (generated["amount"] > 0).all()
    assert {"Groceries", "Transfer", "Uncategorized", "Loan/EMI"} <= set(training.category)
    tested = []
    for train, test in grouped_splits(training):
        assert set(training.loc[train, "group"]).isdisjoint(training.loc[test, "group"])
        assert set(training.loc[test, "category"]) == set(training.category)
        tested.extend(test)
    assert sorted(tested) == list(training.index)


def test_holdout_rejects_reused_description_with_different_reference(tmp_path):
    holdout = tmp_path / "holdout.csv"
    training = pd.read_csv(DATA_PATH)
    reference = r"^UPI/DR/\d{12}/"
    example = training.loc[training.description.str.match(reference), ["description", "category"]].head(1).copy()
    assert not example.empty
    example["description"] = example.description.str.replace(reference, "UPI/DR/000000000000/", regex=True)
    example.to_csv(holdout, index=False)
    with pytest.raises(ValueError, match="Duplicate normalized narration"):
        load_data(DATA_PATH, holdout)


def test_evaluation_separates_rules_review_and_abstention():
    frame = pd.DataFrame({
        "category": ["Rent", "Transfer", "Healthcare", "Shopping", "Uncategorized"],
        "rule": ["Rent", "Transfer", None, None, None],
    })
    predictions = pd.DataFrame({
        "prediction": ["Shopping", "Rent", "Healthcare", "Shopping", "Uncategorized"],
        "confidence": [0.99, 0.91, CONFIDENCE_THRESHOLD, 0.3, 0.95],
    })
    results = evaluate(frame, predictions, "Routing check")
    assert results["automatic"].tolist() == [True, False, True, False, False]
    assert results["decision"].fillna("fallback").tolist() == [
        "Rent", "Transfer", "Healthcare", "fallback", "Uncategorized",
    ]


def test_validation_matches_runtime_and_keeps_ambiguous_payments_in_review(tmp_path):
    training, validation = load_data()
    with threadpool_limits(limits=1, user_api="blas"):
        model = build_pipeline().fit(training["normalized"], training["category"])
    path = tmp_path / "categorizer.joblib"
    joblib.dump(model, path)
    runtime = ExpenseCategorizer(str(path)).categorize_batch(validation.description.tolist())
    report = evaluate(validation, predictions(model, validation), "Validation")
    assert [row["category"] for row in runtime] == [
        None if pd.isna(category) else category for category in report["decision"]
    ]
    ambiguous = validation.category.isin(REVIEW_LABELS)
    assert ambiguous.any()
    assert not report.loc[ambiguous, "automatic"].any()
    assert (report["automatic"] & validation.rule.isna()).any()

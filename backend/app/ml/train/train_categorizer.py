"""
Trains a TF-IDF + Logistic Regression classifier on labeled transaction
descriptions and saves the fitted pipeline to app/ml/artifacts/categorizer_model.joblib

Run from anywhere:
    python app/ml/train/train_categorizer.py
"""
import os
import sys

import joblib
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline

# Allow running this file directly without package installation
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from normalize import normalize_merchant  # noqa: E402

_ML_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_PATH = os.path.join(_ML_DIR, "data", "sample_transactions.csv")
ARTIFACT_DIR = os.path.join(_ML_DIR, "artifacts")
MODEL_PATH = os.path.join(ARTIFACT_DIR, "categorizer_model.joblib")


def main():
    df = pd.read_csv(DATA_PATH)
    df["normalized"] = df["description"].apply(normalize_merchant)

    X_train, X_test, y_train, y_test = train_test_split(
        df["normalized"], df["category"],
        test_size=0.2, random_state=42, stratify=df["category"],
    )

    pipeline = Pipeline([
        ("tfidf", TfidfVectorizer(ngram_range=(1, 2), min_df=1)),
        ("clf", LogisticRegression(max_iter=1000, class_weight="balanced")),
    ])

    pipeline.fit(X_train, y_train)

    preds = pipeline.predict(X_test)
    print("Held-out evaluation:\n")
    print(classification_report(y_test, preds))

    os.makedirs(ARTIFACT_DIR, exist_ok=True)
    joblib.dump(pipeline, MODEL_PATH)
    print(f"Model saved to {MODEL_PATH}")


if __name__ == "__main__":
    main()

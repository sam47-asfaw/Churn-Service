"""Train the churn model and write model.json.

    python -m churn_service.train
"""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (average_precision_score, confusion_matrix,
                             precision_recall_curve, roc_auc_score)
from sklearn.model_selection import (StratifiedKFold, cross_val_predict,
                                     cross_val_score, train_test_split)
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder

from .features import CHOICES, FEATURES, NUMBERS, clean, group
from .model import MODEL_PATH

DATA_PATH = Path(__file__).parents[1] / "data" / "telecom_customer_churn.csv"
SEED = 42


def load_data(path=DATA_PATH):
    """Return the grouped inputs and whether each customer churned."""
    # "None" is a real value in this file (no offer, no internet), so only blanks are missing.
    df = pd.read_csv(path, keep_default_na=False, na_values=[""])
    df.columns = df.columns.str.lower().str.replace(" ", "_")
    customers = [clean(row) for row in df.to_dict("records")]
    X = pd.DataFrame([{f: group(f, c[f]) for f in FEATURES} for c in customers],
                     index=df["customer_id"])
    y = (df["customer_status"] == "Churned").to_numpy()
    return X, y


def split(X, y):
    return train_test_split(X, y, test_size=0.2, random_state=SEED, stratify=y)


def build():
    return make_pipeline(OneHotEncoder(handle_unknown="ignore"), LogisticRegression(max_iter=1000))


def to_model(pipeline, X):
    """Rewrite the fitted regression as a starting point plus one effect per group.

    Each feature's effects are shifted so they average zero over the training
    customers. The starting point is then the average customer, and an effect
    reads as "compared with the average customer". Predictions do not change.
    """
    encoder, regression = pipeline[0], pipeline[-1]
    weights = iter(regression.coef_[0])
    base = float(regression.intercept_[0])
    features = []
    for name, groups in zip(FEATURES, encoder.categories_):
        effects = {g: float(next(weights)) for g in groups}
        average = float(X[name].map(effects).mean())
        base += average
        if name in NUMBERS:
            spec = NUMBERS[name]
            order = [label for _, label in spec["bins"]]
            extra = {"label": spec["label"], "min": spec["min"], "bins": spec["bins"]}
        else:
            label, order = CHOICES[name]
            extra = {"label": label}
        features.append({"name": name, **extra,
                         "effects": {g: round(effects[g] - average, 6) for g in order}})
    return {"base": round(base, 6), "features": features}


def pick_threshold(y, probability):
    """The cut-off with the best balance (F1) of leavers caught and false alarms."""
    precision, recall, thresholds = precision_recall_curve(y, probability)
    f1 = 2 * precision * recall / np.maximum(precision + recall, 1e-9)
    return round(float(thresholds[f1[:-1].argmax()]), 2)


def evaluate(y, probability, threshold):
    tn, fp, fn, tp = (int(n) for n in confusion_matrix(y, probability >= threshold).ravel())
    # Actual churn in ten equal groups of customers, from lowest to highest predicted risk.
    tenths = [round(float(y[i].mean()), 4) for i in np.array_split(np.argsort(probability), 10)]
    return {
        "customers": len(y),
        "roc_auc": round(float(roc_auc_score(y, probability)), 4),
        "average_precision": round(float(average_precision_score(y, probability)), 4),
        "accuracy": round((tp + tn) / len(y), 4),
        "precision": round(tp / (tp + fp), 4),
        "recall": round(tp / (tp + fn), 4),
        "churn_rate": round(float(y.mean()), 4),
        "churn_by_risk_tenth": tenths,
    }


def train(path=DATA_PATH):
    X, y = load_data(path)
    X_train, X_test, y_train, y_test = split(X, y)
    folds = StratifiedKFold(5, shuffle=True, random_state=SEED)
    cv_auc = cross_val_score(build(), X_train, y_train, cv=folds, scoring="roc_auc")
    held_out = cross_val_predict(build(), X_train, y_train, cv=folds, method="predict_proba")[:, 1]
    threshold = pick_threshold(y_train, held_out)

    pipeline = build().fit(X_train, y_train)
    metrics = evaluate(y_test, pipeline.predict_proba(X_test)[:, 1], threshold)
    metrics["cv_roc_auc"] = round(float(cv_auc.mean()), 4)
    return {**to_model(pipeline, X_train), "threshold": threshold, "metrics": metrics}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=DATA_PATH)
    parser.add_argument("--out", type=Path, default=MODEL_PATH)
    args = parser.parse_args()
    model = train(args.data)
    args.out.write_text(json.dumps(model, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(model["metrics"], indent=2))
    print(f"threshold {model['threshold']}, written to {args.out}")


if __name__ == "__main__":
    main()

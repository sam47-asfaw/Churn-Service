import numpy as np
import pytest

from churn_service.model import load, score, sigmoid
from churn_service.train import load_data, split, train


@pytest.fixture(scope="module")
def retrained():
    return train()


def test_saved_model_matches_the_code_and_data(retrained):
    saved = load()
    assert retrained["base"] == pytest.approx(saved["base"], abs=1e-3)
    assert retrained["threshold"] == saved["threshold"]
    for new, old in zip(retrained["features"], saved["features"], strict=True):
        assert new["effects"] == pytest.approx(old["effects"], abs=1e-3)


def test_quality_on_unseen_customers(retrained):
    metrics = retrained["metrics"]
    assert metrics["roc_auc"] > 0.87
    # Far better than this would suggest that the reason for leaving has crept back in.
    assert metrics["roc_auc"] < 0.95


def test_effects_reproduce_the_reported_accuracy():
    """The exported sums, not only the scikit-learn pipeline, reach the reported numbers."""
    model = load()
    X, y = load_data()
    _, X_test, _, y_test = split(X, y)
    totals = sum(X_test[f["name"]].map(f["effects"]) for f in model["features"]) + model["base"]
    flagged = np.array([sigmoid(t) for t in totals]) >= model["threshold"]
    assert (flagged == y_test).mean() == pytest.approx(model["metrics"]["accuracy"], abs=1e-3)

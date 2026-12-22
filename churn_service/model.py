"""Score a customer from model.json. Needs nothing beyond the standard library.

The model is a logistic regression over groups, stored as a starting point plus
one effect per group. A score is a plain sum, so the explanation is the
calculation itself and not an approximation of it.
"""

import json
import math
from pathlib import Path

from .features import clean, group

MODEL_PATH = Path(__file__).with_name("model.json")
NEW_CUSTOMER_MONTHS = 3  # In the data, "Joined" is exactly: still here, 3 months or less.


def load(path=MODEL_PATH):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def sigmoid(x):
    return 1 / (1 + math.exp(-x))


def score(model, raw):
    """Predict one customer's status and list what moved the prediction, largest first."""
    customer = clean(raw)
    factors = []
    for feature in model["features"]:
        name = feature["name"]
        label = group(name, customer[name])
        factors.append({
            "feature": name,
            "label": feature["label"],
            "value": label,
            "effect": feature["effects"][label],
        })
    probability = sigmoid(model["base"] + sum(f["effect"] for f in factors))
    will_churn = probability >= model["threshold"]
    if will_churn:
        status = "Churned"
    elif customer["tenure_in_months"] <= NEW_CUSTOMER_MONTHS:
        status = "Joined"
    else:
        status = "Stayed"
    return {
        "status": status,
        "will_churn": will_churn,
        "churn_probability": round(probability, 4),
        "threshold": model["threshold"],
        "factors": sorted(factors, key=lambda f: -abs(f["effect"])),
    }

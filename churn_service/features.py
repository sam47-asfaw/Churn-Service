"""The customer details the model uses, and the rules for reading them.

Training and serving both go through `clean`, so a customer is always
interpreted the same way.

Left out on purpose:
- churn_category, churn_reason: only known after a customer has left.
- city, zip code, latitude, longitude: San Diego lost 65% of its customers in
  this one quarter. A model that learns that is learning the quarter.
- gender, age, married: personal traits a retention offer should not depend on.
- total_* and monthly_charge, the last offer, streaming, unlimited data and the
  device plan: each changes the score by about 0.002 or less.
  notebooks/why_rebuilt.ipynb has the comparison.
"""

YES_NO = ("Yes", "No")

# Whole-number inputs: each is grouped into ranges, given by their upper ends.
NUMBERS = {
    "tenure_in_months": {
        "label": "Months as a customer",
        "min": 1,
        "bins": [(3, "1–3"), (6, "4–6"), (12, "7–12"), (24, "13–24"),
                 (36, "25–36"), (48, "37–48"), (60, "49–60"), (None, "61 or more")],
    },
    "number_of_referrals": {
        "label": "Friends referred",
        "min": 0,
        "bins": [(0, "none"), (1, "1"), (3, "2–3"), (None, "4 or more")],
    },
    "number_of_dependents": {
        "label": "Dependents at home",
        "min": 0,
        "bins": [(0, "none"), (None, "1 or more")],
    },
}

CHOICES = {
    "contract": ("Contract", ("Month-to-Month", "One Year", "Two Year")),
    "internet_type": ("Internet", ("Fiber Optic", "Cable", "DSL", "None")),
    "payment_method": ("Pays by", ("Bank Withdrawal", "Credit Card", "Mailed Check")),
    "paperless_billing": ("Paperless billing", YES_NO),
    "multiple_lines": ("Multiple phone lines", YES_NO),
    "online_security": ("Online security", YES_NO),
    "online_backup": ("Online backup", YES_NO),
    "premium_tech_support": ("Premium tech support", YES_NO),
}

NEEDS_INTERNET = ("online_security", "online_backup", "premium_tech_support")
FEATURES = (*NUMBERS, *CHOICES)


class InvalidCustomer(ValueError):
    """Raised with one message per field that is missing or not usable."""

    def __init__(self, errors):
        super().__init__("; ".join(f"{k}: {v}" for k, v in errors.items()))
        self.errors = errors


def _is_blank(value):
    return value is None or value == "" or value != value  # NaN is not equal to itself


def clean(raw):
    """Return only the model's inputs from `raw`, validated and consistent.

    Accepts the CSV's own headers ("Tenure in Months") or snake_case names.
    Unknown fields are ignored.
    """
    if not isinstance(raw, dict):
        raise InvalidCustomer({"customer": "must be an object"})
    raw = {str(k).strip().lower().replace(" ", "_"): v for k, v in raw.items()}
    raw = {k: None if _is_blank(v) else v for k, v in raw.items()}

    # In the data, blank means "does not have this service", not "unknown".
    if raw.get("internet_service") == "No":
        raw["internet_type"] = "None"
    if raw.get("internet_type") == "None":
        raw.update(dict.fromkeys(NEEDS_INTERNET, "No"))
    if raw.get("phone_service") == "No":
        raw["multiple_lines"] = "No"

    customer, errors = {}, {}
    for name, spec in NUMBERS.items():
        value = raw.get(name)
        if value is None:
            errors[name] = "is required"
        elif isinstance(value, bool) or not isinstance(value, (int, float)) or value % 1:
            errors[name] = "must be a whole number"
        elif value < spec["min"]:
            errors[name] = f"must be {spec['min']} or more"
        else:
            customer[name] = int(value)
    for name, (_, options) in CHOICES.items():
        value = raw.get(name)
        if value is None:
            errors[name] = "is required"
        elif value not in options:
            errors[name] = "must be one of: " + ", ".join(options)
        else:
            customer[name] = value
    if errors:
        raise InvalidCustomer(errors)
    return customer


def group(name, value):
    """The group a value falls in: a range for numbers, the option itself otherwise."""
    if name in CHOICES:
        return value
    return next(label for top, label in NUMBERS[name]["bins"] if top is None or value <= top)

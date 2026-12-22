import json
from pathlib import Path

import pytest

from churn_service.features import CHOICES, NUMBERS, InvalidCustomer, clean, group
from churn_service.model import load, score

EXAMPLES = Path(__file__).parents[1] / "examples"
MODEL = load()


def example(name):
    return json.loads((EXAMPLES / f"{name}.json").read_text())


@pytest.mark.parametrize("name", ["stayed", "churned", "joined"])
def test_each_status_can_be_predicted(name):
    assert score(MODEL, example(name))["status"] == name.capitalize()


def test_reason_for_leaving_does_not_change_the_score():
    customer = example("stayed")
    before = score(MODEL, customer)
    customer.update(churn_category="Competitor", churn_reason="Competitor made better offer",
                    customer_status="Churned")
    assert score(MODEL, customer) == before


def test_no_leaked_or_location_inputs():
    names = {f["name"] for f in MODEL["features"]}
    assert names == {*NUMBERS, *CHOICES}
    assert not names & {"churn_reason", "churn_category", "city", "zip_code"}


def test_csv_headers_and_snake_case_mean_the_same():
    customer = example("churned")
    as_csv = {k.replace("_", " ").title(): v for k, v in customer.items()}
    assert clean(as_csv) == clean(customer)


def test_no_internet_means_no_internet_extras():
    customer = {**example("churned"), "internet_service": "No", "online_security": "Yes"}
    cleaned = clean(customer)
    assert cleaned["internet_type"] == "None"
    assert cleaned["online_security"] == "No"


@pytest.mark.parametrize("months, expected", [(1, "1–3"), (3, "1–3"), (4, "4–6"), (60, "49–60"),
                                              (61, "61 or more"), (500, "61 or more")])
def test_tenure_groups(months, expected):
    assert group("tenure_in_months", months) == expected


@pytest.mark.parametrize("field, value", [
    ("tenure_in_months", 0), ("tenure_in_months", 1.5), ("tenure_in_months", "12"),
    ("tenure_in_months", True), ("tenure_in_months", float("inf")),
    ("number_of_referrals", -1), ("contract", "Weekly"), ("contract", ["One Year"]),
    ("contract", None),
])
def test_bad_values_are_named(field, value):
    with pytest.raises(InvalidCustomer) as caught:
        clean({**example("stayed"), field: value})
    assert list(caught.value.errors) == [field]

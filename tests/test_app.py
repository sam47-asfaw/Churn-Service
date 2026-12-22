import json
from pathlib import Path

import pytest

from churn_service.app import app

EXAMPLES = Path(__file__).parents[1] / "examples"
STAYED, CHURNED = (json.loads((EXAMPLES / f"{n}.json").read_text()) for n in ("stayed", "churned"))


@pytest.fixture
def client():
    return app.test_client()


def test_predict_one(client):
    response = client.post("/predict", json=CHURNED)
    assert response.status_code == 200
    assert response.json["status"] == "Churned"
    assert response.json["will_churn"] is True
    assert len(response.json["factors"]) == 11


def test_predict_many_keeps_order(client):
    response = client.post("/predict", json=[STAYED, CHURNED])
    assert [r["status"] for r in response.json] == ["Stayed", "Churned"]


def test_missing_fields_are_listed(client):
    response = client.post("/predict", json={"tenure_in_months": 5})
    assert response.status_code == 400
    assert response.json["fields"]["contract"] == "is required"


def test_bad_customer_in_a_list_is_located(client):
    response = client.post("/predict", json=[STAYED, {}])
    assert response.status_code == 400
    assert "position 1" in response.json["error"]


@pytest.mark.parametrize("body", ["not json", "3", "null", ""])
def test_unusable_body(client, body):
    response = client.post("/predict", data=body, content_type="application/json")
    assert response.status_code == 400


def test_too_many_customers(client):
    assert client.post("/predict", json=[{}] * 1001).status_code == 400


def test_pages(client):
    assert client.get("/health").json == {"status": "ok"}
    assert client.get("/model").json["threshold"] > 0
    assert b"Will this customer leave?" in client.get("/").data
    assert client.get("/static/app.js").status_code == 200

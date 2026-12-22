# Telecom churn service

Estimates how likely a telecom customer is to leave, and shows what raises and lowers that chance. It comes with a JSON API and a demo page.

![The demo page scoring a customer at 87% likely to leave](docs/demo.png)

## Try it

Download [`docs/index.html`](docs/index.html) and open it in a browser. It holds the page and the model, so there is nothing to install.

To run the service itself:

```
pip install -r requirements.txt
python -m churn_service.app
```

or with Docker:

```
docker build -t churn-service .
docker run --rm -p 8080:8080 churn-service
```

Then open http://localhost:8080.

## API

`POST /predict` takes one customer, or a list of up to 1,000.

```
curl -X POST localhost:8080/predict -H 'Content-Type: application/json' -d @examples/churned.json
```

```
{
  "status": "Churned",
  "will_churn": true,
  "churn_probability": 0.5987,
  "threshold": 0.41,
  "factors": [
    {"feature": "contract", "label": "Contract", "value": "Month-to-Month", "effect": 0.957217},
    ...
  ]
}
```

- `status` is `Churned`, `Stayed`, or `Joined` for someone expected to stay who has been a customer for three months or less.
- `factors` lists all 11 inputs, largest effect first. An effect is in log-odds, compared with the average customer: above zero raises the chance of leaving.
- Extra fields are ignored. A missing or unusable field gets a 400 response that names it.

`GET /model` returns the inputs, their effects and the test results. `GET /health` is for uptime checks.

## How good is it?

Measured on 1,409 customers held back from training:

| | |
|---|---|
| ROC AUC (0.5 is guessing, 1 is perfect) | 0.889 |
| Share of leavers it catches | 74% |
| Share of flagged customers who did leave | 63% |
| Accuracy | 82% |

An earlier version reported 0.989. It used the customer's stated reason for leaving, which is only recorded once they have left. Without that, the same model scored 0.867 at telling leavers from the rest. [`notebooks/why_rebuilt.ipynb`](notebooks/why_rebuilt.ipynb) reproduces this and shows how the inputs were chosen.

Keep in mind:

- The data covers one quarter at one company, so expect a lower score elsewhere.
- Effects are patterns, not causes. Two-year customers leave less, but that does not prove a two-year contract would keep someone.
- One pattern looks odd: customers with exactly one referral left far more often than those with none. The data does not say why.

## How it works

The model is a logistic regression over groups, such as "1–3 months" or "One Year". Training writes it to `churn_service/model.json` as a starting point plus one effect per group. Scoring adds those up, so the explanation is the actual calculation, and the running service needs no machine learning libraries.

| Path | |
|---|---|
| `churn_service/features.py` | The inputs, and the rules for reading a customer |
| `churn_service/train.py` | Trains and tests the model, writes `model.json` |
| `churn_service/model.py` | Scores a customer |
| `churn_service/app.py`, `static/` | The API and the demo page |
| `scripts/build_demo.py` | Packs the demo into `docs/index.html` |
| `data/` | The dataset and its data dictionary |

## Develop

```
pip install -r requirements-dev.txt
python -m churn_service.train    # retrain
python scripts/build_demo.py     # then rebuild the standalone page
pytest
```

## Data

[Telecom Customer Churn by Maven Analytics](https://www.kaggle.com/datasets/shilongzhuang/telecom-customer-churn-by-maven-analytics): 7,043 customers of a California telecom company in Q2 2022.

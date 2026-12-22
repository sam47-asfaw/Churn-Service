"""The web service: a scoring API and the demo page."""

from flask import Flask, jsonify, request

from .features import InvalidCustomer
from .model import load, score

MAX_CUSTOMERS = 1000

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 2 * 1024 * 1024
app.json.sort_keys = False
model = load()


@app.get("/")
def home():
    return app.send_static_file("index.html")


@app.get("/health")
def health():
    return jsonify(status="ok")


@app.get("/model")
def describe():
    """The inputs, their effects, the cut-off and the test results."""
    return jsonify(model)


@app.post("/predict")
def predict():
    """Score one customer (an object) or up to 1,000 (a list)."""
    body = request.get_json(silent=True)
    if isinstance(body, dict):
        try:
            return jsonify(score(model, body))
        except InvalidCustomer as error:
            return jsonify(error="Invalid customer", fields=error.errors), 400
    if not isinstance(body, list):
        return jsonify(error="Send a customer as a JSON object, or a list of them"), 400
    if len(body) > MAX_CUSTOMERS:
        return jsonify(error=f"Send at most {MAX_CUSTOMERS} customers at a time"), 400
    results = []
    for position, customer in enumerate(body):
        try:
            results.append(score(model, customer))
        except InvalidCustomer as error:
            return jsonify(error=f"Invalid customer at position {position}",
                           fields=error.errors), 400
    return jsonify(results)


if __name__ == "__main__":
    app.run(port=8080)

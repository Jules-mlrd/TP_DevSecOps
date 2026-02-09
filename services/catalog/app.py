from flask import Flask, jsonify, request
import os


app = Flask(__name__)


CATALOG_ITEMS = [
    {"id": 1, "name": "Item A", "price": 10.0},
    {"id": 2, "name": "Item B", "price": 20.0},
]


@app.route("/health", methods=["GET"])
def health() -> tuple[dict, int]:
    """
    Simple health endpoint used by Docker healthchecks and monitoring scripts.
    """
    return jsonify(status="ok", service="catalog"), 200


@app.route("/items", methods=["GET"])
def items() -> tuple[dict, int]:
    """
    Trivial in-memory catalog used only to give the microservice
    something concrete to expose.
    """
    return jsonify(items=CATALOG_ITEMS), 200


@app.post("/discount")
def discount() -> tuple[dict, int]:
    """
    Simple discount endpoint used both for business logic and
    as a concrete example for tests / gates.
    """
    body = request.get_json(force=True) or {}
    pct = int(body.get("pct", 0))
    if not CATALOG_ITEMS:
        return jsonify(error="no_items"), 400
    price = CATALOG_ITEMS[0]["price"]
    new_price = price * (100 - pct) / 100
    return jsonify(new_price=new_price), 200


if __name__ == "__main__":
    port = int(os.getenv("PORT", "5000"))
    app.run(host="0.0.0.0", port=port)


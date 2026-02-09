from flask import Flask, jsonify, request
import os
import requests


app = Flask(__name__)


CATALOG_BASE_URL = os.getenv("CATALOG_BASE_URL", "http://catalog:5000")


@app.route("/health", methods=["GET"])
def health() -> tuple[dict, int]:
    """
    Simple health endpoint used by Docker healthchecks and monitoring scripts.
    """
    return jsonify(status="ok", service="api-gateway"), 200


@app.route("/items", methods=["GET"])
def list_items() -> tuple[dict, int]:
    """
    Proxy endpoint that forwards the request to the catalog microservice.
    This keeps the example minimal while still illustrating an API gateway pattern.
    """
    try:
        resp = requests.get(f"{CATALOG_BASE_URL}/items", timeout=3)
        resp.raise_for_status()
    except requests.RequestException as exc:
        app.logger.error("Error calling catalog service: %s", exc)
        return jsonify(error="catalog_unavailable"), 503

    data = resp.json()
    return jsonify(data), 200


if __name__ == "__main__":
    port = int(os.getenv("PORT", "5000"))
    app.run(host="0.0.0.0", port=port)


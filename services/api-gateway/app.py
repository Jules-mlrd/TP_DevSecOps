from flask import Flask, jsonify, request, g
import os
import requests
import time
import uuid
import json
import logging
import sys


app = Flask(__name__)

# Partie B : une ligne JSON brute par requête sur stdout. Sans ce réglage, le logger de Flask
# n'émet rien sous le niveau WARNING en production (gunicorn) et préfixe chaque ligne,
# ce qui empêche la gate d'exécution (monitoring/log_gate.sh) de retrouver les logs.
_json_handler = logging.StreamHandler(sys.stdout)
_json_handler.setFormatter(logging.Formatter("%(message)s"))
app.logger.handlers = [_json_handler]
app.logger.setLevel(logging.INFO)
app.logger.propagate = False


CATALOG_BASE_URL = os.getenv("CATALOG_BASE_URL", "http://catalog:5000")
SERVICE_NAME = "api-gateway"


@app.before_request
def _before_request_logging() -> None:
    """
    Store the start time and a request id for the incoming request.
    If the client provided X-Request-Id, reuse it, otherwise generate a UUID.
    """
    g.t0 = time.time()
    incoming_rid = request.headers.get("X-Request-Id")
    g.request_id = incoming_rid if incoming_rid else str(uuid.uuid4())


@app.after_request
def _after_request_logging(response):
    """
    Log one JSON line per request with basic HTTP information and latency.
    Also propagate X-Request-Id back to the client.
    """
    t0 = getattr(g, "t0", None)
    latency_ms = None
    if t0 is not None:
        latency_ms = int((time.time() - t0) * 1000)

    request_id = getattr(g, "request_id", None)
    if request_id is None:
        request_id = request.headers.get("X-Request-Id") or str(uuid.uuid4())

    query_string = request.query_string.decode("utf-8", errors="replace")
    if len(query_string) > 200:
        query_string = query_string[:200]

    log_record = {
        "ts": time.time(),
        "level": "INFO",
        "service": SERVICE_NAME,
        "request_id": request_id,
        "method": request.method,
        "path": request.path,
        "status": response.status_code,
        "latency_ms": latency_ms,
        "query_string": query_string,
    }
    app.logger.info(json.dumps(log_record, ensure_ascii=False))

    response.headers["X-Request-Id"] = request_id
    return response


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


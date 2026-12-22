from flask import Flask, jsonify, request, g
import os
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


CATALOG_ITEMS = [
    {"id": 1, "name": "Item A", "price": 10.0},
    {"id": 2, "name": "Item B", "price": 20.0},
]


SERVICE_NAME = "catalog"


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

    # Truncate query string to avoid logging too much / sensitive data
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

    # Return the request id to the caller
    response.headers["X-Request-Id"] = request_id
    return response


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


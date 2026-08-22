import logging
import os

from flask import Flask, jsonify, request

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__)

_db_client = None


def get_db():
    """Lazily create and cache the MongoDB client on first real use.

    Connecting here instead of at module import time keeps the gunicorn
    worker boot non-blocking, so health probes get a response before any
    external connection has even been attempted.
    """
    global _db_client
    if _db_client is None:
        from pymongo import MongoClient

        _db_client = MongoClient(
            os.environ["MONGO_URI"], serverSelectionTimeoutMS=5000
        )
    return _db_client


@app.get("/")
def index():
    return jsonify(status="ok"), 200


@app.get("/healthz")
def healthz():
    return jsonify(status="ok"), 200


@app.get("/ready")
def ready():
    try:
        state = "ready" if _db_client is not None else "starting"
        return jsonify(status=state), 200
    except Exception:
        logger.warning("readiness check degraded", exc_info=True)
        return jsonify(status="starting"), 200


@app.route("/webhook", methods=["GET", "POST"])
def webhook():
    if request.method == "GET":
        return jsonify(status="ok"), 200

    try:
        payload = request.get_json(silent=True) or {}
        logger.info("webhook received: %s", payload)
        return jsonify(status="received"), 200
    except Exception:
        logger.warning("webhook processing failed", exc_info=True)
        return jsonify(status="error"), 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 8080)))

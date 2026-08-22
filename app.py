# GEMINI_API_KEY, GEMINI_MODEL, WHATSAPP_ACCESS_TOKEN, WHATSAPP_PHONE_NUMBER_ID
# and WHATSAPP_VERIFY_TOKEN are read from the environment (Replit Secrets),
# never hardcoded here — see gemini_client.py / whatsapp_client.py.
import hashlib
import hmac
import logging
import os

from flask import Flask, jsonify, request

from gemini_client import generate_reply
from whatsapp_client import extract_incoming_message, send_text_message

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = Flask(__name__)

VERIFY_TOKEN = os.environ.get("WHATSAPP_VERIFY_TOKEN")
APP_SECRET = os.environ.get("WHATSAPP_APP_SECRET")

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


def _signature_valid(payload_body: bytes, signature_header: str | None) -> bool:
    """Verify Meta's X-Hub-Signature-256 header, when configured."""
    if not APP_SECRET or not signature_header:
        return True
    try:
        expected = "sha256=" + hmac.new(
            APP_SECRET.encode(), payload_body, hashlib.sha256
        ).hexdigest()
        return hmac.compare_digest(expected, signature_header)
    except Exception:
        return False


@app.route("/webhook", methods=["GET", "POST"])
def webhook():
    if request.method == "GET":
        mode = request.args.get("hub.mode")
        challenge = request.args.get("hub.challenge")

        if mode is None and challenge is None:
            # Plain probe from the orchestrator/load balancer, not a Meta
            # verification handshake — always answer 200 here.
            return jsonify(status="ok"), 200

        token = request.args.get("hub.verify_token")
        if mode == "subscribe" and VERIFY_TOKEN and token == VERIFY_TOKEN:
            return challenge, 200

        logger.warning("webhook verification rejected: mode=%s", mode)
        return "Forbidden", 403

    try:
        if not _signature_valid(
            request.get_data(), request.headers.get("X-Hub-Signature-256")
        ):
            logger.warning("webhook signature mismatch")
            return jsonify(status="rejected"), 403

        payload = request.get_json(silent=True) or {}
        logger.info("webhook event received")

        from_number, text = extract_incoming_message(payload)
        if from_number and text:
            try:
                reply = generate_reply(text)
                send_text_message(from_number, reply)
            except Exception:
                logger.warning("gemini/whatsapp reply pipeline failed", exc_info=True)

        return jsonify(status="received"), 200
    except Exception:
        logger.warning("webhook processing failed", exc_info=True)
        return jsonify(status="error"), 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 8080)))

import os

import requests

WHATSAPP_ACCESS_TOKEN = os.environ.get("WHATSAPP_ACCESS_TOKEN")
WHATSAPP_PHONE_NUMBER_ID = os.environ.get("WHATSAPP_PHONE_NUMBER_ID")
WHATSAPP_API_VERSION = os.environ.get("WHATSAPP_API_VERSION", "v20.0")


def send_text_message(to: str, body: str) -> None:
    if not WHATSAPP_ACCESS_TOKEN or not WHATSAPP_PHONE_NUMBER_ID:
        raise RuntimeError(
            "WHATSAPP_ACCESS_TOKEN / WHATSAPP_PHONE_NUMBER_ID is not configured"
        )

    url = (
        f"https://graph.facebook.com/{WHATSAPP_API_VERSION}/"
        f"{WHATSAPP_PHONE_NUMBER_ID}/messages"
    )
    response = requests.post(
        url,
        headers={"Authorization": f"Bearer {WHATSAPP_ACCESS_TOKEN}"},
        json={"messaging_product": "whatsapp", "to": to, "text": {"body": body}},
        timeout=10,
    )
    response.raise_for_status()


def extract_incoming_message(payload: dict):
    """Pull (from_number, text) out of a WhatsApp Cloud API webhook payload.

    Returns (None, None) for non-message events (delivery/read statuses,
    unrecognized shapes) so callers can skip them without special-casing.
    """
    try:
        value = payload["entry"][0]["changes"][0]["value"]
        messages = value.get("messages")
        if not messages:
            return None, None
        message = messages[0]
        return message["from"], message.get("text", {}).get("body")
    except (KeyError, IndexError, TypeError):
        return None, None

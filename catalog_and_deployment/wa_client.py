"""WhatsApp Cloud API helpers: send a text message, verify Meta's signature."""
import hashlib
import hmac
import os

import requests
from dotenv import load_dotenv

load_dotenv()


def verify_signature(raw_body: bytes, header: str | None) -> bool:
    """Meta signs every webhook call: header X-Hub-Signature-256 = 'sha256=' + HMAC_SHA256(app_secret, body)."""
    secret = os.getenv("WHATSAPP_APP_SECRET", "")
    if not secret or not header or not header.startswith("sha256="):
        return False
    expected = hmac.new(secret.encode(), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, header.split("=", 1)[1])


def send_text(to: str, text: str) -> bool:
    url = (f"https://graph.facebook.com/{os.getenv('GRAPH_API_VERSION', 'v23.0')}/"
           f"{os.getenv('WHATSAPP_PHONE_NUMBER_ID')}/messages")
    payload = {"messaging_product": "whatsapp", "to": to, "type": "text",
               "text": {"body": text[:4000], "preview_url": False}}
    try:
        r = requests.post(url, json=payload, timeout=15,
                          headers={"Authorization": f"Bearer {os.getenv('WHATSAPP_TOKEN')}"})
        if r.status_code >= 400:
            print(f"[wa_client] send failed {r.status_code}: {r.text}", flush=True)
            return False
        return True
    except requests.RequestException as e:
        print(f"[wa_client] send error: {e}", flush=True)
        return False
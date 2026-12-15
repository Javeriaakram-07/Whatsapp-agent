"""WhatsApp webhook (FastAPI).

GET  /webhook   Meta verifies your URL once (verify token + challenge).
POST /webhook   Meta sends every customer message here. We: check the signature, ignore duplicates,
                return 200 immediately, then reply in the background.
Run locally:    uvicorn main:app --reload --port 8000
"""
import json
import os
from collections import OrderedDict
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import BackgroundTasks, FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import PlainTextResponse

import catalog_store
import brain_stub as brain          # when Javeria and Ayesha are ready, import their real modules here
import wa_client

load_dotenv()


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        print("[startup] catalog index documents:", catalog_store.ensure_index(), flush=True)
    except Exception as e:  # noqa: BLE001 - the server must still start
        print(f"[startup] could not build the index: {type(e).__name__}: {e}", flush=True)
    yield


app = FastAPI(title="Noor Clothing WhatsApp Assistant", lifespan=lifespan)

SEEN: "OrderedDict[str, bool]" = OrderedDict()   # message ids already handled (Meta retries when we are slow)
FALLBACK = "Sorry, something went wrong on our side. Please send your message again in a moment."


def is_duplicate(msg_id: str) -> bool:
    if msg_id in SEEN:
        return True
    SEEN[msg_id] = True
    while len(SEEN) > 5000:
        SEEN.popitem(last=False)
    return False


@app.get("/")
def health():
    return {"status": "ok"}


@app.get("/webhook")
def verify(mode: str = Query(None, alias="hub.mode"), token: str = Query(None, alias="hub.verify_token"),
           challenge: str = Query(None, alias="hub.challenge")):
    if mode == "subscribe" and token and token == os.getenv("WHATSAPP_VERIFY_TOKEN"):
        return PlainTextResponse(challenge or "")
    raise HTTPException(status_code=403, detail="Verification failed")


def process(phone: str, text: str) -> None:
    """Runs after we already answered Meta with 200."""
    try:
        brain.save_message(phone, "in", text)
        reply = brain.handle_message(phone, text)
    except Exception as e:  # noqa: BLE001
        print(f"[process] ERROR {type(e).__name__}: {e}", flush=True)
        reply = FALLBACK
    if wa_client.send_text(phone, reply):
        brain.save_message(phone, "out", reply)


@app.post("/webhook")
async def receive(request: Request, background: BackgroundTasks):
    raw = await request.body()
    if not wa_client.verify_signature(raw, request.headers.get("X-Hub-Signature-256")):
        raise HTTPException(status_code=403, detail="Bad signature")
    payload = json.loads(raw or b"{}")
    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            for st in change.get("value", {}).get("statuses", []):
                err = st.get("errors")
                print(f"[status] {st.get('status')} to {st.get('recipient_id')} {err if err else ''}", flush=True)
            for msg in change.get("value", {}).get("messages", []):   # 'statuses' (delivered/read) are ignored
                if is_duplicate(msg["id"]):
                    continue
                phone = msg["from"]
                if msg.get("type") == "text":
                    background.add_task(process, phone, msg["text"]["body"])
                else:
                    background.add_task(wa_client.send_text, phone,
                                        "Please send your message as text. Shukriya!")
    return Response(status_code=200)
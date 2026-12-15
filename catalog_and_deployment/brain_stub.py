"""TEMPORARY dummy versions of your teammates' parts, using the agreed formats.
Javeria replaces understand() and handle_message(); Ayesha replaces handle_order() and the save_* functions.
"""
import catalog_agent


def understand(msg: str) -> dict:          # Javeria: real intent model
    m = msg.lower()
    intent = ("refund" if "refund" in m or "wapis" in m else
              "complaint" if any(w in m for w in ("torn", "damaged", "complaint", "kharab")) else
              "order" if any(w in m for w in ("order", "buy", "khareedna")) else
              "price" if any(w in m for w in ("price", "kitne", "kitna", "qeemat")) else "inquiry")
    return {"intent": intent, "confidence": 0.9, "product": None, "qty": None, "address": None}


def handle_order(data: dict, state: dict) -> dict:   # Ayesha: real order agent
    return {"reply": "Order taking is not connected yet.", "state": state, "done": False}


def save_message(phone: str, direction: str, text: str) -> None:   # Ayesha: Supabase
    print(f"[save_message] {direction} {phone}: {text[:80]}")


def save_order(order: dict) -> None:                               # Ayesha
    print("[save_order]", order)


def save_alert(phone: str, reason: str, summary: str) -> None:     # Ayesha
    print(f"[save_alert] {phone}: {reason} | {summary}")


def handle_message(phone: str, text: str) -> str:   # Javeria: real orchestrator
    data = understand(text)
    if data["intent"] in ("complaint", "refund") or data["confidence"] < 0.5:
        save_alert(phone, data["intent"], text[:200])
        return "Sorry about that. I have informed the owner, who will contact you personally."
    if data["intent"] == "order":
        return handle_order(data, {})["reply"]
    return catalog_agent.answer(text, data)["reply"]
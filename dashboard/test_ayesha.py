"""Run: python dashboard/test_ayesha.py   (uses a temporary local database, no internet needed)"""
import os, sys, tempfile
os.environ.pop("SUPABASE_URL", None)
os.environ["LOCAL_DB_PATH"] = os.path.join(tempfile.mkdtemp(), "t.db")
sys.path.insert(0, os.path.dirname(__file__))
import db, order_agent as oa


def chat(msgs, phone="923001234567"):
    state, replies, done = None, [], False
    for m in msgs:
        r = oa.handle_order({"msg": m, "phone": phone}, state)
        state, done = r["state"], r["done"]
        replies.append(r["reply"])
    return replies, state, done


def test_full_order():
    before = len(db.get_orders())
    rep, st, done = chat(["I want Black Cotton Kurta", "M", "2", "Ali Khan",
                          "House 5, Street 3, Model Town, Lahore", "COD", "yes"])
    assert "Total" in rep[-2] and "4650" in rep[-2], rep[-2]      # 2*2200 + 250
    assert done and st["order"]["total"] == 4650
    orders = db.get_orders()
    assert len(orders) == before + 1 and orders[0]["name"] == "Ali Khan" and orders[0]["total"] == 4650

def test_one_message_order():
    rep, st, done = chat(["K1 size L 3 pieces", "Sara", "Hostel 2, Canal Road, Lahore", "cash on delivery"])
    assert "Reply YES" in rep[-1] and st["qty"] == 3 and st["size"] == "L"

def test_out_of_stock():
    rep, st, done = chat(["I want Wool Shawl"])
    assert "out of stock" in rep[0] and st["item"] is None

def test_invalid_input():
    rep, st, done = chat(["K2", "XL", "M", "50", "3"])
    assert "not available" in rep[1]                  # K2 has no XL
    assert "between 1 and" in rep[3] or "only 8" in rep[3]
    assert st["qty"] == 3
    rep, st, _ = chat(["K1", "M", "2", "12345", "Bilal", "hi", "Street 4 Garden Town Lahore", "bitcoin"])
    assert "name" in rep[3].lower() and "incomplete" in rep[5] and "only accept" in rep[7].lower()

def test_unknown_item():
    rep, st, _ = chat(["Hello", "red saree"])
    assert "couldn't find" in rep[1]

def test_cancel_and_change():
    rep, st, done = chat(["K1", "M", "2", "Ali", "Street 4 Garden Town Lahore", "COD", "cancel"])
    assert done and "cancelled" in rep[-1]
    rep, st, done = chat(["K1", "M", "2", "Ali", "Street 4 Garden Town Lahore", "COD", "change size to L", ])
    assert st["size"] == "L" and st["step"] == "confirm" and "Reply YES" in rep[-1]
    rep, st, done = chat(["K1", "M", "2", "Ali", "Street 4 Garden Town Lahore", "COD", "change quantity", "1", "maybe"])
    assert st["qty"] == 1 and "YES" in rep[-1]

def test_roman_urdu():
    rep, st, done = chat(["mujhe Maroon Embroidered Kurta chahiye", "M", "ek adad", "Ahmed", "Gulberg, Lahore Main Boulevard", "cod", "haan"])
    assert "Aap" in rep[0] or "size" in rep[0].lower()
    assert done and st["order"]["items"][0]["id"] == "K3"

def test_alerts_messages():
    db.save_message("92300", "in", "hello"); db.save_alert("92300", "refund", "wants refund")
    assert db.get_messages()[0]["text"] == "hello" and db.get_alerts()[0]["reason"] == "refund"
    db.save_order({"phone": "9", "items": [], "name": "x", "address": "y", "payment": "COD",
                   "subtotal_pkr": 100, "delivery_pkr": 250, "total_pkr": 350})   # orchestrator format
    assert db.get_orders()[0]["total"] == 350


if __name__ == "__main__":
    for n, f in list(globals().items()):
        if n.startswith("test_"):
            try: f(); print("PASS", n)
            except AssertionError as e: print("FAIL", n, e); raise

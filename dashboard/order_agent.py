"""Ayesha: Order Agent.

handle_order(data, state) -> {reply, state, done}

data  : {"msg": str, "phone": str (optional), and optionally the extracted fields
         "product", "qty", "size", "address" from understand()}
state : None for a new order, otherwise the state returned by the previous call.

Collects item, size, quantity, name, address, payment; shows a summary; saves the order
only after an explicit yes. Handles changes, cancellation, invalid input, out-of-stock.
All prices, stock and totals come from brain/catalog.csv in code, never from the model.
Replies in English, Roman Urdu or Urdu script (follows the customer).
"""
import csv, re
from pathlib import Path

try:
    from . import db
except ImportError:  # run as a plain script
    import db

CATALOG_PATH = Path(__file__).resolve().parents[1] / "brain" / "catalog.csv"
DELIVERY = 250                      # same as the store info in brain/agent.py
PAYMENT_METHODS = {"Cash on Delivery": ["cod", "cash on delivery", "cash", "delivery par", "delivery pe",
                                        "کیش", "کیش آن ڈلیوری"]}


def load_catalog():
    with CATALOG_PATH.open(encoding="utf-8-sig") as f:
        return {r["id"]: r for r in csv.DictReader(f)}


CATALOG = load_catalog()

# ---------------------------------------------------------------- language & wording
ROMAN_WORDS = {"mujhe", "chahiye", "chahye", "kitne", "kitna", "ka", "ki", "ke", "hai", "hain", "nahi", "nahin",
               "haan", "han", "ji", "jee", "kar", "karo", "do", "dein", "den", "aur", "mera", "meri", "apna",
               "bhej", "bhejo", "theek", "thik", "acha", "accha", "ek", "teen", "char", "paanch", "adad",
               "badal", "tabdeel", "rehne", "rehny", "naam", "pata", "wala", "wali", "lena", "lunga", "chahta",
               "chahti", "krdo", "kardo", "krna", "karna", "order", "shukriya", "abhi", "bilkul"}
YES = {"yes", "y", "yeah", "yep", "ok", "okay", "confirm", "confirmed", "sure", "haan", "han", "ji", "jee",
       "theek", "thik", "bilkul", "done", "correct", "yup", "ہاں", "جی", "ٹھیک", "کنفرم"}
CANCEL_WORDS = ["cancel", "never mind", "nevermind", "stop order", "forget it", "dont want", "don't want",
                "nahi chahiye", "nahin chahiye", "rehne do", "rehny do", "mat karo", "cancel kar", "cancel kr",
                "منسوخ", "کینسل", "نہیں چاہیے", "رہنے دیں"]
NO = {"no", "n", "nope", "nahi", "nahin", "نہیں"}
CHANGE_WORDS = ["change", "edit", "wrong", "modify", "badal", "tabdeel", "galat", "بدل", "تبدیل", "غلط"]
NUMBER_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "ek": 1, "do": 2, "teen": 3,
                "char": 4, "chaar": 4, "paanch": 5, "panch": 5, "ایک": 1, "دو": 2, "تین": 3, "چار": 4, "پانچ": 5}
FIELD_WORDS = {  # words a customer uses to say WHAT they want to change
    "item": ["item", "product", "kurta", "suit", "shirt", "shawl", "dress", "ٹم", "آئٹم"],
    "size": ["size", "سائز"],
    "qty": ["qty", "quantity", "pieces", "piece", "adad", "تعداد"],
    "name": ["name", "naam", "نام"],
    "address": ["address", "pata", "پتہ", "پتا"],
    "payment": ["payment", "pay", "paise", "ادائیگی"],
}


def detect_lang(text, fallback="en"):
    if re.search(r"[؀-ۿ]", text):
        return "ur"
    words = set(re.findall(r"[a-z]+", text.lower()))
    return "ro" if len(words & ROMAN_WORDS) >= 1 and words & (ROMAN_WORDS - {"do", "order", "ek", "ji"}) else fallback


T = {  # reply templates: en / ro (Roman Urdu) / ur
    "ask_item": {"en": "Which item would you like to order?\n{menu}",
                 "ro": "Aap kaun si item order karna chahte hain?\n{menu}",
                 "ur": "آپ کون سی آئٹم آرڈر کرنا چاہتے ہیں؟\n{menu}"},
    "unknown_item": {"en": "Sorry, I couldn't find that item in our catalog. Please choose from:\n{menu}",
                     "ro": "Maaf kijiye, yeh item hamare catalog mein nahi hai. In mein se chunein:\n{menu}",
                     "ur": "معذرت، یہ آئٹم ہمارے کیٹلاگ میں نہیں ہے۔ ان میں سے چنیں:\n{menu}"},
    "out_of_stock": {"en": "Sorry, {name} is out of stock right now. Similar items in stock:\n{alts}\nWould you like one of these?",
                     "ro": "Maaf kijiye, {name} abhi stock mein nahi hai. Mojooda items:\n{alts}\nKya in mein se koi chahiye?",
                     "ur": "معذرت، {name} ابھی اسٹاک میں نہیں ہے۔ دستیاب آئٹمز:\n{alts}\nکیا ان میں سے کوئی چاہیے؟"},
    "out_of_stock_none": {"en": "Sorry, {name} is out of stock right now and I have no similar item in stock. Please pick another item:\n{menu}",
                          "ro": "Maaf kijiye, {name} abhi stock mein nahi hai. Koi aur item chunein:\n{menu}",
                          "ur": "معذرت، {name} ابھی اسٹاک میں نہیں ہے۔ کوئی اور آئٹم چنیں:\n{menu}"},
    "ask_size": {"en": "{name} comes in sizes: {sizes}. Which size do you want?",
                 "ro": "{name} in sizes mojood hain: {sizes}. Aap ko kaun sa size chahiye?",
                 "ur": "{name} ان سائز میں دستیاب ہے: {sizes}۔ آپ کو کون سا سائز چاہیے؟"},
    "bad_size": {"en": "Size {size} is not available for {name}. Available sizes: {sizes}.",
                 "ro": "{name} ka size {size} available nahi hai. Available sizes: {sizes}.",
                 "ur": "{name} کا سائز {size} دستیاب نہیں ہے۔ دستیاب سائز: {sizes}۔"},
    "ask_qty": {"en": "How many pieces? (We have {stock} in stock)",
                "ro": "Kitne pieces chahiye? (Stock mein {stock} hain)",
                "ur": "کتنے پیس چاہیے؟ (اسٹاک میں {stock} ہیں)"},
    "bad_qty": {"en": "Please send a number between 1 and {stock}.",
                "ro": "Barae meherbani 1 se {stock} ke darmiyan number likhein.",
                "ur": "براہ کرم 1 سے {stock} کے درمیان نمبر لکھیں۔"},
    "too_many": {"en": "Sorry, only {stock} of {name} (size {size}) in stock. Please choose {stock} or fewer.",
                 "ro": "Maaf kijiye, {name} (size {size}) ke sirf {stock} pieces hain. {stock} ya us se kam likhein.",
                 "ur": "معذرت، {name} (سائز {size}) کے صرف {stock} پیس ہیں۔ {stock} یا کم لکھیں۔"},
    "ask_name": {"en": "May I have your full name for the order?",
                 "ro": "Order ke liye apna poora naam bata dein?",
                 "ur": "آرڈر کے لیے اپنا پورا نام بتا دیں؟"},
    "bad_name": {"en": "That doesn't look like a name. Please type your name (letters only).",
                 "ro": "Yeh naam nahi lag raha. Apna naam likhein (sirf huroof).",
                 "ur": "یہ نام نہیں لگتا۔ اپنا نام لکھیں (صرف حروف)۔"},
    "ask_address": {"en": "Please send your full delivery address (house/hostel/shop, street, area and city).",
                    "ro": "Apna poora delivery address bhejein (ghar/hostel/shop, street, area aur city).",
                    "ur": "اپنا مکمل ڈلیوری ایڈریس بھیجیں (گھر/ہاسٹل/دکان، گلی، علاقہ اور شہر)۔"},
    "bad_address": {"en": "The address looks incomplete. Please add street/area and city. Delivery needs a full address.",
                    "ro": "Address adhoora lag raha hai. Street/area aur city bhi likhein, delivery ke liye poora address chahiye.",
                    "ur": "ایڈریس ادھورا لگتا ہے۔ گلی/علاقہ اور شہر بھی لکھیں، ڈلیوری کے لیے مکمل ایڈریس ضروری ہے۔"},
    "ask_payment": {"en": "How would you like to pay? We accept: {methods}.",
                    "ro": "Payment kaise karein ge? Hum accept karte hain: {methods}.",
                    "ur": "ادائیگی کیسے کریں گے؟ ہم قبول کرتے ہیں: {methods}۔"},
    "bad_payment": {"en": "Sorry, we only accept: {methods}. Which one do you choose?",
                    "ro": "Maaf kijiye, sirf yeh payment method hai: {methods}. Kaun sa chunein ge?",
                    "ur": "معذرت، صرف یہ طریقہ دستیاب ہے: {methods}۔ کون سا چنیں گے؟"},
    "summary": {"en": "Please check your order:\n{lines}\nSubtotal: {sub} PKR\nDelivery: {dlv} PKR\nTotal: {tot} PKR\nName: {name}\nAddress: {address}\nPayment: {payment}\n\nReply YES to confirm, CANCEL to cancel, or tell me what to change.",
                "ro": "Apna order check karein:\n{lines}\nSubtotal: {sub} PKR\nDelivery: {dlv} PKR\nTotal: {tot} PKR\nNaam: {name}\nAddress: {address}\nPayment: {payment}\n\nConfirm ke liye YES likhein, cancel ke liye CANCEL, ya bata dein kya badalna hai.",
                "ur": "اپنا آرڈر چیک کریں:\n{lines}\nسب ٹوٹل: {sub} PKR\nڈلیوری: {dlv} PKR\nکل: {tot} PKR\nنام: {name}\nایڈریس: {address}\nادائیگی: {payment}\n\nتصدیق کے لیے YES لکھیں، منسوخی کے لیے CANCEL، یا بتائیں کیا بدلنا ہے۔"},
    "confirm_again": {"en": "Please reply YES to confirm, CANCEL to cancel, or say what you want to change (item, size, quantity, name, address or payment).",
                      "ro": "Confirm ke liye YES likhein, cancel ke liye CANCEL, ya batayein kya badalna hai (item, size, quantity, naam, address ya payment).",
                      "ur": "تصدیق کے لیے YES، منسوخی کے لیے CANCEL لکھیں، یا بتائیں کیا بدلنا ہے (آئٹم، سائز، تعداد، نام، ایڈریس یا ادائیگی)۔"},
    "done": {"en": "Thank you, {name}! Your order #{ref} is confirmed. Total {tot} PKR. Delivery in 3 to 5 days.",
             "ro": "Shukriya {name}! Aap ka order #{ref} confirm ho gaya. Total {tot} PKR. Delivery 3 se 5 din mein hogi.",
             "ur": "شکریہ {name}! آپ کا آرڈر #{ref} کنفرم ہو گیا۔ کل {tot} PKR۔ ڈلیوری 3 سے 5 دن میں ہوگی۔"},
    "cancelled": {"en": "Your order has been cancelled. Message us anytime to order again.",
                  "ro": "Aap ka order cancel kar diya gaya hai. Dobara order ke liye kabhi bhi message karein.",
                  "ur": "آپ کا آرڈر منسوخ کر دیا گیا ہے۔ دوبارہ آرڈر کے لیے کبھی بھی پیغام کریں۔"},
    "stock_changed": {"en": "Sorry, stock changed and this order can no longer be placed ({why}). Please start again.",
                      "ro": "Maaf kijiye, stock change ho gaya aur yeh order nahi ho sakta ({why}). Dobara shuru karein.",
                      "ur": "معذرت، اسٹاک بدل گیا ہے اور یہ آرڈر نہیں ہو سکتا ({why})۔ دوبارہ شروع کریں۔"},
    "save_failed": {"en": "Sorry, I couldn't save your order right now. The owner has been notified and will contact you.",
                    "ro": "Maaf kijiye, order abhi save nahi ho saka. Owner ko bata diya gaya hai, woh aap se rabta karein ge.",
                    "ur": "معذرت، آرڈر ابھی محفوظ نہیں ہو سکا۔ مالک کو اطلاع دے دی گئی ہے، وہ آپ سے رابطہ کریں گے۔"},
}


def say(key, lang, **kw):
    return T[key][lang].format(**kw)


# ---------------------------------------------------------------- parsing helpers
def norm(text):
    return re.sub(r"\s+", " ", text.strip().lower())


def menu():
    return "\n".join(f"- {p['id']}: {p['name']} ({p['price_pkr']} PKR)" for p in CATALOG.values() if int(p["stock"]) > 0)


def find_product(text, hint=None):
    """Match a catalog item by id, full name, or by name words. Returns product or None."""
    t = norm(" ".join(x for x in (hint, text) if x))
    for p in CATALOG.values():                       # id such as K1 or S2
        if re.search(rf"\b{p['id'].lower()}\b", t):
            return p
    best, best_score = None, 0
    for p in CATALOG.values():
        words = [w for w in re.findall(r"[a-z]+", p["name"].lower())]
        score = sum(1 for w in words if re.search(rf"\b{w}\b", t))
        if p["name"].lower() in t:
            score += 10
        if score > best_score:
            best, best_score = p, score
    # a lone generic word like "kurta" matches several items: accept only if one item matches best
    if best_score == 0:
        return None
    ties = [p for p in CATALOG.values()
            if sum(1 for w in re.findall(r"[a-z]+", p["name"].lower()) if re.search(rf"\b{w}\b", t)) == best_score
            and p["name"].lower() not in t]
    if len(ties) > 1 and best_score < 10:
        colour_or_distinct = [p for p in ties if best_score >= 2]
        return colour_or_distinct[0] if len(colour_or_distinct) == 1 else None
    return best


def candidates(text):
    """All products whose category or name words appear in text (for 'kurta' style messages)."""
    t = norm(text)
    return [p for p in CATALOG.values() if re.search(rf"\b{p['category']}s?\b", t)]


def parse_size(text, product=None, loose=False):
    t = text.strip()
    m = re.search(r"\bsize\s*[:\-]?\s*(xxl|xl|s|m|l|free)\b", t, re.I)
    if m:
        return m.group(1).upper() if m.group(1).lower() != "free" else "Free"
    if loose:  # we just asked for the size: a single token is the answer
        tok = re.sub(r"[^A-Za-z]", "", t)
        if tok.lower() in {"s", "m", "l", "xl", "xxl", "free", "small", "medium", "large"}:
            return {"small": "S", "medium": "M", "large": "L", "free": "Free"}.get(tok.lower(), tok.upper())
    m = re.search(r"(?<![A-Za-z0-9])(XXL|XL|S|M|L)(?![A-Za-z0-9])", t)   # capital letters only
    return m.group(1) if m else None


def parse_qty(text, loose=False):
    t = norm(text)
    m = re.search(r"(?:qty|quantity|x)\s*[:\-]?\s*(\d{1,3})\b|\b(\d{1,3})\s*(?:pcs?|pieces?|piece|adad|items?|x\b)", t)
    if m:
        return int(m.group(1) or m.group(2))
    for w, n in NUMBER_WORDS.items():
        if re.search(rf"(?<!\w){w}(?!\w)\s*(?:pcs?|pieces?|piece|adad|items?|عدد|پیس)", t):
            return n
    if loose:
        if re.fullmatch(r"\d{1,3}", t):
            return int(t)
        if t in NUMBER_WORDS:
            return NUMBER_WORDS[t]
        m = re.search(r"\b(\d{1,3})\b", t)
        if m:
            return int(m.group(1))
        for w, n in NUMBER_WORDS.items():
            if re.search(rf"(?<!\w){w}(?!\w)", t):
                return n
    return None


def parse_payment(text):
    t = norm(text)
    for method, keys in PAYMENT_METHODS.items():
        if any(re.search(rf"(?<!\w){re.escape(k)}(?!\w)", t) for k in keys):
            return method
    return None


def is_yes(text):
    t = norm(re.sub(r"[.!?،]", " ", text))
    return t in YES or bool(set(t.split()) & {"yes", "confirm", "confirmed", "haan", "ہاں"}) and not is_cancel(text)


def is_cancel(text):
    t = norm(text)
    return any(c in t for c in CANCEL_WORDS) or t in NO


def valid_name(text):
    t = text.strip()
    return 2 <= len(t) <= 40 and bool(re.fullmatch(r"[A-Za-z؀-ۿ .'\-]+", t)) and not is_cancel(t)


def valid_address(text):
    t = text.strip()
    return len(t) >= 10 and len(re.findall(r"[A-Za-z؀-ۿ]{2,}", t)) >= 2 and not is_cancel(t)


def change_target(text):
    t = norm(text)
    for field, words in FIELD_WORDS.items():
        if any(re.search(rf"(?<!\w){w}(?!\w)", t) for w in words):
            return field
    return None


# ---------------------------------------------------------------- conversation logic
NEW_STATE = {"step": "item", "lang": "en", "item": None, "size": None, "qty": None,
             "name": None, "address": None, "payment": None, "order": None}


def stock_problem(s):
    p = CATALOG[s["item"]]
    if int(p["stock"]) <= 0:
        return "out of stock"
    if s["size"] and s["size"].upper() not in p["sizes"].upper().split():
        return f"size {s['size']} unavailable"
    if s["qty"] and s["qty"] > int(p["stock"]):
        return f"only {p['stock']} left"
    return None


def next_missing(s):
    for step in ("item", "size", "qty", "name", "address", "payment"):
        if not s[step]:
            return step
    return "confirm"


def totals(s):
    p = CATALOG[s["item"]]
    sub = int(p["price_pkr"]) * s["qty"]
    return sub, DELIVERY, sub + DELIVERY


def prompt_for(step, s):
    lang = s["lang"]
    if step == "item":
        return say("ask_item", lang, menu=menu())
    p = CATALOG[s["item"]]
    if step == "size":
        return say("ask_size", lang, name=p["name"], sizes=", ".join(p["sizes"].split()))
    if step == "qty":
        return say("ask_qty", lang, stock=p["stock"])
    if step == "name":
        return say("ask_name", lang)
    if step == "address":
        return say("ask_address", lang)
    if step == "payment":
        return say("ask_payment", lang, methods=", ".join(PAYMENT_METHODS))
    sub, dlv, tot = totals(s)
    line = f"- {p['name']} | size {s['size']} | qty {s['qty']} | {int(p['price_pkr']) * s['qty']} PKR"
    return say("summary", lang, lines=line, sub=sub, dlv=dlv, tot=tot,
               name=s["name"], address=s["address"], payment=s["payment"])


def set_item(s, p):
    """Put a product in the order. Returns a reply string if it can't be used, else None."""
    lang = s["lang"]
    if int(p["stock"]) <= 0:
        alts = [a for a in CATALOG.values() if a["category"] == p["category"] and int(a["stock"]) > 0 and a["id"] != p["id"]]
        s["item"] = None
        if alts:
            return say("out_of_stock", lang, name=p["name"],
                       alts="\n".join(f"- {a['id']}: {a['name']} ({a['price_pkr']} PKR)" for a in alts))
        return say("out_of_stock_none", lang, name=p["name"], menu=menu())
    if s["item"] != p["id"]:
        s["size"] = s["qty"] = None if s["item"] else s["qty"]   # new product: ask size again
        if s["item"] is None and s["size"] and s["size"].upper() not in p["sizes"].upper().split():
            s["size"] = None
    s["item"] = p["id"]
    return None


def handle_order(data, state=None):
    msg = (data.get("msg") or data.get("text") or "").strip()
    s = dict(NEW_STATE) if not state or state.get("step") in (None, "done", "cancelled") else dict(state)
    s["lang"] = detect_lang(msg, s["lang"])
    lang, step = s["lang"], s["step"]
    reply = None

    def out(text, done=False):
        return {"reply": text, "state": s, "done": done}

    # 1. cancel works at every step
    if msg and is_cancel(msg) and (step != "item" or s["item"] or state):
        s["step"] = "cancelled"
        return out(say("cancelled", lang), done=True)

    # 2. pre-filled fields from the AI brain (understand) are used if valid
    if step == "item" and not s["item"]:
        if data.get("size"):
            s["size"] = parse_size(f"size {data['size']}") or s["size"]
        if data.get("qty"):
            try:
                s["qty"] = int(data["qty"]) if 0 < int(data["qty"]) < 1000 else s["qty"]
            except (TypeError, ValueError):
                pass
        if data.get("address") and valid_address(str(data["address"])):
            s["address"] = str(data["address"]).strip()

    # 3. confirmation step
    if step == "confirm":
        if is_yes(msg):
            problem = stock_problem(s)
            if problem:
                s["step"] = "cancelled"
                return out(say("stock_changed", lang, why=problem), done=True)
            sub, dlv, tot = totals(s)
            p = CATALOG[s["item"]]
            order = {"phone": data.get("phone", ""), "name": s["name"], "address": s["address"],
                     "payment": s["payment"], "subtotal": sub, "delivery": dlv, "total": tot,
                     "items": [{"id": p["id"], "name": p["name"], "size": s["size"], "qty": s["qty"],
                                "price": int(p["price_pkr"])}], "status": "confirmed"}
            try:
                order["ref"] = db.save_order(order)
            except Exception as e:  # never lose the customer silently
                print("save_order failed:", e)
                try:
                    db.save_alert(order["phone"], "order save failed", f"{s['name']} {s['item']} x{s['qty']}: {e}")
                except Exception:
                    pass
                s["step"] = "cancelled"
                return out(say("save_failed", lang), done=True)
            s["step"], s["order"] = "done", order
            return out(say("done", lang, name=s["name"], ref=order.get("ref") or "OK", tot=tot), done=True)
        target = change_target(msg)
        if target:  # "change size", "address galat hai", or "change size to L"
            s[target], s["step"] = None, "item" if target == "item" else target
            step = s["step"]
            if target == "size":
                s["size"] = parse_size(msg, loose=False)
            if target == "qty":
                s["qty"] = parse_qty(msg)
            if target == "payment":
                s["payment"] = parse_payment(msg)
            if target == "item":
                s["size"] = s["qty"] = None
                p = find_product(msg)
                if p and (r := set_item(s, p)):
                    return out(r)
            if s[target] or (target == "item" and s["item"]):
                s["step"] = next_missing(s)
                return out(prompt_for(s["step"], s))
            return out(prompt_for(step, s))
        return out(say("confirm_again", lang))

    # 4. collect fields. First try to pull everything out of the message.
    p = find_product(msg, data.get("product") if step == "item" else None)
    if step == "item" and not p:
        cands = candidates(msg)
        if cands and not s["item"]:   # "I want a kurta": offer those
            s["step"] = "item"
            return out(say("ask_item", lang, menu="\n".join(
                f"- {c['id']}: {c['name']} ({c['price_pkr']} PKR)" for c in cands if int(c["stock"]) > 0) or menu()))
    if p and (step == "item" or not s["item"]):
        if (r := set_item(s, p)):
            return out(r)
    elif p and step != "item" and p["id"] != s["item"] and re.search(
            rf"\b{p['id'].lower()}\b|{re.escape(p['name'].lower())}", norm(msg)):
        if (r := set_item(s, p)):    # customer switched product mid-order
            return out(r)

    if s["item"]:
        prod = CATALOG[s["item"]]
        sz = parse_size(msg, prod, loose=(step == "size"))
        if step == "size" and not sz and msg:
            return out(say("bad_size", lang, size=msg[:15], name=prod["name"], sizes=", ".join(prod["sizes"].split())))
        if sz:
            if sz.upper() not in prod["sizes"].upper().split():
                s["size"] = None
                return out(say("bad_size", lang, size=sz, name=prod["name"], sizes=", ".join(prod["sizes"].split())))
            s["size"] = sz if sz != "FREE" else "Free"
        qty = parse_qty(msg, loose=(step == "qty"))
        if step == "qty" and qty is None:
            return out(say("bad_qty", lang, stock=prod["stock"]))
        if qty is not None:
            if qty < 1:
                return out(say("bad_qty", lang, stock=prod["stock"]))
            if qty > int(prod["stock"]):
                s["qty"] = None
                return out(say("too_many", lang, stock=prod["stock"], name=prod["name"], size=s["size"] or "-"))
            s["qty"] = qty
        if step == "payment" or parse_payment(msg):
            pay = parse_payment(msg)
            if step == "payment" and not pay:
                return out(say("bad_payment", lang, methods=", ".join(PAYMENT_METHODS)))
            s["payment"] = pay or s["payment"]
        if step == "name" and not s["name"]:
            if not valid_name(msg):
                return out(say("bad_name", lang))
            s["name"] = msg.title() if msg.islower() else msg
        elif step == "address" and not s["address"]:
            if not valid_address(msg):
                return out(say("bad_address", lang))
            s["address"] = msg

    s["step"] = next_missing(s) if s["item"] else "item"
    if s["step"] == "item" and p is None and msg and state and state.get("step") == "item":
        return out(say("unknown_item", lang, menu=menu()))
    return out(prompt_for(s["step"], s))

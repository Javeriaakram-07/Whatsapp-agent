"""Ayesha: storage layer. Three save functions + read helpers for the dashboard.

Uses Supabase when SUPABASE_URL and SUPABASE_KEY are set (tables: see schema.sql).
Otherwise it falls back to a local SQLite file so everything works offline for testing.
Secrets come from environment variables only (never commit them).
"""
import json, os, sqlite3
from datetime import datetime, timezone
from pathlib import Path

try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parents[1] / ".env")
except ImportError:
    pass

_sb = None
LOCAL_DB = Path(os.getenv("LOCAL_DB_PATH", Path(__file__).parent / "local.db"))


def _supabase():
    """Return the Supabase client, or None if not configured."""
    global _sb
    url, key = os.getenv("SUPABASE_URL"), os.getenv("SUPABASE_KEY")
    if not (url and key):
        return None
    if _sb is None:
        from supabase import create_client
        _sb = create_client(url, key)
    return _sb


def backend() -> str:
    return "supabase" if _supabase() else "local sqlite"


def _local():
    con = sqlite3.connect(LOCAL_DB)
    con.row_factory = sqlite3.Row
    con.executescript("""
    create table if not exists messages(id integer primary key autoincrement, created_at text,
        phone text, direction text, text text, intent text);
    create table if not exists orders(id integer primary key autoincrement, created_at text,
        phone text, name text, address text, payment text, items text,
        subtotal integer, delivery integer, total integer, status text);
    create table if not exists alerts(id integer primary key autoincrement, created_at text,
        phone text, reason text, summary text, resolved integer default 0);""")
    return con


def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _insert(table, row):
    """Insert a row and return its id (None if unknown)."""
    sb = _supabase()
    if sb:
        data = sb.table(table).insert(row).execute().data
        return data[0].get("id") if data else None
    row = {**row, "created_at": _now()}
    if "items" in row:
        row["items"] = json.dumps(row["items"])
    cols = ",".join(row)
    with _local() as con:
        return con.execute(f"insert into {table}({cols}) values({','.join('?' * len(row))})",
                           list(row.values())).lastrowid


def _select(table, limit=500):
    sb = _supabase()
    if sb:
        return sb.table(table).select("*").order("created_at", desc=True).limit(limit).execute().data
    with _local() as con:
        rows = [dict(r) for r in con.execute(f"select * from {table} order by id desc limit ?", (limit,))]
    for r in rows:
        if "items" in r and isinstance(r["items"], str):
            r["items"] = json.loads(r["items"])
    return rows


# ---- the three agreed functions -------------------------------------------------------
def save_message(phone, direction, text, intent=None):
    """direction: 'in' (customer -> bot) or 'out' (bot -> customer)."""
    return _insert("messages", {"phone": str(phone), "direction": str(direction),
                         "text": str(text), "intent": intent})


def save_order(order: dict):
    """Accepts the Order Agent's order or the orchestrator's dict
    ({phone, items, name, address, payment, subtotal_pkr, delivery_pkr, total_pkr})."""
    subtotal = order.get("subtotal", order.get("subtotal_pkr", 0))
    delivery = order.get("delivery", order.get("delivery_pkr", 0))
    return _insert("orders", {
        "phone": str(order.get("phone", "")), "name": order.get("name"),
        "address": order.get("address"), "payment": order.get("payment"),
        "items": order.get("items", []), "subtotal": int(subtotal), "delivery": int(delivery),
        "total": int(order.get("total", order.get("total_pkr", subtotal + delivery))),
        "status": order.get("status", "confirmed")})


def save_alert(phone, reason, summary):
    return _insert("alerts", {"phone": str(phone), "reason": str(reason), "summary": str(summary)})


# ---- read helpers for the dashboard ---------------------------------------------------
def get_orders(limit=500):   return _select("orders", limit)
def get_messages(limit=500): return _select("messages", limit)
def get_alerts(limit=500):   return _select("alerts", limit)


def resolve_alert(alert_id):
    sb = _supabase()
    if sb:
        sb.table("alerts").update({"resolved": True}).eq("id", alert_id).execute()
    else:
        with _local() as con:
            con.execute("update alerts set resolved=1 where id=?", (alert_id,))

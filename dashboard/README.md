# Ayesha's part: Orders, Database, Dashboard

Folder: `dashboard/` (no other folder is changed).

| File | What it does |
|---|---|
| `order_agent.py` | `handle_order(data, state) -> {reply, state, done}`. Collects item, size, quantity, name, address, payment; shows a summary; saves only after YES. Handles change, cancel, invalid input, out-of-stock. English, Roman Urdu, Urdu. Prices/stock/totals come from `brain/catalog.csv` in code. |
| `db.py` | `save_message(phone, direction, text)`, `save_order(order)`, `save_alert(phone, reason, summary)` + read helpers. Supabase if configured, otherwise a local SQLite file (`dashboard/local.db`) so it works offline. |
| `schema.sql` | Supabase tables `messages`, `orders`, `alerts`. |
| `dashboard.py` | Password-protected Streamlit dashboard: orders, chats, owner alerts, total orders and sales. |
| `test_ayesha.py` | Offline tests: `python dashboard/test_ayesha.py` |

## Setup
1. Supabase: create a project, run `schema.sql` in the SQL editor.
2. Put `SUPABASE_URL`, `SUPABASE_KEY`, `DASHBOARD_PASSWORD` in the repo-root `.env` (see `.env.example`). `.env` is git-ignored.
3. `pip install -r dashboard/requirements.txt`
4. `streamlit run dashboard/dashboard.py`

## Integration (for the shared hour)
Ayesha did not edit other people's files. To plug in, the owner of `brain/agent.py` replaces the three dummy functions (marked `# DUMMIES: replace with Ayesha's database functions`) with:
```python
from dashboard.db import save_message, save_order, save_alert
```
Direction values are `"in"` (customer) and `"out"` (bot). `save_order` accepts both the Order Agent's order and the existing dict from `brain/agent.py` (`subtotal_pkr`, `delivery_pkr`, `total_pkr`). If the orchestrator routes order messages to the Order Agent, call
`r = handle_order({"msg": text, "phone": phone, "product": ..., "qty": ..., "address": ...}, states.get(phone))`, store `r["state"]` per phone, send `r["reply"]`, and when `r["done"]` is true the order is already saved (or cancelled).

## Done when
A confirmed order appears on the dashboard: verified by `test_ayesha.py` (order saved, read back by the dashboard's `get_orders`).

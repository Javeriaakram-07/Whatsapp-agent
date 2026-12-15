"""Libas: Streamlit owner dashboard (password protected).
Run:  streamlit run dashboard/dashboard.py
Set DASHBOARD_PASSWORD (env var or Streamlit secrets). Never commit it.
"""
import hmac, os, sys
from pathlib import Path

import pandas as pd
import streamlit as st

sys.path.insert(0, str(Path(__file__).parent))
import db
from order_agent import CATALOG

BRAND = "Libas"
ROSE, ROSE_DK, ROSE_LT = "#C48B9F", "#9E5F73", "#EBD3DA"
SAND, SAND_DK, CREAM = "#EADBC8", "#CBB594", "#FAF5EC"
INK, MUTED = "#4A3238", "#8B7378"

st.set_page_config(page_title=f"{BRAND} | Dashboard", page_icon="👗", layout="wide")

st.markdown(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Playfair+Display:wght@600;700&family=Inter:wght@400;500;600&display=swap');
html, body, [class*="css"], .stApp {{ font-family: 'Inter', sans-serif; color: {INK}; }}
.stApp {{ background: linear-gradient(180deg, {CREAM} 0%, {SAND} 100%); }}
header[data-testid="stHeader"] {{ background: transparent; }}
.block-container {{ padding-top: 1.5rem; max-width: 1250px; }}
h1, h2, h3, .brand {{ font-family: 'Playfair Display', serif !important; color: {INK}; }}
.hero {{ background: linear-gradient(120deg, {ROSE_LT} 0%, {SAND} 100%); border: 1px solid {SAND_DK};
        border-radius: 22px; padding: 22px 30px 8px; margin-bottom: 22px;
        box-shadow: 0 8px 24px rgba(158,95,115,.15); }}
.hero .row {{ display:flex; align-items:center; justify-content:space-between; gap:20px; flex-wrap:wrap; }}
.hero .brand {{ font-size: 2.5rem; font-weight: 700; line-height: 1.1; margin: 0; }}
.hero .brand span {{ color: {ROSE_DK}; font-style: italic; }}
.hero .tag {{ color: {MUTED}; letter-spacing: .18em; text-transform: uppercase; font-size: .75rem; margin-top: 6px; }}
.hero svg {{ max-width: 100%; height: auto; }}
.kpi {{ background: {CREAM}; border: 1px solid {SAND_DK}; border-left: 6px solid {ROSE};
       border-radius: 16px; padding: 16px 20px; box-shadow: 0 4px 14px rgba(74,50,56,.08); }}
.kpi .l {{ color: {MUTED}; font-size: .78rem; text-transform: uppercase; letter-spacing: .12em; }}
.kpi .v {{ font-family: 'Playfair Display', serif; font-size: 2rem; font-weight: 700; color: {ROSE_DK}; }}
.tile {{ background: {CREAM}; border: 1px solid {SAND_DK}; border-radius: 16px; padding: 10px 8px 12px;
        text-align: center; box-shadow: 0 4px 12px rgba(74,50,56,.07); }}
.tile .n {{ font-weight: 600; font-size: .85rem; margin-top: 2px; }}
.tile .p {{ color: {ROSE_DK}; font-weight: 600; font-size: .85rem; }}
.badge {{ display:inline-block; padding: 2px 10px; border-radius: 999px; font-size: .7rem; font-weight: 600; }}
.ok {{ background: {ROSE_LT}; color: {ROSE_DK}; }} .out {{ background: #E9CFC9; color: #8A3B3B; }}
div[data-baseweb="tab-list"], [data-testid="stTabs"] [role="tablist"] {{ gap: 8px; border-bottom: 1px solid {SAND_DK}; }}
button[data-baseweb="tab"], [data-testid="stTab"] {{ background: transparent; border-radius: 12px 12px 0 0; font-weight: 600; color: {MUTED}; }}
button[data-baseweb="tab"][aria-selected="true"], [data-testid="stTab"][aria-selected="true"],
[data-testid="stTab"][aria-selected="true"] *, button[data-baseweb="tab"][aria-selected="true"] p {{ background: {ROSE_LT}; color: {ROSE_DK} !important; }}
[data-testid="stTab"] p {{ color: inherit; }}
[data-testid="stTab"][aria-selected="true"] {{ border-bottom: 3px solid {ROSE_DK} !important; }}
div[data-baseweb="tab-highlight"], [data-testid="stTabs"] [class*="highlight"] {{ background-color: {ROSE_DK} !important; }}
.tile {{ margin-bottom: 14px; }}
.stButton > button {{ background: {ROSE_DK}; color: white; border: none; border-radius: 12px; padding: .45rem 1.2rem; font-weight: 600; }}
.stButton > button:hover {{ background: {ROSE}; color: white; }}
[data-testid="stDataFrame"] {{ border: 1px solid {SAND_DK}; border-radius: 14px; overflow: hidden; }}
[data-testid="stChatMessage"] {{ background: {CREAM}; border: 1px solid {SAND_DK}; border-radius: 14px; }}
[data-testid="stVerticalBlockBorderWrapper"] {{ background: {CREAM}; border-color: {SAND_DK} !important; border-radius: 14px; }}
.footer {{ text-align:center; color:{MUTED}; font-size:.75rem; margin-top: 28px; }}
</style>
""", unsafe_allow_html=True)


# ------------------------------------------------------------------ wardrobe pictures (original SVG art)
def garment(kind, x, color, accent):
    """One hanging garment, centred on x. Drawn from simple shapes."""
    hanger = (f'<path d="M{x} 18 q0 -9 7 -9 q6 0 6 6 M{x} 18 L{x-30} 34 H{x+30} Z" fill="none" '
              f'stroke="{ROSE_DK}" stroke-width="2.2" stroke-linejoin="round"/>')
    if kind == "kurta":
        body = (f'<path d="M{x-24} 34 L{x-14} 30 Q{x} 40 {x+14} 30 L{x+24} 34 L{x+34} 62 L{x+22} 66 L{x+20} 50 '
                f'L{x+22} 128 H{x-22} L{x-20} 50 L{x-22} 66 L{x-34} 62 Z" fill="{color}"/>'
                f'<path d="M{x-14} 30 Q{x} 40 {x+14} 30 L{x+8} 62 H{x-8} Z" fill="{accent}" opacity=".8"/>')
    elif kind == "suit":
        body = (f'<path d="M{x-24} 34 L{x-12} 30 Q{x} 38 {x+12} 30 L{x+24} 34 L{x+28} 100 H{x-28} Z" fill="{color}"/>'
                f'<path d="M{x-26} 100 H{x+26} L{x+30} 130 H{x+4} L{x} 108 L{x-4} 130 H{x-30} Z" fill="{accent}"/>'
                f'<circle cx="{x}" cy="58" r="3" fill="{accent}"/><circle cx="{x}" cy="74" r="3" fill="{accent}"/>')
    elif kind == "shirt":
        body = (f'<path d="M{x-26} 34 L{x-10} 30 L{x} 42 L{x+10} 30 L{x+26} 34 L{x+38} 70 L{x+26} 74 L{x+22} 60 '
                f'L{x+22} 112 H{x-22} L{x-22} 60 L{x-26} 74 L{x-38} 70 Z" fill="{color}"/>'
                f'<path d="M{x-10} 30 L{x} 42 L{x+10} 30 L{x+6} 28 L{x} 34 L{x-6} 28 Z" fill="{accent}"/>'
                f'<path d="M{x} 42 V112" stroke="{accent}" stroke-width="1.5"/>')
    else:  # shawl / dupatta
        body = (f'<path d="M{x-34} 34 H{x+34} Q{x+38} 90 {x+30} 124 H{x-30} Q{x-38} 90 {x-34} 34 Z" fill="{color}"/>'
                + "".join(f'<path d="M{x-30+i*10} 36 V122" stroke="{accent}" stroke-width="1.4" opacity=".7"/>' for i in range(7))
                + f'<path d="M{x-30} 124 h60" stroke="{accent}" stroke-width="5" stroke-dasharray="2 3"/>')
    return hanger + body


def wardrobe_svg(width=520):
    items = [("kurta", "#B76E79", "#F3DCE1"), ("suit", "#E3CBA8", "#B58B6B"), ("shirt", "#D9A5B3", "#FAF5EC"),
             ("kurta", "#8C5A68", "#E3CBA8"), ("shawl", "#C9AE8C", "#9E5F73"), ("suit", "#F0DDE2", "#C48B9F")]
    parts = "".join(garment(k, 55 + i * 82, c, a) for i, (k, c, a) in enumerate(items))
    return (f'<svg viewBox="0 0 540 140" width="{width}" xmlns="http://www.w3.org/2000/svg">'
            f'<rect x="4" y="12" width="532" height="5" rx="2.5" fill="{ROSE_DK}"/>'
            f'<rect x="0" y="8" width="9" height="14" rx="3" fill="{SAND_DK}"/><rect x="531" y="8" width="9" height="14" rx="3" fill="{SAND_DK}"/>'
            f'{parts}</svg>')


def icon_svg(category, color):
    kind = {"kurta": "kurta", "suit": "suit", "shirt": "shirt", "shawl": "shawl"}.get(category, "kurta")
    accent = {"kurta": "#F3DCE1", "suit": "#B58B6B", "shirt": "#FAF5EC", "shawl": "#9E5F73"}[kind]
    return f'<svg viewBox="0 0 110 140" width="84" xmlns="http://www.w3.org/2000/svg">{garment(kind, 55, color, accent)}</svg>'


COLORS = {"kurta": "#B76E79", "suit": "#D9A5B3", "shirt": "#C9AE8C", "shawl": "#8C5A68"}


# ------------------------------------------------------------------ helpers
def password():
    try:
        return st.secrets["DASHBOARD_PASSWORD"]
    except Exception:
        return os.getenv("DASHBOARD_PASSWORD", "")


def hero(subtitle="Orders &amp; Customer Dashboard"):
    st.markdown(f"""<div class="hero"><div class="row"><div>
        <p class="brand">Libas</p>
        <div class="tag">{subtitle}</div></div>{wardrobe_svg()}</div></div>""", unsafe_allow_html=True)


def login():
    if st.session_state.get("ok"):
        return True
    hero("Owner Login")
    secret = password()
    if not secret:
        st.error("DASHBOARD_PASSWORD is not set. Set it as an environment variable and restart.")
        return False
    _, mid, _ = st.columns([1, 1.2, 1])
    with mid:
        entered = st.text_input("Password", type="password")
        if st.button("Log in", use_container_width=True):
            if hmac.compare_digest(entered.encode(), secret.encode()):
                st.session_state["ok"] = True
                st.rerun()
            else:
                st.error("Wrong password")
    return False


def items_text(items):
    return ", ".join(f"{i.get('name', i.get('id'))} ({i.get('size')}) x{i.get('qty')}" for i in items or [])


def kpi(col, label, value):
    col.markdown(f'<div class="kpi"><div class="l">{label}</div><div class="v">{value}</div></div>', unsafe_allow_html=True)


# ------------------------------------------------------------------ page
if login():
    hero()
    top = st.columns([8, 1])
    top[0].caption(f"Data source: {db.backend()}")
    if top[1].button("Refresh"):
        st.rerun()

    orders, messages, alerts = db.get_orders(), db.get_messages(), db.get_alerts()
    open_alerts = [a for a in alerts if not a.get("resolved")]
    sales = sum(int(o.get("total") or 0) for o in orders if o.get("status") != "cancelled")

    k = st.columns(4)
    kpi(k[0], "Total orders", len(orders))
    kpi(k[1], "Total sales (PKR)", f"{sales:,}")
    kpi(k[2], "Open owner alerts", len(open_alerts))
    kpi(k[3], "Messages", len(messages))
    st.write("")

    t_orders, t_chats, t_alerts, t_wardrobe = st.tabs(["Orders", "Chats", "Owner alerts", "Wardrobe"])

    with t_orders:
        if orders:
            df = pd.DataFrame(orders)
            df["items"] = df["items"].apply(items_text)
            cols = [c for c in ["id", "created_at", "phone", "name", "items", "address", "payment",
                                "subtotal", "delivery", "total", "status"] if c in df]
            st.dataframe(df[cols], width="stretch", hide_index=True)
        else:
            st.info("No orders yet.")

    with t_chats:
        if messages:
            df = pd.DataFrame(messages)
            phones = ["All"] + sorted(df["phone"].unique())
            pick = st.selectbox("Customer phone", phones)
            if pick != "All":
                df = df[df["phone"] == pick]
            df = df.sort_values("created_at")
            if pick == "All":
                cols = [c for c in ["created_at", "phone", "direction", "intent", "text"] if c in df]
                st.dataframe(df[cols], width="stretch", hide_index=True)
            else:
                for _, m in df.iterrows():
                    with st.chat_message("user" if m["direction"] == "in" else "assistant"):
                        st.write(m["text"])
                        st.caption(f"{m['created_at']}" + (f" | intent: {m['intent']}" if m.get("intent") else ""))
        else:
            st.info("No messages yet.")

    with t_alerts:
        if alerts:
            for a in alerts:
                done = bool(a.get("resolved"))
                with st.container(border=True):
                    st.markdown(f"**{a['reason']}**: {a['phone']} ({a['created_at']})" + ("  ✅ resolved" if done else ""))
                    st.write(a["summary"])
                    if not done and st.button("Mark resolved", key=f"res{a['id']}"):
                        db.resolve_alert(a["id"])
                        st.rerun()
        else:
            st.info("No alerts.")

    with t_wardrobe:
        st.subheader("Our collection")
        prods = list(CATALOG.values())
        for start in range(0, len(prods), 4):
            cols = st.columns(4)
            for col, p in zip(cols, prods[start:start + 4]):
                stock = int(p["stock"])
                badge = (f'<span class="badge ok">{stock} in stock</span>' if stock > 0
                         else '<span class="badge out">Out of stock</span>')
                col.markdown(f"""<div class="tile">{icon_svg(p['category'], COLORS.get(p['category'], ROSE))}
                    <div class="n">{p['name']}</div><div class="p">{int(p['price_pkr']):,} PKR</div>{badge}</div>""",
                             unsafe_allow_html=True)

    st.markdown(f'<div class="footer">{BRAND} · WhatsApp AI Sales Assistant · Artificial Intelligence project</div>',
                unsafe_allow_html=True)

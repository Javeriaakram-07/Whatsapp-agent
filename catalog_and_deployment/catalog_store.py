"""Catalog + retrieval (RAG). Reads catalog.csv and policies.md, builds a Chroma vector index.

Run once (and again whenever you change the files):   python catalog_store.py --build
"""
import csv
import sys
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()
HERE = Path(__file__).parent
DELIVERY_FEE, FREE_DELIVERY_ABOVE = 250, 5000

_PRODUCTS = None
_STORE = None


def products() -> dict:
    """product id -> row (price and stock are numbers). This is the single source of truth."""
    global _PRODUCTS
    if _PRODUCTS is None:
        with open(HERE / "catalog.csv", newline="", encoding="utf-8-sig") as f:
            _PRODUCTS = {r["id"]: {**r, "price": int(r["price"]), "stock": int(r["stock"])}
                         for r in csv.DictReader(f)}
    return _PRODUCTS


def get_embeddings():
    from langchain_google_genai import GoogleGenerativeAIEmbeddings
    return GoogleGenerativeAIEmbeddings(model="models/gemini-embedding-001")


def get_store():
    global _STORE
    if _STORE is None:
        from langchain_chroma import Chroma
        _STORE = Chroma(collection_name="noor", embedding_function=get_embeddings(),
                        persist_directory=str(HERE / "chroma_db"))
    return _STORE


def build_index(reset: bool = True) -> int:
    from langchain_core.documents import Document
    store = get_store()
    if reset:
        store.delete_collection()
        globals()["_STORE"] = None
        store = get_store()
    docs, ids = [], []
    for p in products().values():
        text = (f"{p['name']}. Category: {p['category']}. Sizes: {p['sizes']}. {p['description']}")
        docs.append(Document(page_content=text, metadata={"type": "product", "id": p["id"]}))
        ids.append(p["id"])
    for chunk in (HERE / "policies.md").read_text(encoding="utf-8").split("## ")[1:]:
        title, _, body = chunk.partition("\n")
        docs.append(Document(page_content=f"{title.strip()}: {body.strip()}",
                             metadata={"type": "policy", "id": title.strip()}))
        ids.append("policy-" + title.strip().lower().replace(" ", "-"))
    store.add_documents(docs, ids=ids)
    return len(docs)


def ensure_index() -> int:
    """Build the index only if it is empty (used when the server starts, e.g. on Render)."""
    store = get_store()
    if store._collection.count() == 0:
        return build_index(reset=False)
    return store._collection.count()


def search(query: str, k: int = 4) -> list[dict]:
    """Return the k best matches: products (with live price/stock) and policy texts."""
    out = []
    for d in get_store().similarity_search(query, k=k):
        if d.metadata["type"] == "product":
            out.append({"type": "product", **products()[d.metadata["id"]]})
        else:
            out.append({"type": "policy", "text": d.page_content})
    return out


if __name__ == "__main__":
    if "--build" in sys.argv:
        print("Indexed", build_index(), "documents")
    else:
        print("Use:  python catalog_store.py --build")
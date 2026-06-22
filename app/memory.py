"""
Session conversation memory — recent turns + structured entities so the
assistant can resolve references like 'usne', 'uska', 'us party', 'wahi'
across questions even if the previous *answer text* didn't name them.

Persisted to a small SQLite file (memory.db) so context SURVIVES a server
restart. Kept separate from the true-source erp.db (which load_data.py
rebuilds from CSVs). No heavy deps — stdlib sqlite3 only.

Long-term semantic memory (ChromaDB) can layer on top of this later.
"""

import sqlite3
import threading

from app.config import BASE_DIR

MEMORY_DB = BASE_DIR / "memory.db"
_MAX_TURNS = 8          # how many recent turns we keep per session

# A short-lived connection per call is simplest + thread-safe for FastAPI's
# threadpool. A module lock guards writes so concurrent turns don't race.
_LOCK = threading.Lock()

# result columns we treat as referable entities
_ENTITY_COLS = {
    "Customer_Name": "last_customer",
    "Customer_ID": "last_customer_id",
    "Supplier_Name": "last_supplier",
    "Supplier_ID": "last_supplier_id",
    "Product_Name": "last_product",
    "Product_ID": "last_product_id",
    "Brand": "last_brand",
    "Invoice_No": "last_invoice",
    "City": "last_city",
}


def _conn() -> sqlite3.Connection:
    con = sqlite3.connect(MEMORY_DB)
    con.execute("PRAGMA journal_mode=WAL")   # better concurrent read/write
    return con


def _init() -> None:
    with _conn() as con:
        con.execute(
            "CREATE TABLE IF NOT EXISTS turns ("
            " id INTEGER PRIMARY KEY AUTOINCREMENT,"
            " session_id TEXT NOT NULL,"
            " q TEXT, answer TEXT, sql TEXT)"
        )
        con.execute(
            "CREATE TABLE IF NOT EXISTS entities ("
            " session_id TEXT NOT NULL,"
            " key TEXT NOT NULL,"
            " value TEXT,"
            " PRIMARY KEY (session_id, key))"
        )
        con.execute("CREATE INDEX IF NOT EXISTS ix_turns_session ON turns(session_id, id)")


_init()


def get_history(session_id: str) -> list[dict]:
    """Recent turns for a session, oldest -> newest (max _MAX_TURNS)."""
    with _conn() as con:
        rows = con.execute(
            "SELECT q, answer, sql FROM turns WHERE session_id=? ORDER BY id DESC LIMIT ?",
            (session_id, _MAX_TURNS),
        ).fetchall()
    return [{"q": q, "answer": a, "sql": s} for q, a, s in reversed(rows)]


def add_turn(session_id: str, question: str, answer: str, sql: str = "") -> None:
    with _LOCK, _conn() as con:
        con.execute(
            "INSERT INTO turns (session_id, q, answer, sql) VALUES (?,?,?,?)",
            (session_id, question, answer, sql),
        )
        # trim to the last _MAX_TURNS rows for this session
        con.execute(
            "DELETE FROM turns WHERE session_id=? AND id NOT IN ("
            " SELECT id FROM turns WHERE session_id=? ORDER BY id DESC LIMIT ?)",
            (session_id, session_id, _MAX_TURNS),
        )


def extract_entities(rows: list[dict]) -> dict:
    """Pull referable entities from the first result row."""
    if not rows:
        return {}
    first = rows[0]
    ents = {}
    for col, label in _ENTITY_COLS.items():
        if col in first and first[col] not in (None, ""):
            ents[label] = first[col]
    return ents


def set_entities(session_id: str, ents: dict) -> None:
    """Persist last-known entities (only overwrite kinds that appeared)."""
    if not ents:
        return
    with _LOCK, _conn() as con:
        con.executemany(
            "INSERT INTO entities (session_id, key, value) VALUES (?,?,?) "
            "ON CONFLICT(session_id, key) DO UPDATE SET value=excluded.value",
            [(session_id, k, str(v)) for k, v in ents.items()],
        )


def get_entities(session_id: str) -> dict:
    with _conn() as con:
        rows = con.execute(
            "SELECT key, value FROM entities WHERE session_id=?", (session_id,)
        ).fetchall()
    return {k: v for k, v in rows}


def history_as_text(session_id: str, max_turns: int = 4) -> str:
    """Render recent turns + known entities as a compact context block."""
    parts = []
    turns = get_history(session_id)[-max_turns:]
    for t in turns:
        parts.append(f"User: {t['q']}")
        parts.append(f"Assistant: {t['answer'][:300]}")
    ents = get_entities(session_id)
    if ents:
        parts.append(
            "KNOWN ENTITIES from earlier turns (use these to resolve 'usne/uska/us party/wahi/same'): "
            + str(ents)
        )
    return "\n".join(parts)


def clear(session_id: str) -> None:
    with _LOCK, _conn() as con:
        con.execute("DELETE FROM turns WHERE session_id=?", (session_id,))
        con.execute("DELETE FROM entities WHERE session_id=?", (session_id,))

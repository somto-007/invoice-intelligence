"""SQLite storage for reviews. Uses parameterised queries throughout."""
import json
import sqlite3
import threading
from datetime import datetime, timezone

SCHEMA = """
CREATE TABLE IF NOT EXISTS reviews (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    supplier TEXT NOT NULL,
    invoice_number TEXT NOT NULL,
    po_number TEXT NOT NULL,
    po_json TEXT NOT NULL,
    invoice_json TEXT NOT NULL,
    result_json TEXT NOT NULL,
    explanation TEXT NOT NULL,
    explanation_source TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending',
    decision_note TEXT,
    created_at TEXT NOT NULL,
    decided_at TEXT
)
"""

VALID_DECISIONS = ("approved", "rejected")


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Database:
    def __init__(self, path: str):
        self.path = path
        self._lock = threading.RLock()  # serialises access to the shared in-memory connection
        self._shared = sqlite3.connect(path, check_same_thread=False) if path == ":memory:" else None
        with self._connect() as conn:
            conn.execute(SCHEMA)

    def _connect(self):
        conn = self._shared or sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        return conn

    @staticmethod
    def _row(row) -> dict:
        d = dict(row)
        for key in ("po_json", "invoice_json", "result_json"):
            d[key.replace("_json", "")] = json.loads(d.pop(key))
        return d

    def add_review(self, *, supplier, invoice_number, po_number, po, invoice, result,
                   explanation, explanation_source) -> int:
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                """INSERT INTO reviews (supplier, invoice_number, po_number, po_json, invoice_json,
                   result_json, explanation, explanation_source, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (supplier, invoice_number, po_number, json.dumps(po), json.dumps(invoice),
                 json.dumps(result), explanation, explanation_source, now()))
            return cur.lastrowid

    def get_review(self, review_id: int):
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT * FROM reviews WHERE id = ?", (review_id,)).fetchone()
        return self._row(row) if row else None

    def list_reviews(self, status=None) -> list:
        query, params = "SELECT * FROM reviews", ()
        if status:
            query, params = query + " WHERE status = ?", (status,)
        with self._lock, self._connect() as conn:
            rows = conn.execute(query + " ORDER BY id DESC", params).fetchall()
        return [self._row(r) for r in rows]

    def record_decision(self, review_id: int, decision: str, note: str | None):
        if decision not in VALID_DECISIONS:
            raise ValueError(f"decision must be one of {VALID_DECISIONS}")
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                "UPDATE reviews SET status = ?, decision_note = ?, decided_at = ? "
                "WHERE id = ? AND status = 'pending'", (decision, note, now(), review_id))
            return cur.rowcount == 1

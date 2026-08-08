"""
SQLite persistence layer for the Mock Identity API.

Swaps the earlier in-memory dict for a real (if simple) database, so:
- Data survives server restarts
- You practice parameterized queries (SQL injection is a real concern
  even in "internal" enterprise APIs)
- You see what a slightly more production-shaped data layer looks like
"""

import os
import sqlite3
from contextlib import contextmanager
from typing import Optional

DB_PATH = os.environ.get("API_LAB_DB_PATH", os.path.join(os.path.dirname(__file__), "..", "identity.db"))


@contextmanager
def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db() -> None:
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE,
                role TEXT NOT NULL,
                active INTEGER NOT NULL DEFAULT 1
            )
            """
        )
        # Seed only if empty, so restarts don't duplicate seed data
        count = conn.execute("SELECT COUNT(*) AS c FROM users").fetchone()["c"]
        if count == 0:
            conn.executemany(
                "INSERT INTO users (username, role, active) VALUES (?, ?, ?)",
                [
                    ("i.twala", "intern", 1),
                    ("t.raborifi", "manager", 1),
                ],
            )


def _row_to_dict(row: sqlite3.Row) -> dict:
    return {
        "id": str(row["id"]),
        "username": row["username"],
        "role": row["role"],
        "active": bool(row["active"]),
    }


def list_users() -> list[dict]:
    with get_connection() as conn:
        rows = conn.execute("SELECT * FROM users ORDER BY id").fetchall()
        return [_row_to_dict(r) for r in rows]


def get_user(user_id: str) -> Optional[dict]:
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        return _row_to_dict(row) if row else None


def create_user(username: str, role: str, active: bool = True) -> dict:
    with get_connection() as conn:
        cursor = conn.execute(
            "INSERT INTO users (username, role, active) VALUES (?, ?, ?)",
            (username, role, int(active)),
        )
        new_id = cursor.lastrowid
        row = conn.execute("SELECT * FROM users WHERE id = ?", (new_id,)).fetchone()
        return _row_to_dict(row)


def username_exists(username: str) -> bool:
    with get_connection() as conn:
        row = conn.execute("SELECT 1 FROM users WHERE username = ?", (username,)).fetchone()
        return row is not None

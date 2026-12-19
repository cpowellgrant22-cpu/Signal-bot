"""SQLite storage for MJH Signal Bot users and bot state."""

from __future__ import annotations

import sqlite3
import threading
import time
from pathlib import Path


class Database:
    def __init__(self, path: str = "bot.db") -> None:
        self.path = Path(path)
        self._lock = threading.Lock()
        self._connection = sqlite3.connect(self.path, check_same_thread=False)
        self._connection.row_factory = sqlite3.Row
        self._create_tables()

    def _create_tables(self) -> None:
        with self._lock, self._connection:
            self._connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    chat_id INTEGER PRIMARY KEY,
                    username TEXT NOT NULL DEFAULT '',
                    first_name TEXT NOT NULL DEFAULT '',
                    first_seen INTEGER NOT NULL,
                    last_seen INTEGER NOT NULL,
                    signals INTEGER NOT NULL DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                """
            )

    def touch_user(self, chat_id: int, username: str = "", first_name: str = "") -> bool:
        """Record a user. Returns True when this is a new user."""
        now = int(time.time())
        with self._lock, self._connection:
            existing = self._connection.execute(
                "SELECT chat_id FROM users WHERE chat_id = ?", (chat_id,)
            ).fetchone()
            if existing:
                self._connection.execute(
                    "UPDATE users SET username = ?, first_name = ?, last_seen = ? WHERE chat_id = ?",
                    (username, first_name, now, chat_id),
                )
                return False
            self._connection.execute(
                "INSERT INTO users (chat_id, username, first_name, first_seen, last_seen) "
                "VALUES (?, ?, ?, ?, ?)",
                (chat_id, username, first_name, now, now),
            )
            return True

    def count_signal(self, chat_id: int) -> None:
        with self._lock, self._connection:
            self._connection.execute(
                "UPDATE users SET signals = signals + 1, last_seen = ? WHERE chat_id = ?",
                (int(time.time()), chat_id),
            )

    def stats(self) -> dict:
        today_start = int(time.time()) - 86400
        with self._lock:
            row = self._connection.execute(
                """
                SELECT COUNT(*) AS users,
                       COALESCE(SUM(signals), 0) AS signals,
                       COALESCE(SUM(CASE WHEN last_seen >= ? THEN 1 ELSE 0 END), 0) AS active_24h,
                       COALESCE(SUM(CASE WHEN first_seen >= ? THEN 1 ELSE 0 END), 0) AS new_24h
                FROM users
                """,
                (today_start, today_start),
            ).fetchone()
        return dict(row) if row else {"users": 0, "signals": 0, "active_24h": 0, "new_24h": 0}

    def all_chat_ids(self) -> list[int]:
        with self._lock:
            rows = self._connection.execute("SELECT chat_id FROM users ORDER BY first_seen").fetchall()
        return [int(row[0]) for row in rows]

    def get_setting(self, key: str, default: str = "") -> str:
        with self._lock:
            row = self._connection.execute(
                "SELECT value FROM settings WHERE key = ?", (key,)
            ).fetchone()
        return str(row[0]) if row else default

    def set_setting(self, key: str, value: str) -> None:
        with self._lock, self._connection:
            self._connection.execute(
                "INSERT INTO settings (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (key, value),
            )

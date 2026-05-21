"""
Слой доступа к SQLite (aiosqlite).

Таблицы:
  users           — пользователь, его настройки напоминаний
  decks           — колоды пользователя
  cards           — карточки + параметры SM-2
  review_history  — журнал ответов (для статистики)
"""

from __future__ import annotations

import aiosqlite
from datetime import datetime, timezone
from pathlib import Path

DB_PATH = Path(__file__).parent / "bot.db"


SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    user_id            INTEGER PRIMARY KEY,
    username           TEXT,
    created_at         TEXT NOT NULL,
    reminder_time      TEXT NOT NULL DEFAULT '09:00',
    timezone           TEXT NOT NULL DEFAULT 'Europe/Moscow',
    reminders_enabled  INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS decks (
    deck_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL,
    name        TEXT NOT NULL,
    created_at  TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(user_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS cards (
    card_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    deck_id      INTEGER NOT NULL,
    question     TEXT NOT NULL,
    answer       TEXT NOT NULL,
    created_at   TEXT NOT NULL,
    repetitions  INTEGER NOT NULL DEFAULT 0,
    ef           REAL    NOT NULL DEFAULT 2.5,
    interval     INTEGER NOT NULL DEFAULT 0,
    next_review  TEXT    NOT NULL,
    last_review  TEXT,
    FOREIGN KEY (deck_id) REFERENCES decks(deck_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS review_history (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    card_id      INTEGER NOT NULL,
    user_id      INTEGER NOT NULL,
    quality      INTEGER NOT NULL,
    reviewed_at  TEXT NOT NULL,
    FOREIGN KEY (card_id) REFERENCES cards(card_id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_cards_deck         ON cards(deck_id);
CREATE INDEX IF NOT EXISTS idx_cards_next_review  ON cards(next_review);
CREATE INDEX IF NOT EXISTS idx_decks_user         ON decks(user_id);
CREATE INDEX IF NOT EXISTS idx_history_user_date  ON review_history(user_id, reviewed_at);
"""


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


async def init_db() -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.executescript(SCHEMA)
        await db.commit()


# ----------------------------------------------------------------------
# Users
# ----------------------------------------------------------------------

async def ensure_user(user_id: int, username: str | None) -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT OR IGNORE INTO users (user_id, username, created_at) VALUES (?, ?, ?)",
            (user_id, username, _now_iso()),
        )
        await db.commit()


async def get_user(user_id: int) -> dict | None:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute("SELECT * FROM users WHERE user_id = ?", (user_id,))
        row = await cursor.fetchone()
        return dict(row) if row else None


async def update_user_settings(
    user_id: int,
    reminder_time: str | None = None,
    timezone_str: str | None = None,
    reminders_enabled: int | None = None,
) -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        if reminder_time is not None:
            await db.execute(
                "UPDATE users SET reminder_time = ? WHERE user_id = ?",
                (reminder_time, user_id),
            )
        if timezone_str is not None:
            await db.execute(
                "UPDATE users SET timezone = ? WHERE user_id = ?",
                (timezone_str, user_id),
            )
        if reminders_enabled is not None:
            await db.execute(
                "UPDATE users SET reminders_enabled = ? WHERE user_id = ?",
                (reminders_enabled, user_id),
            )
        await db.commit()


async def get_all_users() -> list[dict]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute("SELECT * FROM users")
        rows = await cursor.fetchall()
        return [dict(r) for r in rows]


# ----------------------------------------------------------------------
# Decks
# ----------------------------------------------------------------------

async def create_deck(user_id: int, name: str) -> int:
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            "INSERT INTO decks (user_id, name, created_at) VALUES (?, ?, ?)",
            (user_id, name, _now_iso()),
        )
        await db.commit()
        return cursor.lastrowid


async def get_user_decks(user_id: int) -> list[dict]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            """
            SELECT d.*, COUNT(c.card_id) AS card_count
            FROM decks d
            LEFT JOIN cards c ON c.deck_id = d.deck_id
            WHERE d.user_id = ?
            GROUP BY d.deck_id
            ORDER BY d.created_at DESC
            """,
            (user_id,),
        )
        rows = await cursor.fetchall()
        return [dict(r) for r in rows]


async def get_deck(deck_id: int) -> dict | None:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute("SELECT * FROM decks WHERE deck_id = ?", (deck_id,))
        row = await cursor.fetchone()
        return dict(row) if row else None


async def delete_deck(deck_id: int) -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("PRAGMA foreign_keys = ON")
        await db.execute("DELETE FROM decks WHERE deck_id = ?", (deck_id,))
        await db.commit()


# ----------------------------------------------------------------------
# Cards
# ----------------------------------------------------------------------

async def create_card(deck_id: int, question: str, answer: str) -> int:
    now = _now_iso()
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            """
            INSERT INTO cards (deck_id, question, answer, created_at, next_review)
            VALUES (?, ?, ?, ?, ?)
            """,
            (deck_id, question, answer, now, now),
        )
        await db.commit()
        return cursor.lastrowid


async def get_card(card_id: int) -> dict | None:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute("SELECT * FROM cards WHERE card_id = ?", (card_id,))
        row = await cursor.fetchone()
        return dict(row) if row else None


async def get_cards_by_deck(deck_id: int, limit: int = 50) -> list[dict]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cursor = await db.execute(
            "SELECT * FROM cards WHERE deck_id = ? ORDER BY created_at DESC LIMIT ?",
            (deck_id, limit),
        )
        rows = await cursor.fetchall()
        return [dict(r) for r in rows]


async def get_due_cards(
    user_id: int,
    deck_id: int | None = None,
    limit: int = 100,
) -> list[dict]:
    now = _now_iso()
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        if deck_id is not None:
            cursor = await db.execute(
                """
                SELECT c.* FROM cards c
                JOIN decks d ON d.deck_id = c.deck_id
                WHERE d.user_id = ? AND c.deck_id = ? AND c.next_review <= ?
                ORDER BY c.next_review ASC
                LIMIT ?
                """,
                (user_id, deck_id, now, limit),
            )
        else:
            cursor = await db.execute(
                """
                SELECT c.* FROM cards c
                JOIN decks d ON d.deck_id = c.deck_id
                WHERE d.user_id = ? AND c.next_review <= ?
                ORDER BY c.next_review ASC
                LIMIT ?
                """,
                (user_id, now, limit),
            )
        rows = await cursor.fetchall()
        return [dict(r) for r in rows]


async def update_card_after_review(
    card_id: int,
    repetitions: int,
    ef: float,
    interval: int,
    next_review_iso: str,
) -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """
            UPDATE cards
               SET repetitions = ?, ef = ?, interval = ?, next_review = ?, last_review = ?
             WHERE card_id = ?
            """,
            (repetitions, ef, interval, next_review_iso, _now_iso(), card_id),
        )
        await db.commit()


async def log_review(user_id: int, card_id: int, quality: int) -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO review_history (card_id, user_id, quality, reviewed_at) VALUES (?, ?, ?, ?)",
            (card_id, user_id, quality, _now_iso()),
        )
        await db.commit()


async def count_due_for_user(user_id: int) -> int:
    async with aiosqlite.connect(DB_PATH) as db:
        cursor = await db.execute(
            """
            SELECT COUNT(*) FROM cards c
            JOIN decks d ON d.deck_id = c.deck_id
            WHERE d.user_id = ? AND c.next_review <= ?
            """,
            (user_id, _now_iso()),
        )
        row = await cursor.fetchone()
        return row[0] if row else 0


# ----------------------------------------------------------------------
# Stats
# ----------------------------------------------------------------------

async def get_stats(user_id: int) -> dict:
    """Сводная статистика по пользователю."""
    now = _now_iso()
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row

        async def scalar(query: str, params: tuple = ()) -> int:
            cur = await db.execute(query, params)
            r = await cur.fetchone()
            return r[0] if r else 0

        total = await scalar(
            "SELECT COUNT(*) FROM cards c JOIN decks d ON d.deck_id = c.deck_id WHERE d.user_id = ?",
            (user_id,),
        )
        new = await scalar(
            """SELECT COUNT(*) FROM cards c JOIN decks d ON d.deck_id = c.deck_id
               WHERE d.user_id = ? AND c.repetitions = 0 AND c.last_review IS NULL""",
            (user_id,),
        )
        due = await scalar(
            """SELECT COUNT(*) FROM cards c JOIN decks d ON d.deck_id = c.deck_id
               WHERE d.user_id = ? AND c.next_review <= ?""",
            (user_id, now),
        )
        learned = await scalar(
            """SELECT COUNT(*) FROM cards c JOIN decks d ON d.deck_id = c.deck_id
               WHERE d.user_id = ? AND c.repetitions >= 3""",
            (user_id,),
        )

        cursor = await db.execute(
            """
            SELECT DATE(reviewed_at) AS day, COUNT(*) AS cnt
            FROM review_history
            WHERE user_id = ? AND reviewed_at >= datetime('now', '-7 days')
            GROUP BY DATE(reviewed_at)
            ORDER BY day
            """,
            (user_id,),
        )
        history_rows = await cursor.fetchall()
        history = [(r["day"], r["cnt"]) for r in history_rows]

        return {
            "total": total,
            "new": new,
            "due": due,
            "learned": learned,
            "history": history,
        }

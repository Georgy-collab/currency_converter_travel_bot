"""SQLite-хранилище путешествий, расходов и сессий пользователей."""

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from bot.formatters import Expense, Trip

DB_PATH = Path(__file__).resolve().parent.parent / "wallet.db"


def _connect() -> sqlite3.Connection:
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def init_db() -> None:
    with _connect() as connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                telegram_id INTEGER PRIMARY KEY,
                active_trip_id INTEGER
            );

            CREATE TABLE IF NOT EXISTS trips (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                home_country TEXT NOT NULL,
                dest_country TEXT NOT NULL,
                home_currency TEXT NOT NULL,
                dest_currency TEXT NOT NULL,
                rate REAL NOT NULL,
                balance_home REAL NOT NULL DEFAULT 0,
                balance_dest REAL NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS expenses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                trip_id INTEGER NOT NULL,
                amount_dest REAL NOT NULL,
                amount_home REAL NOT NULL,
                created_at TEXT NOT NULL,
                FOREIGN KEY (trip_id) REFERENCES trips(id)
            );

            CREATE TABLE IF NOT EXISTS user_sessions (
                telegram_id INTEGER PRIMARY KEY,
                state TEXT,
                payload TEXT
            );
            """
        )


def _row_to_trip(row: sqlite3.Row) -> Trip:
    return Trip(
        id=row["id"],
        user_id=row["user_id"],
        title=row["title"],
        home_country=row["home_country"],
        dest_country=row["dest_country"],
        home_currency=row["home_currency"],
        dest_currency=row["dest_currency"],
        rate=row["rate"],
        balance_home=row["balance_home"],
        balance_dest=row["balance_dest"],
        created_at=row["created_at"],
    )


def ensure_user(telegram_id: int) -> None:
    with _connect() as connection:
        connection.execute(
            "INSERT OR IGNORE INTO users (telegram_id) VALUES (?)",
            (telegram_id,),
        )


def get_active_trip(telegram_id: int) -> Trip | None:
    with _connect() as connection:
        row = connection.execute(
            """
            SELECT t.*
            FROM users u
            JOIN trips t ON t.id = u.active_trip_id
            WHERE u.telegram_id = ?
            """,
            (telegram_id,),
        ).fetchone()
    return _row_to_trip(row) if row else None


def get_trip(trip_id: int, user_id: int) -> Trip | None:
    with _connect() as connection:
        row = connection.execute(
            "SELECT * FROM trips WHERE id = ? AND user_id = ?",
            (trip_id, user_id),
        ).fetchone()
    return _row_to_trip(row) if row else None


def list_trips(user_id: int) -> list[Trip]:
    with _connect() as connection:
        rows = connection.execute(
            "SELECT * FROM trips WHERE user_id = ? ORDER BY id DESC",
            (user_id,),
        ).fetchall()
    return [_row_to_trip(row) for row in rows]


def set_active_trip(telegram_id: int, trip_id: int | None) -> None:
    with _connect() as connection:
        connection.execute(
            "UPDATE users SET active_trip_id = ? WHERE telegram_id = ?",
            (trip_id, telegram_id),
        )


def create_trip(
    user_id: int,
    title: str,
    home_country: str,
    dest_country: str,
    home_currency: str,
    dest_currency: str,
    rate: float,
    balance_home: float,
    balance_dest: float,
) -> Trip:
    created_at = datetime.now(timezone.utc).isoformat()
    with _connect() as connection:
        cursor = connection.execute(
            """
            INSERT INTO trips (
                user_id, title, home_country, dest_country,
                home_currency, dest_currency, rate,
                balance_home, balance_dest, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                user_id,
                title,
                home_country,
                dest_country,
                home_currency,
                dest_currency,
                rate,
                balance_home,
                balance_dest,
                created_at,
            ),
        )
        trip_id = cursor.lastrowid
        connection.execute(
            "UPDATE users SET active_trip_id = ? WHERE telegram_id = ?",
            (trip_id, user_id),
        )
    return get_trip(trip_id, user_id)  # type: ignore[return-value]


def update_trip_rate(trip_id: int, user_id: int, rate: float) -> None:
    with _connect() as connection:
        connection.execute(
            "UPDATE trips SET rate = ? WHERE id = ? AND user_id = ?",
            (rate, trip_id, user_id),
        )


def apply_expense(trip_id: int, user_id: int, amount_dest: float, amount_home: float) -> None:
    created_at = datetime.now(timezone.utc).isoformat()
    with _connect() as connection:
        connection.execute(
            """
            UPDATE trips
            SET balance_dest = balance_dest - ?,
                balance_home = balance_home - ?
            WHERE id = ? AND user_id = ?
            """,
            (amount_dest, amount_home, trip_id, user_id),
        )
        connection.execute(
            """
            INSERT INTO expenses (trip_id, amount_dest, amount_home, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (trip_id, amount_dest, amount_home, created_at),
        )


def list_expenses(trip_id: int, user_id: int) -> list[Expense]:
    with _connect() as connection:
        rows = connection.execute(
            """
            SELECT e.*
            FROM expenses e
            JOIN trips t ON t.id = e.trip_id
            WHERE e.trip_id = ? AND t.user_id = ?
            ORDER BY e.id DESC
            """,
            (trip_id, user_id),
        ).fetchall()
    return [
        Expense(
            id=row["id"],
            trip_id=row["trip_id"],
            amount_dest=row["amount_dest"],
            amount_home=row["amount_home"],
            created_at=row["created_at"],
        )
        for row in rows
    ]


def get_session(telegram_id: int) -> tuple[str | None, dict]:
    with _connect() as connection:
        row = connection.execute(
            "SELECT state, payload FROM user_sessions WHERE telegram_id = ?",
            (telegram_id,),
        ).fetchone()
    if not row:
        return None, {}
    payload = json.loads(row["payload"]) if row["payload"] else {}
    return row["state"], payload


def set_session(telegram_id: int, state: str | None, payload: dict | None = None) -> None:
    with _connect() as connection:
        if state is None:
            connection.execute(
                "DELETE FROM user_sessions WHERE telegram_id = ?",
                (telegram_id,),
            )
            return
        connection.execute(
            """
            INSERT INTO user_sessions (telegram_id, state, payload)
            VALUES (?, ?, ?)
            ON CONFLICT(telegram_id) DO UPDATE SET
                state = excluded.state,
                payload = excluded.payload
            """,
            (telegram_id, state, json.dumps(payload or {}, ensure_ascii=False)),
        )


def clear_session(telegram_id: int) -> None:
    set_session(telegram_id, None)

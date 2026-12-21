import os
import sqlite3
from pathlib import Path

DB_PATH = Path(os.getenv("DB_PATH", "mythicbot.db"))


def _connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with _connect() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS levels (
                guild_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                xp INTEGER NOT NULL DEFAULT 0,
                level INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (guild_id, user_id)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS counting_config (
                guild_id INTEGER PRIMARY KEY,
                channel_id INTEGER NOT NULL,
                current_number INTEGER NOT NULL DEFAULT 0,
                best_number INTEGER NOT NULL DEFAULT 0,
                last_user_id INTEGER NOT NULL DEFAULT 0
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS spell_config (
                guild_id INTEGER PRIMARY KEY,
                category_id INTEGER,
                channel_id INTEGER,
                role_id INTEGER,
                cooldown_seconds INTEGER NOT NULL DEFAULT 5
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS sanctions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                guild_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                kind TEXT NOT NULL,
                moderator_id INTEGER NOT NULL,
                reason TEXT NOT NULL,
                duration TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS wheel_prizes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                guild_id INTEGER NOT NULL,
                emoji TEXT NOT NULL,
                label TEXT NOT NULL,
                weight INTEGER NOT NULL DEFAULT 5
            )
            """
        )
        cols = [r["name"] for r in conn.execute("PRAGMA table_info(wheel_prizes)").fetchall()]
        if "weight" not in cols:
            conn.execute("ALTER TABLE wheel_prizes ADD COLUMN weight INTEGER NOT NULL DEFAULT 5")

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                kind TEXT NOT NULL,
                detail TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        conn.commit()


def add_log(kind: str, detail: str):
    with _connect() as conn:
        conn.execute("INSERT INTO logs (kind, detail) VALUES (?, ?)", (kind, detail[:500]))
        conn.commit()


def add_xp(guild_id: int, user_id: int, amount: int) -> tuple[int, int, bool]:
    with _connect() as conn:
        row = conn.execute(
            "SELECT xp, level FROM levels WHERE guild_id = ? AND user_id = ?",
            (guild_id, user_id),
        ).fetchone()
        xp = (row["xp"] if row else 0) + amount
        old_level = row["level"] if row else 0
        new_level = int((xp / 100) ** 0.5) * 1 + (xp // 150)
        conn.execute(
            """
            INSERT INTO levels (guild_id, user_id, xp, level)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(guild_id, user_id) DO UPDATE SET
                xp = excluded.xp,
                level = excluded.level
            """,
            (guild_id, user_id, xp, new_level),
        )
        conn.commit()
        return xp, new_level, new_level > old_level


def get_level(guild_id: int, user_id: int) -> tuple[int, int]:
    with _connect() as conn:
        row = conn.execute(
            "SELECT xp, level FROM levels WHERE guild_id = ? AND user_id = ?",
            (guild_id, user_id),
        ).fetchone()
        if not row:
            return 0, 0
        return int(row["xp"]), int(row["level"])


def get_leaderboard(guild_id: int, limit: int = 10) -> list[tuple[int, int, int]]:
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT user_id, xp, level FROM levels
            WHERE guild_id = ?
            ORDER BY xp DESC
            LIMIT ?
            """,
            (guild_id, limit),
        ).fetchall()
        return [(int(r["user_id"]), int(r["xp"]), int(r["level"])) for r in rows]


def set_counting_channel(guild_id: int, channel_id: int):
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO counting_config (guild_id, channel_id, current_number, best_number, last_user_id)
            VALUES (?, ?, 0, 0, 0)
            ON CONFLICT(guild_id) DO UPDATE SET channel_id = excluded.channel_id
            """,
            (guild_id, channel_id),
        )
        conn.commit()


def get_counting(guild_id: int):
    with _connect() as conn:
        return conn.execute(
            "SELECT * FROM counting_config WHERE guild_id = ?",
            (guild_id,),
        ).fetchone()


def update_counting(guild_id: int, current_number: int, best_number: int, last_user_id: int):
    with _connect() as conn:
        conn.execute(
            """
            UPDATE counting_config
            SET current_number = ?, best_number = ?, last_user_id = ?
            WHERE guild_id = ?
            """,
            (current_number, best_number, last_user_id, guild_id),
        )
        conn.commit()


def set_spell_config(
    guild_id: int,
    category_id: int | None,
    channel_id: int | None,
    role_id: int | None,
    cooldown_seconds: int = 5,
):
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO spell_config (guild_id, category_id, channel_id, role_id, cooldown_seconds)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(guild_id) DO UPDATE SET
                category_id = excluded.category_id,
                channel_id = excluded.channel_id,
                role_id = excluded.role_id,
                cooldown_seconds = excluded.cooldown_seconds
            """,
            (guild_id, category_id, channel_id, role_id, cooldown_seconds),
        )
        conn.commit()


def get_spell_config(guild_id: int):
    with _connect() as conn:
        return conn.execute(
            "SELECT * FROM spell_config WHERE guild_id = ?",
            (guild_id,),
        ).fetchone()


def add_sanction(
    guild_id: int,
    user_id: int,
    kind: str,
    moderator_id: int,
    reason: str,
    duration: str | None = None,
) -> int:
    with _connect() as conn:
        cur = conn.execute(
            """
            INSERT INTO sanctions (guild_id, user_id, kind, moderator_id, reason, duration)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (guild_id, user_id, kind, moderator_id, reason[:300], duration),
        )
        conn.commit()
        return int(cur.lastrowid)


def get_sanctions(guild_id: int, user_id: int) -> list[sqlite3.Row]:
    with _connect() as conn:
        return conn.execute(
            """
            SELECT * FROM sanctions
            WHERE guild_id = ? AND user_id = ?
            ORDER BY id DESC
            """,
            (guild_id, user_id),
        ).fetchall()


def count_warns(guild_id: int, user_id: int) -> int:
    with _connect() as conn:
        row = conn.execute(
            """
            SELECT COUNT(*) AS total FROM sanctions
            WHERE guild_id = ? AND user_id = ? AND kind = 'warn'
            """,
            (guild_id, user_id),
        ).fetchone()
        return int(row["total"]) if row else 0


def clear_warns(guild_id: int, user_id: int) -> int:
    with _connect() as conn:
        cur = conn.execute(
            "DELETE FROM sanctions WHERE guild_id = ? AND user_id = ? AND kind = 'warn'",
            (guild_id, user_id),
        )
        conn.commit()
        return cur.rowcount


def get_wheel_prizes(guild_id: int) -> list[tuple[int, str, str, int]]:
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT id, emoji, label, COALESCE(weight, 5) AS weight
            FROM wheel_prizes
            WHERE guild_id = ?
            ORDER BY id ASC
            """,
            (guild_id,),
        ).fetchall()
        return [
            (int(r["id"]), str(r["emoji"]), str(r["label"]), max(1, min(10, int(r["weight"]))))
            for r in rows
        ]


def add_wheel_prize(guild_id: int, emoji: str, label: str, weight: int = 5) -> int:
    clean_weight = max(1, min(10, int(weight)))
    with _connect() as conn:
        cur = conn.execute(
            "INSERT INTO wheel_prizes (guild_id, emoji, label, weight) VALUES (?, ?, ?, ?)",
            (guild_id, emoji[:8], label[:80], clean_weight),
        )
        conn.commit()
        return int(cur.lastrowid)


def remove_wheel_prize(guild_id: int, prize_id: int) -> int:
    with _connect() as conn:
        cur = conn.execute(
            "DELETE FROM wheel_prizes WHERE guild_id = ? AND id = ?",
            (guild_id, prize_id),
        )
        conn.commit()
        return cur.rowcount


def clear_wheel_prizes(guild_id: int):
    with _connect() as conn:
        conn.execute("DELETE FROM wheel_prizes WHERE guild_id = ?", (guild_id,))
        conn.commit()

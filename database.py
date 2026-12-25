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
            CREATE TABLE IF NOT EXISTS level_rewards (
                guild_id INTEGER NOT NULL,
                level INTEGER NOT NULL,
                role_id INTEGER NOT NULL,
                PRIMARY KEY (guild_id, level)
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
            CREATE TABLE IF NOT EXISTS guild_config (
                guild_id INTEGER PRIMARY KEY,
                special_role_id INTEGER NOT NULL DEFAULT 0
            )
            """
        )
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
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS command_allowed_roles (
                guild_id INTEGER NOT NULL,
                role_id INTEGER NOT NULL,
                PRIMARY KEY (guild_id, role_id)
            )
            """
        )
                conn.execute(
            """
            CREATE TABLE IF NOT EXISTS panel_accounts (
                discord_user_id INTEGER PRIMARY KEY,
                username TEXT NOT NULL,
                role_label TEXT NOT NULL DEFAULT 'staff',
                salt TEXT NOT NULL,
                password_hash TEXT NOT NULL,
                active INTEGER NOT NULL DEFAULT 1,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """
        )

        conn.commit()


def add_log(kind: str, detail: str):
    with _connect() as conn:
        conn.execute("INSERT INTO logs (kind, detail) VALUES (?, ?)", (kind, detail[:500]))
        conn.commit()


def get_recent_logs(limit: int = 30) -> list[sqlite3.Row]:
    with _connect() as conn:
        return conn.execute(
            "SELECT * FROM logs ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()


def set_special_role(guild_id: int, role_id: int):
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO guild_config (guild_id, special_role_id)
            VALUES (?, ?)
            ON CONFLICT(guild_id) DO UPDATE SET special_role_id = excluded.special_role_id
            """,
            (guild_id, role_id),
        )
        conn.commit()


def get_special_role(guild_id: int) -> int:
    with _connect() as conn:
        row = conn.execute(
            "SELECT special_role_id FROM guild_config WHERE guild_id = ?",
            (guild_id,),
        ).fetchone()
        return int(row["special_role_id"]) if row else 0


def xp_for_level(level: int) -> int:
    return max(0, level) * 100


def level_from_xp(xp: int) -> int:
    return max(0, int(xp) // 100)


def add_xp(guild_id: int, user_id: int, amount: int) -> tuple[int, int, bool]:
    with _connect() as conn:
        row = conn.execute(
            "SELECT xp, level FROM levels WHERE guild_id = ? AND user_id = ?",
            (guild_id, user_id),
        ).fetchone()
        old_xp = int(row["xp"]) if row else 0
        old_level = int(row["level"]) if row else 0
        new_xp = max(0, old_xp + amount)
        new_level = level_from_xp(new_xp)
        conn.execute(
            """
            INSERT INTO levels (guild_id, user_id, xp, level)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(guild_id, user_id) DO UPDATE SET
                xp = excluded.xp,
                level = excluded.level
            """,
            (guild_id, user_id, new_xp, new_level),
        )
        conn.commit()
        return new_xp, new_level, new_level > old_level


def set_level(guild_id: int, user_id: int, target_level: int) -> tuple[int, int]:
    lvl = max(0, int(target_level))
    xp = xp_for_level(lvl)
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO levels (guild_id, user_id, xp, level)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(guild_id, user_id) DO UPDATE SET
                xp = excluded.xp,
                level = excluded.level
            """,
            (guild_id, user_id, xp, lvl),
        )
        conn.commit()
    return xp, lvl


def get_level(guild_id: int, user_id: int) -> tuple[int, int]:
    with _connect() as conn:
        row = conn.execute(
            "SELECT xp, level FROM levels WHERE guild_id = ? AND user_id = ?",
            (guild_id, user_id),
        ).fetchone()
        return (int(row["xp"]), int(row["level"])) if row else (0, 0)


def get_leaderboard(guild_id: int, limit: int = 15) -> list[sqlite3.Row]:
    with _connect() as conn:
        return conn.execute(
            "SELECT * FROM levels WHERE guild_id = ? ORDER BY xp DESC LIMIT ?",
            (guild_id, limit),
        ).fetchall()


def set_level_reward(guild_id: int, level: int, role_id: int):
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO level_rewards (guild_id, level, role_id)
            VALUES (?, ?, ?)
            ON CONFLICT(guild_id, level) DO UPDATE SET role_id = excluded.role_id
            """,
            (guild_id, max(1, int(level)), role_id),
        )
        conn.commit()


def get_rewards_up_to(guild_id: int, level: int) -> list[sqlite3.Row]:
    with _connect() as conn:
        return conn.execute(
            "SELECT * FROM level_rewards WHERE guild_id = ? AND level <= ? ORDER BY level ASC",
            (guild_id, level),
        ).fetchall()


def get_all_rewards(guild_id: int) -> list[sqlite3.Row]:
    with _connect() as conn:
        return conn.execute(
            "SELECT * FROM level_rewards WHERE guild_id = ? ORDER BY level ASC",
            (guild_id,),
        ).fetchall()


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


def get_sanctions(guild_id: int | None = None, user_id: int | None = None, limit: int = 50) -> list[sqlite3.Row]:
    with _connect() as conn:
        if guild_id is not None and user_id is not None:
            return conn.execute(
                "SELECT * FROM sanctions WHERE guild_id = ? AND user_id = ? ORDER BY id DESC LIMIT ?",
                (guild_id, user_id, limit),
            ).fetchall()
        if guild_id is not None:
            return conn.execute(
                "SELECT * FROM sanctions WHERE guild_id = ? ORDER BY id DESC LIMIT ?",
                (guild_id, limit),
            ).fetchall()
        return conn.execute(
            "SELECT * FROM sanctions ORDER BY id DESC LIMIT ?",
            (limit,),
        ).fetchall()
def set_allowed_roles(guild_id: int, role_ids: list[int]):
    clean_ids = sorted({int(rid) for rid in role_ids if int(rid) > 0})
    with _connect() as conn:
        conn.execute("DELETE FROM command_allowed_roles WHERE guild_id = ?", (guild_id,))
        for rid in clean_ids:
            conn.execute(
                "INSERT INTO command_allowed_roles (guild_id, role_id) VALUES (?, ?)",
                (guild_id, rid),
            )
        conn.commit()


def get_allowed_roles(guild_id: int) -> list[int]:
    with _connect() as conn:
        rows = conn.execute(
            "SELECT role_id FROM command_allowed_roles WHERE guild_id = ? ORDER BY role_id ASC",
            (guild_id,),
        ).fetchall()
        role_ids = [int(r["role_id"]) for r in rows]
        if role_ids:
            return role_ids
        legacy = get_special_role(guild_id)
        return [legacy] if legacy else []

def delete_level_reward(guild_id: int, level: int) -> int:
    with _connect() as conn:
        cur = conn.execute(
            "DELETE FROM level_rewards WHERE guild_id = ? AND level = ?",
            (guild_id, int(level)),
        )
        conn.commit()
        return cur.rowcount

def count_warns(guild_id: int, user_id: int) -> int:
    with _connect() as conn:
        row = conn.execute(
            "SELECT COUNT(*) AS total FROM sanctions WHERE guild_id = ? AND user_id = ? AND kind = 'warn'",
            (guild_id, user_id),
        ).fetchone()
        return int(row["total"]) if row else 0

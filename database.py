import hashlib
import hmac
import os
import secrets
import sqlite3
from pathlib import Path
import json

DB_PATH = Path(os.getenv("DB_PATH", "mythicbot.db"))


def _connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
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
                moderator_id INTEGER NOT NULL,
                kind TEXT NOT NULL,
                duration TEXT,
                reason TEXT NOT NULL,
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
            CREATE TABLE IF NOT EXISTS command_allowed_roles (
                guild_id INTEGER NOT NULL,
                role_id INTEGER NOT NULL,
                PRIMARY KEY (guild_id, role_id)
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS wheel_prizes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                guild_id INTEGER NOT NULL,
                label TEXT NOT NULL,
                rarity INTEGER NOT NULL DEFAULT 5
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
                conn.execute(
            """
            CREATE TABLE IF NOT EXISTS colle_sessions (
                guild_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                channel_id INTEGER NOT NULL,
                role_ids_json TEXT NOT NULL,
                reason TEXT NOT NULL,
                expires_at REAL,
                PRIMARY KEY (guild_id, user_id)
            )
            """
        )

        conn.commit()


def add_log(kind: str, detail: str) -> None:
    if kind in ("PANEL_LOGIN", "PANEL_LOGOUT"):
        return
    with _connect() as conn:
        conn.execute(
            "INSERT INTO logs (kind, detail) VALUES (?, ?)",
            (kind[:32], detail[:500]),
        )
        conn.commit()


def get_recent_logs(limit: int = 50) -> list[sqlite3.Row]:
    with _connect() as conn:
        return conn.execute(
            "SELECT id, kind, detail, created_at FROM logs ORDER BY id DESC LIMIT ?",
            (int(limit),),
        ).fetchall()


def delete_log(log_id: int) -> int:
    with _connect() as conn:
        cur = conn.execute("DELETE FROM logs WHERE id = ?", (int(log_id),))
        conn.commit()
        return cur.rowcount


def clear_logs() -> int:
    with _connect() as conn:
        cur = conn.execute("DELETE FROM logs")
        conn.commit()
        return cur.rowcount


def _xp_for_level(level: int) -> int:
    return max(0, int(level)) * 100


def get_level(guild_id: int, user_id: int) -> tuple[int, int]:
    with _connect() as conn:
        row = conn.execute(
            "SELECT xp, level FROM levels WHERE guild_id = ? AND user_id = ?",
            (int(guild_id), int(user_id)),
        ).fetchone()
        if not row:
            return 0, 0
        return int(row["xp"]), int(row["level"])


def set_level(guild_id: int, user_id: int, level: int) -> tuple[int, int]:
    lvl = max(0, int(level))
    xp = _xp_for_level(lvl)
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO levels (guild_id, user_id, xp, level)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(guild_id, user_id) DO UPDATE SET
                level = excluded.level,
                xp = excluded.xp
            """,
            (int(guild_id), int(user_id), xp, lvl),
        )
        conn.commit()
    return xp, lvl


def save_colle_session(
    guild_id: int,
    user_id: int,
    channel_id: int,
    role_ids: list[int],
    reason: str,
    expires_at: float | None = None,
) -> None:
    payload = json.dumps([int(r) for r in role_ids])
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO colle_sessions (guild_id, user_id, channel_id, role_ids_json, reason, expires_at)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(guild_id, user_id) DO UPDATE SET
                channel_id = excluded.channel_id,
                role_ids_json = excluded.role_ids_json,
                reason = excluded.reason,
                expires_at = excluded.expires_at
            """,
            (int(guild_id), int(user_id), int(channel_id), payload, str(reason)[:400], expires_at),
        )
        conn.commit()


def get_colle_session(guild_id: int, user_id: int) -> dict | None:
    with _connect() as conn:
        row = conn.execute(
            """
            SELECT guild_id, user_id, channel_id, role_ids_json, reason, expires_at
            FROM colle_sessions
            WHERE guild_id = ? AND user_id = ?
            """,
            (int(guild_id), int(user_id)),
        ).fetchone()
        if not row:
            return None
        return {
            "guild_id": int(row["guild_id"]),
            "user_id": int(row["user_id"]),
            "channel_id": int(row["channel_id"]),
            "role_ids": [int(x) for x in json.loads(row["role_ids_json"] or "[]")],
            "reason": str(row["reason"]),
            "expires_at": row["expires_at"],
        }


def delete_colle_session(guild_id: int, user_id: int) -> None:
    with _connect() as conn:
        conn.execute(
            "DELETE FROM colle_sessions WHERE guild_id = ? AND user_id = ?",
            (int(guild_id), int(user_id)),
        )
        conn.commit()


def add_xp(guild_id: int, user_id: int, amount: int) -> tuple[int, int, bool]:
    gain = max(0, int(amount))
    with _connect() as conn:
        row = conn.execute(
            "SELECT xp, level FROM levels WHERE guild_id = ? AND user_id = ?",
            (int(guild_id), int(user_id)),
        ).fetchone()
        old_xp = int(row["xp"]) if row else 0
        old_lvl = int(row["level"]) if row else 0
        new_xp = old_xp + gain
        new_lvl = new_xp // 100
        conn.execute(
            """
            INSERT INTO levels (guild_id, user_id, xp, level)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(guild_id, user_id) DO UPDATE SET
                xp = excluded.xp,
                level = excluded.level
            """,
            (int(guild_id), int(user_id), new_xp, new_lvl),
        )
        conn.commit()
    return new_xp, new_lvl, new_lvl > old_lvl


def get_leaderboard(guild_id: int, limit: int = 25) -> list[sqlite3.Row]:
    with _connect() as conn:
        return conn.execute(
            """
            SELECT user_id, level, xp
            FROM levels
            WHERE guild_id = ?
            ORDER BY level DESC, xp DESC
            LIMIT ?
            """,
            (int(guild_id), int(limit)),
        ).fetchall()


def set_level_reward(guild_id: int, level: int, role_id: int) -> None:
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO level_rewards (guild_id, level, role_id)
            VALUES (?, ?, ?)
            ON CONFLICT(guild_id, level) DO UPDATE SET role_id = excluded.role_id
            """,
            (int(guild_id), int(level), int(role_id)),
        )
        conn.commit()


def delete_level_reward(guild_id: int, level: int) -> int:
    with _connect() as conn:
        cur = conn.execute(
            "DELETE FROM level_rewards WHERE guild_id = ? AND level = ?",
            (int(guild_id), int(level)),
        )
        conn.commit()
        return cur.rowcount


def get_all_rewards(guild_id: int) -> list[sqlite3.Row]:
    with _connect() as conn:
        return conn.execute(
            "SELECT level, role_id FROM level_rewards WHERE guild_id = ? ORDER BY level ASC",
            (int(guild_id),),
        ).fetchall()


def get_rewards_up_to(guild_id: int, level: int) -> list[sqlite3.Row]:
    with _connect() as conn:
        return conn.execute(
            """
            SELECT level, role_id
            FROM level_rewards
            WHERE guild_id = ? AND level <= ?
            ORDER BY level ASC
            """,
            (int(guild_id), int(level)),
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
            INSERT INTO sanctions (guild_id, user_id, moderator_id, kind, duration, reason)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                int(guild_id),
                int(user_id),
                int(moderator_id or 0),
                str(kind)[:32],
                duration,
                str(reason)[:400],
            ),
        )
        conn.commit()
        return int(cur.lastrowid)


def count_warns(guild_id: int, user_id: int) -> int:
    with _connect() as conn:
        row = conn.execute(
            """
            SELECT COUNT(*) AS cnt
            FROM sanctions
            WHERE guild_id = ? AND user_id = ? AND kind = 'warn'
            """,
            (int(guild_id), int(user_id)),
        ).fetchone()
        return int(row["cnt"]) if row else 0
        
def remove_last_warn(guild_id: int, user_id: int) -> int | None:
    with _connect() as conn:
        row = conn.execute(
            """
            SELECT id FROM sanctions
            WHERE guild_id = ? AND user_id = ? AND kind = 'warn'
            ORDER BY id DESC
            LIMIT 1
            """,
            (int(guild_id), int(user_id)),
        ).fetchone()
        if not row:
            return None
        warn_id = int(row["id"])
        conn.execute("DELETE FROM sanctions WHERE id = ?", (warn_id,))
        conn.commit()
        return warn_id


def delete_sanction(sanction_id: int) -> int:
    with _connect() as conn:
        cur = conn.execute("DELETE FROM sanctions WHERE id = ?", (int(sanction_id),))
        conn.commit()
        return cur.rowcount

def get_sanctions(
    guild_id: int | None = None,
    user_id: int | None = None,
    limit: int = 50,
) -> list[sqlite3.Row]:
    query = """
        SELECT id, guild_id, user_id, moderator_id, kind, duration, reason, created_at
        FROM sanctions
    """
    clauses: list[str] = []
    params: list[object] = []

    if guild_id is not None:
        clauses.append("guild_id = ?")
        params.append(int(guild_id))
    if user_id is not None:
        clauses.append("user_id = ?")
        params.append(int(user_id))

    if clauses:
        query += " WHERE " + " AND ".join(clauses)

    query += " ORDER BY id DESC LIMIT ?"
    params.append(int(limit))

    with _connect() as conn:
        return conn.execute(query, params).fetchall()


def set_special_role(guild_id: int, role_id: int) -> None:
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO guild_config (guild_id, special_role_id)
            VALUES (?, ?)
            ON CONFLICT(guild_id) DO UPDATE SET special_role_id = excluded.special_role_id
            """,
            (int(guild_id), int(role_id)),
        )
        conn.commit()


def set_allowed_roles(guild_id: int, role_ids: list[int]) -> None:
    clean_ids = sorted({int(r) for r in role_ids if int(r) > 0})
    with _connect() as conn:
        conn.execute("DELETE FROM command_allowed_roles WHERE guild_id = ?", (int(guild_id),))
        for rid in clean_ids:
            conn.execute(
                "INSERT INTO command_allowed_roles (guild_id, role_id) VALUES (?, ?)",
                (int(guild_id), rid),
            )
        conn.commit()


def get_allowed_roles(guild_id: int) -> list[int]:
    with _connect() as conn:
        rows = conn.execute(
            "SELECT role_id FROM command_allowed_roles WHERE guild_id = ? ORDER BY role_id ASC",
            (int(guild_id),),
        ).fetchall()
        return [int(r["role_id"]) for r in rows]


def _hash_panel_password(password: str, salt: str) -> str:
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        120_000,
    )
    return digest.hex()


def upsert_panel_account(
    discord_user_id: int,
    username: str,
    password: str,
    role_label: str = "staff",
) -> None:
    salt = secrets.token_hex(16)
    pw_hash = _hash_panel_password(password, salt)
    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO panel_accounts (discord_user_id, username, role_label, salt, password_hash, active)
            VALUES (?, ?, 'staff', ?, ?, 1)
            ON CONFLICT(discord_user_id) DO UPDATE SET
                username = excluded.username,
                role_label = 'staff',
                salt = excluded.salt,
                password_hash = excluded.password_hash,
                active = 1
            """,
            (int(discord_user_id), (username or str(discord_user_id))[:80], salt, pw_hash),
        )
        conn.commit()


def verify_panel_password(password: str) -> sqlite3.Row | None:
    secret = (password or "").strip()
    if not secret:
        return None
    with _connect() as conn:
        rows = conn.execute("SELECT * FROM panel_accounts WHERE active = 1").fetchall()
        for row in rows:
            expected = _hash_panel_password(secret, str(row["salt"]))
            if hmac.compare_digest(expected, str(row["password_hash"])):
                return row
    return None


def verify_account_password(discord_user_id: int, password: str) -> sqlite3.Row | None:
    secret = (password or "").strip()
    if not secret:
        return None
    with _connect() as conn:
        row = conn.execute(
            "SELECT * FROM panel_accounts WHERE discord_user_id = ? AND active = 1",
            (int(discord_user_id),),
        ).fetchone()
        if not row:
            return None
        expected = _hash_panel_password(secret, str(row["salt"]))
        if hmac.compare_digest(expected, str(row["password_hash"])):
            return row
    return None


def list_panel_accounts() -> list[sqlite3.Row]:
    with _connect() as conn:
        return conn.execute(
            """
            SELECT discord_user_id, username, role_label, active, created_at
            FROM panel_accounts
            ORDER BY discord_user_id ASC
            """
        ).fetchall()


def delete_panel_account(discord_user_id: int) -> int:
    with _connect() as conn:
        cur = conn.execute(
            "DELETE FROM panel_accounts WHERE discord_user_id = ?",
            (int(discord_user_id),),
        )
        conn.commit()
        return cur.rowcount

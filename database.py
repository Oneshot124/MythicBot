import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DB_PATH = Path(__file__).parent / "mythicbot.db"


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def now_str() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


def init_db() -> None:
    with get_conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS tickets (
                id TEXT PRIMARY KEY,
                guild_id INTEGER,
                channel_id INTEGER,
                author_id INTEGER,
                author_name TEXT,
                subject TEXT,
                status TEXT,
                created_at TEXT,
                closed_at TEXT,
                messages_json TEXT,
                pending_replies_json TEXT
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS sanctions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                type TEXT,
                guild_id INTEGER,
                user_id INTEGER,
                user_name TEXT,
                moderator_id INTEGER,
                moderator_name TEXT,
                reason TEXT,
                duration TEXT,
                active INTEGER DEFAULT 1,
                created_at TEXT
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_type TEXT,
                details TEXT,
                created_at TEXT
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS guild_config (
                guild_id INTEGER PRIMARY KEY,
                log_channel_id INTEGER,
                treve_active INTEGER DEFAULT 0,
                blocked_words_json TEXT DEFAULT '[]'
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS ai_actions_queue (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                guild_id INTEGER,
                channel_id INTEGER,
                payload_json TEXT,
                status TEXT DEFAULT 'pending',
                created_at TEXT
            )
            """
        )
        conn.commit()


# --- Tickets ---
def add_ticket(ticket_id: str, guild_id: int, channel_id: int, author_id: int, author_name: str, subject: str) -> None:
    msgs = [{"author": author_name, "source": "discord", "content": subject, "time": now_str()}]
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO tickets (
                id, guild_id, channel_id, author_id, author_name, subject,
                status, created_at, messages_json, pending_replies_json
            ) VALUES (?, ?, ?, ?, ?, ?, 'open', ?, ?, '[]')
            """,
            (ticket_id, guild_id, channel_id, author_id, author_name, subject, now_str(), json.dumps(msgs)),
        )
        conn.commit()


def get_tickets() -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM tickets ORDER BY created_at DESC").fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["messages"] = json.loads(d.pop("messages_json") or "[]")
        d["pending_replies"] = json.loads(d.pop("pending_replies_json") or "[]")
        out.append(d)
    return out


def add_ticket_message(
    ticket_id: str | None = None,
    channel_id: int | None = None,
    author: str = "",
    source: str = "discord",
    content: str = "",
    queue_for_discord: bool = False,
) -> bool:
    with get_conn() as conn:
        if ticket_id:
            row = conn.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,)).fetchone()
        else:
            row = conn.execute("SELECT * FROM tickets WHERE channel_id = ? AND status = 'open'", (channel_id,)).fetchone()
        if not row:
            return False
        msgs = json.loads(row["messages_json"] or "[]")
        msgs.append({"author": author, "source": source, "content": content, "time": now_str()})
        pending = json.loads(row["pending_replies_json"] or "[]")
        if queue_for_discord:
            pending.append(f"**{author} (Site) :** {content}")
        conn.execute(
            "UPDATE tickets SET messages_json = ?, pending_replies_json = ? WHERE id = ?",
            (json.dumps(msgs), json.dumps(pending), row["id"]),
        )
        conn.commit()
    return True


def pop_pending_replies() -> list[tuple[str, int, list[str]]]:
    out = []
    with get_conn() as conn:
        rows = conn.execute("SELECT id, channel_id, pending_replies_json FROM tickets WHERE pending_replies_json != '[]'").fetchall()
        for r in rows:
            pending = json.loads(r["pending_replies_json"] or "[]")
            if pending:
                out.append((r["id"], r["channel_id"], pending))
                conn.execute("UPDATE tickets SET pending_replies_json = '[]' WHERE id = ?", (r["id"],))
        conn.commit()
    return out


def close_ticket_db(ticket_id: str | None = None, channel_id: int | None = None) -> None:
    with get_conn() as conn:
        if ticket_id:
            conn.execute("UPDATE tickets SET status = 'closed', closed_at = ? WHERE id = ?", (now_str(), ticket_id))
        else:
            conn.execute("UPDATE tickets SET status = 'closed', closed_at = ? WHERE channel_id = ?", (now_str(), channel_id))
        conn.commit()



def add_sanction(
    s_type: str,
    guild_id: int,
    user_id: int,
    user_name: str,
    mod_id: int,
    mod_name: str,
    reason: str,
    duration: str = "N/A",
) -> None:
    with get_conn() as conn:
        conn.execute(
            """
            INSERT INTO sanctions (
                type, guild_id, user_id, user_name, moderator_id, moderator_name,
                reason, duration, active, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, ?)
            """,
            (s_type, guild_id, user_id, user_name, mod_id, mod_name, reason, duration, now_str()),
        )
        conn.commit()


def get_sanctions(s_type: str | None = None) -> list[dict[str, Any]]:
    with get_conn() as conn:
        if s_type:
            rows = conn.execute("SELECT * FROM sanctions WHERE type = ? ORDER BY id DESC LIMIT 150", (s_type,)).fetchall()
        else:
            rows = conn.execute("SELECT * FROM sanctions ORDER BY id DESC LIMIT 150").fetchall()
    return [dict(r) for r in rows]


def deactivate_sanctions(user_id: int, s_type: str) -> None:
    with get_conn() as conn:
        conn.execute(
            "UPDATE sanctions SET active = 0 WHERE user_id = ? AND type = ? AND active = 1",
            (user_id, s_type),
        )
        conn.commit()



def add_log(event_type: str, details: str) -> None:
    with get_conn() as conn:
        conn.execute("INSERT INTO logs (event_type, details, created_at) VALUES (?, ?, ?)", (event_type, details, now_str()))
        conn.commit()


def get_logs(limit: int = 150) -> list[dict[str, Any]]:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM logs ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return [dict(r) for r in rows]



def _ensure_guild_row(conn: sqlite3.Connection, guild_id: int) -> None:
    conn.execute("INSERT OR IGNORE INTO guild_config (guild_id) VALUES (?)", (guild_id,))


def set_log_channel(guild_id: int, channel_id: int) -> None:
    with get_conn() as conn:
        _ensure_guild_row(conn, guild_id)
        conn.execute("UPDATE guild_config SET log_channel_id = ? WHERE guild_id = ?", (channel_id, guild_id))
        conn.commit()


def get_log_channel(guild_id: int) -> int | None:
    with get_conn() as conn:
        row = conn.execute("SELECT log_channel_id FROM guild_config WHERE guild_id = ?", (guild_id,)).fetchone()
    return row["log_channel_id"] if row else None


def toggle_treve(guild_id: int) -> bool:
    with get_conn() as conn:
        _ensure_guild_row(conn, guild_id)
        row = conn.execute("SELECT treve_active FROM guild_config WHERE guild_id = ?", (guild_id,)).fetchone()
        new_val = 0 if (row and row["treve_active"]) else 1
        conn.execute("UPDATE guild_config SET treve_active = ? WHERE guild_id = ?", (new_val, guild_id))
        conn.commit()
    return bool(new_val)


def is_treve_active(guild_id: int) -> bool:
    with get_conn() as conn:
        row = conn.execute("SELECT treve_active FROM guild_config WHERE guild_id = ?", (guild_id,)).fetchone()
    return bool(row and row["treve_active"])


def add_blocked_word(guild_id: int, word: str) -> list[str]:
    clean = word.lower().strip()
    with get_conn() as conn:
        _ensure_guild_row(conn, guild_id)
        row = conn.execute("SELECT blocked_words_json FROM guild_config WHERE guild_id = ?", (guild_id,)).fetchone()
        words = set(json.loads(row["blocked_words_json"] or "[]"))
        if clean:
            words.add(clean)
        ordered = sorted(words)
        conn.execute("UPDATE guild_config SET blocked_words_json = ? WHERE guild_id = ?", (json.dumps(ordered), guild_id))
        conn.commit()
    return ordered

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


def get_blocked_words(guild_id: int) -> list[str]:
    with get_conn() as conn:
        row = conn.execute("SELECT blocked_words_json FROM guild_config WHERE guild_id = ?", (guild_id,)).fetchone()
    return json.loads(row["blocked_words_json"] or "[]") if row else []


init_db()

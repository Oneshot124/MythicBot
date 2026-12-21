import json
import os
import threading
import urllib.parse
import urllib.request
from functools import wraps
from flask import Flask, jsonify, redirect, render_template, request, session, url_for
import database as db
from perme import ALLOWED_USER_IDS

app = Flask(__name__, template_folder="templates")
app.secret_key = os.getenv("FLASK_SECRET_KEY", "change-me-in-render").strip()

CLIENT_ID = os.getenv("DISCORD_CLIENT_ID", "").strip()
CLIENT_SECRET = os.getenv("DISCORD_CLIENT_SECRET", "").strip()
REDIRECT_URI = os.getenv("OAUTH_REDIRECT_URI", "").strip()
API_KEY = os.getenv("SUPPORT_API_KEY", "").strip()
BOT_INVITE_URL = os.getenv("BOT_INVITE_URL", "https://discord.com").strip()


def _is_logged_in_staff() -> bool:
    user = session.get("discord_user")
    if not isinstance(user, dict):
        return False
    try:
        uid = int(user.get("id", 0))
    except (TypeError, ValueError):
        return False
    return uid in ALLOWED_USER_IDS


def _has_api_key() -> bool:
    return bool(API_KEY) and request.headers.get("X-Api-Key") == API_KEY


def login_required_page(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not _is_logged_in_staff():
            return redirect(url_for("login_page"))
        return fn(*args, **kwargs)
    return wrapper


def login_required_api(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not (_is_logged_in_staff() or _has_api_key()):
            return jsonify({"error": "unauthorized"}), 401
        return fn(*args, **kwargs)
    return wrapper


@app.get("/")
def health():
    return "OK", 200


@app.get("/login")
def login_page():
    if _is_logged_in_staff():
        return redirect(url_for("dashboard"))
    return render_template("login.html", error=request.args.get("error", ""))


@app.get("/auth/discord")
def auth_discord():
    if not (CLIENT_ID and REDIRECT_URI):
        return "OAuth2 non configuré sur Render.", 500
    params = urllib.parse.urlencode({
        "client_id": CLIENT_ID,
        "redirect_uri": REDIRECT_URI,
        "response_type": "code",
        "scope": "identify",
    })
    return redirect(f"https://discord.com/oauth2/authorize?{params}")


@app.get("/auth/callback")
def auth_callback():
    code = request.args.get("code", "").strip()
    if not code:
        return redirect(url_for("login_page", error="Code OAuth manquant."))

    token_data = urllib.parse.urlencode({
        "client_id": CLIENT_ID,
        "client_secret": CLIENT_SECRET,
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": REDIRECT_URI,
    }).encode("utf-8")

    token_req = urllib.request.Request(
        "https://discord.com/api/oauth2/token",
        data=token_data,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(token_req, timeout=15) as resp:
            token_json = json.loads(resp.read().decode("utf-8"))
        access_token = token_json["access_token"]

        user_req = urllib.request.Request(
            "https://discord.com/api/users/@me",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        with urllib.request.urlopen(user_req, timeout=15) as resp:
            user_json = json.loads(resp.read().decode("utf-8"))
    except Exception:
        return redirect(url_for("login_page", error="Échec de connexion Discord."))

    uid = int(user_json.get("id", 0))
    if uid not in ALLOWED_USER_IDS:
        return redirect(url_for("login_page", error="Ton compte Discord n'est pas autorisé."))

    session["discord_user"] = {
        "id": uid,
        "username": user_json.get("global_name") or user_json.get("username") or str(uid),
    }
    return redirect(url_for("dashboard"))


@app.get("/logout")
def logout():
    session.clear()
    return redirect(url_for("login_page"))


@app.get("/site")
@app.get("/dashboard")
@login_required_page
def dashboard():
    user = session.get("discord_user", {})
    return render_template("dashboard.html", invite_url=BOT_INVITE_URL, current_user=user)


@app.get("/api/overview")
@login_required_api
def api_overview():
    tickets = db.get_tickets()
    sanctions = db.get_sanctions()
    return jsonify({
        "tickets_open": sum(1 for t in tickets if t["status"] == "open"),
        "tickets_total": len(tickets),
        "mutes_active": sum(1 for s in sanctions if s["type"] == "mute" and s["active"] == 1),
        "colles_active": sum(1 for s in sanctions if s["type"] == "ordre_de_colle" and s["active"] == 1),
        "sanctions_total": len(sanctions),
    })


@app.get("/api/tickets")
@login_required_api
def api_tickets():
    return jsonify(db.get_tickets())


@app.post("/api/tickets/<ticket_id>/reply")
@login_required_api
def api_ticket_reply(ticket_id: str):
    body = request.get_json(silent=True) or {}
    content = (body.get("content") or "").strip()
    user = session.get("discord_user") or {}
    author = (body.get("author") or user.get("username") or "Support Web").strip()
    if not content:
        return jsonify({"error": "empty_content"}), 400
    ok = db.add_ticket_message(
        ticket_id=ticket_id,
        author=author,
        source="web",
        content=content,
        queue_for_discord=True,
    )
    if not ok:
        return jsonify({"error": "not_found"}), 404
    db.add_log("TICKET_WEB_REPLY", f"{author} -> {ticket_id}: {content[:120]}")
    return jsonify({"ok": True})


@app.get("/api/sanctions")
@login_required_api
def api_sanctions():
    return jsonify(db.get_sanctions(request.args.get("type")))


@app.get("/api/logs")
@login_required_api
def api_logs():
    return jsonify(db.get_logs(150))
def _parse_id_set(env_name: str) -> set[int]:
    raw = os.getenv(env_name, "")
    ids: set[int] = set()
    for part in raw.split(","):
        part = part.strip()
        if part.isdigit():
            ids.add(int(part))
    return ids


ALLOWED_ROLE_IDS = _parse_id_set("ALLOWED_ROLE_IDS")
GUILD_ID = os.getenv("GUILD_ID", "").strip()
BOT_TOKEN = os.getenv("DISCORD_TOKEN", "").strip()


def _user_has_allowed_role(user_id: int) -> bool:
    if not (ALLOWED_ROLE_IDS and GUILD_ID and BOT_TOKEN):
        return False

    url = f"https://discord.com/api/v10/guilds/{GUILD_ID}/members/{user_id}"
    req = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bot {BOT_TOKEN}",
            "User-Agent": "MythicBot-Auth/1.0",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=8) as resp:
            member = json.loads(resp.read().decode("utf-8"))
    except Exception:
        return False

    role_ids = {int(r) for r in member.get("roles", []) if str(r).isdigit()}
    return bool(role_ids & ALLOWED_ROLE_IDS)


def _is_authorized_user(user_id: int) -> bool:
    return (user_id in ALLOWED_USER_IDS) or _user_has_allowed_role(user_id)


def start_keep_alive() -> None:
    port = int(os.environ.get("PORT", 10000))

    def _run() -> None:
        app.run(host="0.0.0.0", port=port, use_reloader=False)

    threading.Thread(target=_run, daemon=True).start()

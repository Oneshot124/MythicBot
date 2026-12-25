import os
import threading
import time
import urllib.parse
import urllib.request
import json
from functools import wraps

from flask import Flask, redirect, render_template_string, request, session, url_for

import database as db

app = Flask("keep_alive")
app.secret_key = os.getenv("FLASK_SECRET_KEY", "mythicbot-dev-secret-change-me")

DISCORD_TOKEN = os.getenv("DISCORD_TOKEN", "").strip()
DISCORD_CLIENT_ID = os.getenv("DISCORD_CLIENT_ID", "").strip()
DISCORD_CLIENT_SECRET = os.getenv("DISCORD_CLIENT_SECRET", "").strip()
OAUTH_REDIRECT_URI = os.getenv("OAUTH_REDIRECT_URI", "").strip()
GUILD_ID = int(os.getenv("GUILD_ID", "0") or "0")

BOT_STATE = {
    "online": False,
    "bot_name": "MythicBot",
    "bot_id": None,
    "guilds": 0,
    "started_at": time.time(),
}

HTML_TEMPLATE = """
<!doctype html>
<html lang="fr">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>MythicBot — Panel Discord</title>
  <style>
    :root { --bg:#0d1017; --card:#161b26; --text:#e6edf3; --muted:#9aa5b1; --ok:#2ea043; --bad:#f85149; --accent:#58a6ff; --border:#262f40; }
    * { box-sizing: border-box; font-family: system-ui, -apple-system, sans-serif; }
    body { margin: 0; background: var(--bg); color: var(--text); padding: 24px; }
    .wrap { max-width: 1180px; margin: 0 auto; }
    .top { display: flex; justify-content: space-between; align-items: center; gap: 16px; flex-wrap: wrap; margin-bottom: 22px; }
    .row { display: flex; gap: 10px; align-items: center; flex-wrap: wrap; }
    .badge { padding: 8px 14px; border-radius: 999px; font-weight: 700; font-size: 13px; }
    .on { background: rgba(46,160,67,.18); color: #7ee787; border: 1px solid var(--ok); }
    .off { background: rgba(248,81,73,.18); color: #ffa198; border: 1px solid var(--bad); }
    .btn { background: #238636; color: #fff; text-decoration: none; border: 0; border-radius: 8px; padding: 9px 14px; font-weight: 600; cursor: pointer; font-size: 14px; }
    .btn.sec { background: #21262d; border: 1px solid #30363d; }
    .btn.warn { background: #9e6a03; }
    .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 14px; margin-bottom: 20px; }
    .card { background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 16px; }
    .kpi { font-size: 28px; font-weight: 800; margin-top: 6px; color: var(--accent); }
    .cols { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin-bottom: 18px; }
    @media (max-width: 860px) { .cols { grid-template-columns: 1fr; } }
    table { width: 100%; border-collapse: collapse; font-size: 13px; }
    th, td { text-align: left; padding: 8px 6px; border-bottom: 1px solid #242c3d; }
    th { color: var(--muted); }
    input, select { background: #0d1117; color: var(--text); border: 1px solid #30363d; border-radius: 8px; padding: 8px 10px; }
    .pill { display: inline-block; background: #1f2937; border: 1px solid #374151; border-radius: 999px; padding: 3px 9px; font-size: 12px; margin: 2px; }
    .flash { background: rgba(88,166,255,.15); border: 1px solid var(--accent); padding: 10px 14px; border-radius: 10px; margin-bottom: 16px; }
    code { color: #a5d6ff; }
  </style>
</head>
<body>
  <div class="wrap">
    <div class="top">
      <div>
        <h1 style="margin:0;">{{ state.bot_name }}</h1>
        <div style="color:var(--muted);font-size:13px;">ID: {{ state.bot_id or "—" }} · Uptime: {{ uptime }}</div>
      </div>
      <div class="row">
        <div class="badge {{ 'on' if state.online else 'off' }}">
          {{ "● EN LIGNE" if state.online else "● HORS LIGNE" }}
        </div>
        {% if user %}
          <span class="pill">{{ user.username }} · {{ "ACCÈS STAFF" if has_access else "MEMBRE" }}</span>
          <a class="btn sec" href="{{ url_for('logout') }}">Déconnexion</a>
        {% else %}
          <a class="btn" href="{{ url_for('login') }}">Se connecter avec Discord</a>
        {% endif %}
      </div>
    </div>

    {% if flash_msg %}
      <div class="flash">{{ flash_msg }}</div>
    {% endif %}

    {% if user %}
      <div class="card" style="margin-bottom:18px;">
        <strong>Rôles détectés sur le serveur ({{ guild_id }}) :</strong>
        <div style="margin-top:8px;">
          {% for rid in user_roles %}
            <span class="pill">{{ role_names.get(rid, rid) }} <code>({{ rid }})</code></span>
          {% else %}
            <span style="color:var(--muted)">Aucun rôle détecté ou membre non trouvé sur le serveur.</span>
          {% endfor %}
        </div>
        <div style="margin-top:10px;color:var(--muted);font-size:13px;">
          Rôles autorisés configurés :
          {% for rid in allowed_roles %}
            <code>{{ role_names.get(rid, rid) }}</code>{% if not loop.last %}, {% endif %}
          {% else %}
            <em>aucun (admins/staff par défaut)</em>
          {% endfor %}
        </div>
      </div>
    {% endif %}

    <div class="grid">
      <div class="card"><div style="color:var(--muted)">Serveurs</div><div class="kpi">{{ state.guilds }}</div></div>
      <div class="card"><div style="color:var(--muted)">Sanctions</div><div class="kpi">{{ sanctions|length }}</div></div>
      <div class="card"><div style="color:var(--muted)">Top niveaux</div><div class="kpi">{{ leaderboard|length }}</div></div>
      <div class="card"><div style="color:var(--muted)">Logs</div><div class="kpi">{{ logs|length }}</div></div>
    </div>

    {% if has_access %}
      <div class="cols">
        <form class="card" method="post" action="{{ url_for('action_level') }}">
          <h2 style="margin:0 0 10px;">Ajuster un niveau (SQLite)</h2>
          <div class="row">
            <input name="user_id" placeholder="ID membre Discord" required>
            <input name="level" type="number" min="0" max="500" placeholder="Niveau" required style="width:110px;">
            <button class="btn" type="submit">Appliquer</button>
          </div>
        </form>

        <form class="card" method="post" action="{{ url_for('action_roles') }}">
          <h2 style="margin:0 0 10px;">Rôles autorisés (IDs séparés par virgule)</h2>
          <div class="row">
            <input name="role_ids" value="{{ allowed_roles|join(',') }}" placeholder="111,222,333" style="flex:1;">
            <button class="btn warn" type="submit">Sauvegarder</button>
          </div>
        </form>
      </div>
    {% endif %}

    <div class="cols">
      <div class="card">
        <h2 style="margin:0 0 10px;">Sanctions récentes</h2>
        <table>
          <thead><tr><th>ID</th><th>Type</th><th>Membre</th><th>Raison</th></tr></thead>
          <tbody>
          {% for s in sanctions %}
            <tr>
              <td>#{{ s["id"] }}</td>
              <td><code>{{ s["kind"] }}</code></td>
              <td>{{ s["user_id"] }}</td>
              <td>{{ s["reason"] }}</td>
            </tr>
          {% else %}
            <tr><td colspan="4" style="color:var(--muted)">Aucune sanction</td></tr>
          {% endfor %}
          </tbody>
        </table>
      </div>

      <div class="card">
        <h2 style="margin:0 0 10px;">Classement Niveaux</h2>
        <table>
          <thead><tr><th>Membre</th><th>Niveau</th><th>XP</th></tr></thead>
          <tbody>
          {% for r in leaderboard %}
            <tr>
              <td>{{ r["user_id"] }}</td>
              <td><strong>{{ r["level"] }}</strong></td>
              <td>{{ r["xp"] }}</td>
            </tr>
          {% else %}
            <tr><td colspan="3" style="color:var(--muted)">Aucune donnée</td></tr>
          {% endfor %}
          </tbody>
        </table>
      </div>
    </div>

    <div class="card">
      <h2 style="margin:0 0 10px;">Logs système</h2>
      <table>
        <thead><tr><th>Type</th><th>Détail</th></tr></thead>
        <tbody>
        {% for l in logs %}
          <tr><td><code>{{ l["kind"] }}</code></td><td>{{ l["detail"] }}</td></tr>
        {% else %}
          <tr><td colspan="2" style="color:var(--muted)">Aucun log</td></tr>
        {% endfor %}
        </tbody>
      </table>
    </div>
  </div>
</body>
</html>
"""


def _discord_api_json(url: str, *, token: str, token_type: str = "Bot", method: str = "GET", data: bytes | None = None):
    req = urllib.request.Request(
        url,
        data=data,
        method=method,
        headers={
            "Authorization": f"{token_type} {token}",
            "User-Agent": "MythicBot-Dashboard/1.0",
            "Content-Type": "application/x-www-form-urlencoded" if data else "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _fetch_guild_roles(guild_id: int) -> dict[int, str]:
    if not guild_id or not DISCORD_TOKEN:
        return {}
    try:
        roles = _discord_api_json(f"https://discord.com/api/v10/guilds/{guild_id}/roles", token=DISCORD_TOKEN)
        return {int(r["id"]): str(r["name"]) for r in roles}
    except Exception:
        return {}


def _fetch_member_roles(guild_id: int, user_id: str) -> list[int]:
    if not guild_id or not DISCORD_TOKEN or not user_id:
        return []
    try:
        member = _discord_api_json(
            f"https://discord.com/api/v10/guilds/{guild_id}/members/{user_id}",
            token=DISCORD_TOKEN,
        )
        return [int(rid) for rid in member.get("roles", [])]
    except Exception:
        return []


def _user_has_dashboard_access(user_roles: list[int]) -> bool:
    if not session.get("discord_user"):
        return False
    allowed = set(db.get_allowed_roles(GUILD_ID)) if GUILD_ID else set()
    env_special = int(os.getenv("SPECIAL_ROLE_ID", "0") or "0")
    if env_special:
        allowed.add(env_special)
    if not allowed:
        return False
    return any(rid in allowed for rid in user_roles)


def require_access(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user_roles = session.get("discord_roles", [])
        if not _user_has_dashboard_access(user_roles):
            return redirect(url_for("dashboard", msg="Accès refusé : rôle requis absent."))
        return fn(*args, **kwargs)
    return wrapper


def set_bot_status(*, online: bool, bot_name: str | None = None, bot_id: int | None = None, guilds: int | None = None):
    BOT_STATE["online"] = online
    if bot_name is not None:
        BOT_STATE["bot_name"] = bot_name
    if bot_id is not None:
        BOT_STATE["bot_id"] = bot_id
    if guilds is not None:
        BOT_STATE["guilds"] = guilds


@app.route("/login")
def login():
    if not DISCORD_CLIENT_ID or not OAUTH_REDIRECT_URI:
        return "Configure DISCORD_CLIENT_ID et OAUTH_REDIRECT_URI sur Render.", 400
    params = urllib.parse.urlencode(
        {
            "client_id": DISCORD_CLIENT_ID,
            "redirect_uri": OAUTH_REDIRECT_URI,
            "response_type": "code",
            "scope": "identify",
        }
    )
    return redirect(f"https://discord.com/oauth2/authorize?{params}")


@app.route("/callback")
def callback():
    code = request.args.get("code", "")
    if not code or not DISCORD_CLIENT_ID or not DISCORD_CLIENT_SECRET or not OAUTH_REDIRECT_URI:
        return redirect(url_for("dashboard", msg="Connexion Discord annulée ou incomplète."))

    payload = urllib.parse.urlencode(
        {
            "client_id": DISCORD_CLIENT_ID,
            "client_secret": DISCORD_CLIENT_SECRET,
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": OAUTH_REDIRECT_URI,
        }
    ).encode("utf-8")

    try:
        req = urllib.request.Request(
            "https://discord.com/api/v10/oauth2/token",
            data=payload,
            method="POST",
            headers={
                "Content-Type": "application/x-www-form-urlencoded",
                "User-Agent": "MythicBot-Dashboard/1.0",
            },
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            token_data = json.loads(resp.read().decode("utf-8"))

        access_token = token_data.get("access_token", "")
        user = _discord_api_json("https://discord.com/api/v10/users/@me", token=access_token, token_type="Bearer")
        roles = _fetch_member_roles(GUILD_ID, str(user.get("id", "")))
        session["discord_user"] = {"id": user.get("id"), "username": user.get("username")}
        session["discord_roles"] = roles
        return redirect(url_for("dashboard", msg=f"Connecté en tant que {user.get('username')}."))
    except Exception as exc:
        return redirect(url_for("dashboard", msg=f"Erreur OAuth Discord : {exc}"))


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("dashboard", msg="Déconnecté."))


@app.post("/action/level")
@require_access
def action_level():
    try:
        uid = int(request.form.get("user_id", "0"))
        lvl = int(request.form.get("level", "0"))
        db.set_level(GUILD_ID, uid, lvl)
        db.add_log("WEB_LVL", f"Niveau {lvl} -> {uid} via dashboard par {session['discord_user']['username']}")
        return redirect(url_for("dashboard", msg=f"Niveau {lvl} appliqué à {uid}."))
    except Exception as exc:
        return redirect(url_for("dashboard", msg=f"Erreur : {exc}"))


@app.post("/action/roles")
@require_access
def action_roles():
    raw = request.form.get("role_ids", "")
    ids = [int(x.strip()) for x in raw.split(",") if x.strip().isdigit()]
    db.set_allowed_roles(GUILD_ID, ids)
    if ids:
        db.set_special_role(GUILD_ID, ids[0])
    db.add_log("WEB_ROLES", f"Rôles autorisés -> {ids} via dashboard par {session['discord_user']['username']}")
    return redirect(url_for("dashboard", msg="Liste des rôles autorisés mise à jour."))


@app.route("/", methods=["GET", "HEAD"])
@app.route("/dashboard", methods=["GET", "HEAD"])
def dashboard():
    elapsed = int(time.time() - BOT_STATE["started_at"])
    h, rem = divmod(elapsed, 3600)
    m, s = divmod(rem, 60)
    uptime = f"{h}h {m}m {s}s"

    user = session.get("discord_user")
    user_roles = session.get("discord_roles", [])
    if user and GUILD_ID:
        user_roles = _fetch_member_roles(GUILD_ID, str(user["id"]))
        session["discord_roles"] = user_roles

    role_names = _fetch_guild_roles(GUILD_ID)
    allowed_roles = db.get_allowed_roles(GUILD_ID) if GUILD_ID else []
    sanctions = db.get_sanctions(limit=25)
    logs = db.get_recent_logs(limit=25)
    leaderboard = db.get_leaderboard(GUILD_ID, limit=15) if GUILD_ID else []

    return render_template_string(
        HTML_TEMPLATE,
        state=BOT_STATE,
        uptime=uptime,
        user=user,
        user_roles=user_roles,
        role_names=role_names,
        allowed_roles=allowed_roles,
        has_access=_user_has_dashboard_access(user_roles),
        guild_id=GUILD_ID,
        sanctions=sanctions,
        logs=logs,
        leaderboard=leaderboard,
        flash_msg=request.args.get("msg", ""),
    )


def _run():
    port = int(os.getenv("PORT", "10000"))
    app.run(host="0.0.0.0", port=port, debug=False, use_reloader=False)


def start_keep_alive():
    t = threading.Thread(target=_run, daemon=True)
    t.start()

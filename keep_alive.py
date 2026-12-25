import json
import os
import secrets
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from functools import wraps

from flask import Flask, redirect, render_template_string, request, session, url_for

import database as db

app = Flask("keep_alive")
app.secret_key = os.getenv("FLASK_SECRET_KEY", "mythicbot-dev-secret-change-me")
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
)

BOT_STATE = {
    "online": False,
    "bot_name": "MythicBot",
    "bot_id": None,
    "guilds": 0,
    "started_at": time.time(),
}

DASHBOARD_HTML = """
<!doctype html>
<html lang="fr">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>MythicBot — Studio Panel</title>
  <style>
    :root {
      --bg: #0b0f17;
      --panel: #121826;
      --panel-2: #182133;
      --line: #26324a;
      --text: #eef2f7;
      --muted: #94a3b8;
      --accent: #6366f1;
      --accent-2: #22d3ee;
      --ok: #10b981;
      --warn: #f59e0b;
      --bad: #ef4444;
    }
    * { box-sizing: border-box; font-family: Inter, system-ui, -apple-system, sans-serif; }
    body {
      margin: 0;
      color: var(--text);
      background:
        radial-gradient(900px 420px at 10% -10%, rgba(99,102,241,.22), transparent 60%),
        radial-gradient(700px 380px at 90% 0%, rgba(34,211,238,.14), transparent 55%),
        var(--bg);
      min-height: 100vh;
      padding: 24px;
    }
    .app { max-width: 1240px; margin: 0 auto; }
    .topbar {
      display: flex; justify-content: space-between; align-items: center; gap: 16px; flex-wrap: wrap;
      background: rgba(18,24,38,.88); backdrop-filter: blur(10px);
      border: 1px solid var(--line); border-radius: 16px; padding: 16px 20px; margin-bottom: 18px;
    }
    .brand { display: flex; align-items: center; gap: 14px; }
    .brand-mark {
      width: 44px; height: 44px; border-radius: 12px; display: grid; place-items: center;
      background: linear-gradient(135deg, var(--accent), var(--accent-2)); font-weight: 900; color: #061018;
    }
    .status-pill {
      display: inline-flex; align-items: center; gap: 8px; padding: 7px 13px;
      border-radius: 999px; font-size: 13px; font-weight: 700;
    }
    .status-on { background: rgba(16,185,129,.15); color: #6ee7b7; border: 1px solid rgba(16,185,129,.45); }
    .status-off { background: rgba(239,68,68,.15); color: #fca5a5; border: 1px solid rgba(239,68,68,.45); }
    .user-chip {
      display: inline-flex; align-items: center; gap: 10px; background: var(--panel-2);
      border: 1px solid var(--line); border-radius: 999px; padding: 5px 12px 5px 6px; font-size: 13px;
    }
    .user-chip img { width: 28px; height: 28px; border-radius: 50%; object-fit: cover; }
    .btn {
      display: inline-flex; align-items: center; justify-content: center; gap: 6px;
      border: 0; border-radius: 10px; padding: 9px 14px; font-weight: 600; font-size: 13px;
      cursor: pointer; text-decoration: none; color: #fff; background: var(--accent);
    }
    .btn.ghost { background: var(--panel-2); border: 1px solid var(--line); color: var(--text); }
    .btn.warn { background: #b45309; }
    .btn.danger { background: #b91c1c; }
    .flash {
      background: rgba(99,102,241,.16); border: 1px solid rgba(99,102,241,.5);
      border-radius: 12px; padding: 12px 16px; margin-bottom: 16px; font-size: 14px;
    }
    .tabs { display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 18px; }
    .tab-btn {
      background: var(--panel); border: 1px solid var(--line); color: var(--muted);
      padding: 10px 15px; border-radius: 11px; font-weight: 600; font-size: 13px; cursor: pointer;
    }
    .tab-btn.active { background: var(--panel-2); color: var(--text); border-color: var(--accent); }
    .tab-pane { display: none; }
    .tab-pane.active { display: block; }
    .kpis { display: grid; grid-template-columns: repeat(auto-fit, minmax(210px, 1fr)); gap: 14px; margin-bottom: 18px; }
    .card { background: var(--panel); border: 1px solid var(--line); border-radius: 16px; padding: 18px; }
    .kpi-label { color: var(--muted); font-size: 12px; text-transform: uppercase; letter-spacing: .06em; }
    .kpi-val { font-size: 28px; font-weight: 800; margin-top: 6px; }
    .grid-2 { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
    @media (max-width: 900px) { .grid-2 { grid-template-columns: 1fr; } }
    .role-badge {
      display: inline-flex; align-items: center; gap: 6px; padding: 4px 10px; border-radius: 999px;
      font-size: 12px; background: var(--panel-2); border: 1px solid var(--line); margin: 3px;
    }
    .dot { width: 9px; height: 9px; border-radius: 50%; }
    table { width: 100%; border-collapse: collapse; font-size: 13px; }
    th, td { padding: 10px 8px; border-bottom: 1px solid var(--line); text-align: left; }
    th { color: var(--muted); font-weight: 600; }
    input, select {
      background: var(--bg); color: var(--text); border: 1px solid var(--line);
      border-radius: 10px; padding: 9px 11px; font-size: 13px;
    }
    .search-row { display: flex; justify-content: space-between; align-items: center; gap: 12px; flex-wrap: wrap; margin-bottom: 12px; }
    .role-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(220px, 1fr)); gap: 8px; margin: 12px 0; }
    .role-check {
      display: flex; align-items: center; gap: 8px; background: var(--bg);
      border: 1px solid var(--line); border-radius: 10px; padding: 9px 11px; font-size: 13px; cursor: pointer;
    }
    code { color: #7dd3fc; }
  </style>
</head>
<body>
  <div class="app">
    <header class="topbar">
      <div class="brand">
        <div class="brand-mark">MB</div>
        <div>
          <div style="font-size:18px;font-weight:800;">{{ state.bot_name }}</div>
          <div style="color:var(--muted);font-size:12px;">ID {{ state.bot_id or "—" }} · Uptime {{ uptime }} · Serveur {{ guild_id or "—" }}</div>
        </div>
      </div>

      <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;">
        <span class="status-pill {{ 'status-on' if state.online else 'status-off' }}">
          ● {{ "EN LIGNE" if state.online else "HORS LIGNE" }}
        </span>

        {% if user %}
          <div class="user-chip">
            {% if user.avatar_url %}<img src="{{ user.avatar_url }}" alt="avatar">{% endif %}
            <span><strong>{{ user.username }}</strong></span>
            <span style="color:{{ '#6ee7b7' if has_access else '#fca5a5' }};font-weight:700;">
              {{ "STAFF" if has_access else "MEMBRE" }}
            </span>
          </div>
          <a class="btn ghost" href="{{ url_for('logout') }}">Déconnexion</a>
        {% else %}
          <a class="btn" href="{{ url_for('login') }}">Se connecter avec Discord</a>
        {% endif %}
      </div>
    </header>

    {% if flash_msg %}
      <div class="flash">{{ flash_msg }}</div>
    {% endif %}

    <nav class="tabs">
      <button class="tab-btn active" data-tab="overview">Vue d'ensemble</button>
      <button class="tab-btn" data-tab="sanctions">Sanctions ({{ sanctions|length }})</button>
      <button class="tab-btn" data-tab="levels">Niveaux & Récompenses</button>
      <button class="tab-btn" data-tab="roles">Rôles & Accès</button>
      <button class="tab-btn" data-tab="logs">Logs ({{ logs|length }})</button>
    </nav>

    <!-- OVERVIEW -->
    <section id="tab-overview" class="tab-pane active">
      <div class="kpis">
        <div class="card"><div class="kpi-label">Serveurs</div><div class="kpi-val">{{ state.guilds }}</div></div>
        <div class="card"><div class="kpi-label">Sanctions</div><div class="kpi-val">{{ sanctions|length }}</div></div>
        <div class="card"><div class="kpi-label">Joueurs classés</div><div class="kpi-val">{{ leaderboard|length }}</div></div>
        <div class="card"><div class="kpi-label">Rôles autorisés</div><div class="kpi-val">{{ allowed_roles|length }}</div></div>
      </div>

      <div class="card" style="margin-bottom:16px;">
        <div style="font-weight:700;margin-bottom:8px;">Tes rôles détectés sur le serveur</div>
        {% if user and guild_roles %}
          {% for r in guild_roles if r.id in user_roles %}
            <span class="role-badge">
              <span class="dot" style="background:{{ r.color_hex }};"></span>
              {{ r.name }} <code>{{ r.id }}</code>
            </span>
          {% else %}
            <span style="color:var(--muted);font-size:13px;">Aucun rôle détecté (vérifie `GUILD_ID` et que le membre est sur le serveur).</span>
          {% endfor %}
        {% else %}
          <span style="color:var(--muted);font-size:13px;">Connecte-toi avec Discord pour afficher tes rôles.</span>
        {% endif %}
      </div>

      <div class="grid-2">
        <div class="card">
          <h3 style="margin:0 0 12px;">Dernières sanctions</h3>
          <table>
            <thead><tr><th>#</th><th>Type</th><th>Membre</th><th>Raison</th></tr></thead>
            <tbody>
              {% for s in sanctions[:8] %}
                <tr><td>{{ s["id"] }}</td><td><code>{{ s["kind"] }}</code></td><td>{{ s["user_id"] }}</td><td>{{ s["reason"] }}</td></tr>
              {% else %}
                <tr><td colspan="4" style="color:var(--muted);">Aucune sanction</td></tr>
              {% endfor %}
            </tbody>
          </table>
        </div>
        <div class="card">
          <h3 style="margin:0 0 12px;">Top niveaux</h3>
          <table>
            <thead><tr><th>Membre</th><th>Niveau</th><th>XP</th></tr></thead>
            <tbody>
              {% for r in leaderboard[:8] %}
                <tr><td>{{ r["user_id"] }}</td><td><strong>{{ r["level"] }}</strong></td><td>{{ r["xp"] }}</td></tr>
              {% else %}
                <tr><td colspan="3" style="color:var(--muted);">Aucune donnée</td></tr>
              {% endfor %}
            </tbody>
          </table>
        </div>
      </div>
    </section>

    <!-- SANCTIONS -->
    <section id="tab-sanctions" class="tab-pane">
      <div class="card">
        <div class="search-row">
          <h3 style="margin:0;">Historique des sanctions</h3>
          <input id="searchSanctions" placeholder="Filtrer par ID, type ou raison...">
        </div>
        <table id="tableSanctions">
          <thead><tr><th>ID</th><th>Type</th><th>Membre</th><th>Durée</th><th>Raison</th><th>Date</th></tr></thead>
          <tbody>
            {% for s in sanctions %}
              <tr>
                <td>#{{ s["id"] }}</td>
                <td><code>{{ s["kind"] }}</code></td>
                <td>{{ s["user_id"] }}</td>
                <td>{{ s["duration"] or "—" }}</td>
                <td>{{ s["reason"] }}</td>
                <td style="color:var(--muted);">{{ s["created_at"] }}</td>
              </tr>
            {% else %}
              <tr><td colspan="6" style="color:var(--muted);">Aucune sanction</td></tr>
            {% endfor %}
          </tbody>
        </table>
      </div>
    </section>

    <!-- LEVELS & REWARDS -->
    <section id="tab-levels" class="tab-pane">
      <div class="grid-2" style="margin-bottom:16px;">
        <form class="card" method="post" action="{{ url_for('action_level') }}">
          <h3 style="margin:0 0 10px;">Définir le niveau d'un membre</h3>
          <div style="display:flex;gap:8px;flex-wrap:wrap;">
            <input name="user_id" placeholder="ID membre Discord" required {% if not has_access %}disabled{% endif %}>
            <input name="level" type="number" min="0" max="500" placeholder="Niveau" required style="width:110px;" {% if not has_access %}disabled{% endif %}>
            <button class="btn" type="submit" {% if not has_access %}disabled{% endif %}>Appliquer</button>
          </div>
        </form>

        <form class="card" method="post" action="{{ url_for('action_reward_add') }}">
          <h3 style="margin:0 0 10px;">Ajouter une récompense de niveau</h3>
          <div style="display:flex;gap:8px;flex-wrap:wrap;">
            <input name="level" type="number" min="1" max="500" placeholder="Niveau" required style="width:105px;" {% if not has_access %}disabled{% endif %}>
            <select name="role_id" {% if not has_access %}disabled{% endif %}>
              {% for r in guild_roles %}
                <option value="{{ r.id }}">{{ r.name }}</option>
              {% endfor %}
            </select>
            <button class="btn" type="submit" {% if not has_access %}disabled{% endif %}>Ajouter</button>
          </div>
        </form>
      </div>

      <div class="grid-2">
        <div class="card">
          <h3 style="margin:0 0 10px;">Récompenses configurées</h3>
          <table>
            <thead><tr><th>Niveau</th><th>Rôle</th><th>Action</th></tr></thead>
            <tbody>
              {% for rw in rewards %}
                <tr>
                  <td>Niv. <strong>{{ rw["level"] }}</strong></td>
                  <td>{{ role_map.get(rw["role_id"], rw["role_id"]) }}</td>
                  <td>
                    {% if has_access %}
                      <form method="post" action="{{ url_for('action_reward_del') }}" style="display:inline;">
                        <input type="hidden" name="level" value="{{ rw['level'] }}">
                        <button class="btn danger" type="submit">Retirer</button>
                      </form>
                    {% else %}
                      <span style="color:var(--muted);">Lecture seule</span>
                    {% endif %}
                  </td>
                </tr>
              {% else %}
                <tr><td colspan="3" style="color:var(--muted);">Aucune récompense</td></tr>
              {% endfor %}
            </tbody>
          </table>
        </div>

        <div class="card">
          <h3 style="margin:0 0 10px;">Classement complet</h3>
          <table>
            <thead><tr><th>#</th><th>Membre</th><th>Niveau</th><th>XP</th></tr></thead>
            <tbody>
              {% for r in leaderboard %}
                <tr><td>{{ loop.index }}</td><td>{{ r["user_id"] }}</td><td><strong>{{ r["level"] }}</strong></td><td>{{ r["xp"] }}</td></tr>
              {% else %}
                <tr><td colspan="4" style="color:var(--muted);">Aucune donnée</td></tr>
              {% endfor %}
            </tbody>
          </table>
        </div>
      </div>
    </section>

    <!-- ROLES & ACCESS -->
    <section id="tab-roles" class="tab-pane">
      <form class="card" method="post" action="{{ url_for('action_roles_multi') }}">
        <div class="search-row">
          <div>
            <h3 style="margin:0;">Rôles autorisés (accès panel & commandes)</h3>
            <div style="color:var(--muted);font-size:12px;">Coche les rôles du serveur qui ont l'accès staff/spécial.</div>
          </div>
          <button class="btn warn" type="submit" {% if not has_access %}disabled{% endif %}>Enregistrer la sélection</button>
        </div>

        {% if guild_roles %}
          <div class="role-grid">
            {% for r in guild_roles %}
              <label class="role-check">
                <input type="checkbox" name="role_ids" value="{{ r.id }}"
                  {% if r.id in allowed_roles %}checked{% endif %}
                  {% if not has_access %}disabled{% endif %}>
                <span class="dot" style="background:{{ r.color_hex }};"></span>
                <span>{{ r.name }}</span>
              </label>
            {% endfor %}
          </div>
        {% else %}
          <div style="color:var(--muted);font-size:13px;">Impossible de charger la liste des rôles (vérifie `DISCORD_TOKEN` et `GUILD_ID`).</div>
        {% endif %}
      </form>
    </section>

    <!-- LOGS -->
    <section id="tab-logs" class="tab-pane">
      <div class="card">
        <div class="search-row">
          <h3 style="margin:0;">Logs système</h3>
          <input id="searchLogs" placeholder="Filtrer les logs...">
        </div>
        <table id="tableLogs">
          <thead><tr><th>Type</th><th>Détail</th><th>Date</th></tr></thead>
          <tbody>
            {% for l in logs %}
              <tr><td><code>{{ l["kind"] }}</code></td><td>{{ l["detail"] }}</td><td style="color:var(--muted);">{{ l["created_at"] }}</td></tr>
            {% else %}
              <tr><td colspan="3" style="color:var(--muted);">Aucun log</td></tr>
            {% endfor %}
          </tbody>
        </table>
      </div>
    </section>
  </div>

  <script>
    const tabBtns = document.querySelectorAll('.tab-btn');
    const panes = document.querySelectorAll('.tab-pane');
    tabBtns.forEach(btn => btn.addEventListener('click', () => {
      tabBtns.forEach(b => b.classList.remove('active'));
      panes.forEach(p => p.classList.remove('active'));
      btn.classList.add('active');
      document.getElementById('tab-' + btn.dataset.tab).classList.add('active');
    }));

    function bindFilter(inputId, tableId) {
      const input = document.getElementById(inputId);
      const table = document.getElementById(tableId);
      if (!input || !table) return;
      input.addEventListener('input', () => {
        const q = input.value.toLowerCase().trim();
        table.querySelectorAll('tbody tr').forEach(tr => {
          tr.style.display = tr.textContent.toLowerCase().includes(q) ? '' : 'none';
        });
      });
    }
    bindFilter('searchSanctions', 'tableSanctions');
    bindFilter('searchLogs', 'tableLogs');
  </script>
</body>
</html>
"""


def _env(name: str, default: str = "") -> str:
    return (os.getenv(name, default) or "").strip()


def _guild_id() -> int:
    raw = _env("GUILD_ID", "0")
    return int(raw) if raw.isdigit() else 0


def _discord_api_json(url: str, *, token: str, token_type: str = "Bot"):
    req = urllib.request.Request(
        url,
        method="GET",
        headers={
            "Authorization": f"{token_type} {token}",
            "User-Agent": "MythicBot-Studio/2.0",
        },
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _post_oauth_token(code: str, redirect_uri: str) -> dict:
    payload = urllib.parse.urlencode(
        {
            "client_id": _env("DISCORD_CLIENT_ID"),
            "client_secret": _env("DISCORD_CLIENT_SECRET"),
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": redirect_uri,
        }
    ).encode("utf-8")
    req = urllib.request.Request(
        "https://discord.com/api/v10/oauth2/token",
        data=payload,
        method="POST",
        headers={
            "Content-Type": "application/x-www-form-urlencoded",
            "Accept": "application/json",
            "User-Agent": "MythicBot-Studio/2.0",
        },
    )
    with urllib.request.urlopen(req, timeout=12) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _fetch_guild_roles(guild_id: int) -> list[dict]:
    token = _env("DISCORD_TOKEN")
    if not guild_id or not token:
        return []
    try:
        roles = _discord_api_json(f"https://discord.com/api/v10/guilds/{guild_id}/roles", token=token)
        out = []
        for r in roles:
            if r.get("name") == "@everyone":
                continue
            color_int = int(r.get("color") or 0)
            color_hex = f"#{color_int:06x}" if color_int else "#64748b"
            out.append({
                "id": int(r["id"]),
                "name": str(r["name"]),
                "position": int(r.get("position") or 0),
                "color_hex": color_hex,
            })
        out.sort(key=lambda x: x["position"], reverse=True)
        return out
    except Exception:
        return []


def _fetch_member_roles(guild_id: int, user_id: str) -> list[int]:
    token = _env("DISCORD_TOKEN")
    if not guild_id or not token or not user_id:
        return []
    try:
        member = _discord_api_json(
            f"https://discord.com/api/v10/guilds/{guild_id}/members/{user_id}",
            token=token,
        )
        return [int(rid) for rid in member.get("roles", [])]
    except Exception:
        return []


def _user_has_access(user_roles: list[int]) -> bool:
    if not session.get("discord_user"):
        return False
    gid = _guild_id()
    allowed = set(db.get_allowed_roles(gid)) if gid else set()
    env_special = int(_env("SPECIAL_ROLE_ID", "0") or "0")
    if env_special:
        allowed.add(env_special)
    if not allowed:
        return False
    return any(rid in allowed for rid in user_roles)


def require_access(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not _user_has_access(session.get("discord_roles", [])):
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
    client_id = _env("DISCORD_CLIENT_ID")
    redirect_uri = _env("OAUTH_REDIRECT_URI")
    if not client_id or not redirect_uri:
        return "Configure DISCORD_CLIENT_ID et OAUTH_REDIRECT_URI.", 400
    state = secrets.token_urlsafe(24)
    session["oauth_state"] = state
    params = urllib.parse.urlencode(
        {
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": "identify",
            "state": state,
        }
    )
    return redirect(f"https://discord.com/oauth2/authorize?{params}")


@app.route("/callback")
def callback():
    if request.args.get("error"):
        err = request.args.get("error_description") or request.args.get("error")
        return redirect(url_for("dashboard", msg=f"OAuth refusé : {err}"))

    expected_state = session.pop("oauth_state", "")
    if not expected_state or request.args.get("state") != expected_state:
        return redirect(url_for("dashboard", msg="State OAuth invalide (réessaie la connexion)."))

    code = (request.args.get("code") or "").strip()
    redirect_uri = _env("OAUTH_REDIRECT_URI")
    if not code or not redirect_uri:
        return redirect(url_for("dashboard", msg="Code OAuth manquant."))

    try:
        token_data = _post_oauth_token(code, redirect_uri)
        access_token = (token_data.get("access_token") or "").strip()
        user = _discord_api_json("https://discord.com/api/v10/users/@me", token=access_token, token_type="Bearer")
        uid = str(user.get("id") or "")
        avatar = user.get("avatar")
        avatar_url = (
            f"https://cdn.discordapp.com/avatars/{uid}/{avatar}.png?size=128"
            if uid and avatar
            else ""
        )
        gid = _guild_id()
        roles = _fetch_member_roles(gid, uid) if gid else []
        session.clear()
        session["discord_user"] = {
            "id": uid,
            "username": user.get("username") or "Utilisateur",
            "avatar_url": avatar_url,
        }
        session["discord_roles"] = roles
        return redirect(url_for("dashboard", msg=f"Connecté en tant que {session['discord_user']['username']}."))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        return redirect(url_for("dashboard", msg=f"Erreur Discord ({exc.code}) : {body[:220]}"))
    except Exception as exc:
        return redirect(url_for("dashboard", msg=f"Erreur OAuth : {exc}"))


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("dashboard", msg="Déconnecté."))


@app.post("/action/level")
@require_access
def action_level():
    gid = _guild_id()
    uid_raw = (request.form.get("user_id") or "").strip()
    lvl_raw = (request.form.get("level") or "").strip()
    if not gid or not uid_raw.isdigit() or not lvl_raw.isdigit():
        return redirect(url_for("dashboard", msg="Paramètres invalides."))
    lvl = max(0, min(500, int(lvl_raw)))
    db.set_level(gid, int(uid_raw), lvl)
    db.add_log("WEB_LVL", f"Niveau {lvl} -> {uid_raw} par {session['discord_user']['username']}")
    return redirect(url_for("dashboard", msg=f"Niveau {lvl} appliqué à {uid_raw}."))


@app.post("/action/reward/add")
@require_access
def action_reward_add():
    gid = _guild_id()
    lvl_raw = (request.form.get("level") or "").strip()
    role_raw = (request.form.get("role_id") or "").strip()
    if not gid or not lvl_raw.isdigit() or not role_raw.isdigit():
        return redirect(url_for("dashboard", msg="Récompense invalide."))
    db.set_level_reward(gid, int(lvl_raw), int(role_raw))
    db.add_log("WEB_REWARD", f"Niv {lvl_raw} -> rôle {role_raw} par {session['discord_user']['username']}")
    return redirect(url_for("dashboard", msg="Récompense enregistrée."))


@app.post("/action/reward/del")
@require_access
def action_reward_del():
    gid = _guild_id()
    lvl_raw = (request.form.get("level") or "").strip()
    if gid and lvl_raw.isdigit() and hasattr(db, "delete_level_reward"):
        db.delete_level_reward(gid, int(lvl_raw))
        db.add_log("WEB_REWARD_DEL", f"Niv {lvl_raw} supprimé par {session['discord_user']['username']}")
    return redirect(url_for("dashboard", msg="Récompense retirée."))


@app.post("/action/roles")
@require_access
def action_roles_multi():
    gid = _guild_id()
    if not gid:
        return redirect(url_for("dashboard", msg="GUILD_ID manquant."))
    ids = [int(v) for v in request.form.getlist("role_ids") if v.isdigit()]
    db.set_allowed_roles(gid, ids)
    db.set_special_role(gid, ids[0] if ids else 0)
    db.add_log("WEB_ROLES", f"Rôles autorisés -> {ids} par {session['discord_user']['username']}")
    return redirect(url_for("dashboard", msg=f"{len(ids)} rôle(s) autorisé(s) enregistré(s)."))


@app.route("/", methods=["GET", "HEAD"])
@app.route("/dashboard", methods=["GET", "HEAD"])
def dashboard():
    elapsed = int(time.time() - BOT_STATE["started_at"])
    h, rem = divmod(elapsed, 3600)
    m, s = divmod(rem, 60)
    uptime = f"{h}h {m}m {s}s"

    gid = _guild_id()
    user = session.get("discord_user")
    user_roles = session.get("discord_roles", [])
    if user and gid:
        user_roles = _fetch_member_roles(gid, str(user["id"]))
        session["discord_roles"] = user_roles

    guild_roles = _fetch_guild_roles(gid)
    role_map = {r["id"]: r["name"] for r in guild_roles}
    allowed_roles = db.get_allowed_roles(gid) if gid else []
    rewards = db.get_all_rewards(gid) if gid else []
    sanctions = db.get_sanctions(limit=50)
    logs = db.get_recent_logs(limit=50)
    leaderboard = db.get_leaderboard(gid, limit=25) if gid else []

    return render_template_string(
        DASHBOARD_HTML,
        state=BOT_STATE,
        uptime=uptime,
        guild_id=gid,
        user=user,
        user_roles=user_roles,
        guild_roles=guild_roles,
        role_map=role_map,
        allowed_roles=allowed_roles,
        has_access=_user_has_access(user_roles),
        rewards=rewards,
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

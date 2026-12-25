import json
import os
import threading
import time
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

GUEST_HTML = """
<!doctype html>
<html lang="fr">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>MythicBot — Accueil & Connexion Staff</title>
  <style>
    :root {
      --bg: #090d14;
      --panel: #111827;
      --panel-2: #182235;
      --line: #233047;
      --text: #f1f5f9;
      --muted: #94a3b8;
      --accent: #6366f1;
      --accent-2: #22d3ee;
    }
    * { box-sizing: border-box; font-family: Inter, system-ui, -apple-system, sans-serif; }
    body {
      margin: 0; min-height: 100vh; color: var(--text); padding: 28px;
      background:
        radial-gradient(900px 420px at 15% -10%, rgba(99,102,241,.28), transparent 60%),
        radial-gradient(750px 380px at 85% 0%, rgba(34,211,238,.16), transparent 55%),
        var(--bg);
    }
    .wrap { max-width: 1120px; margin: 0 auto; }
    .hero {
      display: grid; grid-template-columns: 1.35fr .9fr; gap: 20px; align-items: stretch;
      background: var(--panel); border: 1px solid var(--line); border-radius: 22px; padding: 26px;
      margin-bottom: 20px;
    }
    @media (max-width: 860px) { .hero { grid-template-columns: 1fr; } }
    .brand { display: flex; align-items: center; gap: 14px; margin-bottom: 14px; }
    .mark {
      width: 48px; height: 48px; border-radius: 14px; display: grid; place-items: center;
      background: linear-gradient(135deg, var(--accent), var(--accent-2)); color: #051018; font-weight: 900;
    }
    .pill {
      display: inline-flex; align-items: center; gap: 6px; padding: 6px 12px; border-radius: 999px;
      font-size: 12px; font-weight: 700; background: rgba(16,185,129,.14); color: #6ee7b7;
      border: 1px solid rgba(16,185,129,.4);
    }
    .pill.off { background: rgba(239,68,68,.14); color: #fca5a5; border-color: rgba(239,68,68,.4); }
    h1 { margin: 0 0 8px; font-size: 28px; }
    p { margin: 0 0 18px; color: var(--muted); font-size: 14px; line-height: 1.55; }
    .kpis { display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; }
    .kpi { background: var(--bg); border: 1px solid var(--line); border-radius: 14px; padding: 14px; }
    .kpi strong { display: block; font-size: 22px; }
    .kpi span { color: var(--muted); font-size: 12px; }
    .login-card {
      background: var(--panel-2); border: 1px solid var(--line); border-radius: 18px; padding: 20px;
      display: flex; flex-direction: column; justify-content: center;
    }
    .login-card h2 { margin: 0 0 6px; font-size: 18px; }
    .login-card input {
      width: 100%; padding: 12px 14px; border-radius: 12px; margin-bottom: 10px;
      border: 1px solid var(--line); background: var(--bg); color: var(--text); font-size: 14px;
    }
    .login-card button {
      width: 100%; padding: 12px 14px; border: 0; border-radius: 12px;
      background: linear-gradient(135deg, var(--accent), #4f46e5); color: #fff;
      font-weight: 700; font-size: 14px; cursor: pointer;
    }
    .flash {
      margin-bottom: 12px; padding: 10px 12px; border-radius: 11px; font-size: 13px;
      background: rgba(239,68,68,.16); border: 1px solid rgba(239,68,68,.45); color: #fecaca;
    }
    .grid-3 { display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px; }
    @media (max-width: 900px) { .grid-3 { grid-template-columns: 1fr; } }
    .card { background: var(--panel); border: 1px solid var(--line); border-radius: 18px; padding: 20px; }
    .card h3 { margin: 0 0 12px; font-size: 16px; }
    ul { margin: 0; padding-left: 18px; color: var(--muted); font-size: 13px; line-height: 1.75; }
    table { width: 100%; border-collapse: collapse; font-size: 13px; }
    th, td { padding: 8px 6px; border-bottom: 1px solid var(--line); text-align: left; }
    th { color: var(--muted); font-weight: 600; }
    code { color: #7dd3fc; }
  </style>
</head>
<body>
  <div class="wrap">
    <section class="hero">
      <div>
        <div class="brand">
          <div class="mark">MB</div>
          <span class="pill {{ '' if state.online else 'off' }}">
            ● {{ "BOT EN LIGNE" if state.online else "BOT HORS LIGNE" }}
          </span>
        </div>
        <h1>{{ state.bot_name }}</h1>
        <p>
          Panneau de supervision du serveur. L'aperçu public reste visible, mais la modération,
          les niveaux, les rôles et la gestion des comptes sont réservés au staff connecté.
        </p>
        <div class="kpis">
          <div class="kpi"><strong>{{ state.guilds }}</strong><span>Serveurs</span></div>
          <div class="kpi"><strong>{{ sanctions_count }}</strong><span>Sanctions</span></div>
          <div class="kpi"><strong>{{ players_count }}</strong><span>Joueurs classés</span></div>
        </div>
      </div>

      <form class="login-card" method="post" action="{{ url_for('login_password') }}">
        <h2>Connexion Staff</h2>
        <p style="margin-bottom:12px;font-size:13px;">Entre ton mot de passe personnel lié à ton compte Discord.</p>
        {% if flash_msg %}
          <div class="flash">{{ flash_msg }}</div>
        {% endif %}
        <input type="password" name="password" placeholder="Mot de passe staff" required autocomplete="current-password">
        <button type="submit">Se connecter en tant que staff</button>
      </form>
    </section>

    <section class="grid-3">
      <div class="card">
        <h3>Modules actifs</h3>
        <ul>
          <li>Modération & casier (/mute, /warn, /ban)</li>
          <li>Niveaux, XP & récompenses de rôles</li>
          <li>Gestion des salons & permissions</li>
          <li>Mini-jeu roue à raretés (/jeu roue)</li>
        </ul>
      </div>

      <div class="card">
        <h3>Top niveaux</h3>
        <table>
          <thead><tr><th>#</th><th>Membre</th><th>Niveau</th></tr></thead>
          <tbody>
            {% for r in leaderboard[:5] %}
              <tr><td>{{ loop.index }}</td><td><code>{{ r["user_id"] }}</code></td><td><strong>{{ r["level"] }}</strong></td></tr>
            {% else %}
              <tr><td colspan="3" style="color:var(--muted);">Aucune donnée</td></tr>
            {% endfor %}
          </tbody>
        </table>
      </div>

      <div class="card">
        <h3>Activité sanctions</h3>
        <table>
          <thead><tr><th>#</th><th>Type</th><th>Date</th></tr></thead>
          <tbody>
            {% for s in sanctions[:5] %}
              <tr><td>#{{ s["id"] }}</td><td><code>{{ s["kind"] }}</code></td><td style="color:var(--muted);">{{ s["created_at"] }}</td></tr>
            {% else %}
              <tr><td colspan="3" style="color:var(--muted);">Aucune sanction</td></tr>
            {% endfor %}
          </tbody>
        </table>
      </div>
    </section>
  </div>
</body>
</html>
"""

STAFF_HTML = """
<!doctype html>
<html lang="fr">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>MythicBot — Panel Staff</title>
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
      --warn: #b45309;
      --bad: #b91c1c;
    }
    * { box-sizing: border-box; font-family: Inter, system-ui, -apple-system, sans-serif; }
    body {
      margin: 0; color: var(--text); min-height: 100vh; padding: 24px;
      background:
        radial-gradient(900px 420px at 10% -10%, rgba(99,102,241,.22), transparent 60%),
        radial-gradient(700px 380px at 90% 0%, rgba(34,211,238,.14), transparent 55%),
        var(--bg);
    }
    .app { max-width: 1240px; margin: 0 auto; }
    .topbar {
      display: flex; justify-content: space-between; align-items: center; gap: 16px; flex-wrap: wrap;
      background: rgba(18,24,38,.92); border: 1px solid var(--line); border-radius: 16px;
      padding: 16px 20px; margin-bottom: 18px;
    }
    .brand { display: flex; align-items: center; gap: 14px; }
    .brand-mark {
      width: 44px; height: 44px; border-radius: 12px; display: grid; place-items: center;
      background: linear-gradient(135deg, var(--accent), var(--accent-2)); font-weight: 900; color: #061018;
    }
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
    .btn.warn { background: var(--warn); }
    .btn.danger { background: var(--bad); }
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
          <div style="font-size:18px;font-weight:800;">{{ state.bot_name }} — Studio Staff</div>
          <div style="color:var(--muted);font-size:12px;">ID {{ state.bot_id or "—" }} · Uptime {{ uptime }} · Serveur {{ guild_id or "—" }}</div>
        </div>
      </div>

      <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;">
        <div class="user-chip">
          {% if user.avatar_url %}<img src="{{ user.avatar_url }}" alt="avatar">{% endif %}
          <span><strong>{{ user.username }}</strong> <code>{{ user.id }}</code></span>
          <span style="color:#6ee7b7;font-weight:700;">STAFF</span>
        </div>
        <a class="btn ghost" href="{{ url_for('logout') }}">Déconnexion</a>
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

    <section id="tab-overview" class="tab-pane active">
      <div class="kpis">
        <div class="card"><div class="kpi-label">Serveurs</div><div class="kpi-val">{{ state.guilds }}</div></div>
        <div class="card"><div class="kpi-label">Sanctions</div><div class="kpi-val">{{ sanctions|length }}</div></div>
        <div class="card"><div class="kpi-label">Joueurs classés</div><div class="kpi-val">{{ leaderboard|length }}</div></div>
        <div class="card"><div class="kpi-label">Comptes staff</div><div class="kpi-val">{{ accounts|length }}</div></div>
      </div>

      <div class="card" style="margin-bottom:16px;">
        <div style="font-weight:700;margin-bottom:8px;">Rôles Discord détectés sur le serveur</div>
        {% if guild_roles %}
          {% for r in guild_roles if r.id in user_roles %}
            <span class="role-badge">
              <span class="dot" style="background:{{ r.color_hex }};"></span>
              {{ r.name }} <code>{{ r.id }}</code>
            </span>
          {% else %}
            <span style="color:var(--muted);font-size:13px;">Aucun rôle détecté sur le serveur.</span>
          {% endfor %}
        {% else %}
          <span style="color:var(--muted);font-size:13px;">Liste des rôles indisponible.</span>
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

    <section id="tab-levels" class="tab-pane">
      <div class="grid-2" style="margin-bottom:16px;">
        <form class="card" method="post" action="{{ url_for('action_level') }}">
          <h3 style="margin:0 0 10px;">Définir le niveau d'un membre</h3>
          <div style="display:flex;gap:8px;flex-wrap:wrap;">
            <input name="user_id" placeholder="ID membre Discord" required>
            <input name="level" type="number" min="0" max="500" placeholder="Niveau" required style="width:110px;">
            <button class="btn" type="submit">Appliquer</button>
          </div>
        </form>

        <form class="card" method="post" action="{{ url_for('action_reward_add') }}">
          <h3 style="margin:0 0 10px;">Ajouter une récompense de niveau</h3>
          <div style="display:flex;gap:8px;flex-wrap:wrap;">
            <input name="level" type="number" min="1" max="500" placeholder="Niveau" required style="width:105px;">
            <select name="role_id">
              {% for r in guild_roles %}
                <option value="{{ r.id }}">{{ r.name }}</option>
              {% endfor %}
            </select>
            <button class="btn" type="submit">Ajouter</button>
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
                    <form method="post" action="{{ url_for('action_reward_del') }}" style="display:inline;">
                      <input type="hidden" name="level" value="{{ rw['level'] }}">
                      <button class="btn danger" type="submit">Retirer</button>
                    </form>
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

    <section id="tab-roles" class="tab-pane">
      <form class="card" method="post" action="{{ url_for('action_roles_multi') }}" style="margin-bottom:16px;">
        <div class="search-row">
          <div>
            <h3 style="margin:0;">Rôles autorisés (commandes & accès)</h3>
            <div style="color:var(--muted);font-size:12px;">Coche les rôles Discord considérés comme staff/spécial.</div>
          </div>
          <button class="btn warn" type="submit">Enregistrer la sélection</button>
        </div>

        {% if guild_roles %}
          <div class="role-grid">
            {% for r in guild_roles %}
              <label class="role-check">
                <input type="checkbox" name="role_ids" value="{{ r.id }}" {% if r.id in allowed_roles %}checked{% endif %}>
                <span class="dot" style="background:{{ r.color_hex }};"></span>
                <span>{{ r.name }}</span>
              </label>
            {% endfor %}
          </div>
        {% else %}
          <div style="color:var(--muted);font-size:13px;">Impossible de charger la liste des rôles.</div>
        {% endif %}
      </form>

      <form class="card" method="post" action="{{ url_for('action_password_change') }}" style="margin-bottom:16px;">
        <h3 style="margin:0 0 10px;">Changer mon mot de passe staff</h3>
        <div style="display:flex;gap:8px;flex-wrap:wrap;">
          <input name="old_password" type="password" placeholder="Mot de passe actuel" required autocomplete="current-password">
          <input name="new_password" type="password" placeholder="Nouveau mot de passe (min. 6)" required autocomplete="new-password">
          <input name="confirm_password" type="password" placeholder="Confirmer" required autocomplete="new-password">
          <button class="btn warn" type="submit">Mettre à jour</button>
        </div>
      </form>

      <div class="grid-2">
        <form class="card" method="post" action="{{ url_for('action_account_save') }}">
          <h3 style="margin:0 0 10px;">Créer / modifier un mot de passe staff</h3>
          <div style="display:flex;flex-direction:column;gap:8px;">
            <input name="discord_user_id" placeholder="ID Discord (ex: 1471452287879745567)" required>
            <input name="username" placeholder="Pseudo Discord" required>
            <input name="password" type="password" placeholder="Mot de passe unique (min. 6 car.)" required>
            <button class="btn" type="submit">Enregistrer le compte staff</button>
          </div>
        </form>

        <div class="card">
          <h3 style="margin:0 0 10px;">Comptes staff enregistrés</h3>
          <table>
            <thead><tr><th>Discord ID</th><th>Pseudo</th><th>Action</th></tr></thead>
            <tbody>
              {% for acc in accounts %}
                <tr>
                  <td><code>{{ acc["discord_user_id"] }}</code></td>
                  <td>{{ acc["username"] }}</td>
                  <td>
                    <form method="post" action="{{ url_for('action_account_del') }}" style="display:inline;">
                      <input type="hidden" name="discord_user_id" value="{{ acc['discord_user_id'] }}">
                      <button class="btn danger" type="submit">Suppr.</button>
                    </form>
                  </td>
                </tr>
              {% else %}
                <tr><td colspan="3" style="color:var(--muted);">Aucun compte</td></tr>
              {% endfor %}
            </tbody>
          </table>
        </div>
      </div>
    </section>

    <section id="tab-logs" class="tab-pane">
      <div class="card">
        <div class="search-row">
          <h3 style="margin:0;">Logs système</h3>
          <div style="display:flex;gap:8px;flex-wrap:wrap;">
            <input id="searchLogs" placeholder="Filtrer les logs...">
            <form method="post" action="{{ url_for('action_logs_clear') }}" style="display:inline;">
              <button class="btn danger" type="submit">Tout supprimer</button>
            </form>
          </div>
        </div>
        <table id="tableLogs">
          <thead><tr><th>Type</th><th>Détail</th><th>Date</th><th>Action</th></tr></thead>
          <tbody>
            {% for l in logs %}
              <tr>
                <td><code>{{ l["kind"] }}</code></td>
                <td>{{ l["detail"] }}</td>
                <td style="color:var(--muted);">{{ l["created_at"] }}</td>
                <td>
                  <form method="post" action="{{ url_for('action_log_del') }}" style="display:inline;">
                    <input type="hidden" name="log_id" value="{{ l['id'] }}">
                    <button class="btn danger" type="submit">Suppr.</button>
                  </form>
                </td>
              </tr>
            {% else %}
              <tr><td colspan="4" style="color:var(--muted);">Aucun log</td></tr>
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


def _discord_api_json(url: str, *, token: str):
    req = urllib.request.Request(
        url,
        method="GET",
        headers={
            "Authorization": f"Bot {token}",
            "User-Agent": "MythicBot-Studio/3.1",
        },
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read().decode("utf-8"))

def _discord_api_request(method: str, url: str, *, token: str, payload: dict | None = None) -> tuple[bool, str]:
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {
        "Authorization": f"Bot {token}",
        "User-Agent": "MythicBot-Studio/3.1",
    }
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return 200 <= resp.status < 300, ""
    except urllib.error.HTTPError as e:
        return False, f"HTTP {e.code}"
    except Exception as e:
        return False, str(e)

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


def _fetch_member_profile(guild_id: int, user_id: str) -> tuple[list[int], str, str]:
    token = _env("DISCORD_TOKEN")
    if not guild_id or not token or not user_id:
        return [], "", ""
    try:
        member = _discord_api_json(
            f"https://discord.com/api/v10/guilds/{guild_id}/members/{user_id}",
            token=token,
        )
        roles = [int(rid) for rid in member.get("roles", [])]
        user_obj = member.get("user") or {}
        username = str(user_obj.get("global_name") or user_obj.get("username") or "")
        avatar = user_obj.get("avatar")
        avatar_url = (
            f"https://cdn.discordapp.com/avatars/{user_id}/{avatar}.png?size=128"
            if avatar
            else ""
        )
        return roles, username, avatar_url
    except Exception:
        return [], "", ""


def _current_user() -> dict | None:
    u = session.get("panel_user")
    return u if isinstance(u, dict) and u.get("id") else None


def require_staff(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        if not _current_user():
            return redirect(url_for("dashboard", msg="Connexion staff requise."))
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


@app.post("/login/password")
def login_password():
    password = request.form.get("password", "")
    acc = db.verify_panel_password(password)
    if not acc:
        return redirect(url_for("dashboard", msg="Mot de passe invalide."))

    uid = str(acc["discord_user_id"])
    gid = _guild_id()
    roles, live_name, avatar_url = _fetch_member_profile(gid, uid)

    session.clear()
    session["panel_user"] = {
        "id": uid,
        "username": live_name or str(acc["username"]),
        "role_label": "staff",
        "avatar_url": avatar_url,
    }
    session["discord_roles"] = roles
    return redirect(url_for("dashboard"))


@app.get("/logout")
def logout():
    session.clear()
    return redirect(url_for("dashboard"))


@app.post("/action/password/change")
@require_staff
def action_password_change():
    user = _current_user()
    uid = int(user["id"])
    old_pw = request.form.get("old_password", "")
    new_pw = (request.form.get("new_password") or "").strip()
    confirm_pw = (request.form.get("confirm_password") or "").strip()

    if not db.verify_account_password(uid, old_pw):
        return redirect(url_for("dashboard", msg="Ancien mot de passe incorrect."))
    if len(new_pw) < 6:
        return redirect(url_for("dashboard", msg="Nouveau mot de passe trop court (min. 6 caractères)."))
    if new_pw != confirm_pw:
        return redirect(url_for("dashboard", msg="La confirmation ne correspond pas."))

    db.upsert_panel_account(uid, str(user["username"]), new_pw, "staff")
    db.add_log("PANEL_PW", f"Mot de passe modifié par {user['username']} ({uid})")
    return redirect(url_for("dashboard", msg="Ton mot de passe staff a bien été mis à jour."))


@app.post("/action/level")
@require_staff
def action_level():
    gid = _guild_id()
    uid_raw = (request.form.get("user_id") or "").strip()
    lvl_raw = (request.form.get("level") or "").strip()
    if not gid or not uid_raw.isdigit() or not lvl_raw.isdigit():
        return redirect(url_for("dashboard", msg="Paramètres invalides."))
    lvl = max(0, min(500, int(lvl_raw)))
    db.set_level(gid, int(uid_raw), lvl)
    user = _current_user()
    db.add_log("WEB_LVL", f"Niveau {lvl} -> {uid_raw} par {user['username']}")
    return redirect(url_for("dashboard", msg=f"Niveau {lvl} appliqué à {uid_raw}."))


@app.post("/action/reward/add")
@require_staff
def action_reward_add():
    gid = _guild_id()
    lvl_raw = (request.form.get("level") or "").strip()
    role_raw = (request.form.get("role_id") or "").strip()
    if not gid or not lvl_raw.isdigit() or not role_raw.isdigit():
        return redirect(url_for("dashboard", msg="Récompense invalide."))
    db.set_level_reward(gid, int(lvl_raw), int(role_raw))
    user = _current_user()
    db.add_log("WEB_REWARD", f"Niv {lvl_raw} -> rôle {role_raw} par {user['username']}")
    return redirect(url_for("dashboard", msg="Récompense enregistrée."))


@app.post("/action/reward/del")
@require_staff
def action_reward_del():
    gid = _guild_id()
    lvl_raw = (request.form.get("level") or "").strip()
    if gid and lvl_raw.isdigit():
        db.delete_level_reward(gid, int(lvl_raw))
        user = _current_user()
        db.add_log("WEB_REWARD_DEL", f"Niv {lvl_raw} supprimé par {user['username']}")
    return redirect(url_for("dashboard", msg="Récompense retirée."))


@app.post("/action/roles")
@require_staff
def action_roles_multi():
    gid = _guild_id()
    if not gid:
        return redirect(url_for("dashboard", msg="GUILD_ID manquant."))
    ids = [int(v) for v in request.form.getlist("role_ids") if v.isdigit()]
    db.set_allowed_roles(gid, ids)
    db.set_special_role(gid, ids[0] if ids else 0)
    user = _current_user()
    db.add_log("WEB_ROLES", f"Rôles autorisés -> {ids} par {user['username']}")
    return redirect(url_for("dashboard", msg=f"{len(ids)} rôle(s) autorisé(s) enregistré(s)."))


@app.post("/action/account/save")
@require_staff
def action_account_save():
    uid_raw = (request.form.get("discord_user_id") or "").strip()
    username = (request.form.get("username") or "").strip()
    password = (request.form.get("password") or "").strip()
    if not uid_raw.isdigit() or len(password) < 6:
        return redirect(url_for("dashboard", msg="ID Discord invalide ou mot de passe trop court (min. 6)."))
    db.upsert_panel_account(int(uid_raw), username or uid_raw, password, "staff")
    user = _current_user()
    db.add_log("PANEL_ACC_SAVE", f"Compte staff {uid_raw} par {user['username']}")
    return redirect(url_for("dashboard", msg=f"Mot de passe staff enregistré pour {uid_raw}."))


@app.post("/action/account/del")
@require_staff
def action_account_del():
    uid_raw = (request.form.get("discord_user_id") or "").strip()
    if uid_raw.isdigit():
        db.delete_panel_account(int(uid_raw))
        user = _current_user()
        db.add_log("PANEL_ACC_DEL", f"Compte staff {uid_raw} supprimé par {user['username']}")
    return redirect(url_for("dashboard", msg="Compte staff supprimé."))


@app.post("/action/log/del")
@require_staff
def action_log_del():
    log_raw = (request.form.get("log_id") or "").strip()
    if log_raw.isdigit():
        db.delete_log(int(log_raw))
    return redirect(url_for("dashboard", msg="Log supprimé."))


@app.post("/action/logs/clear")
@require_staff
def action_logs_clear():
    db.clear_logs()
    return redirect(url_for("dashboard", msg="Tous les logs ont été supprimés."))


@app.route("/", methods=["GET", "HEAD"])
@app.route("/dashboard", methods=["GET", "HEAD"])
def dashboard():
    gid = _guild_id()
    user = _current_user()
    sanctions = db.get_sanctions(limit=50)
    leaderboard = db.get_leaderboard(gid, limit=25) if gid else []

    if not user:
        return render_template_string(
            GUEST_HTML,
            state=BOT_STATE,
            sanctions_count=len(sanctions),
            players_count=len(leaderboard),
            leaderboard=leaderboard,
            sanctions=sanctions,
            flash_msg=request.args.get("msg", ""),
        )

    elapsed = int(time.time() - BOT_STATE["started_at"])
    h, rem = divmod(elapsed, 3600)
    m, s = divmod(rem, 60)
    uptime = f"{h}h {m}m {s}s"

    user_roles = session.get("discord_roles", [])
    if gid:
        roles, live_name, avatar_url = _fetch_member_profile(gid, str(user["id"]))
        user_roles = roles
        session["discord_roles"] = roles
        if live_name:
            user["username"] = live_name
        if avatar_url:
            user["avatar_url"] = avatar_url
        user["role_label"] = "staff"
        session["panel_user"] = user

    guild_roles = _fetch_guild_roles(gid)
    role_map = {r["id"]: r["name"] for r in guild_roles}
    allowed_roles = db.get_allowed_roles(gid) if gid else []
    rewards = db.get_all_rewards(gid) if gid else []
    logs = db.get_recent_logs(limit=100)
    accounts = db.list_panel_accounts()

    return render_template_string(
        STAFF_HTML,
        state=BOT_STATE,
        uptime=uptime,
        guild_id=gid,
        user=user,
        user_roles=user_roles,
        guild_roles=guild_roles,
        role_map=role_map,
        allowed_roles=allowed_roles,
        rewards=rewards,
        sanctions=sanctions,
        logs=logs,
        leaderboard=leaderboard,
        accounts=accounts,
        flash_msg=request.args.get("msg", ""),
    )


def _run():
    port = int(os.getenv("PORT", "10000"))
    app.run(host="0.0.0.0", port=port, debug=False, use_reloader=False)


def start_keep_alive():
    t = threading.Thread(target=_run, daemon=True)
    t.start()

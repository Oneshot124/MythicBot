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

      <div style="display:flex;align-items:center;gap:1

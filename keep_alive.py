import os
import threading
import time
from flask import Flask, render_template_string

import database as db

app = Flask("keep_alive")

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
  <title>MythicBot — Dashboard</title>
  <style>
    :root { --bg:#0d1017; --card:#161b26; --text:#e6edf3; --muted:#9aa5b1; --ok:#2ea043; --bad:#f85149; --accent:#58a6ff; }
    * { box-sizing: border-box; font-family: system-ui, -apple-system, sans-serif; }
    body { margin: 0; background: var(--bg); color: var(--text); padding: 24px; }
    .wrap { max-width: 1100px; margin: 0 auto; }
    .top { display: flex; justify-content: space-between; align-items: center; gap: 16px; flex-wrap: wrap; margin-bottom: 24px; }
    .badge { padding: 8px 14px; border-radius: 999px; font-weight: 700; font-size: 14px; }
    .on { background: rgba(46,160,67,.18); color: #7ee787; border: 1px solid var(--ok); }
    .off { background: rgba(248,81,73,.18); color: #ffa198; border: 1px solid var(--bad); }
    .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(220px, 1fr)); gap: 14px; margin-bottom: 24px; }
    .card { background: var(--card); border: 1px solid #262f40; border-radius: 12px; padding: 16px; }
    .kpi { font-size: 28px; font-weight: 800; margin-top: 6px; color: var(--accent); }
    h2 { margin: 0 0 12px; font-size: 18px; }
    table { width: 100%; border-collapse: collapse; font-size: 14px; }
    th, td { text-align: left; padding: 9px 8px; border-bottom: 1px solid #242c3d; }
    th { color: var(--muted); font-weight: 600; }
    .cols { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
    @media (max-width: 820px) { .cols { grid-template-columns: 1fr; } }
    code { color: #a5d6ff; }
  </style>
</head>
<body>
  <div class="wrap">
    <div class="top">
      <div>
        <h1 style="margin:0;">{{ state.bot_name }}</h1>
        <div style="color:var(--muted);font-size:14px;">ID: {{ state.bot_id or "—" }} · Uptime: {{ uptime }}</div>
      </div>
      <div class="badge {{ 'on' if state.online else 'off' }}">
        {{ "● EN LIGNE" if state.online else "● HORS LIGNE" }}
      </div>
    </div>

    <div class="grid">
      <div class="card"><div style="color:var(--muted)">Serveurs</div><div class="kpi">{{ state.guilds }}</div></div>
      <div class="card"><div style="color:var(--muted)">Sanctions récentes</div><div class="kpi">{{ sanctions|length }}</div></div>
      <div class="card"><div style="color:var(--muted)">Logs récents</div><div class="kpi">{{ logs|length }}</div></div>
    </div>

    <div class="cols">
      <div class="card">
        <h2>Sanctions</h2>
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
        <h2>Logs système</h2>
        <table>
          <thead><tr><th>Type</th><th>Détail</th></tr></thead>
          <tbody>
          {% for l in logs %}
            <tr>
              <td><code>{{ l["kind"] }}</code></td>
              <td>{{ l["detail"] }}</td>
            </tr>
          {% else %}
            <tr><td colspan="2" style="color:var(--muted)">Aucun log</td></tr>
          {% endfor %}
          </tbody>
        </table>
      </div>
    </div>
  </div>
</body>
</html>
"""


def set_bot_status(*, online: bool, bot_name: str | None = None, bot_id: int | None = None, guilds: int | None = None):
    BOT_STATE["online"] = online
    if bot_name is not None:
        BOT_STATE["bot_name"] = bot_name
    if bot_id is not None:
        BOT_STATE["bot_id"] = bot_id
    if guilds is not None:
        BOT_STATE["guilds"] = guilds


@app.route("/", methods=["GET", "HEAD"])
@app.route("/dashboard", methods=["GET", "HEAD"])
def dashboard():
    elapsed = int(time.time() - BOT_STATE["started_at"])
    h, rem = divmod(elapsed, 3600)
    m, s = divmod(rem, 60)
    uptime = f"{h}h {m}m {s}s"
    sanctions = db.get_sanctions(limit=25)
    logs = db.get_recent_logs(limit=25)
    return render_template_string(HTML_TEMPLATE, state=BOT_STATE, uptime=uptime, sanctions=sanctions, logs=logs)


def _run():
    port = int(os.getenv("PORT", "10000"))
    app.run(host="0.0.0.0", port=port, debug=False, use_reloader=False)


def start_keep_alive():
    t = threading.Thread(target=_run, daemon=True)
    t.start()

import os
from flask import Flask, jsonify, render_template_string, request
from cogs.tickets import TICKETS_STORE
import threading

app = Flask(__name__)
API_KEY = os.getenv("SUPPORT_API_KEY", "")

SUPPORT_HTML = """
<!doctype html>
<html lang="fr">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>MythicBot — Support Tickets</title>
  <style>
    body { font-family: system-ui, sans-serif; max-width: 900px; margin: 2rem auto; padding: 0 1rem; background: #0f172a; color: #e2e8f0; }
    .ticket { background: #1e293b; border-radius: 10px; padding: 1rem; margin-bottom: 1rem; }
    .msg { border-left: 3px solid #6366f1; padding-left: .75rem; margin: .5rem 0; }
    input, button { padding: .5rem .75rem; border-radius: 6px; border: 1px solid #334155; background: #0f172a; color: #fff; }
    button { background: #4f46e5; border: none; cursor: pointer; }
  </style>
</head>
<body>
  <h1>Panel Support — MythicBot</h1>
  <div style="margin-bottom:1rem;">
    <input id="apiKey" type="password" placeholder="SUPPORT_API_KEY" />
    <button onclick="loadTickets()">Charger</button>
  </div>
  <div id="tickets"></div>

  <script>
    function key() { return document.getElementById("apiKey").value.trim(); }

    async function loadTickets() {
      const res = await fetch("/api/tickets", { headers: { "X-Api-Key": key() } });
      if (!res.ok) { alert("Clé invalide ou erreur"); return; }
      const data = await res.json();
      const root = document.getElementById("tickets");
      root.innerHTML = "";
      for (const t of data) {
        const div = document.createElement("div");
        div.className = "ticket";
        div.innerHTML = `
          <h3>${t.id} — ${t.author_name} (${t.status})</h3>
          <p><strong>Sujet :</strong> ${t.subject}</p>
          ${(t.messages || []).map(m => `<div class="msg"><strong>${m.author}</strong> [${m.source}]: ${m.content}</div>`).join("")}
          <input id="in-${t.id}" placeholder="Répondre au ticket..." />
          <button onclick="sendReply('${t.id}')">Envoyer</button>
        `;
        root.appendChild(div);
      }
    }

    async function sendReply(ticketId) {
      const input = document.getElementById("in-" + ticketId);
      const content = input.value.trim();
      if (!content) return;
      const res = await fetch(`/api/tickets/${encodeURIComponent(ticketId)}/reply`, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Api-Key": key() },
        body: JSON.stringify({ content, author: "Support Web" })
      });
      if (res.ok) { input.value = ""; loadTickets(); }
    }
  </script>
</body>
</html>
"""


def _authorized() -> bool:
    return bool(API_KEY) and request.headers.get("X-Api-Key") == API_KEY


@app.get("/")
def health():
    return "OK", 200


@app.get("/support")
def support_page():
    return render_template_string(SUPPORT_HTML)


@app.get("/api/tickets")
def list_tickets():
    if not _authorized():
        return jsonify({"error": "unauthorized"}), 401
    return jsonify(list(TICKETS_STORE.values()))


@app.post("/api/tickets/<ticket_id>/reply")
def reply_ticket(ticket_id: str):
    if not _authorized():
        return jsonify({"error": "unauthorized"}), 401
    ticket = TICKETS_STORE.get(ticket_id)
    if not ticket:
        return jsonify({"error": "not_found"}), 404
    body = request.get_json(silent=True) or {}
    content = (body.get("content") or "").strip()
    author = (body.get("author") or "Support Web").strip()
    if not content:
        return jsonify({"error": "empty_content"}), 400

def start_keep_alive() -> None:
    port = int(os.environ.get("PORT", 10000))

    def _run() -> None:
        app.run(host="0.0.0.0", port=port, use_reloader=False)

    thread = threading.Thread(target=_run, daemon=True)
    thread.start()

    ticket["messages"].append({"author": author, "source": "web", "content": content})
    ticket["pending_discord_replies"] = ticket.get("pending_discord_replies", []) + [
        f"**{author} (Web) :** {content}"
    ]
    return jsonify({"ok": True})

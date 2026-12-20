import os
import threading
from flask import Flask, jsonify, render_template_string, request

try:
    from cogs.tickets import TICKETS_STORE
except ModuleNotFoundError:
    TICKETS_STORE = {}

app = Flask(__name__)
API_KEY = os.getenv("SUPPORT_API_KEY", "")


def _authorized() -> bool:
    return bool(API_KEY) and request.headers.get("X-Api-Key") == API_KEY


@app.get("/")
def health():
    return "OK", 200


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
    ticket.setdefault("messages", []).append(
        {"author": author, "source": "web", "content": content}
    )
    ticket["pending_discord_replies"] = ticket.get("pending_discord_replies", []) + [
        f"**{author} (Web) :** {content}"
    ]
    return jsonify({"ok": True})


def start_keep_alive() -> None:
    port = int(os.environ.get("PORT", 10000))

    def _run() -> None:
        app.run(host="0.0.0.0", port=port, use_reloader=False)

    thread = threading.Thread(target=_run, daemon=True)
    thread.start()

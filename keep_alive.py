import os
from flask import Flask, jsonify, request
from cogs.tickets import TICKETS_STORE

app = Flask(__name__)
API_KEY = os.getenv("SUPPORT_API_KEY", "")


def _authorized() -> bool:
    return bool(API_KEY) and request.headers.get("X-Api-Key") == API_KEY


@app.get("/")
def health():
    return "OK", 200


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
    ticket["messages"].append({"author": author, "source": "web", "content": content})
    ticket["pending_discord_replies"] = ticket.get("pending_discord_replies", []) + [
        f"**{author} (Web) :** {content}"
    ]
    return jsonify({"ok": True})

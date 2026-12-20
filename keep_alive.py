import os
import threading
from flask import Flask, jsonify, render_template, request
import database as db

app = Flask(__name__, template_folder="templates")
API_KEY = os.getenv("SUPPORT_API_KEY", "").strip()
BOT_INVITE_URL = os.getenv("BOT_INVITE_URL", "https://discord.com").strip()


def _authorized() -> bool:
    if not API_KEY:
        return True
    header_key = request.headers.get("X-Api-Key", "")
    query_key = request.args.get("key", "")
    return header_key == API_KEY or query_key == API_KEY


@app.get("/")
def health():
    return "OK", 200


@app.get("/site")
@app.get("/dashboard")
def dashboard():
    return render_template("dashboard.html", invite_url=BOT_INVITE_URL)


@app.get("/api/overview")
def api_overview():
    if not _authorized():
        return jsonify({"error": "unauthorized"}), 401
    tickets = db.get_tickets()
    sanctions = db.get_sanctions()
    return jsonify(
        {
            "tickets_open": sum(1 for t in tickets if t["status"] == "open"),
            "tickets_total": len(tickets),
            "mutes_active": sum(1 for s in sanctions if s["type"] == "mute" and s["active"] == 1),
            "colles_active": sum(1 for s in sanctions if s["type"] == "ordre_de_colle" and s["active"] == 1),
            "sanctions_total": len(sanctions),
        }
    )


@app.get("/api/tickets")
def api_tickets():
    if not _authorized():
        return jsonify({"error": "unauthorized"}), 401
    return jsonify(db.get_tickets())


@app.post("/api/tickets/<ticket_id>/reply")
def api_ticket_reply(ticket_id: str):
    if not _authorized():
        return jsonify({"error": "unauthorized"}), 401
    body = request.get_json(silent=True) or {}
    content = (body.get("content") or "").strip()
    author = (body.get("author") or "Support Web").strip()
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
def api_sanctions():
    if not _authorized():
        return jsonify({"error": "unauthorized"}), 401
    s_type = request.args.get("type")
    return jsonify(db.get_sanctions(s_type))


@app.get("/api/logs")
def api_logs():
    if not _authorized():
        return jsonify({"error": "unauthorized"}), 401
    return jsonify(db.get_logs(150))


def start_keep_alive() -> None:
    port = int(os.environ.get("PORT", 10000))

    def _run() -> None:
        app.run(host="0.0.0.0", port=port, use_reloader=False)

    threading.Thread(target=_run, daemon=True).start()

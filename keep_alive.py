import os
import threading
from flask import Flask

app = Flask("keep_alive")


@app.route("/", methods=["GET", "HEAD"])
def home():
    return "MythicBot OK", 200


def _run():
    port = int(os.getenv("PORT", "10000"))
    app.run(host="0.0.0.0", port=port, debug=False, use_reloader=False)


def start_keep_alive():
    t = threading.Thread(target=_run, daemon=True)
    t.start()

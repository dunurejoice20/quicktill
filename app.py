import os
import sqlite3

from flask import Flask, jsonify, render_template_string

app = Flask(__name__)

# These two values are how we'll visually tell "Blue" and "Green" apart
# during the demo. We set them as environment variables in the Dockerfile
# (and can override them per-deployment) rather than hardcoding them.
APP_VERSION = os.environ.get("APP_VERSION", "1.0.0")
DEPLOY_COLOR = os.environ.get("DEPLOY_COLOR", "blue")

DB_PATH = os.environ.get("DB_PATH", "/tmp/quicktill.db")


def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("CREATE TABLE IF NOT EXISTS orders (id INTEGER PRIMARY KEY, item TEXT)")
    conn.commit()
    conn.close()


init_db()

PAGE = """
<!doctype html>
<html>
<head>
  <title>QuickTill</title>
  <style>
    body { font-family: sans-serif; text-align: center; padding-top: 80px;
           background: {{ bg }}; color: white; margin: 0; }
    h1 { font-size: 3em; margin-bottom: 0; }
    p { font-size: 1.3em; }
    button { font-size: 1.2em; padding: 12px 24px; border: none;
             border-radius: 6px; cursor: pointer; }
    #result { margin-top: 20px; font-size: 1.1em; }
  </style>
</head>
<body>
  <h1>QuickTill</h1>
  <p>Deploy slot: <strong>{{ color }}</strong> &nbsp;|&nbsp; Version: <strong>{{ version }}</strong></p>
  <button onclick="checkout()">Buy Widget - $12.99</button>
  <p id="result"></p>

  <script>
    async function checkout() {
      const res = await fetch('/checkout', { method: 'POST' });
      const data = await res.json();
      document.getElementById('result').innerText =
        data.status === 'success' ? 'Order placed! (' + data.color + ')' : 'Error: ' + data.message;
    }
  </script>
</body>
</html>
"""


@app.route("/")
def index():
    bg = "#2563eb" if DEPLOY_COLOR == "blue" else "#16a34a"
    return render_template_string(PAGE, color=DEPLOY_COLOR, version=APP_VERSION, bg=bg)


@app.route("/checkout", methods=["POST"])
def checkout():
    # This is the REAL code path a customer uses. Note that our /health
    # check below does NOT call this path - that gap is intentional and
    # is something you should flag in your failure-mode brainstorm (2.3).
    try:
        conn = sqlite3.connect(DB_PATH)
        conn.execute("INSERT INTO orders (item) VALUES (?)", ("Widget",))
        conn.commit()
        conn.close()
        return jsonify({"status": "success", "message": "Order placed", "color": DEPLOY_COLOR}), 200
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route("/health")
def health():
    # A real health check: it actually touches the dependency (the DB),
    # it doesn't just return "ok" unconditionally.
    try:
        conn = sqlite3.connect(DB_PATH)
        conn.execute("SELECT 1")
        conn.close()
        return jsonify({
            "status": "healthy",
            "version": APP_VERSION,
            "color": DEPLOY_COLOR,
            "database": "reachable",
        }), 200
    except Exception as e:
        return jsonify({"status": "unhealthy", "error": str(e)}), 500


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)
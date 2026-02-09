from flask import Flask, request, jsonify, send_file
import sqlite3
import subprocess

app = Flask(__name__)

# (1) Secret en dur (détectable par secret scanning)
app.config["SECRET_KEY"] = "dev-secret-do-not-use"
ADMIN_TOKEN = "admin-token-do-not-use"


@app.get("/health")
def health():
    return {"status": "ok"}


# (2) SQL injection (SAST)
@app.get("/search")
def search():
    q = request.args.get("q", "")
    conn = sqlite3.connect("db.sqlite")
    cur = conn.cursor()
    # VULNERABLE: concaténation directe dans la requête SQL
    rows = cur.execute(
        f"SELECT id, name, price FROM products WHERE name LIKE '%{q}%'"
    ).fetchall()
    return jsonify(rows)


# (3) Command injection (SAST)
@app.get("/debug/run")
def debug_run():
    # VULNERABLE: commande contrôlée par l'utilisateur, shell=True
    cmd = request.args.get("cmd", "id")
    out = subprocess.check_output(cmd, shell=True, text=True)
    return {"output": out}


# (4) Path traversal / file disclosure
@app.get("/report")
def report():
    # VULNERABLE: l'utilisateur contrôle le chemin de fichier
    filename = request.args.get("file", "README.md")
    return send_file(filename)


# (5) Code qui ne marche pas (bug volontaire pour tests)
@app.post("/discount")
def discount():
    pct = int(request.json["pct"])
    # BUG: variable 'price' non définie -> 500
    new_price = price * (100 - pct) / 100  # noqa: F821
    return {"new_price": new_price}


if __name__ == "__main__":
    # (6) Debug active (mauvaise pratique)
    app.run(host="0.0.0.0", port=5000, debug=True)


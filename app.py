"""
Tiered access demo.

A small Flask app with three roles (public, private, admin) and fake data.
It mirrors the access model of a real membership app, using made-up people.

All names, notes, and passwords here are fake and for demo use only.
"""
import sqlite3
from functools import wraps

from flask import Flask, abort, current_app, g, jsonify, request, session
from werkzeug.security import check_password_hash, generate_password_hash

ROLES = ("public", "private", "admin")

# The only member fields a "public" account is allowed to receive.
# Everything else (like notes) stays on the server.
PUBLIC_FIELDS = ("id", "name", "is_historical")


# ---------------------------------------------------------------- database

def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DB_PATH"])
        g.db.row_factory = sqlite3.Row
    return g.db


def init_db(db_path):
    """Create the tables and add fake users and members if the DB is empty."""
    con = sqlite3.connect(db_path)
    con.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS members (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            is_active INTEGER NOT NULL,
            is_historical INTEGER NOT NULL,
            notes TEXT NOT NULL DEFAULT ''
        );
        """
    )
    if con.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
        users = [
            ("pat", "pat-demo-pass", "public"),
            ("blake", "blake-demo-pass", "private"),
            ("alex", "alex-demo-pass", "admin"),
        ]
        for username, password, role in users:
            con.execute(
                "INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)",
                (username, generate_password_hash(password), role),
            )
        # ids 1-5 historical, 6-9 active, 10-12 inactive but possibly living
        for i in range(1, 13):
            historical = 1 if i <= 5 else 0
            active = 1 if 6 <= i <= 9 else 0
            con.execute(
                "INSERT INTO members (name, is_active, is_historical, notes) "
                "VALUES (?, ?, ?, ?)",
                (f"Test Member {i:02d}", active, historical, f"private note {i}"),
            )
    con.commit()
    con.close()


# ---------------------------------------------------------------- who is calling

def current_user():
    """
    Return the logged-in user, or None.

    The role is read from the database on every request, not stored in the
    session, so a role change takes effect immediately.
    """
    user_id = session.get("user_id")
    if user_id is None:
        return None
    return get_db().execute(
        "SELECT id, username, role FROM users WHERE id = ?", (user_id,)
    ).fetchone()


def require_role(*allowed_roles):
    """
    Checks the logged-in user on each request, returns 401 if nobody is logged in,
    and returns 403 if the role isn't allowed.
    The user is looked up inside the wrapper so the role is read fresh from the database on every request,
    which means a role change or revoked account takes effect immediately.
    """
    def decorator(view):
        @wraps(view)
        def wrapper(*args, **kwargs):
            user = current_user()
            if user is None:
                abort(401)  # Unauthorized
            if user["role"] not in allowed_roles:
                abort(403)  # Forbidden
            return view(*args, **kwargs)
        return wrapper
    return decorator


# ---------------------------------------------------------------- the app

def member_to_dict(row, role):
    full = {
        "id": row["id"],
        "name": row["name"],
        "is_active": bool(row["is_active"]),
        "is_historical": bool(row["is_historical"]),
        "notes": row["notes"],
    }
    if role == "public":
        return {k: full[k] for k in PUBLIC_FIELDS}
    return full


def create_app(db_path="demo.db"):
    app = Flask(__name__)
    app.config.update(SECRET_KEY="demo-only-not-a-real-secret", DB_PATH=db_path)
    init_db(db_path)

    @app.teardown_appcontext
    def close_db(_exc):
        db = g.pop("db", None)
        if db is not None:
            db.close()

    @app.post("/login")
    def login():
        data = request.get_json(silent=True) or {}
        row = get_db().execute(
            "SELECT * FROM users WHERE username = ?", (data.get("username", ""),)
        ).fetchone()
        if row is None or not check_password_hash(
            row["password_hash"], data.get("password", "")
        ):
            abort(401)
        session["user_id"] = row["id"]
        return jsonify(ok=True)

    @app.post("/logout")
    def logout():
        session.clear()
        return jsonify(ok=True)

    @app.get("/members")
    @require_role("public", "private", "admin")
    def list_members():
        role = current_user()["role"]
        rows = get_db().execute("SELECT * FROM members ORDER BY id").fetchall()
        if role == "public":
            rows = [r for r in rows if r["is_historical"]]
        return jsonify([member_to_dict(r, role) for r in rows])

    @app.get("/members/<int:member_id>")
    @require_role("public", "private", "admin")
    def get_member(member_id):
        role = current_user()["role"]
        row = get_db().execute(
            "SELECT * FROM members WHERE id = ?", (member_id,)
        ).fetchone()
        # A public account gets "not found" for anyone who isn't historical,
        # so it can't even tell whether the record exists.
        if row is None or (role == "public" and not row["is_historical"]):
            abort(404)
        return jsonify(member_to_dict(row, role))

    @app.put("/members/<int:member_id>")
    @require_role("admin")
    def edit_member(member_id):
        data = request.get_json(silent=True) or {}
        db = get_db()
        row = db.execute("SELECT * FROM members WHERE id = ?", (member_id,)).fetchone()
        if row is None:
            abort(404)
        db.execute(
            "UPDATE members SET name = ?, notes = ? WHERE id = ?",
            (data.get("name", row["name"]), data.get("notes", row["notes"]), member_id),
        )
        db.commit()
        updated = db.execute("SELECT * FROM members WHERE id = ?", (member_id,)).fetchone()
        return jsonify(member_to_dict(updated, "admin"))

    @app.put("/users/<int:user_id>/role")
    @require_role("admin")
    def change_role(user_id):
        data = request.get_json(silent=True) or {}
        new_role = data.get("role")
        if new_role not in ROLES:
            abort(400)
        db = get_db()
        if db.execute("SELECT id FROM users WHERE id = ?", (user_id,)).fetchone() is None:
            abort(404)
        db.execute("UPDATE users SET role = ? WHERE id = ?", (new_role, user_id))
        db.commit()
        return jsonify(ok=True, user_id=user_id, role=new_role)

    return app


if __name__ == "__main__":
    create_app().run(debug=True)

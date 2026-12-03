
from flask import Flask, render_template, request, session, redirect
import sqlite3
from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)

app = Flask(__name__)

app.secret_key = "sih2026-development-key-change-before-deployment"


# DATABASE CONNECTION
def get_db():
    return sqlite3.connect("challenges.db")


# CREATE DATABASE TABLES
def init_db():
    conn = get_db()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS challenges (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            category TEXT NOT NULL,
            location TEXT NOT NULL,
            description TEXT NOT NULL
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )
    """)

    columns = [
        row[1] for row in
        conn.execute("PRAGMA table_info(challenges)").fetchall()
    ]

    if "user_id" not in columns:
        conn.execute("""
            ALTER TABLE challenges ADD COLUMN user_id INTEGER
        """)

    conn.commit()
    conn.close()


# HOME PAGE
@app.route("/")
def home():
    return render_template("index.html")


# REGISTRATION PAGE
@app.route("/register", methods=["GET"])
def register_page():
    return render_template("register.html")


# USER REGISTRATION
@app.route("/register", methods=["POST"])
def register():

    username = request.form.get("username", "").strip()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")

    if not username or not email or len(password) < 8:
        return """
            <h2>Please enter valid details.
            Password must be at least 8 characters.</h2>
            <a href="/register">Try Again</a>
        """

    hashed_password = generate_password_hash(password)
    conn = get_db()

    try:
        conn.execute("""
            INSERT INTO users (username, email, password)
            VALUES (?, ?, ?)
        """, (username, email, hashed_password))

        conn.commit()

        return """
            <h1>Registration Successful!</h1>
            <a href="/login">Login Now</a>
        """

    except sqlite3.IntegrityError:
        return """
            <h1>Username or email already exists!</h1>
            <a href="/register">Try Again</a>
        """

    finally:
        conn.close()


# LOGIN PAGE
@app.route("/login", methods=["GET"])
def login_page():
    return render_template("login.html")


# USER LOGIN
@app.route("/login", methods=["POST"])
def login():

    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")

    conn = get_db()

    user = conn.execute(
        "SELECT * FROM users WHERE email = ?",
        (email,)
    ).fetchone()

    conn.close()

    if user and check_password_hash(user[3], password):
        session.clear()
        session["user_id"] = user[0]
        session["username"] = user[1]
        return redirect("/dashboard")

    return """
        <h1>Login Failed!</h1>
        <p>Incorrect email or password.</p>
        <a href="/login">Try Again</a>
    """


# USER DASHBOARD
@app.route("/dashboard")
def dashboard():

    if "user_id" not in session:
        return redirect("/login")

    return render_template(
        "dashboard.html",
        username=session["username"]
    )


# CHALLENGE SUBMISSION PAGE
@app.route("/submit-page")
def submit_page():

    if "user_id" not in session:
        return redirect("/login")

    return render_template("submit_challenge.html")


# SUBMIT A CHALLENGE
@app.route("/submit", methods=["POST"])
def submit():

    if "user_id" not in session:
        return redirect("/login")

    title = request.form.get("title", "").strip()
    category = request.form.get("category", "").strip()
    location = request.form.get("location", "").strip()
    description = request.form.get("description", "").strip()

    if not title or not category or not location or not description:
        return "<h2>Please fill in all challenge details.</h2>"

    conn = get_db()

    conn.execute("""
        INSERT INTO challenges
        (title, category, location, description, user_id)
        VALUES (?, ?, ?, ?, ?)
    """, (
        title,
        category,
        location,
        description,
        session["user_id"]
    ))

    conn.commit()
    conn.close()

    return redirect("/challenges")


# VIEW ALL CHALLENGES
@app.route("/challenges")
def view_challenges():

    conn = get_db()

    challenges = conn.execute("""
        SELECT
            challenges.id,
            challenges.title,
            challenges.category,
            challenges.location,
            challenges.description,
            COALESCE(users.username, 'Unknown'),
            challenges.user_id
        FROM challenges
        LEFT JOIN users
        ON challenges.user_id = users.id
        ORDER BY challenges.id DESC
    """).fetchall()

    conn.close()

    return render_template(
        "challenges.html",
        challenges=challenges,
        current_user=session.get("user_id")
    )


# MY CHALLENGES
@app.route("/my-challenges")
def my_challenges():

    if "user_id" not in session:
        return redirect("/login")

    conn = get_db()

    challenges = conn.execute("""
        SELECT
            id,
            title,
            category,
            location,
            description
        FROM challenges
        WHERE user_id = ?
        ORDER BY id DESC
    """, (session["user_id"],)).fetchall()

    conn.close()

    return render_template(
        "my_challenges.html",
        challenges=challenges
    )


# EDIT CHALLENGE
@app.route("/edit/<int:challenge_id>", methods=["GET", "POST"])
def edit_challenge(challenge_id):

    if "user_id" not in session:
        return redirect("/login")

    conn = get_db()

    challenge = conn.execute("""
        SELECT * FROM challenges
        WHERE id = ? AND user_id = ?
    """, (challenge_id, session["user_id"])).fetchone()

    if challenge is None:
        conn.close()
        return "<h2>Challenge not found or you cannot edit it.</h2>"

    if request.method == "POST":

        title = request.form.get("title", "").strip()
        category = request.form.get("category", "").strip()
        location = request.form.get("location", "").strip()
        description = request.form.get("description", "").strip()

        if not title or not category or not location or not description:
            conn.close()
            return "<h2>Please fill in all fields.</h2>"

        conn.execute("""
            UPDATE challenges
            SET title = ?, category = ?, location = ?, description = ?
            WHERE id = ? AND user_id = ?
        """, (
            title,
            category,
            location,
            description,
            challenge_id,
            session["user_id"]
        ))

        conn.commit()
        conn.close()

        return redirect("/challenges")

    conn.close()

    return render_template(
        "edit_challenge.html",
        challenge=challenge
    )


# DELETE CHALLENGE
@app.route("/delete/<int:challenge_id>", methods=["POST"])
def delete_challenge(challenge_id):

    if "user_id" not in session:
        return redirect("/login")

    conn = get_db()

    conn.execute("""
        DELETE FROM challenges
        WHERE id = ? AND user_id = ?
    """, (challenge_id, session["user_id"]))

    conn.commit()
    conn.close()

    return redirect("/challenges")


# USER LOGOUT
@app.route("/logout")
def logout():

    session.clear()
    return redirect("/login")


# RUN APPLICATION
if __name__ == "__main__":
    init_db()
    app.run(debug=True)

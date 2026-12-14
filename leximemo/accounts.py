import sqlite3
import re
from contextlib import closing
from werkzeug.security import generate_password_hash, check_password_hash


def connect(path):
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row

    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL COLLATE NOCASE UNIQUE,
            password_hash TEXT NOT NULL
        )
    """)

    conn.commit()

    return conn


def register_user(path, username, password):

    username = username.strip()

    if not re.fullmatch(r"[a-zA-Z0-9_]{3,30}", username):
        raise ValueError(
            "Uporabniško ime mora imeti od 3 do 30 znakov "
            "(črke A-Z, številke ali podčrtaj)."
        )

    if not 8 <= len(password) <= 128:
        raise ValueError(
            "Geslo mora vsebovati vsaj 8 znakov."
        )
    if len(password) > 128:
        raise ValueError(
            "Geslo je predolgo."
        )

    password_hash = generate_password_hash(password)

    with closing(connect(path)) as conn:

        try:
            cursor = conn.execute(
                """
                INSERT INTO users (username, password_hash)
                VALUES (?, ?)
                """,
                (username, password_hash)
            )

            conn.commit()

            return cursor.lastrowid

        except sqlite3.IntegrityError:
            raise ValueError(
                "Uporabniško ime že obstaja."
            )


def authenticate(path, username, password):

    with closing(connect(path)) as conn:

        user = conn.execute(
            "SELECT * FROM users WHERE username = ?",
            (username.strip(),)
        ).fetchone()

        if user and check_password_hash(
            user["password_hash"], password
        ):
            return user["id"]

    return None


def get_user(path, user_id):

    with closing(connect(path)) as conn:

        user = conn.execute(
            "SELECT id, username FROM users WHERE id = ?",
            (user_id,)
        ).fetchone()

        return dict(user) if user else None
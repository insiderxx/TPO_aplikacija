# tole je baza za racune (kdo je registriran). besede vsakega userja so v njegovi svoji bazi, glej app.py
import sqlite3
import re
from contextlib import closing
# gesla NIKOLI ne shranimo kot navadno besedilo, samo hash (nepovratna sifra)
from werkzeug.security import generate_password_hash, check_password_hash


# odpre bazo z racuni (datoteka users.db)
def connect(path):
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row

    # ce tabela users se ne obstaja, jo naredimo, COLLATE NOCASE = Irna in irna je isti user
    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL COLLATE NOCASE UNIQUE,
            password_hash TEXT NOT NULL
        )
    """)

    conn.commit()

    return conn


# naredi nov racun, vrne id userja. ce kaj ni ok vrze ValueError z sporocilom
def register_user(path, username, password):

    username = username.strip()

    # dovoljene so crke, stevilke in _ ; dolzina 3 do 30
    if not re.fullmatch(r"[a-zA-Z0-9_]{3,30}", username):
        raise ValueError(
            "Uporabniško ime mora imeti od 3 do 30 znakov "
            "(črke A-Z, številke ali podčrtaj)."
        )

    # geslo mora imeti vsaj 8 znakov (zgornja meja je da nekdo ne zafrkava s predolgim)
    if len(password) < 8:
        raise ValueError(
            "Geslo mora vsebovati vsaj 8 znakov."
        )
    if len(password) > 128:
        raise ValueError(
            "Geslo je predolgo."
        )

    # geslo spremenimo v hash, v bazo gre samo to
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

        # username je UNIQUE, zato baza javi napako ce ze obstaja
        except sqlite3.IntegrityError:
            raise ValueError(
                "Uporabniško ime že obstaja."
            )


# preveri login. vrne id userja ce je ok, sicer None
def authenticate(path, username, password):

    with closing(connect(path)) as conn:

        user = conn.execute(
            "SELECT * FROM users WHERE username = ?",
            (username.strip(),)
        ).fetchone()

        # primerjamo vpisano geslo s hashom v bazi (ne da bi geslo kdaj videli)
        if user and check_password_hash(
            user["password_hash"], password
        ):
            return user["id"]

    return None


# vrne podatke userja (id in ime) ali None. app.py to klice ob vsakem zahtevku
def get_user(path, user_id):

    with closing(connect(path)) as conn:

        user = conn.execute(
            "SELECT id, username FROM users WHERE id = ?",
            (user_id,)
        ).fetchone()

        return dict(user) if user else None
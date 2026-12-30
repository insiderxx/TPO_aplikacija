# baza: dodajanje, urejanje, brisanje in iskanje besed
# sqlite3 je ze vgrajen v python, posebej ga ni treba namescat
import sqlite3
from datetime import date

# sheme tabel, CREATE TABLE IF NOT EXISTS = naredi tabelo samo ce se ne obstaja
# (languages, categories, sources so locene tabele, da se podatki ne ponavljajo)
SCHEMA = """
CREATE TABLE IF NOT EXISTS languages (
    id   INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS categories (
    id   INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE
);
CREATE TABLE IF NOT EXISTS sources (
    id    INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    kind  TEXT NOT NULL CHECK (kind IN ('knjiga', 'film', 'serija')),
    UNIQUE (title, kind)
);
CREATE TABLE IF NOT EXISTS words (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    language_id INTEGER NOT NULL REFERENCES languages(id),
    word        TEXT NOT NULL,
    translation TEXT NOT NULL,
    example     TEXT,
    category_id INTEGER REFERENCES categories(id),
    source_id   INTEGER REFERENCES sources(id),
    level       INTEGER NOT NULL DEFAULT 1,      -- stopnja znanja (Leitner), uporablja A22
    next_review TEXT NOT NULL,                   -- datum naslednjega ponavljanja (YYYY-MM-DD)
    wrong_count INTEGER NOT NULL DEFAULT 0,      -- za "najtežje besede" (A23)
    created_at  TEXT NOT NULL,
    UNIQUE (language_id, word)
);
CREATE TABLE IF NOT EXISTS reviews (            -- rezultati vaj, za statistiko (A23)
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    word_id     INTEGER NOT NULL REFERENCES words(id) ON DELETE CASCADE,
    reviewed_at TEXT NOT NULL,
    correct     INTEGER NOT NULL CHECK (correct IN (0, 1))
);
"""


# svoja napaka, da app.py ve da je beseda ze v slovarju (in ne kaksna druga napaka)
class DuplicateWordError(Exception):
    pass


# odpre bazo (ce je ni, jo naredi) in poskrbi da vse tabele obstajajo
def connect(path="leximemo.db"):

    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row

    try:
        # sqlite privzeto ne preverja tujih kljucev, zato jih vklopimo (da brisanje besede zbrise tudi njene reviews)
        conn.execute("PRAGMA foreign_keys = ON")
        conn.executescript(SCHEMA)

        # popravi stare baze, da podpirajo tudi 'serija' kot izvor
        _migrate_sources(conn)

        return conn

    except Exception:
        conn.close()
        raise


# poisce id (npr. jezika). ce ga se ni, ga naredi. tako nam ni treba posebej dodajat jezikov
def _get_or_create(conn, table, column, value):
    row = conn.execute(f"SELECT id FROM {table} WHERE {column} = ?", (value,)).fetchone()
    if row:
        return row["id"]
    return conn.execute(f"INSERT INTO {table} ({column}) VALUES (?)", (value,)).lastrowid


def _get_or_create_source(conn, title, kind):
    row = conn.execute("SELECT id FROM sources WHERE title = ? AND kind = ?", (title, kind)).fetchone()
    if row:
        return row["id"]
    return conn.execute("INSERT INTO sources (title, kind) VALUES (?, ?)", (title, kind)).lastrowid


def _clean(text):
    return text.strip() if text else ""


# doda novo besedo v slovar (US1)
def add_word(conn, word, translation, language, example=None, category=None,
             source_title=None, source_kind=None, today=None):
    word, translation, language = _clean(word), _clean(translation), _clean(language)
    if not word or not translation or not language:
        raise ValueError("Beseda, prevod in jezik so obvezni.")
    source_title = _clean(source_title)
    if source_title and source_kind not in ("knjiga", "film", "serija"):
        raise ValueError("Izvor mora biti 'knjiga', 'film' ali 'serija'.")

    lang_id = _get_or_create(conn, "languages", "name", language)
    cat_id = _get_or_create(conn, "categories", "name", _clean(category)) if _clean(category) else None
    src_id = _get_or_create_source(conn, source_title, source_kind) if source_title else None
    # datum shranimo kot besedilo YYYY-MM-DD. nova beseda je takoj na vrsti za ponavljanje
    today = (today or date.today()).isoformat()
    try:
        cur = conn.execute(
            "INSERT INTO words (language_id, word, translation, example, category_id, source_id,"
            " next_review, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (lang_id, word, translation, _clean(example) or None, cat_id, src_id, today, today),
        )
    # UNIQUE (jezik, beseda) javi napako ce beseda ze obstaja
    except sqlite3.IntegrityError:
        raise DuplicateWordError(f"Beseda '{word}' ({language}) že obstaja.")
    conn.commit()
    return cur.lastrowid


# uredi obstojeco besedo (jezika ne moremo spremeniti)
def update_word(conn, word_id, word, translation, example=None, category=None,
                source_title=None, source_kind=None):
    word, translation = _clean(word), _clean(translation)
    if not word or not translation:
        raise ValueError("Beseda in prevod sta obvezna.")
    source_title = _clean(source_title)
    if source_title and source_kind not in ("knjiga", "film", "serija"):
        raise ValueError("Izvor mora biti 'knjiga', 'film' ali 'serija'.")
    cat_id = _get_or_create(conn, "categories", "name", _clean(category)) if _clean(category) else None
    src_id = _get_or_create_source(conn, source_title, source_kind) if source_title else None
    try:
        cur = conn.execute(
            "UPDATE words SET word = ?, translation = ?, example = ?, category_id = ?, source_id = ?"
            " WHERE id = ?",
            (word, translation, _clean(example) or None, cat_id, src_id, word_id),
        )
    except sqlite3.IntegrityError:
        raise DuplicateWordError(f"Beseda '{word}' v tem jeziku že obstaja.")
    # rowcount 0 = nobena vrstica ni bila spremenjena, torej take besede ni
    if cur.rowcount == 0:
        raise KeyError(f"Beseda z id {word_id} ne obstaja.")
    conn.commit()


# zbrise besedo. reviews se zbrisejo same (ON DELETE CASCADE)
def delete_word(conn, word_id):
    cur = conn.execute("DELETE FROM words WHERE id = ?", (word_id,))
    if cur.rowcount == 0:
        raise KeyError(f"Beseda z id {word_id} ne obstaja.")
    conn.commit()


def list_words(conn, language=None, category=None, source_title=None, query=None):
    # sql sestavimo po kosih, LEFT JOIN, ker beseda lahko nima kategorije ali izvora
    sql = (
        "SELECT w.id, w.word, w.translation, w.example, l.name AS language,"
        " c.name AS category, s.title AS source_title, s.kind AS source_kind,"
        " w.level, w.next_review, w.wrong_count"
        " FROM words w JOIN languages l ON l.id = w.language_id"
        " LEFT JOIN categories c ON c.id = w.category_id"
        " LEFT JOIN sources s ON s.id = w.source_id WHERE 1 = 1"
    )
    # vrednosti za ? v sql-ju (nikoli ne lepimo vnosa direktno v sql, zaradi SQL injectiona)
    params = []
    if language:
        sql += " AND l.name = ?"; params.append(language)
    if category:
        sql += " AND c.name = ?"; params.append(category)
    if source_title:
        sql += " AND s.title = ?"; params.append(source_title)
    if _clean(query):
        # iskanje po zacetku besede. znake % in _ moramo pobegniti, ker imajo v LIKE poseben pomen
        like = _clean(query).lower().replace("%", r"\%").replace("_", r"\_") + "%"
        sql += " AND (LOWER(w.word) LIKE ? ESCAPE '\\' OR LOWER(w.translation) LIKE ? ESCAPE '\\')"
        params += [like, like]
    sql += " ORDER BY w.id DESC"
    return [dict(r) for r in conn.execute(sql, params).fetchall()]


def list_languages(conn):
    return [r["name"] for r in conn.execute("SELECT name FROM languages ORDER BY name")]


def list_categories(conn):
    return [r["name"] for r in conn.execute("SELECT name FROM categories ORDER BY name")]


def list_sources(conn):
    return [dict(r) for r in conn.execute("SELECT title, kind FROM sources ORDER BY title")]

# stare baze so imele izvor samo knjiga/film. tukaj tabelo prestavimo na novo shemo
def _migrate_sources(conn):

    schema = conn.execute(
        "SELECT sql FROM sqlite_master "
        "WHERE type = 'table' AND name = 'sources'"
    ).fetchone()["sql"]

    if "'serija'" in schema:
        return

    conn.execute("PRAGMA foreign_keys = OFF")

    try:
        conn.execute("BEGIN IMMEDIATE")

        conn.execute("""
            CREATE TABLE sources_new (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                kind TEXT NOT NULL
                    CHECK (kind IN ('knjiga', 'film', 'serija')),
                UNIQUE (title, kind)
            )
        """)

        conn.execute("""
            INSERT INTO sources_new (id, title, kind)
            SELECT id, title, kind FROM sources
        """)

        conn.execute("DROP TABLE sources")

        conn.execute(
            "ALTER TABLE sources_new RENAME TO sources"
        )

        if conn.execute("PRAGMA foreign_key_check").fetchall():
            raise sqlite3.IntegrityError(
                "Napaka pri migraciji izvora."
            )

        conn.commit()

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.execute("PRAGMA foreign_keys = ON")
"""Testi za db.py. Vsak test ustreza kriteriju iz uporabniških zgodb (US1 do US6, US15)."""
import pytest

import db


@pytest.fixture
def conn():
    c = db.connect(":memory:")  # baza v pomnilniku, vsak test začne s prazno
    yield c
    c.close()


# ---- US1: dodajanje besede ----

def test_add_word_appears_in_list(conn):
    db.add_word(conn, "house", "hiša", "angleščina", example="This is my house.", category="dom")
    words = db.list_words(conn)
    assert len(words) == 1
    assert words[0]["word"] == "house"
    assert words[0]["translation"] == "hiša"
    assert words[0]["language"] == "angleščina"
    assert words[0]["category"] == "dom"
    assert words[0]["level"] == 1  # nova beseda začne na prvi stopnji


@pytest.mark.parametrize("word,translation,language", [
    ("", "hiša", "angleščina"),
    ("house", "", "angleščina"),
    ("house", "hiša", ""),
    ("   ", "hiša", "angleščina"),
])
def test_add_word_requires_word_translation_language(conn, word, translation, language):
    with pytest.raises(ValueError):
        db.add_word(conn, word, translation, language)
    assert db.list_words(conn) == []  # nič se ne shrani


def test_add_duplicate_word_same_language_is_rejected(conn):
    db.add_word(conn, "house", "hiša", "angleščina")
    with pytest.raises(db.DuplicateWordError):
        db.add_word(conn, "house", "hiša", "angleščina")
    assert len(db.list_words(conn)) == 1


def test_same_word_in_different_language_is_allowed(conn):
    db.add_word(conn, "gift", "darilo", "angleščina")
    db.add_word(conn, "Gift", "strup", "nemščina")
    assert len(db.list_words(conn)) == 2


# ---- US2a: urejanje besede ----

def test_update_word_changes_are_saved(conn):
    wid = db.add_word(conn, "hous", "hiša", "angleščina")
    db.update_word(conn, wid, "house", "hiša", example="My house.")
    w = db.list_words(conn)[0]
    assert w["word"] == "house"
    assert w["example"] == "My house."


def test_update_word_with_empty_required_field_is_rejected(conn):
    wid = db.add_word(conn, "house", "hiša", "angleščina")
    with pytest.raises(ValueError):
        db.update_word(conn, wid, "house", "")
    assert db.list_words(conn)[0]["translation"] == "hiša"  # prvotna vrednost ostane


def test_update_missing_word_raises(conn):
    with pytest.raises(KeyError):
        db.update_word(conn, 999, "a", "b")


# ---- US2b: brisanje besede ----

def test_delete_word_removes_it_from_list(conn):
    wid = db.add_word(conn, "house", "hiša", "angleščina")
    db.delete_word(conn, wid)
    assert db.list_words(conn) == []


def test_delete_word_also_removes_its_reviews(conn):
    wid = db.add_word(conn, "house", "hiša", "angleščina")
    conn.execute("INSERT INTO reviews (word_id, reviewed_at, correct) VALUES (?, '2026-12-01', 1)", (wid,))
    conn.commit()
    db.delete_word(conn, wid)
    assert conn.execute("SELECT COUNT(*) FROM reviews").fetchone()[0] == 0


def test_delete_missing_word_raises(conn):
    with pytest.raises(KeyError):
        db.delete_word(conn, 999)


# ---- US3: iskanje ----

def test_search_matches_start_of_word_or_translation_case_insensitive(conn):
    db.add_word(conn, "house", "hiša", "angleščina")
    db.add_word(conn, "horse", "konj", "angleščina")
    db.add_word(conn, "tree", "drevo", "angleščina")
    assert {w["word"] for w in db.list_words(conn, query="HO")} == {"house", "horse"}
    assert {w["word"] for w in db.list_words(conn, query="dre")} == {"tree"}   # po prevodu
    assert {w["word"] for w in db.list_words(conn, query="ouse")} == set()     # samo začetek


def test_search_without_results_returns_empty_list(conn):
    db.add_word(conn, "house", "hiša", "angleščina")
    assert db.list_words(conn, query="xyz") == []


def test_search_treats_percent_literally(conn):
    db.add_word(conn, "house", "hiša", "angleščina")
    assert db.list_words(conn, query="%") == []


# ---- US4: več jezikov ----

def test_filter_by_language(conn):
    db.add_word(conn, "house", "hiša", "angleščina")
    db.add_word(conn, "Haus", "hiša", "nemščina")
    assert [w["word"] for w in db.list_words(conn, language="nemščina")] == ["Haus"]
    assert db.list_languages(conn) == ["angleščina", "nemščina"]


# ---- US5: izvor ----

def test_filter_by_source(conn):
    db.add_word(conn, "wand", "palica", "angleščina", source_title="Harry Potter", source_kind="knjiga")
    db.add_word(conn, "house", "hiša", "angleščina", source_title="Friends", source_kind="film")
    result = db.list_words(conn, source_title="Harry Potter")
    assert [w["word"] for w in result] == ["wand"]
    assert result[0]["source_kind"] == "knjiga"


def test_invalid_source_kind_is_rejected(conn):
    with pytest.raises(ValueError):
        db.add_word(conn, "wand", "palica", "angleščina", source_title="X", source_kind="igra")


# ---- US6: kategorije ----

def test_filter_by_category(conn):
    db.add_word(conn, "house", "hiša", "angleščina", category="dom")
    db.add_word(conn, "dog", "pes", "angleščina", category="živali")
    assert [w["word"] for w in db.list_words(conn, category="živali")] == ["dog"]
    assert db.list_categories(conn) == ["dom", "živali"]


# ---- US15: pregled seznama ----

def test_list_shows_word_translation_language_and_source(conn):
    db.add_word(conn, "wand", "palica", "angleščina", source_title="Harry Potter", source_kind="knjiga")
    w = db.list_words(conn)[0]
    assert (w["word"], w["translation"], w["language"], w["source_title"]) == (
        "wand", "palica", "angleščina", "Harry Potter")


def test_empty_dictionary_returns_empty_list(conn):
    assert db.list_words(conn) == []
"""Testi za review.py (Leitnerjev sistem). Ustrezajo zgodbama US7 in US8."""
from datetime import date, timedelta

import pytest

import db
import review

DAY = date(2026, 12, 1)  # fiksen "današnji" datum, da so testi ponovljivi


@pytest.fixture
def conn():
    c = db.connect(":memory:")
    yield c
    c.close()


def _word(conn, word="house", language="angleščina"):
    return db.add_word(conn, word, "prevod-" + word, language)


def _row(conn, wid):
    return dict(conn.execute("SELECT * FROM words WHERE id = ?", (wid,)).fetchone())


# ---- US7: dnevno ponavljanje ----

def test_new_word_is_due_immediately(conn):
    wid = _word(conn)
    due = review.get_due_words(conn, today=date.today())
    assert [w["id"] for w in due] == [wid]


def test_no_due_words_returns_empty_list(conn):
    wid = _word(conn)
    review.record_answer(conn, wid, True, today=DAY)  # naslednje ponavljanje je čez 2 dni
    assert review.get_due_words(conn, today=DAY) == []


def test_word_becomes_due_when_date_is_reached(conn):
    wid = _word(conn)
    review.record_answer(conn, wid, True, today=DAY)  # stopnja 2, čez 2 dni
    assert review.get_due_words(conn, today=DAY + timedelta(days=1)) == []
    assert [w["id"] for w in review.get_due_words(conn, today=DAY + timedelta(days=2))] == [wid]


def test_due_words_ordered_by_level_lowest_first(conn):
    easy, hard = _word(conn, "easy"), _word(conn, "hard")
    for _ in range(3):  # easy zraste na stopnjo 4
        review.record_answer(conn, easy, True, today=DAY)
    later = DAY + timedelta(days=30)
    assert [w["id"] for w in review.get_due_words(conn, today=later)] == [hard, easy]


def test_due_words_respects_daily_limit(conn):
    for i in range(5):
        _word(conn, f"w{i}")
    assert len(review.get_due_words(conn, today=date.today(), limit=3)) == 3


def test_due_words_can_be_filtered_by_language(conn):
    _word(conn, "house", "angleščina")
    de = _word(conn, "Haus", "nemščina")
    assert [w["id"] for w in review.get_due_words(conn, today=date.today(), language="nemščina")] == [de]


# ---- US8: ocena odgovora in stopnja ----

def test_correct_answer_raises_level_and_sets_next_review(conn):
    wid = _word(conn)
    level, nxt = review.record_answer(conn, wid, True, today=DAY)
    assert level == 2
    assert nxt == (DAY + timedelta(days=review.INTERVAL_DAYS[2])).isoformat()
    assert _row(conn, wid)["level"] == 2


def test_level_never_exceeds_maximum(conn):
    wid = _word(conn)
    for _ in range(review.MAX_LEVEL + 3):
        review.record_answer(conn, wid, True, today=DAY)
    assert _row(conn, wid)["level"] == review.MAX_LEVEL


def test_wrong_answer_returns_word_to_level_one(conn):
    wid = _word(conn)
    for _ in range(3):
        review.record_answer(conn, wid, True, today=DAY)
    assert _row(conn, wid)["level"] == 4
    level, nxt = review.record_answer(conn, wid, False, today=DAY)
    assert level == 1
    assert nxt == (DAY + timedelta(days=review.INTERVAL_DAYS[1])).isoformat()


def test_wrong_answer_increases_wrong_count_correct_does_not(conn):
    wid = _word(conn)
    review.record_answer(conn, wid, False, today=DAY)
    review.record_answer(conn, wid, False, today=DAY)
    review.record_answer(conn, wid, True, today=DAY)
    assert _row(conn, wid)["wrong_count"] == 2


def test_answer_is_stored_in_reviews(conn):
    wid = _word(conn)
    review.record_answer(conn, wid, True, today=DAY)
    review.record_answer(conn, wid, False, today=DAY)
    rows = conn.execute("SELECT reviewed_at, correct FROM reviews WHERE word_id = ? ORDER BY id", (wid,)).fetchall()
    assert [(r["reviewed_at"], r["correct"]) for r in rows] == [(DAY.isoformat(), 1), (DAY.isoformat(), 0)]


def test_record_answer_for_missing_word_raises(conn):
    with pytest.raises(KeyError):
        review.record_answer(conn, 999, True, today=DAY)


def test_mastered_means_highest_level(conn):
    assert not review.is_mastered(review.MAX_LEVEL - 1)
    assert review.is_mastered(review.MAX_LEVEL)
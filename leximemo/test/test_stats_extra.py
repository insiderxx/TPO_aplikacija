"""Testi za answer_counts in level_distribution (dodatek k statistiki)."""
from datetime import date

import pytest

import db
import review
import stats

DAY = date(2026, 12, 10)  # fiksen "današnji" datum, da so testi ponovljivi


@pytest.fixture
def conn():
    c = db.connect(":memory:")
    yield c
    c.close()


def _word(conn, word, language="angleščina"):
    return db.add_word(conn, word, "prevod-" + word, language, today=DAY)


def test_answer_counts_empty(conn):
    assert stats.answer_counts(conn) == {"total": 0, "correct": 0, "percent": 0}


def test_answer_counts_correct_and_wrong(conn):
    a = _word(conn, "a")
    for ok in (True, True, True, False):
        review.record_answer(conn, a, ok, today=DAY)
    assert stats.answer_counts(conn) == {"total": 4, "correct": 3, "percent": 75}


def test_answer_counts_filtered_by_language(conn):
    en, de = _word(conn, "house"), _word(conn, "Haus", "nemščina")
    review.record_answer(conn, en, True, today=DAY)
    review.record_answer(conn, de, False, today=DAY)
    assert stats.answer_counts(conn, language="nemščina") == {"total": 1, "correct": 0, "percent": 0}


def test_level_distribution_counts_words_per_level(conn):
    a, b, _c = _word(conn, "a"), _word(conn, "b"), _word(conn, "c")
    review.record_answer(conn, a, True, today=DAY)           # stopnja 2
    review.record_answer(conn, b, True, today=DAY)
    review.record_answer(conn, b, True, today=DAY)           # stopnja 3
    assert stats.level_distribution(conn) == {1: 1, 2: 1, 3: 1, 4: 0, 5: 0}


def test_level_distribution_empty_has_all_levels_zero(conn):
    assert stats.level_distribution(conn) == {1: 0, 2: 0, 3: 0, 4: 0, 5: 0}


def test_level_distribution_filtered_by_language(conn):
    _word(conn, "house", "angleščina")
    _word(conn, "Haus", "nemščina")
    assert stats.level_distribution(conn, language="nemščina")[1] == 1

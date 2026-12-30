from datetime import date

import pytest

import db
import review
import stats

DAY = date(2026, 12, 10)  # fiksen datum, da so testi vedno enaki


@pytest.fixture
def conn():
    # baza samo v pomnilniku, po testu se pobrise
    c = db.connect(":memory:")
    yield c
    c.close()


def _word(conn, word, language="angleščina"):
    # pomozna funkcija: doda besedo z izmisljenim prevodom
    return db.add_word(conn, word, "prevod-" + word, language, today=DAY)


# besede po stopnjah

def test_level_distribution_empty_dictionary(conn):
    # brez besed so vse stopnje 0, vedno je vseh 5 kljucev
    assert stats.level_distribution(conn) == {1: 0, 2: 0, 3: 0, 4: 0, 5: 0}


def test_level_distribution_counts_words_per_level(conn):
    a, b, c = _word(conn, "a"), _word(conn, "b"), _word(conn, "c")
    # b gre na stopnjo 2, c na stopnjo 3, a ostane na 1
    review.record_answer(conn, b, True, today=DAY)
    review.record_answer(conn, c, True, today=DAY)
    review.record_answer(conn, c, True, today=DAY)
    assert stats.level_distribution(conn) == {1: 1, 2: 1, 3: 1, 4: 0, 5: 0}


def test_level_distribution_wrong_answer_resets_to_level_1(conn):
    a = _word(conn, "a")
    review.record_answer(conn, a, True, today=DAY)   # stopnja 2
    review.record_answer(conn, a, False, today=DAY)  # nazaj na 1
    assert stats.level_distribution(conn)[1] == 1


def test_level_distribution_filtered_by_language(conn):
    en = _word(conn, "house", "angleščina")
    _word(conn, "Haus", "nemščina")
    review.record_answer(conn, en, True, today=DAY)
    assert stats.level_distribution(conn, "angleščina") == {1: 0, 2: 1, 3: 0, 4: 0, 5: 0}
    assert stats.level_distribution(conn, "nemščina") == {1: 1, 2: 0, 3: 0, 4: 0, 5: 0}


# odgovori po jeziku

def test_answer_counts_filtered_by_language(conn):
    en = _word(conn, "house", "angleščina")
    de = _word(conn, "Haus", "nemščina")
    review.record_answer(conn, en, True, today=DAY)
    review.record_answer(conn, en, False, today=DAY)
    review.record_answer(conn, de, True, today=DAY)

    # vsi jeziki skupaj
    assert stats.answer_counts(conn)["total"] == 3
    # samo anglescina: 1 pravilen, 1 napacen
    en_counts = stats.answer_counts(conn, "angleščina")
    assert (en_counts["correct"], en_counts["wrong"], en_counts["percent"]) == (1, 1, 50)
    # samo nemscina: 1 pravilen
    assert stats.answer_counts(conn, "nemščina")["percent"] == 100


def test_answer_counts_for_language_without_answers(conn):
    _word(conn, "house", "angleščina")
    # brez odgovorov ne sme biti deljenja z 0
    assert stats.answer_counts(conn, "angleščina") == {
        "total": 0, "correct": 0, "wrong": 0, "percent": 0}


# aktivnost po jeziku

def test_daily_activity_filtered_by_language(conn):
    en = _word(conn, "house", "angleščina")
    de = _word(conn, "Haus", "nemščina")
    review.record_answer(conn, en, True, today=DAY)
    review.record_answer(conn, en, True, today=DAY)
    review.record_answer(conn, de, True, today=DAY)

    def last_day(language=None):
        # zadnji element seznama je vedno "danes" (= DAY)
        return stats.daily_activity(conn, 7, today=DAY, language=language)[-1]["count"]

    assert last_day() == 3
    assert last_day("angleščina") == 2
    assert last_day("nemščina") == 1

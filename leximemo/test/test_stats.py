"""Testi za stats.py. Ustrezajo zgodbam US11, US12, US13 in US14."""
from datetime import date, timedelta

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


def _master(conn, wid):
    """Pomožna funkcija: besedo pripelje do najvišje stopnje (z več pravilnimi odgovori)."""
    for _ in range(review.MAX_LEVEL):
        review.record_answer(conn, wid, True, today=DAY)


def _practice(conn, wid, day):
    """Pomožna funkcija: zabeleži en odgovor na določen dan (za serijo dni)."""
    review.record_answer(conn, wid, True, today=day)


# ---- US11: število besed in osvojene besede ----

def test_counts_total_and_mastered(conn):
    a, b, _c = _word(conn, "a"), _word(conn, "b"), _word(conn, "c")
    _master(conn, a)
    review.record_answer(conn, b, True, today=DAY)  # stopnja 2: še ni osvojena
    assert stats.word_counts(conn) == {"total": 3, "mastered": 1}


def test_counts_for_empty_dictionary_are_zero(conn):
    assert stats.word_counts(conn) == {"total": 0, "mastered": 0}


def test_counts_can_be_filtered_by_language(conn):
    _word(conn, "house", "angleščina")
    de = _word(conn, "Haus", "nemščina")
    _master(conn, de)
    assert stats.word_counts(conn, language="nemščina") == {"total": 1, "mastered": 1}
    assert stats.word_counts(conn, language="angleščina") == {"total": 1, "mastered": 0}


def test_word_falls_out_of_mastered_after_wrong_answer(conn):
    wid = _word(conn, "a")
    _master(conn, wid)
    review.record_answer(conn, wid, False, today=DAY)  # napaka: nazaj na stopnjo 1
    assert stats.word_counts(conn)["mastered"] == 0


# ---- US12: serija zaporednih dni ----

def test_streak_is_zero_without_any_practice(conn):
    assert stats.practice_streak(conn, today=DAY) == 0


def test_streak_counts_consecutive_days_up_to_today(conn):
    wid = _word(conn, "a")
    for back in (2, 1, 0):
        _practice(conn, wid, DAY - timedelta(days=back))
    assert stats.practice_streak(conn, today=DAY) == 3


def test_streak_still_alive_if_only_yesterday_was_practiced(conn):
    wid = _word(conn, "a")
    _practice(conn, wid, DAY - timedelta(days=2))
    _practice(conn, wid, DAY - timedelta(days=1))
    assert stats.practice_streak(conn, today=DAY) == 2  # danes še ni vadbe, a serija velja


def test_streak_resets_after_a_skipped_day(conn):
    wid = _word(conn, "a")
    _practice(conn, wid, DAY - timedelta(days=3))
    _practice(conn, wid, DAY - timedelta(days=2))
    # včeraj in danes ni vadbe -> serija je prekinjena
    assert stats.practice_streak(conn, today=DAY) == 0


def test_streak_counts_gap_inside_history_correctly(conn):
    wid = _word(conn, "a")
    _practice(conn, wid, DAY - timedelta(days=5))   # stara serija, ločena z vrzeljo
    _practice(conn, wid, DAY - timedelta(days=4))
    _practice(conn, wid, DAY - timedelta(days=1))
    _practice(conn, wid, DAY)
    assert stats.practice_streak(conn, today=DAY) == 2


def test_several_answers_on_same_day_count_once(conn):
    a, b = _word(conn, "a"), _word(conn, "b")
    _practice(conn, a, DAY)
    _practice(conn, b, DAY)
    _practice(conn, a, DAY)
    assert stats.practice_streak(conn, today=DAY) == 1


# ---- US13: najtežje besede ----

def test_hardest_words_sorted_by_mistakes_descending(conn):
    a, b, c = _word(conn, "a"), _word(conn, "b"), _word(conn, "c")
    for wid, mistakes in ((a, 1), (b, 3), (c, 2)):
        for _ in range(mistakes):
            review.record_answer(conn, wid, False, today=DAY)
    result = stats.hardest_words(conn)
    assert [w["word"] for w in result] == ["b", "c", "a"]
    assert [w["wrong_count"] for w in result] == [3, 2, 1]


def test_hardest_words_excludes_words_without_mistakes(conn):
    ok, bad = _word(conn, "ok"), _word(conn, "bad")
    review.record_answer(conn, ok, True, today=DAY)
    review.record_answer(conn, bad, False, today=DAY)
    assert [w["word"] for w in stats.hardest_words(conn)] == ["bad"]


def test_hardest_words_returns_only_ten_by_default(conn):
    for i in range(12):
        wid = _word(conn, f"w{i:02d}")
        review.record_answer(conn, wid, False, today=DAY)
    assert len(stats.hardest_words(conn)) == 10


def test_hardest_words_returns_all_if_fewer_than_limit(conn):
    wid = _word(conn, "a")
    review.record_answer(conn, wid, False, today=DAY)
    assert len(stats.hardest_words(conn)) == 1


def test_hardest_words_ties_are_sorted_alphabetically(conn):
    z, a = _word(conn, "zebra"), _word(conn, "apple")
    review.record_answer(conn, z, False, today=DAY)
    review.record_answer(conn, a, False, today=DAY)
    assert [w["word"] for w in stats.hardest_words(conn)] == ["apple", "zebra"]


def test_hardest_words_can_be_filtered_by_language(conn):
    en = _word(conn, "house", "angleščina")
    de = _word(conn, "Haus", "nemščina")
    review.record_answer(conn, en, False, today=DAY)
    review.record_answer(conn, de, False, today=DAY)
    assert [w["word"] for w in stats.hardest_words(conn, language="nemščina")] == ["Haus"]


# ---- US14: število besed za današnje ponavljanje ----

def test_count_due_words_counts_new_words(conn):
    _word(conn, "a")
    _word(conn, "b")
    assert stats.count_due_words(conn, today=DAY) == 2


def test_count_due_words_excludes_words_scheduled_for_later(conn):
    a, _b = _word(conn, "a"), _word(conn, "b")
    review.record_answer(conn, a, True, today=DAY)  # a je na vrsti šele čez 2 dni
    assert stats.count_due_words(conn, today=DAY) == 1
    assert stats.count_due_words(conn, today=DAY + timedelta(days=2)) == 2


def test_count_due_words_can_be_filtered_by_language(conn):
    _word(conn, "house", "angleščina")
    _word(conn, "Haus", "nemščina")
    assert stats.count_due_words(conn, today=DAY, language="nemščina") == 1


def test_count_due_words_is_not_limited_to_daily_limit(conn):
    for i in range(review.DEFAULT_DAILY_LIMIT + 5):
        _word(conn, f"w{i}")
    assert stats.count_due_words(conn, today=DAY) == review.DEFAULT_DAILY_LIMIT + 5
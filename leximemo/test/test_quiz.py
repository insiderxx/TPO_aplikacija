"""Testi za quiz.py. Ustrezajo zgodbama US9 (izbira prevoda) in US10 (vpisovanje)."""
import random

import pytest

import db
import quiz


@pytest.fixture
def conn():
    c = db.connect(":memory:")
    yield c
    c.close()


@pytest.fixture
def rng():
    # Fiksno seme: naključje je vsakič enako, zato so testi ponovljivi.
    return random.Random(1)


def _fill(conn, pairs, language="angleščina"):
    """Pomožna funkcija: v slovar doda več parov (beseda, prevod)."""
    for word, translation in pairs:
        db.add_word(conn, word, translation, language)


PAIRS = [("house", "hiša"), ("dog", "pes"), ("tree", "drevo"), ("water", "voda"), ("sun", "sonce")]


# ---- US9: kviz izbire prevoda ----

def test_choice_quiz_is_built_from_users_words(conn, rng):
    _fill(conn, PAIRS)
    questions = quiz.build_choice_quiz(conn, "angleščina", rng=rng)
    assert {q["prompt"] for q in questions} == {w for w, _ in PAIRS}


def test_choice_question_offers_several_options_including_correct_one(conn, rng):
    _fill(conn, PAIRS)
    for q in quiz.build_choice_quiz(conn, "angleščina", rng=rng):
        assert len(q["options"]) == quiz.DEFAULT_OPTIONS
        assert len(set(q["options"])) == len(q["options"])  # brez dvojnikov
        assert q["correct"] in q["options"]


def test_choice_quiz_respects_number_of_questions(conn, rng):
    _fill(conn, PAIRS)
    assert len(quiz.build_choice_quiz(conn, "angleščina", num_questions=3, rng=rng)) == 3


def test_choice_quiz_with_few_words_has_fewer_options(conn, rng):
    _fill(conn, PAIRS[:2])  # samo dve besedi: ena pravilna + ena napačna
    questions = quiz.build_choice_quiz(conn, "angleščina", rng=rng)
    assert all(len(q["options"]) == 2 for q in questions)


def test_choice_quiz_needs_at_least_two_words(conn, rng):
    _fill(conn, PAIRS[:1])
    with pytest.raises(quiz.NotEnoughWordsError):
        quiz.build_choice_quiz(conn, "angleščina", rng=rng)


def test_choice_quiz_only_uses_words_of_requested_language(conn, rng):
    _fill(conn, PAIRS)
    _fill(conn, [("Haus", "hiša2"), ("Hund", "pes2")], language="nemščina")
    for q in quiz.build_choice_quiz(conn, "angleščina", rng=rng):
        assert not any(o.endswith("2") for o in q["options"])


def test_choice_quiz_with_identical_translations_cannot_be_built(conn, rng):
    _fill(conn, [("big", "velik"), ("large", "velik")])  # enak prevod: ni napačnih odgovorov
    with pytest.raises(quiz.NotEnoughWordsError):
        quiz.build_choice_quiz(conn, "angleščina", rng=rng)


def test_check_choice_answer(conn, rng):
    _fill(conn, PAIRS)
    q = quiz.build_choice_quiz(conn, "angleščina", rng=rng)[0]
    wrong = next(o for o in q["options"] if o != q["correct"])
    assert quiz.check_choice_answer(q, q["correct"]) is True
    assert quiz.check_choice_answer(q, wrong) is False


# ---- US10: kviz vpisovanja ----

def test_typed_quiz_shows_translation_and_expects_word(conn, rng):
    _fill(conn, PAIRS)
    questions = quiz.build_typed_quiz(conn, "angleščina", rng=rng)
    assert {(q["prompt"], q["correct"]) for q in questions} == {(t, w) for w, t in PAIRS}


def test_typed_quiz_works_with_a_single_word(conn, rng):
    _fill(conn, PAIRS[:1])
    assert len(quiz.build_typed_quiz(conn, "angleščina", rng=rng)) == 1


def test_typed_quiz_with_empty_language_raises(conn, rng):
    with pytest.raises(quiz.NotEnoughWordsError):
        quiz.build_typed_quiz(conn, "angleščina", rng=rng)


@pytest.mark.parametrize("typed", ["house", "House", "  house  ", "HOUSE"])
def test_typed_answer_ignores_case_and_extra_spaces(typed):
    assert quiz.check_typed_answer({"correct": "house"}, typed) is True


@pytest.mark.parametrize("typed", ["hous", "houses", "", "dog"])
def test_typed_answer_wrong(typed):
    assert quiz.check_typed_answer({"correct": "house"}, typed) is False


def test_typed_answer_requires_correct_special_characters():
    assert quiz.check_typed_answer({"correct": "čaj"}, "ČAJ") is True   # velike črke so vseeno
    assert quiz.check_typed_answer({"correct": "čaj"}, "caj") is False  # strešica mora biti


def test_typed_answer_with_inner_spaces_is_normalized():
    assert quiz.check_typed_answer({"correct": "ice cream"}, "ice    cream") is True


# ---- Rezultat kviza ----

def test_score_counts_correct_answers():
    assert quiz.score([True, False, True, True]) == {"correct": 3, "total": 4, "percent": 75}


def test_score_of_empty_quiz_is_zero():
    assert quiz.score([]) == {"correct": 0, "total": 0, "percent": 0}
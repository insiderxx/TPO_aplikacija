# kvizi: pripravi vprasanja in preveri odgovore, prikaz je v app.py
# random rabimo za nakljucno izbiro vprasanj in napacnih odgovorov
import random

DEFAULT_OPTIONS = 4
DEFAULT_QUESTIONS = 10


# v slovarju je premalo besed za kviz (npr. za izbiro prevoda potrebujemo vsaj dve razlicni)
class NotEnoughWordsError(Exception):
    pass


# da se "Hisa", "hisa " in "HISA" stejejo enako ko preverjamo odgovor
def _normalize(text):
    return " ".join(text.split()).casefold()


def _words_in_language(conn, language):
    return conn.execute(
        "SELECT w.id, w.word, w.translation FROM words w"
        " JOIN languages l ON l.id = w.language_id"
        " WHERE l.name = ? ORDER BY w.id",
        (language,),
    ).fetchall()


# izbira pravega prevoda

# sestavi eno vprasanje izbire prevoda za dano besedo
def _build_choice_question(word_row, all_rows, num_options, rng):
    correct = word_row["translation"]

    # ne ponudimo dvakrat enakega prevoda: kljuc je normalizirano besedilo, zato se
    # "Hisa" in "hisa" stejeta za isti odgovor, Pravi prevod izlocimo ze na zacetku
    distractors = {}
    for row in all_rows:
        key = _normalize(row["translation"])
        if row["id"] != word_row["id"] and key != _normalize(correct):
            distractors[key] = row["translation"]

    if not distractors:
        raise NotEnoughWordsError("Za izbiro prevoda potrebujemo vsaj še eno besedo z drugačnim prevodom.")

    pool = list(distractors.values())
    wrong = rng.sample(pool, min(num_options - 1, len(pool)))

    options = wrong + [correct]
    rng.shuffle(options)

    return {
        "word_id": word_row["id"],
        "prompt": word_row["word"],   # to uporabnik vidi
        "options": options,           # to uporabnik izbira
        "correct": correct,           # to vmesnik NE sme pokazati pred odgovorom
    }


# pripravi kviz izbire prevoda iz uporabnikovih besed v danem jeziku
def build_choice_quiz(conn, language, num_questions=DEFAULT_QUESTIONS,
                      num_options=DEFAULT_OPTIONS, rng=None):
    # rng je za teste: z enakim seedom dobimo vsakic enako vrstni red
    rng = rng or random.Random()
    rows = _words_in_language(conn, language)
    if len(rows) < 2:
        raise NotEnoughWordsError("Za kviz izbire prevoda potrebujemo vsaj dve besedi v tem jeziku.")

    chosen = rng.sample(rows, min(num_questions, len(rows)))

    questions = []
    for row in chosen:
        try:
            questions.append(_build_choice_question(row, rows, num_options, rng))
        except NotEnoughWordsError:
            continue  # ce za to besedo ni napacnih odgovorov, jo preskocimo

    if not questions:
        raise NotEnoughWordsError("Besede imajo enake prevode, zato kviza ni mogoče sestaviti.")
    return questions


def check_choice_answer(question, chosen_option):
    return _normalize(chosen_option) == _normalize(question["correct"])


# vpisovanje besede

# pripravi kviz vpisovanja: uporabnik vidi prevod in mora vpisati besedo
def build_typed_quiz(conn, language, num_questions=DEFAULT_QUESTIONS, rng=None):
    rng = rng or random.Random()
    rows = _words_in_language(conn, language)
    if not rows:
        raise NotEnoughWordsError("V tem jeziku še ni nobene besede.")

    chosen = rng.sample(rows, min(num_questions, len(rows)))
    return [
        {
            "word_id": row["id"],
            "prompt": row["translation"],  # to uporabnik vidi
            "correct": row["word"],        # to mora vpisati
        }
        for row in chosen
    ]


# preveri odgovor pri vpisovanju (crke s stresicami morajo biti prave)
def check_typed_answer(question, typed):
    return _normalize(typed) == _normalize(question["correct"])


# iz seznama True/False naredi rezultat (stevilo, odstotek)
def score(results):
    total = len(results)
    correct = sum(1 for r in results if r)  # sestejemo, kolikokrat je bilo True
    percent = round(100 * correct / total) if total else 0  # pri 0 vprasanjih se izognemo deljenju z 0
    return {"correct": correct, "total": total, "percent": percent}
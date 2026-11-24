"""LexiMemo: kvizi (aktivnost A22, del brez vmesnika).

Dva kviza:
  1) Izbira prevoda (US9): uporabnik vidi besedo in izbere pravi prevod med več ponujenimi.
  2) Vpisovanje (US10): uporabnik vidi prevod in mora vpisati besedo.

Ta modul samo PRIPRAVI vprašanja in PREVERI odgovore. Prikaz na zaslonu bo naloga vmesnika.
Ko uporabnik odgovori, naj vmesnik pokliče review.record_answer(...), da se rezultat shrani
(stopnja besede se spremeni in odgovor pride v statistiko).
"""
import random

# Koliko ponujenih odgovorov je pri kvizu izbire (1 pravi + 3 napačni).
DEFAULT_OPTIONS = 4
# Koliko vprašanj ima kviz, če ni določeno drugače.
DEFAULT_QUESTIONS = 10


class NotEnoughWordsError(Exception):
    """V slovarju je premalo besed za kviz (npr. za izbiro prevoda potrebujemo vsaj dve različni)."""


def _normalize(text):
    """Pripravi besedilo za primerjavo odgovorov.

    - split() razdeli besedilo na besede in odstrani odvečne presledke (tudi na začetku in koncu),
      " ".join(...) jih spet sestavi z enim presledkom: "  big   house " -> "big house"
    - casefold() pretvori v male črke (deluje tudi za č, š, ž): "HIŠA" -> "hiša"
    """
    return " ".join(text.split()).casefold()


def _words_in_language(conn, language):
    """Vrne vrstice (id, word, translation) vseh besed v danem jeziku."""
    return conn.execute(
        "SELECT w.id, w.word, w.translation FROM words w"
        " JOIN languages l ON l.id = w.language_id"
        " WHERE l.name = ? ORDER BY w.id",
        (language,),
    ).fetchall()


# ---------------------------------------------------------------------------
# Kviz 1: izbira pravega prevoda (US9)
# ---------------------------------------------------------------------------

def _build_choice_question(word_row, all_rows, num_options, rng):
    """Sestavi eno vprašanje izbire prevoda za dano besedo.

    word_row: vrstica besede, za katero sprašujemo
    all_rows: vse besede v istem jeziku (iz njih vzamemo napačne odgovore)
    """
    correct = word_row["translation"]

    # Napačni odgovori so prevodi DRUGIH besed. Slovar (dict) uporabimo za to, da
    # ne ponudimo dvakrat enakega prevoda: ključ je normalizirano besedilo, zato se
    # "Hiša" in "hiša" štejeta za isti odgovor. Pravi prevod izločimo že na začetku.
    distractors = {}
    for row in all_rows:
        key = _normalize(row["translation"])
        if row["id"] != word_row["id"] and key != _normalize(correct):
            distractors[key] = row["translation"]

    if not distractors:
        raise NotEnoughWordsError("Za izbiro prevoda potrebujemo vsaj še eno besedo z drugačnim prevodom.")

    # Iz napačnih odgovorov naključno izberemo največ (num_options - 1).
    # rng.sample vzame naključne elemente brez ponavljanja.
    pool = list(distractors.values())
    wrong = rng.sample(pool, min(num_options - 1, len(pool)))

    # Pravi odgovor dodamo med napačne in jih premešamo, da pravi ni vedno na istem mestu.
    options = wrong + [correct]
    rng.shuffle(options)

    return {
        "word_id": word_row["id"],
        "prompt": word_row["word"],   # to uporabnik vidi
        "options": options,           # to uporabnik izbira
        "correct": correct,           # to vmesnik NE sme pokazati pred odgovorom
    }


def build_choice_quiz(conn, language, num_questions=DEFAULT_QUESTIONS,
                      num_options=DEFAULT_OPTIONS, rng=None):
    """Pripravi kviz izbire prevoda iz uporabnikovih besed v danem jeziku.

    Vrne seznam vprašanj. Če besed ni dovolj, sproži NotEnoughWordsError
    (vmesnik takrat pokaže obvestilo, da je treba dodati več besed).

    rng: generator naključnih števil. Navadno ga ne podamo; v testih podamo
    random.Random(1), da so rezultati vsakič enaki.
    """
    rng = rng or random.Random()
    rows = _words_in_language(conn, language)
    if len(rows) < 2:
        raise NotEnoughWordsError("Za kviz izbire prevoda potrebujemo vsaj dve besedi v tem jeziku.")

    # Naključno izberemo, katere besede bodo vprašanja (največ toliko, kolikor jih imamo).
    chosen = rng.sample(rows, min(num_questions, len(rows)))

    questions = []
    for row in chosen:
        try:
            questions.append(_build_choice_question(row, rows, num_options, rng))
        except NotEnoughWordsError:
            continue  # če za to besedo ni napačnih odgovorov, jo preskočimo

    if not questions:
        raise NotEnoughWordsError("Besede imajo enake prevode, zato kviza ni mogoče sestaviti.")
    return questions


def check_choice_answer(question, chosen_option):
    """Je izbrani odgovor pravilen? Primerjamo normalizirano besedilo."""
    return _normalize(chosen_option) == _normalize(question["correct"])


# ---------------------------------------------------------------------------
# Kviz 2: vpisovanje besede (US10)
# ---------------------------------------------------------------------------

def build_typed_quiz(conn, language, num_questions=DEFAULT_QUESTIONS, rng=None):
    """Pripravi kviz vpisovanja: uporabnik vidi prevod in mora vpisati besedo.

    Tu zadošča že ena beseda, ker ne ponujamo odgovorov. Če jezik nima besed,
    sproži NotEnoughWordsError.
    """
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


def check_typed_answer(question, typed):
    """Je vpisana beseda pravilna?

    Odvečni presledki in velike/male črke ne štejejo ("  House " je enako kot "house").
    Črke s strešicami (č, š, ž) pa morajo biti pravilne.
    """
    return _normalize(typed) == _normalize(question["correct"])


# ---------------------------------------------------------------------------
# Rezultat kviza
# ---------------------------------------------------------------------------

def score(results):
    """Povzetek kviza iz seznama True/False (po en element na vprašanje).

    Primer: score([True, False, True, True]) -> {"correct": 3, "total": 4, "percent": 75}
    """
    total = len(results)
    correct = sum(1 for r in results if r)  # seštejemo, kolikokrat je bilo True
    percent = round(100 * correct / total) if total else 0  # pri 0 vprašanjih se izognemo deljenju z 0
    return {"correct": correct, "total": total, "percent": percent}
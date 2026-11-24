"""LexiMemo: ponavljanje po Leitnerjevem sistemu (aktivnost A22, del brez vmesnika).

Pravila:
- Vsaka beseda ima stopnjo znanja od 1 do MAX_LEVEL (nova beseda začne na 1).
- Pravilen odgovor: stopnja +1 (največ MAX_LEVEL), naslednje ponavljanje je čez toliko dni,
  kolikor določa nova stopnja.
- Napačen odgovor: stopnja nazaj na 1, napake besede se povečajo za 1.
- Beseda na najvišji stopnji se šteje za "osvojeno" (za statistiko v A23).
"""
from datetime import date, timedelta

MAX_LEVEL = 5

# Razmik do naslednjega ponavljanja (v dnevih) glede na stopnjo.
# To je predlog; skupina ga lahko spremeni, ne da bi se spremenilo ostalo.
INTERVAL_DAYS = {1: 1, 2: 2, 3: 4, 4: 7, 5: 14}

DEFAULT_DAILY_LIMIT = 20  # koliko besed največ pokaže dnevna vaja


def is_mastered(level):
    """Beseda je osvojena, ko doseže najvišjo stopnjo."""
    return level >= MAX_LEVEL


def get_due_words(conn, today=None, language=None, limit=DEFAULT_DAILY_LIMIT):
    """Besede za današnje ponavljanje (US7): tiste, ki jim je datum ponavljanja danes ali že mimo.
    Najprej pridejo besede z nižjo stopnjo (težje), nato tiste, ki čakajo najdlje.
    Če ni nobene, vrne prazen seznam (vmesnik pokaže obvestilo)."""
    today = (today or date.today()).isoformat()
    sql = (
        "SELECT w.id, w.word, w.translation, w.example, l.name AS language, w.level, w.next_review"
        " FROM words w JOIN languages l ON l.id = w.language_id"
        " WHERE w.next_review <= ?"
    )
    params = [today]
    if language:
        sql += " AND l.name = ?"
        params.append(language)
    sql += " ORDER BY w.level ASC, w.next_review ASC, w.id ASC LIMIT ?"
    params.append(limit)
    return [dict(r) for r in conn.execute(sql, params).fetchall()]


def record_answer(conn, word_id, correct, today=None):
    """Zabeleži odgovor na besedo (US8): posodobi stopnjo in datum naslednjega ponavljanja
    ter shrani rezultat vaje. Vrne novo stopnjo in datum."""
    today = today or date.today()
    row = conn.execute("SELECT level FROM words WHERE id = ?", (word_id,)).fetchone()
    if row is None:
        raise KeyError(f"Beseda z id {word_id} ne obstaja.")

    if correct:
        new_level = min(row["level"] + 1, MAX_LEVEL)
        conn.execute("UPDATE words SET level = ?, next_review = ? WHERE id = ?",
                     (new_level, (today + timedelta(days=INTERVAL_DAYS[new_level])).isoformat(), word_id))
    else:
        new_level = 1
        conn.execute("UPDATE words SET level = 1, next_review = ?, wrong_count = wrong_count + 1 WHERE id = ?",
                     ((today + timedelta(days=INTERVAL_DAYS[1])).isoformat(), word_id))

    conn.execute("INSERT INTO reviews (word_id, reviewed_at, correct) VALUES (?, ?, ?)",
                 (word_id, today.isoformat(), 1 if correct else 0))
    conn.commit()
    next_review = conn.execute("SELECT next_review FROM words WHERE id = ?", (word_id,)).fetchone()["next_review"]
    return new_level, next_review
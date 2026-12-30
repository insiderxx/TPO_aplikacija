# ponavljanje po leitnerju: stopnje 1-5, pravilen odgovor gre gor, napacen nazaj na 1
# timedelta rabimo za racunanje datuma naslednjega ponavljanja (danes + n dni)
from datetime import date, timedelta

MAX_LEVEL = 5

# stopnja -> koliko dni cakamo do naslednjega ponavljanja
INTERVAL_DAYS = {1: 1, 2: 2, 3: 4, 4: 7, 5: 14}

# vec kot toliko besed na dan ne pokaze, da ne postane preveliko
DEFAULT_DAILY_LIMIT = 20  # koliko besed najvec pokaze dnevna vaja


def is_mastered(level):
    return level >= MAX_LEVEL


# besede za danasnje ponavljanje : tiste, ki jim je datum ponavljanja danes ali ze mimo
def get_due_words(conn, today=None, language=None, limit=DEFAULT_DAILY_LIMIT):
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
    # najprej tezje besede (nizka stopnja), potem tiste ki cakajo najdlje
    sql += " ORDER BY w.level ASC, w.next_review ASC, w.id ASC LIMIT ?"
    params.append(limit)
    return [dict(r) for r in conn.execute(sql, params).fetchall()]


# shrani odgovor: premakne besedo gor/dol po stopnjah in zapise v reviews (za statistiko)
def record_answer(conn, word_id, correct, today=None):
    today = today or date.today()
    row = conn.execute("SELECT level FROM words WHERE id = ?", (word_id,)).fetchone()
    if row is None:
        raise KeyError(f"Beseda z id {word_id} ne obstaja.")

    if correct:
        new_level = min(row["level"] + 1, MAX_LEVEL)
        conn.execute("UPDATE words SET level = ?, next_review = ? WHERE id = ?",
                     (new_level, (today + timedelta(days=INTERVAL_DAYS[new_level])).isoformat(), word_id))
    # narobe: nazaj na 1 in dodamo napako (za najtezje besede)
    else:
        new_level = 1
        conn.execute("UPDATE words SET level = 1, next_review = ?, wrong_count = wrong_count + 1 WHERE id = ?",
                     ((today + timedelta(days=INTERVAL_DAYS[1])).isoformat(), word_id))

    conn.execute("INSERT INTO reviews (word_id, reviewed_at, correct) VALUES (?, ?, ?)",
                 (word_id, today.isoformat(), 1 if correct else 0))
    conn.commit()
    next_review = conn.execute("SELECT next_review FROM words WHERE id = ?", (word_id,)).fetchone()["next_review"]
    return new_level, next_review
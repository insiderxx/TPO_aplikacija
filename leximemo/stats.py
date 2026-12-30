# statistika: stevila iz baze, prikaz je v app.py
from datetime import date, timedelta

import review  # od tam vzamemo MAX_LEVEL: beseda je osvojena, ko doseze najvisjo stopnjo

HARDEST_LIMIT = 10


# vrne koliko besed imas in koliko jih je osvojenih
def word_counts(conn, language=None):
    sql = (
        "SELECT COUNT(*) AS total,"
        # SUM(...) sesteje, koliko besed ima stopnjo >= najvisja, Pogoj v SQL vrne 1 ali 0
        " COALESCE(SUM(w.level >= ?), 0) AS mastered"
        " FROM words w JOIN languages l ON l.id = w.language_id WHERE 1 = 1"
    )
    params = [review.MAX_LEVEL]
    if language:
        sql += " AND l.name = ?"
        params.append(language)

    row = conn.execute(sql, params).fetchone()
    return {"total": row["total"], "mastered": row["mastered"]}


# racuna serijo dni zapored, ko si vadil
def practice_streak(conn, today=None):
    today = today or date.today()

    rows = conn.execute("SELECT DISTINCT reviewed_at FROM reviews").fetchall()
    practiced_days = {date.fromisoformat(r["reviewed_at"]) for r in rows}

    if today in practiced_days:
        day = today
    elif (today - timedelta(days=1)) in practiced_days:
        day = today - timedelta(days=1)
    else:
        return 0  # serija je prekinjena

    # stejemo, koliko zaporednih dni nazaj je v mnozici, Ko naletimo na dan brez vadbe, se ustavimo
    streak = 0
    while day in practiced_days:
        streak += 1
        day -= timedelta(days=1)
    return streak


# besede kjer si naredil najvec napak
def hardest_words(conn, limit=HARDEST_LIMIT, language=None):
    sql = (
        "SELECT w.id, w.word, w.translation, l.name AS language, w.wrong_count"
        " FROM words w JOIN languages l ON l.id = w.language_id"
        " WHERE w.wrong_count > 0"
    )
    params = []
    if language:
        sql += " AND l.name = ?"
        params.append(language)
    # ORDER BY wrong_count DESC: najvec napak prve, LIMIT: najvec toliko vrstic
    sql += " ORDER BY w.wrong_count DESC, w.word ASC LIMIT ?"
    params.append(limit)
    return [dict(r) for r in conn.execute(sql, params).fetchall()]


# koliko besed je danes na vrsti (za domaci zaslon)
def count_due_words(conn, today=None, language=None):
    today = (today or date.today()).isoformat()  # v bazi so datumi shranjeni kot besedilo YYYY-MM-DD
    sql = (
        "SELECT COUNT(*) AS n FROM words w JOIN languages l ON l.id = w.language_id"
        " WHERE w.next_review <= ?"
    )
    params = [today]
    if language:
        sql += " AND l.name = ?"
        params.append(language)
    return conn.execute(sql, params).fetchone()["n"]

# vrne stevilo odgovorov za vsak dan izbranega obdobja
def daily_activity(conn, days=7, today=None, language=None):

    today = today or date.today()
    start = today - timedelta(days=days - 1)

    # osnovni sql: reviews se veze na words, ker jezik ni v reviews ampak pri besedi
    sql = (
        "SELECT r.reviewed_at, COUNT(*) AS n"
        " FROM reviews r"
        " JOIN words w ON w.id = r.word_id"
        " JOIN languages l ON l.id = w.language_id"
        " WHERE r.reviewed_at BETWEEN ? AND ?"
    )
    params = [start.isoformat(), today.isoformat()]

    # ce je izbran jezik, dodamo se ta pogoj (sicer pustimo vse jezike)
    if language:
        sql += " AND l.name = ?"
        params.append(language)

    sql += " GROUP BY r.reviewed_at"
    rows = conn.execute(sql, params).fetchall()

    counts = {
        row["reviewed_at"]: row["n"]
        for row in rows
    }

    activity = []

    for i in range(days):
        day = start + timedelta(days=i)

        activity.append({
            "label": day.strftime("%d.%m."),
            "count": counts.get(day.isoformat(), 0)
        })

    return activity


# vrne stevilo pravilnih in napacnih odgovorov (po zelji samo za en jezik)
def answer_counts(conn, language=None):

    sql = (
        "SELECT COUNT(*) AS total,"
        " COALESCE(SUM(r.correct), 0) AS correct"
        " FROM reviews r"
        " JOIN words w ON w.id = r.word_id"
        " JOIN languages l ON l.id = w.language_id"
        " WHERE 1 = 1"
    )
    params = []
    if language:
        sql += " AND l.name = ?"
        params.append(language)

    row = conn.execute(sql, params).fetchone()

    total = row["total"]
    correct = row["correct"]

    return {
        "total": total,
        "correct": correct,
        "wrong": total - correct,
        # pazi: ce ni odgovorov, ne delimo z 0
        "percent": round(correct / total * 100)
                   if total else 0
    }


# koliko besed je na posamezni stopnji (1 do MAX_LEVEL)
def level_distribution(conn, language=None):
    result = {level: 0 for level in range(1, review.MAX_LEVEL + 1)}

    sql = (
        "SELECT w.level AS level, COUNT(*) AS n"
        " FROM words w JOIN languages l ON l.id = w.language_id"
        " WHERE 1 = 1"
    )
    params = []
    if language:
        sql += " AND l.name = ?"
        params.append(language)
    sql += " GROUP BY w.level"

    for row in conn.execute(sql, params).fetchall():
        # varnost: ce bi bila v bazi stopnja izven 1..MAX, je ne stejemo
        if row["level"] in result:
            result[row["level"]] = row["n"]

    return result

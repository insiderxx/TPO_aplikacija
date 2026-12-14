"""LexiMemo: statistika napredka (aktivnost A23, del brez vmesnika).

Funkcije v tem modulu samo IZRAČUNAJO številke iz baze. Prikaz na zaslonu je naloga vmesnika.

Pokrivajo zgodbe:
  US11: število besed in število osvojenih besed      -> word_counts
  US12: serija zaporednih dni vadbe                   -> practice_streak
  US13: najtežje besede (največ napak)                -> hardest_words
  US14: število besed za današnje ponavljanje         -> count_due_words
"""
from datetime import date, timedelta

import review  # od tam vzamemo MAX_LEVEL: beseda je osvojena, ko doseže najvišjo stopnjo

# Koliko najtežjih besed pokažemo (US13).
HARDEST_LIMIT = 10


def word_counts(conn, language=None):
    """Vrne skupno število besed in število osvojenih besed (US11).

    Če podamo jezik, štejemo samo besede v tem jeziku; sicer vse.
    Primer rezultata: {"total": 40, "mastered": 12}
    """
    # Osnovni SQL: štejemo vrstice v tabeli words. Jezik je v ločeni tabeli (languages),
    # zato tabeli povežemo (JOIN) čez language_id.
    sql = (
        "SELECT COUNT(*) AS total,"
        # SUM(...) sešteje, koliko besed ima stopnjo >= najvišja. Pogoj v SQL vrne 1 ali 0.
        " COALESCE(SUM(w.level >= ?), 0) AS mastered"
        " FROM words w JOIN languages l ON l.id = w.language_id WHERE 1 = 1"
    )
    params = [review.MAX_LEVEL]
    if language:
        sql += " AND l.name = ?"
        params.append(language)

    row = conn.execute(sql, params).fetchone()
    # COALESCE(..., 0) zgoraj poskrbi, da pri praznem slovarju dobimo 0 in ne None.
    return {"total": row["total"], "mastered": row["mastered"]}


def practice_streak(conn, today=None):
    """Serija zaporednih dni vadbe (US12).

    Pravila:
      - Dan se šteje kot "vadil si", če je ta dan vsaj en zapis v tabeli reviews.
        Če si ta dan odgovoril na 20 besed, se dan vseeno šteje samo enkrat.
      - Če si vadil danes, štejemo nazaj od danes.
      - Če danes še nisi vadil, a si včeraj, serija še velja (današnji dan še ni mimo)
        in štejemo nazaj od včeraj.
      - Če nisi vadil niti danes niti včeraj, je serija 0 (dan je bil izpuščen).
    """
    today = today or date.today()

    # DISTINCT: vsak datum samo enkrat. Datume pretvorimo iz besedila v date objekte,
    # nato jih shranimo v množico (set), ker je v njej iskanje "ali je ta dan notri" hitro.
    rows = conn.execute("SELECT DISTINCT reviewed_at FROM reviews").fetchall()
    practiced_days = {date.fromisoformat(r["reviewed_at"]) for r in rows}

    # Določimo, od kje začnemo šteti nazaj.
    if today in practiced_days:
        day = today
    elif (today - timedelta(days=1)) in practiced_days:
        day = today - timedelta(days=1)
    else:
        return 0  # serija je prekinjena

    # Štejemo, koliko zaporednih dni nazaj je v množici. Ko naletimo na dan brez vadbe, se ustavimo.
    streak = 0
    while day in practiced_days:
        streak += 1
        day -= timedelta(days=1)
    return streak


def hardest_words(conn, limit=HARDEST_LIMIT, language=None):
    """Najtežje besede: tiste z največ napakami (US13), od največ do najmanj napak.

    - Vključimo samo besede, pri katerih je bila vsaj ena napaka (beseda brez napak ni težka).
    - Če je takih besed manj kot limit, vrnemo vse.
    - Pri enakem številu napak so besede razvrščene po abecedi, da je vrstni red vedno enak.
    """
    sql = (
        "SELECT w.id, w.word, w.translation, l.name AS language, w.wrong_count"
        " FROM words w JOIN languages l ON l.id = w.language_id"
        " WHERE w.wrong_count > 0"
    )
    params = []
    if language:
        sql += " AND l.name = ?"
        params.append(language)
    # ORDER BY wrong_count DESC: največ napak prve. LIMIT: največ toliko vrstic.
    sql += " ORDER BY w.wrong_count DESC, w.word ASC LIMIT ?"
    params.append(limit)
    return [dict(r) for r in conn.execute(sql, params).fetchall()]


def count_due_words(conn, today=None, language=None):
    """Koliko besed čaka na ponavljanje danes (US14, domači zaslon).

    To je skupno število besed, ki so na vrsti. Dnevna vaja (review.get_due_words)
    jih pokaže največ review.DEFAULT_DAILY_LIMIT, zato lahko vmesnik pokaže
    min(count_due_words(...), review.DEFAULT_DAILY_LIMIT).
    """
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

def daily_activity(conn, days=7, today=None):
    """Vrne število odgovorov za vsak dan izbranega obdobja."""

    today = today or date.today()
    start = today - timedelta(days=days - 1)

    rows = conn.execute(
        """
        SELECT reviewed_at, COUNT(*) AS n
        FROM reviews
        WHERE reviewed_at BETWEEN ? AND ?
        GROUP BY reviewed_at
        """,
        (start.isoformat(), today.isoformat())
    ).fetchall()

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


def answer_counts(conn):
    """Vrne število pravilnih in napačnih odgovorov."""

    row = conn.execute(
        """
        SELECT
            COUNT(*) AS total,
            COALESCE(SUM(correct), 0) AS correct
        FROM reviews
        """
    ).fetchone()

    total = row["total"]
    correct = row["correct"]

    return {
        "total": total,
        "correct": correct,
        "wrong": total - correct,
        "percent": round(correct / total * 100)
                   if total else 0
    }
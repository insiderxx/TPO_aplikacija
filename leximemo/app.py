from flask import Flask, render_template, request, redirect, url_for, abort, session, g
from pathlib import Path
from contextlib import closing
from datetime import date

import db
import stats
import review
import quiz
import secrets
import accounts

app = Flask(__name__)

# mapa instance = tu se hranijo vsi podatki (baze, kljuc). ni v gitu!
DATA_DIR = Path(app.instance_path)
DATA_DIR.mkdir(parents=True, exist_ok=True)

USERS_DIR = DATA_DIR / "users"
USERS_DIR.mkdir(exist_ok=True)

ACCOUNTS_DATABASE = DATA_DIR / "users.db"

# skrivni kljuc za podpis piskotkov. ce bi se menjal ob vsakem zagonu, bi se vsi odjavili
SECRET_FILE = DATA_DIR / "secret.key"

if not SECRET_FILE.exists():
    SECRET_FILE.write_bytes(secrets.token_bytes(32))

app.secret_key = SECRET_FILE.read_bytes()

# varnostne nastavitve piskotka: HTTPONLY = JavaScript ne more do njega, SAMESITE = ne posilja se z drugih strani
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax"
)

# pravilno sklanjanje glede na stevilo n
@app.template_filter("sl")
def slovenian_plural(n, one, two, few, many):
    n = int(n)
    rest = n % 100          # npr. 101 -> 1, 112 -> 12

    if rest == 1:
        return one          # 1 beseda
    if rest == 2:
        return two          # 2 besedi
    if rest in (3, 4):
        return few          # 3 besede
    return many             # 0, 5, 6 ... besed
# trenutni kvizi, za vsak kviz en zapis. samo v pomnilniku, ob ponovnem zagonu se pobrisejo
quiz_sessions = {}

@app.template_global()
def csrf_token():

    # csrf zascita: vsak obrazec poslje skrit zeton, da nam ne more nekdo drug poslat zahtevka v tvojem imenu
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(32)

    return session["csrf_token"]


# tole se izvede pred VSAKIM zahtevkom (preveri prijavo in csrf)
@app.before_request
def protect_pages():

    user_id = session.get("user_id")

    g.user = (
        accounts.get_user(ACCOUNTS_DATABASE, user_id)
        if user_id is not None
        else None
    )

    if request.method == "POST":

        expected = session.get("csrf_token", "")
        received = request.form.get("csrf_token", "")

        if not expected or not secrets.compare_digest(
            expected.encode(), received.encode()
        ):
            abort(400)

    public_pages = (
        "index", "login", "register", "static"
    )

    if (
        request.endpoint is not None
        and request.endpoint not in public_pages
        and g.user is None
    ):
        return redirect(url_for("login"))


# vrne pot do baze trenutnega userja
def user_database():
    if g.user is None:
        abort(401)

    return USERS_DIR / f"{g.user['id']}.db"


@app.route("/")
# uvodna stran
def index():
    return render_template("intro.html")


@app.route("/home")
# domaca stran: stevilo besed, serija dni, besede za danes
def home():
    with closing(db.connect(user_database())) as conn:
        counts = stats.word_counts(conn)
        streak = stats.practice_streak(conn)
        due_words = stats.count_due_words(conn)

    return render_template(
        "home.html",
        total_words=counts["total"],
        mastered_words=counts["mastered"],
        streak=streak,
        due_words=due_words
    )

@app.route("/dictionary", methods=["GET", "POST"])
# slovar: izpis besed, iskanje, filtri in dodajanje nove besede
def dictionary():
    error = None

    query = request.args.get("query", "")
    language = request.args.get("language", "")
    category = request.args.get("category", "")
    source_title = request.args.get("source_title", "")
    source_kind = request.args.get("source_kind", "")

    with closing(db.connect(user_database())) as conn:

        if request.method == "POST":
            try:
                db.add_word(
                    conn,
                    word=request.form.get("word"),
                    translation=request.form.get("translation"),
                    language=request.form.get("language"),
                    example=request.form.get("example"),
                    category=request.form.get("category"),
                    source_title=request.form.get("source_title"),
                    source_kind=request.form.get("source_kind")
                )

                return redirect(url_for("dictionary"))

            # napacen vnos ali beseda ze obstaja -> pokazemo napako v obrazcu (ne sesujemo strani)
            except (ValueError, db.DuplicateWordError) as e:
                conn.rollback()
                error = str(e)

        words = db.list_words(
            conn,
            query=query,
            language=language,
            category=category,
            source_title=source_title
        )

        # vrsto izvora (knjiga/film) filtriramo tukaj v pythonu
        if source_kind:
            words = [
                word for word in words
                if word["source_kind"] == source_kind
            ]

        languages = db.list_languages(conn)
        categories = db.list_categories(conn)

        sources = sorted({
            source["title"]
            for source in db.list_sources(conn)
        })

    return render_template(
        "dictionary.html",
        words=words,
        query=query,
        error=error,
        languages=languages,
        categories=categories,
        sources=sources,
        selected_language=language,
        selected_category=category,
        selected_source=source_title,
        selected_kind=source_kind
    )

@app.route("/dictionary/edit/<int:word_id>", methods=["GET", "POST"])
# urejanje ene besede (stran z obrazcem)
def edit_word(word_id):
    error = None

    with closing(db.connect(user_database())) as conn:
        words = db.list_words(conn)

        word = next(
            (w for w in words if w["id"] == word_id),
            None
        )

        if word is None:
            abort(404)

        if request.method == "POST":
            try:
                db.update_word(
                    conn,
                    word_id,
                    word = request.form.get("word"),
                    translation = request.form.get("translation"),
                    example = request.form.get("example"),
                    category = request.form.get("category"),
                    source_title = request.form.get("source_title"),
                    source_kind = request.form.get("source_kind")
                )

                return redirect(url_for("dictionary"))

            except (ValueError, db.DuplicateWordError) as e:
                conn.rollback()
                error = str(e)
                word.update(request.form.to_dict())

            except KeyError:
                abort(404)

        return render_template(
            "edit_word.html",
            word = word,
            error = error
        )

@app.route("/dictionary/delete/<int:word_id>", methods=["POST"])
# brisanje besede (samo POST, da je ne zbrise slucajno link)
def delete_word(word_id):

    with closing(db.connect(user_database())) as conn:
        try:
            db.delete_word(conn, word_id)
        except KeyError:
            abort(404)

    return redirect(url_for("dictionary"))

@app.route("/review", methods=["GET", "POST"])
# dnevno ponavljanje: pokaze eno besedo naenkrat
def daily_review():
    today = date.today()

    with closing(db.connect(user_database())) as conn:

        reviewed_today = conn.execute(
            """
            SELECT COUNT(DISTINCT word_id) AS n
            FROM reviews
            WHERE reviewed_at = ?
            """,
            (today.isoformat(),)
        ).fetchone()["n"]

        remaining = max(
            0,
            review.DEFAULT_DAILY_LIMIT - reviewed_today
        )

        words = review.get_due_words(
            conn,
            today=today,
            limit=remaining
        )

        current_word = words[0] if words else None

        if request.method == "POST":

            word_id = request.form.get("word_id", type=int)
            answer = request.form.get("answer")

            if answer not in ("correct", "wrong"):
                abort(400)

            # ce odgovor ni za trenutno besedo (npr. dvojni klik), ga ignoriramo
            if current_word is None or current_word["id"] != word_id:
                return redirect(url_for("daily_review"))

            review.record_answer(
                conn,
                word_id,
                correct=(answer == "correct"),
                today=today
            )

            return redirect(url_for("daily_review"))

    return render_template(
        "review.html",
        word=current_word,
        reviewed_today=reviewed_today,
        daily_limit=review.DEFAULT_DAILY_LIMIT,
        remaining=len(words)
    )

@app.route("/quiz", methods=["GET", "POST"])
# kvizi: izbira prevoda ali vpisovanje. stanje kviza je v quiz_sessions
def quiz_page():

    token = session.get("quiz_token")
    state = quiz_sessions.get(token)
    error = None

    with closing(db.connect(user_database())) as conn:

        languages = db.list_languages(conn)

        if request.method == "POST":

            # kaj je uporabnik naredil: zacel kviz (choice/typed), odgovoril (answer) ali ponastavil (reset)
            action = request.form.get("action")

            if action in ("choice", "typed"):

                language = request.form.get("language")

                try:
                    if action == "choice":
                        questions = quiz.build_choice_quiz(
                            conn, language
                        )
                    else:
                        questions = quiz.build_typed_quiz(
                            conn, language
                        )

                    quiz_sessions.pop(token, None)

                    token = secrets.token_hex(16)
                    session["quiz_token"] = token

                    quiz_sessions[token] = {
                        "mode": action,
                        "language": language,
                        "questions": questions,
                        "results": [],
                        "feedback": None
                    }

                    return redirect(url_for("quiz_page"))

                except quiz.NotEnoughWordsError as e:
                    error = str(e)
                    state = None

            elif action == "answer":

                if state is None:
                    return redirect(url_for("quiz_page"))

                index = len(state["results"])

                submitted_index = request.form.get(
                    "question_index", type=int
                )

                if (
                    index >= len(state["questions"])
                    # ce se vprasanje ne ujema (npr. osvezitev strani), ne stejemo dvakrat
                    or submitted_index != index
                ):
                    return redirect(url_for("quiz_page"))

                question = state["questions"][index]
                answer = request.form.get("answer", "")

                if state["mode"] == "choice":

                    if answer not in question["options"]:
                        abort(400)

                    correct = quiz.check_choice_answer(
                        question, answer
                    )

                else:
                    correct = quiz.check_typed_answer(
                        question, answer
                    )

                try:
                    review.record_answer(
                        conn,
                        question["word_id"],
                        correct=correct
                    )

                except KeyError:
                    quiz_sessions.pop(token, None)
                    session.pop("quiz_token", None)

                    return redirect(url_for("quiz_page"))

                state["results"].append(correct)

                state["feedback"] = {
                    "correct": correct,
                    "answer": question["correct"]
                }

                return redirect(url_for("quiz_page"))

            elif action == "reset":

                quiz_sessions.pop(token, None)
                session.pop("quiz_token", None)

                return redirect(url_for("quiz_page"))

            else:
                abort(400)

    question = None
    result = None
    index = 0

    if state:

        index = len(state["results"])

        if index < len(state["questions"]):
            question = state["questions"][index]
        else:
            result = quiz.score(state["results"])

    return render_template(
        "quiz.html",
        languages=languages,
        state=state,
        question=question,
        result=result,
        index=index,
        error=error
    )

@app.route("/statistics")
# statistika: graf aktivnosti, napredek, uspesnost, besede po stopnjah in najtezje besede
def statistics_page():

    period = request.args.get("period", "week")

    if period not in ("week", "month"):
        period = "week"

    days = 30 if period == "month" else 7

    with closing(db.connect(user_database())) as conn:

        languages = db.list_languages(conn)
        language = request.args.get("language", "")

        # ce nekdo vpise jezik, ki ga ni, ga ignoriramo (da ne dobimo praznih statistik)
        if language not in languages:
            language = ""

        counts = stats.word_counts(conn, language or None)
        # serija dni je skupna (vadba nasploh), zato je ne filtriramo
        streak = stats.practice_streak(conn)
        hardest = stats.hardest_words(conn, language=language or None)
        due_words = stats.count_due_words(conn, language=language or None)

        activity = stats.daily_activity(conn, days, language=language or None)
        answers = stats.answer_counts(conn, language or None)
        levels = stats.level_distribution(conn, language or None)

    total = counts["total"]
    mastered = counts["mastered"]

    progress = round(mastered / total * 100) if total else 0

    reviewed = sum(day["count"] for day in activity)

    max_activity = max(
        (day["count"] for day in activity),
        default=0
    ) or 1

    # za stolpce "besede po stopnjah": najvisji stolpec = 100 % visine
    max_level_count = max(levels.values(), default=0) or 1

    return render_template(
        "statistics.html",
        period=period,
        total=total,
        mastered=mastered,
        progress=progress,
        streak=streak,
        hardest=hardest,
        due_words=due_words,
        activity=activity,
        reviewed=reviewed,
        max_activity=max_activity,
        answers=answers,
        languages=languages,
        selected_language=language,
        levels=levels,
        max_level_count=max_level_count
    )

# pobrise prijavo in morebitni kviz
def clear_login_session():

    quiz_sessions.pop(session.get("quiz_token"), None)
    session.clear()


@app.route("/register", methods=["GET", "POST"])
# registracija novega uporabnika
def register():

    error = None

    if g.user:
        return redirect(url_for("home"))

    if request.method == "POST":

        username = request.form.get("username", "")
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")

        try:

            if password != confirm:
                raise ValueError("Gesli se ne ujemata.")

            user_id = accounts.register_user(
                ACCOUNTS_DATABASE,
                username,
                password
            )

            clear_login_session()
            session["user_id"] = user_id

            return redirect(url_for("home"))

        except ValueError as e:
            error = str(e)

    return render_template(
        "auth.html",
        mode="register",
        error=error
    )


@app.route("/login", methods=["GET", "POST"])
# prijava
def login():

    error = None

    if g.user:
        return redirect(url_for("home"))

    if request.method == "POST":

        username = request.form.get("username", "")
        password = request.form.get("password", "")

        user_id = accounts.authenticate(
            ACCOUNTS_DATABASE,
            username,
            password
        )

        if user_id is not None:

            clear_login_session()
            session["user_id"] = user_id

            return redirect(url_for("home"))

        # ne povemo ali je narobe ime ali geslo (varnost)
        error = "Napačno uporabniško ime ali geslo."

    return render_template(
        "auth.html",
        mode="login",
        error=error
    )


@app.route("/logout", methods=["POST"])
# odjava (POST, da jo ne sprozi kaksen link)
def logout():

    clear_login_session()

    return redirect(url_for("login"))


@app.route("/profile")
# profil uporabnika
def profile():

    with closing(db.connect(user_database())) as conn:
        counts = stats.word_counts(conn)
        streak = stats.practice_streak(conn)

    return render_template(
        "profile.html",
        counts=counts,
        streak=streak
    )

# zagon: python app.py
if __name__ == "__main__":
    # debug=False = varno za predstavitev (pri napaki ne pokaze kode). ce med razvojem
    # hoces da se server sam osvezi ob spremembah, daj debug=True
    app.run(debug=False)


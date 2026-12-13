from idlelib import query

from flask import Flask, render_template, request, redirect, url_for, abort
from pathlib import Path
from contextlib import closing

import db
import stats

app = Flask(__name__)

DATABASE = Path(__file__).parent / "leximemo.db"


@app.route("/")
def index():
    return render_template("intro.html")


@app.route("/home")
def home():
    with closing(db.connect(DATABASE)) as conn:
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
def dictionary():
    error = None

    query = request.args.get("query", "")
    language = request.args.get("language", "")
    category = request.args.get("category", "")
    source_title = request.args.get("source_title", "")
    source_kind = request.args.get("source_kind", "")

    with closing(db.connect(DATABASE)) as conn:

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
def edit_word(word_id):
    error = None

    with closing(db.connect(DATABASE)) as conn:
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
def delete_word(word_id):

    with closing(db.connect(DATABASE)) as conn:
        try:
            db.delete_word(conn, word_id)
        except KeyError:
            abort(404)

    return redirect(url_for("dictionary"))

if __name__ == "__main__":
    app.run(debug=True)
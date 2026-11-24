# TPO_aplikacija
# LexiMemo

Aplikacija za učenje jezikov z osebnim slovarjem (projekt pri predmetu TPO).

## Zgradba mape

```
leximemo/
├── db.py              # baza SQLite in upravljanje slovarja (A21)
├── review.py          # ponavljanje po Leitnerjevem sistemu (A22)
├── quiz.py            # kvizi: izbira prevoda in vpisovanje (A22)
├── stats.py           # statistika napredka (A23)
├── conftest.py        # prazna datoteka, da pytest najde db.py
└── tests/
    ├── test_db.py     # testi slovarja
    ├── test_review.py # testi ponavljanja
    ├── test_quiz.py   # testi kvizov
    └── test_stats.py  # testi statistike
```

## Zagon testov

```
pip install pytest
python -m pytest -q
```

## Hiter preizkus v Pythonu

```python
import db
conn = db.connect("leximemo.db")          # ustvari datoteko z bazo
db.add_word(conn, "house", "hiša", "angleščina", source_title="Friends", source_kind="film")
print(db.list_words(conn))
```

## Kaj je narejeno

| Zgodba | Funkcija |
|---|---|
| US1 dodajanje | `add_word` (obvezni polji, opozorilo ob podvojeni besedi) |
| US2a urejanje | `update_word` |
| US2b brisanje | `delete_word` |
| US3 iskanje | `list_words(query=...)` |
| US4 jeziki | `list_words(language=...)`, `list_languages` |
| US5 izvor | `add_word(source_title, source_kind)`, `list_words(source_title=...)` |
| US6 kategorije | `list_words(category=...)`, `list_categories` |
| US15 pregled | `list_words()` |
| US7 dnevno ponavljanje | `review.get_due_words` |
| US8 ocena odgovora | `review.record_answer` (pravilno: stopnja +1, napačno: nazaj na 1) |
| US9 kviz izbire prevoda | `quiz.build_choice_quiz`, `quiz.check_choice_answer` |
| US10 kviz vpisovanja | `quiz.build_typed_quiz`, `quiz.check_typed_answer` |
| US11 število in osvojene besede | `stats.word_counts` |
| US12 serija dni | `stats.practice_streak` |
| US13 najtežje besede | `stats.hardest_words` |
| US14 besede za današnjo vajo | `stats.count_due_words` |

Stopnje in razmiki ponavljanja (`INTERVAL_DAYS` v `review.py`) so predlog, ki ga lahko skupina spremeni.

Stolpci `level`, `next_review`, `wrong_count` in tabela `reviews` so že v bazi za ponavljanje (A22) in statistiko (A23).

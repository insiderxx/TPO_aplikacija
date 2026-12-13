"""LexiMemo: namizni uporabniški vmesnik (CustomTkinter), temna tema.

Ta datoteka NIMA nobene poslovne logike. Samo prikazuje zaslone in kliče funkcije,
ki jih že imamo in imajo teste:
    db.py     -> slovar (dodajanje, urejanje, brisanje, iskanje)
    review.py -> dnevno ponavljanje po Leitnerjevem sistemu
    quiz.py   -> kvizi
    stats.py  -> statistika

Zagon:       python app.py
Namestitev:  pip install customtkinter

Videz: vse barve so zbrane takoj spodaj. Če želiš drugo barvno shemo, spremeniš samo te vrstice.
"""
import sys
from datetime import datetime
import tkinter.messagebox as messagebox

import customtkinter as ctk

import db
import quiz
import review
import stats

# Vsi jeziki = brez filtra (v funkcije podamo None)
ALL_LANGUAGES = "Vsi jeziki"
NO_SOURCE = "Brez"  # izbira "brez izvora" v oknu za besedo

# ---- Barvna shema (temno vijolična) ----
BG = "#1B1733"            # ozadje okna
SIDEBAR = "#120F26"       # stranska vrstica (najtemnejša)
SIDEBAR_ACTIVE = "#2A2352"
CARD = "#2A2352"          # kartice
ACCENT = "#8B6CFF"        # glavna barva (poudarki, izbrani elementi)
ACCENT_HOVER = "#7656F0"
CHIP = "#3A3270"          # majhne oznake in "hover" stanja
TEXT = "#F3F0FF"          # glavno besedilo
MUTED = "#A39BC9"         # sivo-vijolično besedilo
BORDER = "#3D3570"
BTN_DARK = "#0C0A1A"      # črni gumbi na karticah
GOOD = "#35C48A"          # pravilen odgovor
BAD = "#F0605D"           # napačen odgovor
# Barve krogov in "pilul" (kot na zgledu)
PINK, RED, BLUE, AMBER = "#D9808F", "#E5484D", "#3B82D6", "#E8A817"

# ---- Pisave ----
# Zamenjaš ju tako, da spremeniš ime v narekovajih. Ime mora biti pisava, ki je nameščena v računalniku.
# Varne izbire na Windows:  "Segoe UI", "Calibri", "Arial", "Verdana", "Trebuchet MS", "Bahnschrift"
#                           (s serifi, za naslove: "Georgia", "Cambria", "Palatino Linotype", "Times New Roman")
# FONT_BODY = None pomeni privzeta pisava knjižnice (Roboto).
FONT_HEADING = "Georgia"  # pisava za velike naslove
FONT_BODY = "Trebuchet MS"          # pisava za vse ostalo besedilo (npr. "Segoe UI")
SERIF = FONT_HEADING      # staro ime, ki ga uporablja ostala koda

# Kratice jezikov za kroge na domačem zaslonu; za neznane vzamemo prvi dve črki.
LANG_CODES = {"angleščina": "EN", "nemščina": "DE", "francoščina": "FR", "španščina": "ES",
              "italijanščina": "IT", "ruščina": "RU", "portugalščina": "PT", "hrvaščina": "HR"}


class App(ctk.CTk):
    """Glavno okno: levo stranska vrstica z menijem, desno vsebina trenutnega zaslona."""

    def __init__(self, db_path="leximemo.db"):
        super().__init__()
        self.title("LexiMemo")
        self.geometry("1120x740")
        self.minsize(980, 660)
        ctk.set_appearance_mode("dark")
        self.configure(fg_color=BG)
        if FONT_BODY:
            # Nastavi privzeto pisavo za vse gradnike, ki nimajo svoje (mora biti PRED ustvarjanjem gradnikov).
            ctk.ThemeManager.theme["CTkFont"]["family"] = FONT_BODY

        # Ena povezava z bazo za celotno aplikacijo; ob zaprtju okna jo zapremo.
        self.conn = db.connect(db_path)
        self.protocol("WM_DELETE_WINDOW", self._on_close)

        self.language = None   # izbrani jezik (None = vsi)

        # Okno razdelimo na dva stolpca: ozka stranska vrstica in široka vsebina.
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self._build_sidebar()

        self.content = ctk.CTkFrame(self, fg_color="transparent")
        self.content.grid(row=0, column=1, sticky="nsew", padx=28, pady=22)

        self.show_home()

    # ------------------------------------------------------------------
    # Splošne pomožne metode (enoten videz na enem mestu)
    # ------------------------------------------------------------------
    def _on_close(self):
        self.conn.close()
        self.destroy()

    def _clear(self):
        """Odstrani vse z desne strani, da lahko narišemo nov zaslon."""
        for child in self.content.winfo_children():
            child.destroy()

    def _title(self, text, subtitle=None):
        """Velik naslov zaslona s serifno pisavo (z neobveznim podnaslovom)."""
        ctk.CTkLabel(self.content, text=text, text_color=TEXT,
                     font=ctk.CTkFont(family=SERIF, size=30, weight="bold")).pack(anchor="w")
        ctk.CTkLabel(self.content, text=subtitle or " ", text_color=MUTED).pack(anchor="w", pady=(0, 14))

    def _card(self, parent=None, **kw):
        """Zaobljena kartica: osnovni gradnik videza."""
        return ctk.CTkFrame(parent or self.content, fg_color=CARD, corner_radius=16,
                            border_width=1, border_color=BORDER, **kw)

    def _button(self, parent, text, command, kind="primary", **kw):
        """Enoten videz gumbov. kind: primary (vijolični), dark (črni), good, bad, ghost, danger_ghost."""
        styles = {
            "primary": dict(fg_color=ACCENT, hover_color=ACCENT_HOVER, text_color="white"),
            "dark": dict(fg_color=BTN_DARK, hover_color="#1B1736", text_color="white"),
            "good": dict(fg_color=GOOD, hover_color="#2AA874", text_color="#08150F"),
            "bad": dict(fg_color=BAD, hover_color="#D94B48", text_color="white"),
            "ghost": dict(fg_color="transparent", hover_color=CHIP, text_color=ACCENT,
                          border_width=1, border_color=BORDER),
            "danger_ghost": dict(fg_color="transparent", hover_color="#4A2340", text_color=BAD,
                                 border_width=1, border_color=BORDER),
        }
        return ctk.CTkButton(parent, text=text, command=command, corner_radius=12,
                             font=ctk.CTkFont(size=14, weight="bold"), **styles[kind], **kw)

    def _chip(self, parent, text):
        """Majhna zaobljena oznaka (npr. jezik, kategorija, izvor)."""
        return ctk.CTkLabel(parent, text=f" {text} ", fg_color=CHIP, text_color=TEXT,
                            corner_radius=8, font=ctk.CTkFont(size=12, weight="bold"))

    def _circle(self, parent, text, size, color, command=None, text_color="white", font_size=16, selected=False):
        """Pravi krog z napisom (okvir z zaobljenostjo = polovica velikosti). Klik sproži command.
        CTkButton raztegne širino glede na besedilo, zato za kroge uporabimo okvir in napis."""
        circle = ctk.CTkFrame(parent, width=size, height=size, corner_radius=size // 2, fg_color=color,
                              border_width=3 if selected else 0, border_color="white")
        circle.pack_propagate(False)          # okvir obdrži fiksno velikost, ne glede na napis
        label = ctk.CTkLabel(circle, text=text, text_color=text_color, justify="center",
                             font=ctk.CTkFont(size=font_size, weight="bold"))
        label.place(relx=0.5, rely=0.5, anchor="center")
        if command:
            for widget in (circle, label):
                widget.bind("<Button-1>", lambda _e: command())
                widget.configure(cursor="hand2")
        return circle

    def _section_label(self, parent, text):
        """Majhen siv naslov razdelka z velikimi črkami (npr. 'TVOJI JEZIKI')."""
        ctk.CTkLabel(parent, text=text, text_color=MUTED, font=ctk.CTkFont(size=12, weight="bold"),
                     anchor="w").pack(anchor="w", pady=(18, 8))

    @staticmethod
    def _dots(level):
        """Stopnja znanja kot pike: stopnja 3 -> '●●●○○'."""
        return "●" * level + "○" * (review.MAX_LEVEL - level)

    @staticmethod
    def _lang_code(language):
        return LANG_CODES.get(language.lower(), language[:2].upper())

    def _language_values(self):
        return [ALL_LANGUAGES] + db.list_languages(self.conn)

    def _quiz_language(self):
        """Kvizi potrebujejo natanko en jezik: izbranega, sicer prvega, ki obstaja."""
        if self.language:
            return self.language
        languages = db.list_languages(self.conn)
        return languages[0] if languages else None

    def _greeting(self):
        """Pozdrav glede na uro."""
        hour = datetime.now().hour
        return "Dobro jutro!" if hour < 11 else ("Dober dan!" if hour < 18 else "Dober večer!")

    # ------------------------------------------------------------------
    # Stranska vrstica
    # ------------------------------------------------------------------
    def _build_sidebar(self):
        bar = ctk.CTkFrame(self, width=220, corner_radius=0, fg_color=SIDEBAR)
        bar.grid(row=0, column=0, sticky="nsw")
        bar.grid_propagate(False)

        ctk.CTkLabel(bar, text="LexiMemo", text_color=TEXT,
                     font=ctk.CTkFont(family=SERIF, size=24, weight="bold")).pack(padx=26, pady=(30, 28), anchor="w")

        # Vsak gumb v meniju odpre svoj zaslon; self.nav si zapomni gumbe za označevanje aktivnega.
        self.nav = {}
        for key, label, action in [("home", "Domov", self.show_home),
                                   ("dict", "Slovar", self.show_dictionary),
                                   ("review", "Dnevna vaja", self.show_review),
                                   ("quiz", "Kvizi", self.show_quiz_menu),
                                   ("stats", "Statistika", self.show_stats)]:
            btn = ctk.CTkButton(bar, text=label, anchor="w", height=44, corner_radius=22,
                                fg_color="transparent", hover_color=SIDEBAR_ACTIVE, text_color=TEXT,
                                border_width=0, border_color=BORDER, font=ctk.CTkFont(size=15),
                                command=action)
            btn.pack(fill="x", padx=14, pady=3)
            self.nav[key] = btn

        # Izbira jezika velja za vse zaslone (slovar, vaja, kvizi, statistika).
        ctk.CTkLabel(bar, text="JEZIK", text_color=MUTED, font=ctk.CTkFont(size=11, weight="bold"),
                     anchor="w").pack(fill="x", padx=28, pady=(34, 4))
        self.language_menu = ctk.CTkOptionMenu(
            bar, values=self._language_values(), command=self._on_language_change,
            fg_color=SIDEBAR_ACTIVE, button_color=SIDEBAR_ACTIVE, button_hover_color=ACCENT,
            dropdown_fg_color=CARD, dropdown_text_color=TEXT, dropdown_hover_color=CHIP,
            text_color=TEXT, corner_radius=12, height=38)
        self.language_menu.pack(fill="x", padx=18)

    def _set_active(self, name):
        """Označi aktivni gumb v stranski vrstici (tabletka z obrobo)."""
        for key, btn in self.nav.items():
            active = key == name
            btn.configure(fg_color=SIDEBAR_ACTIVE if active else "transparent",
                          border_width=1 if active else 0)

    def _refresh_language_menu(self):
        """Po dodajanju besede se lahko pojavi nov jezik; osvežimo seznam."""
        values = self._language_values()
        self.language_menu.configure(values=values)
        self.language_menu.set(self.language or ALL_LANGUAGES)
        if (self.language or ALL_LANGUAGES) not in values:
            self.language_menu.set(ALL_LANGUAGES)
            self.language = None

    def _on_language_change(self, value):
        self.language = None if value == ALL_LANGUAGES else value
        self.show_home()

    # ------------------------------------------------------------------
    # Domov (US14, US12, US11): v slogu zgleda LearnLingo
    #   levo: pozdrav, jeziki, kartici za kviz in vajo, aktivnosti
    #   desno: dnevni izziv in najtežje besede
    # ------------------------------------------------------------------
    def show_home(self):
        self._clear()
        self._set_active("home")
        self._refresh_language_menu()

        due = stats.count_due_words(self.conn, language=self.language)
        streak = stats.practice_streak(self.conn)
        counts = stats.word_counts(self.conn, language=self.language)
        todays = min(due, review.DEFAULT_DAILY_LIMIT)    # vaja pokaže največ toliko besed

        # Vsebino razdelimo na levi (širok) in desni (ozek) stolpec.
        self.content.grid_columnconfigure(0, weight=1)
        self.content.grid_columnconfigure(1, weight=0, minsize=290)
        self.content.grid_rowconfigure(0, weight=1)
        left = ctk.CTkFrame(self.content, fg_color="transparent")
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 22))
        right = ctk.CTkFrame(self.content, fg_color="transparent")
        right.grid(row=0, column=1, sticky="nsew")

        # --- Levi stolpec: pozdrav ---
        ctk.CTkLabel(left, text=self._greeting(), text_color=TEXT,
                     font=ctk.CTkFont(family=SERIF, size=32, weight="bold")).pack(anchor="w")
        ctk.CTkLabel(left, text=f"Serija: {streak} dni zapored   ·   {counts['mastered']} od {counts['total']} besed osvojenih",
                     text_color=MUTED).pack(anchor="w")

        # --- Jeziki: krogi, klik izbere jezik; "+" doda besedo ---
        self._section_label(left, "TVOJI JEZIKI")
        langs_row = ctk.CTkFrame(left, fg_color="transparent")
        langs_row.pack(anchor="w")
        circle_colors = [ACCENT, BLUE, PINK, AMBER, RED]
        for i, lang in enumerate(db.list_languages(self.conn)):
            selected = self.language == lang
            item = ctk.CTkFrame(langs_row, fg_color="transparent")
            item.pack(side="left", padx=(0, 16))
            self._circle(item, self._lang_code(lang), 70, circle_colors[i % len(circle_colors)], font_size=18,
                         selected=selected,
                         command=lambda l=lang: self._on_language_change(None if self.language == l else l)).pack()
            ctk.CTkLabel(item, text=lang, text_color=MUTED, font=ctk.CTkFont(size=11)).pack(pady=(4, 0))
        item = ctk.CTkFrame(langs_row, fg_color="transparent")
        item.pack(side="left")
        self._circle(item, "+", 70, CARD, command=lambda: self._add_word_from_home(new_language=True),
                     text_color=TEXT, font_size=28).pack()
        ctk.CTkLabel(item, text="nov jezik", text_color=MUTED, font=ctk.CTkFont(size=11)).pack(pady=(4, 0))

        # --- Kartica: danes na vrsti ---
        self._section_label(left, "DANES NA VRSTI")
        today_card = self._card(left)
        today_card.pack(fill="x")
        today_card.grid_columnconfigure(0, weight=1)
        if counts["total"] == 0:
            text_title, text_sub, btn_text, btn_cmd = ("Slovar je še prazen", "Dodaj prvo besedo iz knjige ali filma.",
                                                       "Dodaj besedo", self._add_word_from_home)
        elif due == 0:
            text_title, text_sub, btn_text, btn_cmd = ("Za danes je vse ponovljeno", "Pridi jutri po nove besede.",
                                                       "Reši kviz", self.show_quiz_menu)
        else:
            text_title, text_sub, btn_text, btn_cmd = (f"Dnevna vaja: {todays} besed", "Ponovi besede po Leitnerjevem sistemu.",
                                                       "Začni", self.show_review)
        box = ctk.CTkFrame(today_card, fg_color="transparent")
        box.grid(row=0, column=0, sticky="w", padx=22, pady=18)
        ctk.CTkLabel(box, text=text_title, text_color=TEXT, font=ctk.CTkFont(size=18, weight="bold")).pack(anchor="w")
        ctk.CTkLabel(box, text=text_sub, text_color=MUTED).pack(anchor="w")
        self._button(today_card, btn_text, btn_cmd, kind="dark", width=120, height=40).grid(row=0, column=1, padx=22)

        # --- Kartica: kviz ---
        quiz_card = self._card(left)
        quiz_card.pack(fill="x", pady=(12, 0))
        quiz_card.grid_columnconfigure(0, weight=1)
        box = ctk.CTkFrame(quiz_card, fg_color="transparent")
        box.grid(row=0, column=0, sticky="w", padx=22, pady=18)
        ctk.CTkLabel(box, text="Preizkusi svoje znanje", text_color=TEXT,
                     font=ctk.CTkFont(size=18, weight="bold")).pack(anchor="w")
        ctk.CTkLabel(box, text="Kviz izbire prevoda ali vpisovanja besed.", text_color=MUTED).pack(anchor="w")
        self._button(quiz_card, "Začni kviz", self.show_quiz_menu, kind="dark", width=120, height=40
                     ).grid(row=0, column=1, padx=22)

        # --- Aktivnosti: barvni krogi (bližnjice do zaslonov) ---
        self._section_label(left, "AKTIVNOSTI")
        act_row = ctk.CTkFrame(left, fg_color="transparent")
        act_row.pack(anchor="w")
        for color, label, action in [(PINK, "Vaja", self.show_review),
                                     (BLUE, "Izbira\nprevoda", lambda: self._quick_quiz("choice")),
                                     (AMBER, "Vpisovanje", lambda: self._quick_quiz("typed")),
                                     (RED, "Statistika", self.show_stats)]:
            self._circle(act_row, label, 84, color, command=action, text_color="#1B1733", font_size=12
                         ).pack(side="left", padx=(0, 14))

        # --- Desni stolpec: dnevni izziv ---
        challenge = self._card(right)
        challenge.pack(fill="x")
        ctk.CTkLabel(challenge, text="Dnevni izziv", text_color=TEXT,
                     font=ctk.CTkFont(size=18, weight="bold")).pack(anchor="w", padx=20, pady=(18, 4))
        ctk.CTkLabel(challenge, text=f"Odgovori brez napake na {todays} besed!" if todays else "Dodaj besede in začni.",
                     text_color=MUTED, wraplength=230, justify="left").pack(anchor="w", padx=20)
        self._button(challenge, "Poskusi", self.show_review if todays else self._add_word_from_home,
                     kind="dark", height=38).pack(fill="x", padx=20, pady=(14, 18))

        # --- Desni stolpec: najtežje besede (barvne "pilule" kot lestvica na zgledu) ---
        ctk.CTkLabel(right, text="NAJTEŽJE BESEDE", text_color=MUTED, font=ctk.CTkFont(size=12, weight="bold")
                     ).pack(anchor="w", pady=(22, 8))
        hardest = stats.hardest_words(self.conn, limit=4, language=self.language)
        pill_colors = [PINK, AMBER, RED, CARD]
        if not hardest:
            pill = ctk.CTkFrame(right, fg_color=CARD, corner_radius=22, border_width=1, border_color=BORDER)
            pill.pack(fill="x", pady=4)
            ctk.CTkLabel(pill, text="Še ni napak. Odlično!", text_color=MUTED).pack(padx=18, pady=12, anchor="w")
        for i, w in enumerate(hardest):
            color = pill_colors[i]
            dark_text = "#1B1733" if color != CARD else TEXT
            pill = ctk.CTkFrame(right, fg_color=color, corner_radius=22, border_width=1, border_color=BORDER)
            pill.pack(fill="x", pady=4)
            pill.grid_columnconfigure(1, weight=1)
            ctk.CTkLabel(pill, text=f"#{i + 1:02d}", text_color=dark_text,
                         font=ctk.CTkFont(size=13, weight="bold")).grid(row=0, column=0, padx=(18, 8), pady=12)
            ctk.CTkLabel(pill, text=w["word"], text_color=dark_text, anchor="w",
                         font=ctk.CTkFont(size=14, weight="bold")).grid(row=0, column=1, sticky="w")
            ctk.CTkLabel(pill, text=f"{w['wrong_count']}× napake", text_color=dark_text,
                         font=ctk.CTkFont(size=12)).grid(row=0, column=2, padx=(6, 18))

    def _add_word_from_home(self, new_language=False):
        """Gumb '+' na domačem zaslonu: odpre okno za novo besedo (po shranitvi osveži domov).
        Z new_language=True je polje Jezik prazno, da vpišeš nov jezik."""
        self._word_dialog(on_saved=self.show_home, new_language=new_language)

    def _quick_quiz(self, mode):
        """Bližnjica z domačega zaslona: takoj zažene kviz (če je dovolj besed)."""
        if self._quiz_language() is None:
            messagebox.showinfo("Prazen slovar", "Najprej dodaj nekaj besed v slovar.")
            return
        self._start_quiz(mode)

    # ------------------------------------------------------------------
    # Slovar: seznam, iskanje, dodajanje, urejanje, brisanje (US1-US6, US15)
    # ------------------------------------------------------------------
    def show_dictionary(self):
        self._clear()
        self._set_active("dict")
        self._title("Slovar", "Vse besede, ki si jih zbrala.")

        top = ctk.CTkFrame(self.content, fg_color="transparent")
        top.pack(fill="x", pady=(0, 12))
        # Seznam se osveži ob vsaki spremembi besedila v iskalnem polju (US3).
        self.search_entry = ctk.CTkEntry(top, placeholder_text="Išči besedo ali prevod…", width=340, height=40,
                                         corner_radius=12, fg_color=CARD, border_color=BORDER, text_color=TEXT)
        self.search_entry.pack(side="left")
        self.search_entry.bind("<KeyRelease>", lambda _e: self._fill_word_list())
        self._button(top, "+ Dodaj besedo", lambda: self._word_dialog(), height=40, width=150).pack(side="right")

        self.word_list = ctk.CTkScrollableFrame(self.content, fg_color="transparent",
                                                scrollbar_button_color=BORDER, scrollbar_button_hover_color=CHIP)
        self.word_list.pack(fill="both", expand=True)
        self._fill_word_list()

    def _fill_word_list(self):
        """Prebere besede iz baze (z iskanjem in jezikom) in jih izpiše kot kartice."""
        for child in self.word_list.winfo_children():
            child.destroy()
        words = db.list_words(self.conn, language=self.language, query=self.search_entry.get())
        if not words:
            ctk.CTkLabel(self.word_list, text="Ni besed.", text_color=MUTED).pack(pady=30)
            return
        for w in words:
            row = self._card(self.word_list)
            row.pack(fill="x", pady=4, padx=(0, 6))
            row.grid_columnconfigure(0, weight=1)

            text = ctk.CTkFrame(row, fg_color="transparent")
            text.grid(row=0, column=0, sticky="w", padx=18, pady=12)
            head = ctk.CTkFrame(text, fg_color="transparent")
            head.pack(anchor="w")
            ctk.CTkLabel(head, text=w["word"], font=ctk.CTkFont(size=17, weight="bold"),
                         text_color=TEXT).pack(side="left")
            ctk.CTkLabel(head, text="   →   " + w["translation"], font=ctk.CTkFont(size=17),
                         text_color=ACCENT).pack(side="left")

            # Oznake: jezik, kategorija, izvor; zraven stopnja znanja v pikah.
            tags = ctk.CTkFrame(text, fg_color="transparent")
            tags.pack(anchor="w", pady=(6, 0))
            self._chip(tags, w["language"]).pack(side="left", padx=(0, 6))
            if w["category"]:
                self._chip(tags, w["category"]).pack(side="left", padx=(0, 6))
            if w["source_title"]:
                self._chip(tags, f"{w['source_kind']}: {w['source_title']}").pack(side="left", padx=(0, 6))
            ctk.CTkLabel(tags, text=self._dots(w["level"]),
                         text_color=GOOD if review.is_mastered(w["level"]) else ACCENT,
                         font=ctk.CTkFont(size=12)).pack(side="left", padx=(6, 0))
            if w["example"]:
                ctk.CTkLabel(text, text=f"„{w['example']}“", text_color=MUTED).pack(anchor="w", pady=(6, 0))

            self._button(row, "Uredi", lambda w=w: self._word_dialog(w), kind="ghost", width=70, height=32
                         ).grid(row=0, column=1, padx=4)
            self._button(row, "Izbriši", lambda w=w: self._delete_word(w), kind="danger_ghost", width=70, height=32
                         ).grid(row=0, column=2, padx=(0, 16))

    def _delete_word(self, w):
        """Pred brisanjem vprašamo za potrditev (US2b)."""
        if messagebox.askyesno("Izbris besede", f"Res želiš izbrisati besedo „{w['word']}“?"):
            db.delete_word(self.conn, w["id"])
            self._fill_word_list()

    def _word_dialog(self, word=None, on_saved=None, new_language=False):
        """Okno za dodajanje (word=None) ali urejanje obstoječe besede.
        on_saved: funkcija, ki jo pokličemo po uspešnem shranjevanju (privzeto osvežimo seznam besed).
        new_language: True = polje Jezik je prazno, da uporabnik vpiše nov jezik (gumb + na domačem zaslonu)."""
        dlg = ctk.CTkToplevel(self, fg_color=BG)
        dlg.title("Nova beseda" if word is None else "Uredi besedo")
        dlg.geometry("460x680")
        dlg.minsize(400, 420)  # okno je spremenljive velikosti; gumb Shrani je vedno viden (glej spodaj)
        dlg.transient(self)   # okno ostane nad glavnim
        dlg.after(100, dlg.grab_set)  # dokler je odprto, glavno okno ni aktivno

        ctk.CTkLabel(dlg, text="Nova beseda" if word is None else "Uredi besedo", text_color=TEXT,
                     font=ctk.CTkFont(family=SERIF, size=24, weight="bold")).pack(anchor="w", padx=28, pady=(24, 0))

        # Gumb Shrani postavimo NAJPREJ na dno okna (side="bottom"), da ga polja nikoli ne potisnejo ven.
        # To je bila težava na zaslonih z večjo povečavo (Windows 125 % / 150 %).
        footer = ctk.CTkFrame(dlg, fg_color="transparent")
        footer.pack(side="bottom", fill="x")
        # Polja so v drsnem področju: če jih je preveč za okno, se lahko pomikaš.
        body = ctk.CTkScrollableFrame(dlg, fg_color="transparent",
                                      scrollbar_button_color=BORDER, scrollbar_button_hover_color=CHIP)
        body.pack(fill="both", expand=True, padx=(0, 6))

        def field(label, value=""):
            ctk.CTkLabel(body, text=label, anchor="w", text_color=MUTED).pack(fill="x", padx=28, pady=(12, 2))
            entry = ctk.CTkEntry(body, height=38, corner_radius=10, fg_color=CARD, border_color=BORDER, text_color=TEXT)
            entry.pack(fill="x", padx=28)
            entry.insert(0, value or "")
            return entry

        e_word = field("Beseda *", word["word"] if word else "")
        e_trans = field("Prevod *", word["translation"] if word else "")

        # Jezik izberemo samo pri novi besedi (jezika obstoječe besede ne spreminjamo).
        e_lang = None
        if word is None:
            ctk.CTkLabel(body, text="Jezik *  (izberi ali vpiši nov jezik)", anchor="w", text_color=MUTED
                         ).pack(fill="x", padx=28, pady=(12, 2))
            langs = db.list_languages(self.conn) or ["angleščina"]
            e_lang = ctk.CTkComboBox(body, values=langs, height=38, corner_radius=10, fg_color=CARD,
                                     border_color=BORDER, button_color=ACCENT, text_color=TEXT,
                                     dropdown_fg_color=CARD, dropdown_text_color=TEXT, dropdown_hover_color=CHIP)
            e_lang.pack(fill="x", padx=28)
            # Pri novem jeziku je polje prazno in pripravljeno za vpis; sicer predlagamo izbrani ali prvi jezik.
            e_lang.set("" if new_language else (self.language or langs[0]))
            if new_language:
                e_lang.focus()

        e_example = field("Primer stavka", word["example"] if word else "")
        e_cat = field("Kategorija", word["category"] if word else "")
        # Izvor je ENO polje: najprej izbereš vrsto (Brez / knjiga / film), nato napišeš naslov.
        # Polje za naslov je izklopljeno, dokler je izbrano "Brez".
        ctk.CTkLabel(body, text="Izvor (neobvezno)", anchor="w", text_color=MUTED).pack(fill="x", padx=28, pady=(12, 2))
        kind = ctk.CTkSegmentedButton(body, values=[NO_SOURCE, "knjiga", "film"], height=36,
                                      selected_color=ACCENT, selected_hover_color=ACCENT_HOVER,
                                      unselected_color=CARD, unselected_hover_color=CHIP,
                                      fg_color=CARD, text_color=TEXT)
        kind.pack(fill="x", padx=28)
        e_src = ctk.CTkEntry(body, height=38, corner_radius=10, fg_color=CARD, border_color=BORDER, text_color=TEXT,
                             placeholder_text="Naslov knjige ali filma")
        e_src.pack(fill="x", padx=28, pady=(8, 0))
        if word and word["source_title"]:
            e_src.insert(0, word["source_title"])

        def update_source_field(choice):
            """Naslov lahko pišeš samo, če je izbrana knjiga ali film."""
            e_src.configure(state="disabled" if choice == NO_SOURCE else "normal")

        kind.configure(command=update_source_field)
        kind.set(word["source_kind"] if word and word["source_kind"] else NO_SOURCE)
        update_source_field(kind.get())

        def save():
            """Zbere vrednosti iz polj in jih preda db.py. Napake pokažemo v okencu."""
            # Če je izbrano "Brez", izvora ne shranimo (tudi če je bil naslov že vpisan).
            source_kind = None if kind.get() == NO_SOURCE else kind.get()
            source_title = "" if source_kind is None else e_src.get()
            try:
                if word is None:
                    db.add_word(self.conn, e_word.get(), e_trans.get(), e_lang.get(),
                                example=e_example.get(), category=e_cat.get(),
                                source_title=source_title, source_kind=source_kind)
                else:
                    db.update_word(self.conn, word["id"], e_word.get(), e_trans.get(),
                                   example=e_example.get(), category=e_cat.get(),
                                   source_title=source_title, source_kind=source_kind)
            except db.DuplicateWordError as err:    # beseda že obstaja (US1)
                messagebox.showwarning("Podvojena beseda", str(err), parent=dlg)
                return
            except ValueError as err:               # manjka obvezno polje ali izvor
                messagebox.showwarning("Manjkajoči podatki", str(err), parent=dlg)
                return
            dlg.destroy()
            if on_saved:
                on_saved()
            else:
                self._refresh_language_menu()
                self._fill_word_list()

        self._button(footer, "Shrani", save, height=42).pack(fill="x", padx=28, pady=16)
        dlg.bind("<Return>", lambda _e: save())   # Enter tudi shrani

    # ------------------------------------------------------------------
    # Dnevna vaja (US7, US8): pokažemo besedo, uporabnik oceni, ali jo zna
    # ------------------------------------------------------------------
    def show_review(self):
        self._clear()
        self._set_active("review")
        # Vzamemo besede, ki so danes na vrsti (največ DEFAULT_DAILY_LIMIT).
        self.r_queue = review.get_due_words(self.conn, language=self.language)
        self.r_index = 0
        self.r_known = 0
        if not self.r_queue:
            self._title("Dnevna vaja")
            card = self._card()
            card.pack(fill="x")
            ctk.CTkLabel(card, text="Za danes je vse ponovljeno", font=ctk.CTkFont(size=20, weight="bold"),
                         text_color=TEXT).pack(padx=24, pady=(26, 4), anchor="w")
            ctk.CTkLabel(card, text="Pridi jutri po nove besede.", text_color=MUTED).pack(padx=24, pady=(0, 26), anchor="w")
            return
        self._review_card()

    def _review_card(self):
        self._clear()
        self._set_active("review")
        self._title("Dnevna vaja")
        if self.r_index >= len(self.r_queue):
            card = self._card()
            card.pack(fill="x")
            ctk.CTkLabel(card, text="Konec vaje!", font=ctk.CTkFont(family=SERIF, size=28, weight="bold"),
                         text_color=TEXT).pack(padx=28, pady=(28, 4), anchor="w")
            ctk.CTkLabel(card, text=f"Znala si {self.r_known} od {len(self.r_queue)} besed.", text_color=MUTED,
                         font=ctk.CTkFont(size=15)).pack(padx=28, anchor="w")
            self._button(card, "Domov", self.show_home, width=160, height=42).pack(padx=28, pady=26, anchor="w")
            return

        w = self.r_queue[self.r_index]
        # Napredek vaje: vrstica + napis "3 / 12".
        progress = ctk.CTkProgressBar(self.content, height=8, progress_color=ACCENT, fg_color=BORDER)
        progress.pack(fill="x", pady=(0, 4))
        progress.set(self.r_index / len(self.r_queue))
        ctk.CTkLabel(self.content, text=f"{self.r_index + 1} / {len(self.r_queue)}", text_color=MUTED).pack(anchor="e")

        card = self._card()
        card.pack(fill="x", pady=14)
        ctk.CTkLabel(card, text=w["language"].upper(), text_color=MUTED,
                     font=ctk.CTkFont(size=12, weight="bold")).pack(pady=(26, 0))
        ctk.CTkLabel(card, text=w["word"], font=ctk.CTkFont(family=SERIF, size=46, weight="bold"),
                     text_color=TEXT).pack(pady=(4, 8))
        answer = ctk.CTkLabel(card, text=" ", font=ctk.CTkFont(size=26), text_color=ACCENT)
        answer.pack(pady=(0, 6))
        example = ctk.CTkLabel(card, text=" ", text_color=MUTED)
        example.pack(pady=(0, 30))

        buttons = ctk.CTkFrame(self.content, fg_color="transparent")
        buttons.pack()

        def reveal():
            """Prikaže prevod in zamenja gumb s 'Znam' / 'Ne znam'."""
            answer.configure(text=w["translation"])
            if w["example"]:
                example.configure(text=f"„{w['example']}“")
            show_btn.destroy()
            self._button(buttons, "Ne znam", lambda: rate(False), kind="bad", width=170, height=46).pack(side="left", padx=8)
            self._button(buttons, "Znam", lambda: rate(True), kind="good", width=170, height=46).pack(side="left", padx=8)

        def rate(correct):
            """Shrani odgovor (Leitner: stopnja gor ali nazaj na 1) in gre na naslednjo besedo."""
            review.record_answer(self.conn, w["id"], correct)
            self.r_known += 1 if correct else 0
            self.r_index += 1
            self._review_card()

        show_btn = self._button(buttons, "Pokaži prevod", reveal, width=220, height=46)
        show_btn.pack()

    # ------------------------------------------------------------------
    # Kvizi (US9, US10)
    # ------------------------------------------------------------------
    def show_quiz_menu(self):
        self._clear()
        self._set_active("quiz")
        language = self._quiz_language()
        self._title("Kvizi", f"Jezik kviza: {language}" if language else None)
        if language is None:
            ctk.CTkLabel(self.content, text="Najprej dodaj nekaj besed v slovar.", text_color=MUTED).pack(anchor="w")
            return
        row = ctk.CTkFrame(self.content, fg_color="transparent")
        row.pack(fill="x")
        for i, (name, desc, mode, color) in enumerate([
                ("Izberi pravi prevod", "Vidiš besedo in izbereš pravi prevod med štirimi.", "choice", BLUE),
                ("Vpiši besedo", "Vidiš prevod in besedo vpišeš sam.", "typed", AMBER)]):
            row.grid_columnconfigure(i, weight=1, uniform="quiz")
            card = self._card(row)
            card.grid(row=0, column=i, padx=(0 if i == 0 else 8, 0 if i == 1 else 8), sticky="nsew")
            self._circle(card, "?" if mode == "choice" else "Aa", 46, color, text_color="#1B1733", font_size=16
                         ).pack(anchor="w", padx=22, pady=(22, 0))
            ctk.CTkLabel(card, text=name, font=ctk.CTkFont(size=18, weight="bold"), text_color=TEXT
                         ).pack(anchor="w", padx=22, pady=(12, 0))
            ctk.CTkLabel(card, text=desc, text_color=MUTED, wraplength=280, justify="left"
                         ).pack(anchor="w", padx=22, pady=(2, 14))
            self._button(card, "Začni", lambda m=mode: self._start_quiz(m), kind="dark", width=120, height=38
                         ).pack(anchor="w", padx=22, pady=(0, 22))

    def _start_quiz(self, mode):
        language = self._quiz_language()
        try:
            if mode == "choice":
                self.q_list = quiz.build_choice_quiz(self.conn, language)
            else:
                self.q_list = quiz.build_typed_quiz(self.conn, language)
        except quiz.NotEnoughWordsError as err:   # premalo besed za kviz
            messagebox.showinfo("Premalo besed", str(err))
            return
        self.q_mode, self.q_index, self.q_results = mode, 0, []
        self._quiz_question()

    def _quiz_question(self):
        self._clear()
        self._set_active("quiz")
        self._title("Kviz")
        if self.q_index >= len(self.q_list):
            result = quiz.score(self.q_results)   # {"correct", "total", "percent"}
            card = self._card()
            card.pack(fill="x")
            ctk.CTkLabel(card, text=f"{result['percent']} %", font=ctk.CTkFont(family=SERIF, size=52, weight="bold"),
                         text_color=GOOD if result["percent"] >= 50 else BAD).pack(padx=28, pady=(26, 0), anchor="w")
            ctk.CTkLabel(card, text=f"Pravilnih odgovorov: {result['correct']} od {result['total']}",
                         text_color=MUTED, font=ctk.CTkFont(size=15)).pack(padx=28, anchor="w")
            self._button(card, "Nov kviz", self.show_quiz_menu, width=160, height=42).pack(padx=28, pady=26, anchor="w")
            return

        q = self.q_list[self.q_index]
        progress = ctk.CTkProgressBar(self.content, height=8, progress_color=ACCENT, fg_color=BORDER)
        progress.pack(fill="x", pady=(0, 4))
        progress.set(self.q_index / len(self.q_list))
        ctk.CTkLabel(self.content, text=f"{self.q_index + 1} / {len(self.q_list)}", text_color=MUTED).pack(anchor="e")

        card = self._card()
        card.pack(fill="x", pady=12)
        ctk.CTkLabel(card, text=q["prompt"], font=ctk.CTkFont(family=SERIF, size=38, weight="bold"),
                     text_color=TEXT).pack(pady=(30, 30))
        self.q_feedback = ctk.CTkLabel(self.content, text=" ", font=ctk.CTkFont(size=16, weight="bold"))

        self.q_buttons = []
        if self.q_mode == "choice":
            # Možni odgovori; po kliku obarvamo pravilnega zeleno, izbranega napačnega rdeče.
            for option in q["options"]:
                btn = ctk.CTkButton(self.content, text=option, height=46, corner_radius=12, fg_color=CARD,
                                    text_color=TEXT, hover_color=CHIP, border_width=1, border_color=BORDER,
                                    font=ctk.CTkFont(size=15))
                btn.configure(command=lambda o=option, b=btn: self._answer(quiz.check_choice_answer(q, o), q, b))
                btn.pack(fill="x", padx=80, pady=4)
                self.q_buttons.append((option, btn))
        else:
            entry = ctk.CTkEntry(self.content, height=44, placeholder_text="Vpiši besedo…", corner_radius=12,
                                 fg_color=CARD, border_color=BORDER, text_color=TEXT, font=ctk.CTkFont(size=16))
            entry.pack(fill="x", padx=80, pady=4)
            entry.focus()
            entry.bind("<Return>", lambda _e: self._answer(quiz.check_typed_answer(q, entry.get()), q))
            self._button(self.content, "Preveri", lambda: self._answer(
                quiz.check_typed_answer(q, entry.get()), q), width=160, height=42).pack(pady=10)
        self.q_feedback.pack(pady=10)

    def _answer(self, correct, q, clicked=None):
        """Shrani rezultat (vpliva tudi na Leitnerjevo stopnjo), pokaže povratno informacijo in gre naprej."""
        review.record_answer(self.conn, q["word_id"], correct)
        self.q_results.append(correct)
        shown = "Pravilno!" if correct else f"Napačno. Pravilen odgovor: {q['correct']}"
        self.q_feedback.configure(text=shown, text_color=GOOD if correct else BAD)
        # Pri izbiri prevoda obarvamo gumbe in jih onemogočimo (da ni dvojnega klika).
        for option, btn in self.q_buttons:
            btn.configure(state="disabled", hover=False)
            if quiz.check_choice_answer(q, option):
                btn.configure(fg_color=GOOD, text_color_disabled="#08150F", border_color=GOOD)
            elif btn is clicked:
                btn.configure(fg_color=BAD, text_color_disabled="white", border_color=BAD)
        self.q_index += 1
        # Po 1,2 sekundi (ali 2 s pri napaki) samodejno naslednje vprašanje.
        self.after(1200 if correct else 2000, self._quiz_question)

    # ------------------------------------------------------------------
    # Statistika (US11, US12, US13)
    # ------------------------------------------------------------------
    def show_stats(self):
        self._clear()
        self._set_active("stats")
        self._title("Statistika", "Tvoj napredek pri učenju.")
        counts = stats.word_counts(self.conn, language=self.language)

        card = self._card()
        card.pack(fill="x")
        ctk.CTkLabel(card, text="Osvojene besede", text_color=MUTED).pack(anchor="w", padx=22, pady=(18, 0))
        ctk.CTkLabel(card, text=f"{counts['mastered']} od {counts['total']}",
                     font=ctk.CTkFont(family=SERIF, size=32, weight="bold"), text_color=GOOD).pack(anchor="w", padx=22)
        bar = ctk.CTkProgressBar(card, height=12, progress_color=GOOD, fg_color=BORDER)
        bar.pack(fill="x", padx=22, pady=(8, 8))
        bar.set(counts["mastered"] / counts["total"] if counts["total"] else 0)
        ctk.CTkLabel(card, text=f"Serija: {stats.practice_streak(self.conn)} dni zapored",
                     text_color=TEXT, font=ctk.CTkFont(size=15)).pack(anchor="w", padx=22, pady=(0, 18))

        # --- Pravilni odgovori (osveži se takoj po vsakem odgovoru) in besede po stopnjah ---
        row = ctk.CTkFrame(self.content, fg_color="transparent")
        row.pack(fill="x", pady=(14, 0))
        row.grid_columnconfigure((0, 1), weight=1, uniform="st")

        answers = stats.answer_counts(self.conn, language=self.language)
        acard = self._card(row)
        acard.grid(row=0, column=0, sticky="nsew", padx=(0, 7))
        ctk.CTkLabel(acard, text="Pravilni odgovori", text_color=MUTED).pack(anchor="w", padx=22, pady=(18, 0))
        ctk.CTkLabel(acard, text=f"{answers['percent']} %", text_color=ACCENT,
                     font=ctk.CTkFont(family=SERIF, size=32, weight="bold")).pack(anchor="w", padx=22)
        ctk.CTkLabel(acard, text=f"{answers['correct']} od {answers['total']} odgovorov", text_color=TEXT
                     ).pack(anchor="w", padx=22, pady=(0, 18))

        lcard = self._card(row)
        lcard.grid(row=0, column=1, sticky="nsew", padx=(7, 0))
        ctk.CTkLabel(lcard, text="Besede po stopnjah", text_color=MUTED).pack(anchor="w", padx=22, pady=(18, 6))
        levels = stats.level_distribution(self.conn, language=self.language)
        biggest = max(max(levels.values()), 1)       # najdaljša vrstica = stopnja z največ besedami
        for level, n in levels.items():
            line = ctk.CTkFrame(lcard, fg_color="transparent")
            line.pack(fill="x", padx=22, pady=2)
            ctk.CTkLabel(line, text=f"Stopnja {level}", text_color=TEXT, width=70, anchor="w").pack(side="left")
            level_bar = ctk.CTkProgressBar(line, height=8, progress_color=GOOD if level == review.MAX_LEVEL else ACCENT,
                                           fg_color=BORDER)
            level_bar.pack(side="left", fill="x", expand=True, padx=8)
            level_bar.set(n / biggest)
            ctk.CTkLabel(line, text=str(n), text_color=MUTED, width=24, anchor="e").pack(side="left")
        ctk.CTkLabel(lcard, text=" ").pack(pady=2)

        hard = self._card()
        hard.pack(fill="x", pady=14)
        ctk.CTkLabel(hard, text="Najtežje besede", font=ctk.CTkFont(size=18, weight="bold"),
                     text_color=TEXT).pack(anchor="w", padx=22, pady=(18, 6))
        hardest = stats.hardest_words(self.conn, limit=5, language=self.language)   # na tem zaslonu 5, da ni predolgo
        if not hardest:
            ctk.CTkLabel(hard, text="Še ni napak. Odlično!", text_color=MUTED).pack(anchor="w", padx=22, pady=(0, 18))
        for w in hardest:
            line = ctk.CTkFrame(hard, fg_color="transparent")
            line.pack(fill="x", padx=22, pady=2)
            ctk.CTkLabel(line, text=w["word"], font=ctk.CTkFont(size=15, weight="bold"), text_color=TEXT).pack(side="left")
            ctk.CTkLabel(line, text="  →  " + w["translation"], text_color=ACCENT).pack(side="left")
            ctk.CTkLabel(line, text=f"{w['wrong_count']}× napačno", text_color=BAD).pack(side="right")
        ctk.CTkLabel(hard, text=" ").pack(pady=2)


if __name__ == "__main__":
    # Neobvezen argument: pot do datoteke z bazo, npr. python app.py moja.db
    App(sys.argv[1] if len(sys.argv) > 1 else "leximemo.db").mainloop()

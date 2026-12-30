# LexiMemo

Spletna aplikacija za učenje tujih jezikov z osebnim slovarjem. Projekt pri predmetu Tehnologija programske opreme (UL FRI), 2026/2027.

Besede iz knjig, filmov in serij shraniš skupaj s prevodom in primerom. Aplikacija ti vsak dan ponudi besede za ponavljanje (Leitnerjev sistem), pripravi kvize in pokaže statistiko napredka.

## Ekipa

Irna Nuhić, Siniša Savić, Marija Trpkova, Vuk Jevtić

## Zagon

```
pip install -r requirements.txt
cd leximemo
python app.py
```

Nato v brskalniku odpri http://127.0.0.1:5000, se registriraj in lahko začneš z dodajanjem besed. 

Podatki se shranjujejo v mapo `leximemo/instance` (nastane sama ob prvem zagonu in ni v gitu).

## Kaj aplikacija zna

- registracija in prijava (vsak uporabnik ima svoj slovar)
- slovar: dodajanje, urejanje, brisanje, iskanje in filtri (jezik, kategorija, izvor)
- dnevno ponavljanje po Leitnerjevem sistemu (stopnje 1–5)
- kvizi: izbira prevoda in vpisovanje
- statistika: aktivnost po dnevih, serija dni, uspešnost, besede po stopnjah, najtežje besede

## Zgradba mape

```
leximemo/
├── app.py          # spletna aplikacija (Flask)
├── accounts.py     # računi: registracija in prijava
├── db.py           # baza SQLite in slovar
├── review.py       # ponavljanje po Leitnerjevem sistemu
├── quiz.py         # kvizi
├── stats.py        # statistika
├── templates/      # HTML strani
├── static/         # CSS
└── test/           # avtomatski testi
```

Podrobnejši opis je v tehnični dokumentaciji, navodila za uporabo pa v dokumentu z navodili :)
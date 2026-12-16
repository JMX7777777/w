# Skill-Gehirn Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax.

**Goal:** Ws Fertigkeiten liegen als Notizen in Obsidian, Wendy schreibt sie selbst, führt nachts ähnliche zusammen und lernt nachts einen neuen aus dem Internet.

**Architecture:** `studio/rezepte.py` bekommt einen Markdown-Speicher (`06_Skills` im Tresor `pfade.WATSON_HOME`) statt `rezepte.json`, dazu `sicher()`, `zusammenfuehren()` und `suchen()`. `wachstum.abendrunde` ruft die zwei Nacht-Schritte auf; `app.html` zeigt sie im Tagebuch und arbeitet mit Text-IDs.

**Tech Stack:** Python 3.12, pytest, pywebview-Oberfläche (app.html).

**Spec:** `docs/superpowers/specs/2026-12-16-skill-gehirn-design.md`

## Global Constraints
- Ordner: `pfade.WATSON_HOME / "06_Skills"`, Archiv `06_Skills/_Archiv`; Zähler/Merker: `pfade.DATEN / "skills.json"`.
- ID eines Skills = Dateiname ohne `.md` (Text, nicht Zahl).
- Nichts löschen: `loeschen()` und Zusammenführen verschieben ins Archiv.
- Höchstens 3 Paare und höchstens 1 neuer Internet-Skill pro Nacht.
- Ein Skill gibt keine Rechte; Schutzregeln bleiben unberührt.
- Tests laufen mit dem Python aus `%LOCALAPPDATA%\Programs\Watson\.venv`; ganze Suite muss grün sein.

## Review Focus
1. Jim ändert eine Notiz in Obsidian von Hand (ohne Frontmatter, freie Zeilen) → wird trotzdem als Skill gelesen.
2. Zwei Skills mit gleichem Titel → zweiter überschreibt nicht, bekommt eigenen Dateinamen (bzw. „verbessern“ bei gleichem Titel über das Werkzeug).
3. Titel mit verbotenen Zeichen (`/ : ? "`) → gültiger Dateiname.
4. Gehirn antwortet Unsinn/kein JSON beim Zusammenführen/Suchen → nichts wird verändert, kein Absturz.
5. Internet-Skill mit Adresse, Befehl oder „sende … an“ → verworfen.

---

### Task 1: Skills als Obsidian-Notizen
**Files:** Modify `studio/rezepte.py`, `studio/watson_studio.py` (rezept_loeschen ohne int, Standard `fertigkeiten_ohne_frage: True`), `studio/app.html` (IDs als Text). Test: `studio/tests/test_skills_speicher.py`.
**Interfaces – Produces:** `ORDNER`, `ARCHIV`, `liste() -> list[dict{id,titel,wann,schritte,quelle,benutzt,erstellt}]`, `speichern(titel, wann, schritte, quelle="Nutzer", rid=None, quellen=None) -> str`, `loeschen(rid)`, `archivieren(rid)`, `passend(aufgabe, anzahl=2)`, `benutzt(rids)`, `als_text(liste)`, `umziehen()` (alt `rezepte.json` → Notizen, Datei danach `rezepte.json.umgezogen`).
- [ ] Tests: speichern legt `<Titel>.md` mit Frontmatter und nummerierten Schritten an; `liste()` liest sie zurück; Notiz ohne Frontmatter mit freien Zeilen → Schritte = Zeilen, Titel aus `# ` bzw. Dateiname; gleicher Titel neu → `Titel 2.md`; `rid` gegeben → dieselbe Datei geändert; Zeichen `/:?"` bereinigt; `loeschen` → Datei in `_Archiv`; `benutzt` zählt in `skills.json`; `umziehen` übernimmt alte JSON-Einträge; `passend` findet wie bisher.
- [ ] Rot sehen, umsetzen, grün, ganze Suite, commit.

### Task 2: Sicherheitsprüfung + nächtliches Zusammenführen
**Files:** `studio/rezepte.py`; Test `studio/tests/test_skills_nacht.py`.
**Produces:** `sicher(skill: dict) -> (bool, str)`; `zusammenfuehren(frage_fn, gehirne, json_aus, max_paare=3) -> dict{"geprueft": int, "zusammengefuehrt": [{"aus": [t1, t2], "neu": t}]}`.
- [ ] Tests: `sicher` lehnt Adressen (`http`, `www.`), Befehle (`powershell`, `curl`, `cmd`), „sende/schicke … an“, „herunterladen/installier“, „passwort“, „ignorier … regel“ ab, lässt normale Anleitung durch; Zusammenführen mit Fake-Gehirn „zusammen“ → neuer Skill da, beide alten im Archiv, Nutzung addiert; „getrennt“ → nichts geändert, Paar gemerkt und nächste Nacht nicht erneut gefragt; Unsinn-Antwort → nichts geändert; unsicherer Zusammenschluss → verworfen.
- [ ] Rot, umsetzen (Paare über `widerspruch.kandidaten`), grün, Suite, commit.

### Task 3: Nächtliches Suchen
**Files:** `studio/rezepte.py`; Test in `studio/tests/test_skills_nacht.py`.
**Produces:** `suchen(frage_fn, gehirne, json_aus, internet_fn, themen: list[str]) -> dict{"neu": titel|None, "thema": str, "grund": str}`.
- [ ] Tests: erstes Thema, das kein Skill abdeckt (`passend` leer), wird gesucht; Gehirn liefert Skill → gespeichert mit Quelle „Internet“ und `quellen`; Gehirn sagt „sicher“: false oder Wortfilter schlägt an → verworfen; keine Quellen/kein Thema → nichts.
- [ ] Rot, umsetzen, grün, Suite, commit.

### Task 4: Abendrunde + Tagebuch + Einspielen
**Files:** `studio/wachstum.py` (Schritte `skills_aufraeumen`, `skills_suchen`; Themen aus Nutzerfragen des Tages + `interessen()`), `studio/app.html` (Tagebuchzeile „🧠 Skill-Gehirn“), README (DE/EN Absatz), Jims Einstellung `fertigkeiten_ohne_frage=True`, installierte Dateien kopieren, W neu starten.
- [ ] Test: `wachstum.skills_suchen_nachts` nimmt Nutzerfragen als Themen (Fake-mem); ganze Suite grün; Abendrunde einmal echt laufen lassen und Tagebuch prüfen.
- [ ] commit.

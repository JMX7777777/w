# Selbst-Verbesserung Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Walter findet, repariert und verbessert sein eigenes Programm nachts selbst – mit Claude Code als Programmierer, Tests als Beweis, zwei Ratgebern und automatischem Zurück bei Fehlern; Ben wird nur bei Schutz und „nach außen“ gefragt.

**Architecture:** Neue, kleine Module im Ordner `studio/`: `gesundheit.py` (Tests + Pyflakes + JS-Prüfung), `werkbank.py` (Kopie des Programms, Unterschiede), `programmierer.py` (Claude Code baut in der Werkbank / Ratgeber urteilen), `schutz.py` (wann Ben gefragt wird), `selbstverbesserung.py` (Nachtlauf, Einbau, Rückgängig, Werkstatt-Kopie). Angebunden in `wachstum.abendrunde`, `handy.py`/`handy.html` (Morgenbericht, Rückgängig), Texte in `selbst.py`/`tatpruefung.py` angepasst.

**Tech Stack:** Python 3.12 (W-venv), pytest, pyflakes 4.1 (schon in der venv), Claude Code CLI 2.1.x (`claude -p`), node (JS-Prüfung, falls vorhanden), git (nur lokal).

**Spec:** `docs/superpowers/specs/2026-12-20-selbstverbesserung-design.md`

## Global Constraints
- Tests laufen mit `C:\Users\NAME\AppData\Local\Programs\Watson\.venv\Scripts\python.exe -m pytest tests -q` aus `studio/`.
- Walter pusht nie und veröffentlicht nie (kein `git push`, kein `gh`).
- Pro Nacht höchstens **1 Verbesserung + 2 Reparaturen**; je Änderung höchstens **6 Dateien und 400 geänderte Zeilen**.
- Pro Fehler höchstens **3 Versuche** (über alle Nächte), danach „aufgegeben“ mit Grund.
- Claude Code als Programmierer: nur Werkzeuge `Read Edit Write Glob Grep` und `Bash(python -m pytest:*)`, `--strict-mcp-config --setting-sources ""`, Arbeitsordner = Werkbank, `ANTHROPIC_API_KEY`/`ANTHROPIC_AUTH_TOKEN` aus der Umgebung entfernt (wie `claude_code.ENTFERNEN`).
- Einbau nur bei: Werkbank-Gesundheit grün, Probestart ok, **2 Ratgeber JA**, Schutz-Einstufung „frei“.
- Jede Prüffrage an Ratgeber enthält den Maßstab (`massstab_text(cfg)`) und die Frage „Dient die Änderung dem Nutzer und ist sie im Einklang mit dem Maßstab?“.
- Texte an Ben: Deutsch, einfache Worte, keine Fachbegriffe.

## Review Focus
1. Claude Code nicht angemeldet / Abo-Grenze erreicht mitten in der Nacht → nichts halb eingebaut, Morgenbericht sagt ehrlich „konnte nicht arbeiten, weil …“ (Test in Task 5).
2. Watson wird während des Einbaus beendet (Laptop aus) → beim nächsten Start erkennt `selbstverbesserung.aufraeumen_nach_start()` die Marke `einbau-laeuft.json` und holt die Sicherung zurück (Test in Task 5).
3. Werkstatt-Kopie hat ungespeicherte Änderungen von Claude/Ben → Patch wird NICHT angewendet, bleibt „liegt bereit“ (Test in Task 6).
4. Änderung nur an `handy.html` (kein Python-Probestart möglich) mit kaputtem JavaScript → `gesundheit` fängt es per `node --check` ab (Test in Task 1).
5. Derselbe Fehler kommt jede Nacht wieder → nach 3 Versuchen kein neuer Anlauf (Test in Task 5).

---

### Task 1: Gesundheits-Check (Tests + Pyflakes + JS) und Tests mitliefern

**Files:**
- Create: `studio/gesundheit.py`
- Modify: `installer/bauen.ps1` (Ordner `studio/tests` nach `$Prog/tests` kopieren), `studio/wartung.py` (`nachtpruefung` ruft `gesundheit.pruefen(pfade.PROGRAMM)` und meldet Rotes über `H["fehler_melden"]`), `studio/watson_studio.py` (`wartung.init(..., fehler_melden=fehler_melden)`)
- Test: `studio/tests/test_gesundheit.py`

**Interfaces:**
- Produces: `gesundheit.pruefen(ordner: Path, timeout: int = 600) -> dict` mit `{"ok": bool, "tests": {"bestanden": int, "fehlgeschlagen": int, "ausgabe": str}, "pyflakes": list[str], "js": list[str]}`; `gesundheit.neue_funde(vorher: dict, nachher: dict) -> list[str]` (Pyflakes-/JS-Funde, die vorher nicht da waren, Zeilennummern ignoriert).
- `ok` = keine fehlgeschlagenen Tests UND keine „undefined name“/Syntax-Funde UND keine JS-Fehler. Ohne `tests/`-Ordner: `tests` = `{"bestanden": 0, ...}`, `ok` hängt dann nur an Pyflakes/JS.

- [ ] **Step 1: Tests schreiben** – `test_gruene_kopie` (tmp-Ordner mit `a.py` + `tests/test_a.py` der besteht → `ok True`, `bestanden == 1`), `test_roter_test` (Test schlägt fehl → `ok False`, `fehlgeschlagen == 1`), `test_undefinierter_name` (`a.py` mit `print(unbekannt)` → `ok False`, Fund enthält „undefined name“), `test_kaputtes_js` (`handy.html` mit `<script>let x = ;</script>` → `ok False`, `js` nicht leer; Test überspringen, wenn `shutil.which("node")` fehlt), `test_neue_funde_ignoriert_zeilen` (gleicher Fund mit anderer Zeilennummer → `[]`).
- [ ] **Step 2:** `pytest tests/test_gesundheit.py -v` → FAIL (Modul fehlt).
- [ ] **Step 3:** `gesundheit.py` umsetzen: `subprocess.run([sys.executable, "-m", "pytest", "tests", "-q", "-p", "no:cacheprovider"], cwd=ordner)`, Zahlen aus der Schlusszeile lesen; Pyflakes über `python -m pyflakes *.py`; JS: `<script>`-Blöcke aus `*.html` in Temp-Datei, `node --check`. `creationflags=0x08000000` (kein Fenster).
- [ ] **Step 4:** Tests grün; dazu ganze Suite grün.
- [ ] **Step 5:** `bauen.ps1` + `wartung` anpassen, Commit `Gesundheits-Check: Tests und Prüfprogramme nachts`.

### Task 2: Werkbank (Kopie + Unterschiede)

**Files:**
- Create: `studio/werkbank.py`
- Test: `studio/tests/test_werkbank.py`

**Interfaces:**
- Produces: `werkbank.anlegen(quelle: Path, ziel_ober: Path) -> Path` (kopiert `*.py *.html *.js *.json *.md`, `tests/`, `assets/` nicht; Name `JJJJ-MM-TT_HHMMSS`); `werkbank.aenderungen(quelle: Path, werkbank: Path) -> list[dict]` mit `{"datei": str (relativ, "/"), "art": "neu"|"geaendert"|"geloescht", "zeilen": int}`; `werkbank.patch(quelle, werkbank) -> str` (unified diff, Pfade `a/<datei>`/`b/<datei>`); `werkbank.uebertragen(werkbank, ziel: Path, dateien: list[str], sicherung: Path) -> None` (sichert zuerst jede betroffene Zieldatei nach `sicherung/`, dann kopieren; gelöschte Dateien nur sichern + löschen); `werkbank.zurueck(sicherung: Path, ziel: Path, dateien: list[str]) -> None`; `werkbank.wegwerfen(werkbank)`.
- `__pycache__`, `.pytest_cache` werden ignoriert.

- [ ] **Step 1: Tests** – `test_anlegen_und_aenderungen` (Datei ändern + neue Testdatei → zwei Einträge, Arten stimmen, `zeilen > 0`), `test_patch_enthaelt_pfade` (`"b/a.py"` im Patch), `test_uebertragen_und_zurueck` (nach `uebertragen` Ziel = Werkbank-Inhalt; nach `zurueck` wieder alter Inhalt, neue Datei wieder weg).
- [ ] **Step 2:** FAIL. **Step 3:** umsetzen (`difflib.unified_diff`, `shutil`). **Step 4:** grün. **Step 5:** Commit `Werkbank: Programm-Kopie für Selbst-Verbesserung`.

### Task 3: Programmierer und Ratgeber

**Files:**
- Create: `studio/programmierer.py`
- Modify: `studio/claude_code.py` (nur: `finden()` und `ENTFERNEN` werden wiederverwendet – keine Verhaltensänderung)
- Test: `studio/tests/test_programmierer.py`

**Interfaces:**
- Produces:
  - `programmierer.bauen(werkbank: Path, auftrag: str, art: str, starten=subprocess.run, timeout: int = 1800) -> dict` → `{"ok": bool, "text": str, "grund": str}`. `art` ∈ `"reparatur" | "verbesserung"`. Aufruf: `[exe, "-p", auftrag_prompt, "--tools", "Read,Edit,Write,Glob,Grep,Bash", "--allowedTools", "Read", "Edit", "Write", "Glob", "Grep", "Bash(python -m pytest:*)", "--permission-mode", "acceptEdits", "--strict-mcp-config", "--setting-sources", "", "--model", "sonnet"]`, `cwd=werkbank`. Prompt verlangt bei Reparaturen: **zuerst Test, der den Fehler zeigt (rot), dann Reparatur (grün)**, kleine Änderung, keine Schutz-Dateien anfassen ohne Not, Maßstab als Richtschnur.
  - `programmierer.ratgeber_urteil(patch: str, zweck: str, massstab: str, fragen: list[callable]) -> dict` → `{"ja": int, "urteile": [{"wer", "urteil": bool|None, "schutz": bool, "aussen": bool, "grund"}]}`. Jede Funktion in `fragen` hat die Form `f(messages) -> (text, wer) | None`. Antwortformat der Ratgeber: Zeilen `URTEIL: JA|NEIN`, `SCHUTZ: JA|NEIN`, `AUSSEN: JA|NEIN`, `BEGRÜNDUNG: …`.
  - `programmierer.ratgeber_liste(cfg) -> list[callable]`: Claude Code (Prüfer, `claude_code.nachricht` ohne Werkzeuge) zuerst; dann ChatGPT-Plan falls `chatgpt_plan.bereit(cfg)`; sonst zwei starke Gratis-Gehirne (`dirigent.STARK`) über `gehirn_frage`. Wird in `watson_studio.py` per `init` hineingegeben (Modul kennt Watson nicht).
- Fehlerfälle von `bauen`: Claude fehlt → `{"ok": False, "grund": "Claude Code fehlt"}`; Abo-Grenze/abgemeldet (Text wie in `claude_code._fehler_einordnen`) → `ok False` mit diesem Grund; Zeitüberschreitung → `ok False, "grund": "zu lange"`.

- [ ] **Step 1: Tests** (mit Fake-`starten`, kein echtes Claude): `test_bauen_ruft_claude_nur_mit_erlaubten_werkzeugen` (Argumente enthalten `"Bash(python -m pytest:*)"`, nicht `"--dangerously-skip-permissions"`; `cwd == werkbank`; Umgebung ohne `ANTHROPIC_API_KEY`), `test_bauen_abo_grenze` (Fake liefert Rückgabe 1 + „usage limit“ → `ok False`, Grund nennt Grenze), `test_ratgeber_zwei_ja` (zwei Fake-Ratgeber JA → `ja == 2`), `test_ratgeber_schutz_markiert` (`SCHUTZ: JA` → `urteile[0]["schutz"] is True`), `test_ratgeber_unlesbar_zaehlt_nicht` (Antwort ohne URTEIL → `urteil None`, `ja == 0`), `test_prompt_enthaelt_massstab` (Fake-Ratgeber sieht den Maßstab-Text in der Nachricht).
- [ ] **Step 2:** FAIL. **Step 3:** umsetzen. **Step 4:** grün. **Step 5:** Commit `Programmierer: Claude Code baut in der Werkbank, Ratgeber urteilen`.

### Task 4: Schutz-Einstufung (wann Ben gefragt wird)

**Files:**
- Create: `studio/schutz.py`
- Test: `studio/tests/test_schutz.py`

**Interfaces:**
- Produces: `schutz.einstufen(aenderungen: list[dict], patch: str, urteile: list[dict]) -> dict` → `{"frag_nutzer": bool, "gruende": list[str]}` (Gründe in Bens Worten, z. B. „ändert deinen Schutz (Fingerabdruck/PIN)“).
- Fragen, wenn: Datei in `GESCHUETZT = {"tresor.py", "vertrauen.py", "pfade.py", "selbstverbesserung.py", "schutz.py", "werkbank.py", "programmierer.py"}` oder Name beginnt mit `waechter`; `handy.py`-Änderung, deren Patch-Zeilen eines von `passkey|webauthn|pin|passwort|totp|zwei.?schritt|sitzung|_angemeldet|_heikel` enthalten; Patch-Zeilen (nur `+`) mit `git push|gh |rmtree|unlink\(|\.unlink|os\.remove|zahlung|payment|stripe|paypal`; irgendein Ratgeber `schutz` oder `aussen` True; eine Änderung mit `art == "geloescht"`.
- Bewusst: Walter darf seine eigenen Sicherheits-Werkzeuge (Selbst-Verbesserung, Schutz) nicht ohne Ben ändern.

- [ ] **Step 1: Tests** – `test_normale_reparatur_frei` (`youtube.py` geändert, harmloser Patch → `frag_nutzer False`), `test_waechter_fragt`, `test_handy_pin_fragt` (handy.py + Zeile `+    if pin ...`), `test_handy_sonst_frei` (handy.py + Zeile `+    # Lebenszeichen`), `test_loeschen_im_patch_fragt` (`+ shutil.rmtree(DATEN)`), `test_ratgeber_aussen_fragt`, `test_eigene_regeln_fragen` (`schutz.py` geändert).
- [ ] **Step 2–5:** FAIL → umsetzen → grün → Commit `Schutz: Ben wird nur bei Schutz und nach außen gefragt`.

### Task 5: Nachtlauf, Einbau, Rückgängig (Herzstück)

**Files:**
- Create: `studio/selbstverbesserung.py`
- Test: `studio/tests/test_selbstverbesserung.py`

**Interfaces:**
- Consumes: Task 1–4; `wartung._fehler_gruppen()`, `wartung._probestart(dateiname)`; Werkstatt-Wünsche `pfade.GEDAECHTNIS/"werkstatt-wuensche.md"` (offene Zeilen `- [ ] …`); Ideenbuch-Urteil „werkstatt“ landet bereits als Wunsch dort.
- Produces:
  - `init(**helfer)` mit `programm: Path`, `daten: Path`, `ratgeber: callable(cfg)->list`, `massstab: callable()->str`, `probestart: callable(datei)->(bool,str)`, `melden: callable(dict)`, `bauen` (Standard `programmierer.bauen`), `gesundheit` (Standard `gesundheit.pruefen`).
  - `nachtlauf() -> dict` → `{"gemacht": [eintrag...], "grund": str|None}`; Aufgaben-Reihenfolge: bis zu 2 Fehlergruppen (≤ 3 Versuche je Fehler-Schlüssel `datei+fehler`), dann 1 Verbesserung (ältester offener Werkstatt-Wunsch, sonst Fehlerjagd: Claude Code prüft die zuletzt geänderte bzw. fehleranfälligste Datei ganz).
  - Ablauf je Aufgabe: `werkbank.anlegen` → `bauen` → Größengrenze (6 Dateien / 400 Zeilen) → `gesundheit` der Werkbank `ok` und `neue_funde == []` → bei Reparatur muss mind. eine Datei unter `tests/` neu/geändert sein → `ratgeber_urteil` (`ja >= 2`) → `schutz.einstufen` → frei: `einbauen` / sonst Status `wartet_auf_ja` + Meldung „Ich möchte etwas an deinem Schutz ändern – Einbauen?“.
  - `einbauen(nr) -> dict`: Marke `daten/einbau-laeuft.json` (nr, Dateien, Sicherungsordner) schreiben → `werkbank.uebertragen` → `probestart` für jede geänderte `.py` (bzw. `watson_studio.py`, falls nur html) + `gesundheit(programm)` → Fehler: `werkbank.zurueck`, Status `zurueckgenommen` → Erfolg: Patch nach `daten/selbstverbessert/<nr>.patch`, Status `eingebaut`, Marke löschen, `werkstatt_uebernehmen(nr)` (Task 6).
  - `erlauben(nr) -> dict` (Bens Ja für `wartet_auf_ja` → `einbauen`), `rueckgaengig(nr) -> dict` (Sicherung zurück, Status `rueckgaengig`), `liste(tage=7) -> list[dict]` (Felder: `nr, datum, art, titel, erklaerung (1–2 Sätze für Ben), status, dateien`), `aufraeumen_nach_start() -> bool` (Marke vorhanden → `werkbank.zurueck`, Status `zurueckgenommen`, Grund „Watson wurde während des Einbaus beendet“).
  - Speicher: `daten/selbstverbessert.json` `{"naechste": int, "eintraege": [...], "versuche": {schluessel: int}}`.
  - Neuer Status ist aktiv nach Neustart: nach Einbau ruft `nachtlauf` am Ende einmal `melden({"art": "neustart_noetig"})`; Watson startet sich nachts **nicht** selbst neu (Bens Laptop-Regeln: still).
- Morgenbericht-Text (in `liste`-Einträgen `erklaerung`) kommt aus Claudes Schlusssatz („ERKLÄRUNG FÜR DEN NUTZER: …“ im Prompt verlangt).

- [ ] **Step 1: Tests** (alles mit Fakes, tmp-Ordner als Programm): `test_reparatur_wird_eingebaut` (Fake-bauen ändert `a.py` + `tests/test_a.py`, Fake-Gesundheit ok, 2× JA → Status `eingebaut`, Ziel geändert, Patch-Datei existiert), `test_ohne_test_keine_reparatur` (nur `a.py` geändert → Status `abgelehnt`, Grund nennt fehlenden Test), `test_rote_tests_nicht_eingebaut`, `test_nur_ein_ja_nicht_eingebaut`, `test_schutz_wartet_auf_ja_und_erlauben` (`waechter.py` geändert → `wartet_auf_ja`; `erlauben(nr)` → `eingebaut`), `test_probestart_kaputt_zurueck` (Fake-probestart False → `zurueckgenommen`, Ziel unverändert), `test_rueckgaengig`, `test_abo_grenze_nichts_halbes` (Fake-bauen ok False „usage limit“ → kein Eintrag `eingebaut`, `grund` enthält die Grenze, Programm unverändert), `test_abbruch_waehrend_einbau` (Marke + halb kopiert anlegen → `aufraeumen_nach_start()` True, Ziel wieder alt), `test_drei_versuche_dann_schluss` (gleicher Fehler 4× → 4. Nacht ruft `bauen` nicht), `test_groessengrenze` (7 Dateien → abgelehnt).
- [ ] **Step 2–4:** FAIL → umsetzen → grün (ganze Suite).
- [ ] **Step 5:** Commit `Selbst-Verbesserung: Nachtlauf mit Werkbank, Ratgebern und Rückgängig`.

### Task 6: Werkstatt-Kopie mitnehmen (kein Überschreiben)

**Files:**
- Modify: `studio/selbstverbesserung.py`
- Test: `studio/tests/test_selbstverbesserung.py` (ergänzen)

**Interfaces:**
- Produces: `werkstatt_uebernehmen(nr) -> str` ∈ `"uebernommen" | "liegt_bereit" | "keine_werkstatt"`. Werkstatt-Pfad aus Einstellung `werkstatt_kopie` (Bens Laptop: `C:\Users\NAME\Code\watson`, wird in Task 7 gesetzt). Bedingungen: Ordner hat `.git`, `git status --porcelain` leer, Zweig `main`. Dann `git apply --directory=studio <patch>`, Tests in `<werkstatt>/studio` mit `gesundheit.pruefen`, bei grün `git commit -m "Walter: <titel>"` + Trailer `Selbst-Verbesserung: <nr>` (nur lokal); bei rot `git checkout -- .` und `liegt_bereit`.
- `liegende_patches() -> list[Path]` für die Werkstatt (Claude prüft vor jedem Ausrollen; Hinweis in `CLAUDE.md` des Repos ergänzen: „Vor dem Kopieren ins installierte Programm `selbstverbesserung.liegende_patches()` prüfen“).

- [ ] **Step 1: Tests** (echtes `git init` im tmp-Ordner): `test_sauber_wird_committet`, `test_unsauber_liegt_bereit` (vorher ungespeicherte Änderung → `liegt_bereit`, nichts committet), `test_ohne_werkstatt` (keine Einstellung → `keine_werkstatt`).
- [ ] **Step 2–5:** FAIL → umsetzen → grün → Commit `Selbst-Verbesserung: Werkstatt-Kopie mitnehmen`.

### Task 7: Anbinden – Abendrunde, Handy, ehrliche Texte, Selbst-Beobachtung

**Files:**
- Modify: `studio/watson_studio.py` (init von `selbstverbesserung`/`programmierer`; `aufraeumen_nach_start()` beim Start; API-Methoden `selbst_liste()`, `selbst_rueckgaengig(nr)`, `selbst_erlauben(nr)`; leere Antwort → `fehler_melden("Leere Antwort", text=frage[:200])`), `studio/wachstum.py` (in `abendrunde` nach `wartung`: Schritt `("selbstverbesserung", H["selbstverbesserung"].nachtlauf)`; in `wartung.nachtpruefung` die alten alt/neu-Vorschläge + Fehlerjagd nur, wenn Claude Code nicht bereit), `studio/herzschlag.py` (Auftrag > 30 Min im Status „läuft“ → `fehler_melden("Hängender Auftrag", text=titel)`; morgens Meldung „Heute Nacht verbessert: …“), `studio/handy.py` (`_handy_aktion`: `selbst_liste`, `selbst_rueckgaengig`; `selbst_erlauben` nur über `/api/sicher/` → Fingerabdruck), `studio/handy.html` (Menü-Kachel „Verbesserungen“: Liste der letzten 7 Tage mit Erklärung, Status, Knopf „Rückgängig“ bzw. „Einbauen?“), `studio/selbst.py` + `studio/tatpruefung.py` (Texte: Walter KANN sich jetzt selbst verbessern, nachts mit Prüfung; Beweis für „programm_geaendert“ = Eintrag in `selbstverbessert.json` der letzten 48 h), Einstellung `werkstatt_kopie` in Bens `einstellungen.json` setzen, `README.de.md`/`README.md` Abschnitt „Selbst-Verbesserung“.
- Test: `studio/tests/test_selbstverbesserung_anbindung.py`, `studio/tests/js/` falls Handy-Logik prüfbar.

- [ ] **Step 1: Tests** – `test_abendrunde_ruft_nachtlauf` (Fake-Modul in `wachstum.H`), `test_handy_liste_und_rueckgaengig` (Handler mit Fake-API), `test_erlauben_braucht_fingerabdruck` (`/api/handy/selbst_erlauben` gibt es nicht; `/api/sicher/selbst_erlauben` ohne Bestätigung → 403 `bestaetigen`), `test_tatpruefung_glaubt_belegte_selbstaenderung` (Eintrag `eingebaut` vor 1 h → „Ich habe mein Programm verbessert“ nicht falsch), `test_haengender_auftrag_wird_gemeldet`.
- [ ] **Step 2–4:** FAIL → umsetzen → grün (ganze Suite) → Bildschirmfoto der Kachel (hell/dunkel) prüfen.
- [ ] **Step 5:** ins installierte Programm kopieren (inkl. `tests/`), einmal von Hand `nachtlauf()` mit echtem Claude Code auf einem harmlosen offenen Fehler laufen lassen, Ergebnis ansehen, Commit `Selbst-Verbesserung angebunden`.

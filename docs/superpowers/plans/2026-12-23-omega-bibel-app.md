# Omega-Bibel-App Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Walters Bibel-Abteilung als eigenständige, offline laufende Windows-App „Omega-Bibel“ (eigenes Git-Projekt), frei von Urheberrechtsproblemen, mit Copy-Paste-KI, EN|DE-Schalter, weiteren gemeinfreien deutschen Bibeln, Selbst-Download unfreier Zusatz-Module und einmaliger Datenübernahme aus Walter.

**Architecture:** Einmalige Kopie (Weg B) der Walter-Module `bibel.py`, `bibliothek.py`, `schule.py` und des Bibel-Teils von `handy.html` in ein neues Projekt `C:\Users\jimme\Code\omega-bibel`. Ein kleiner Python-Server (nur 127.0.0.1, zufälliger Port, Einmal-Schlüssel) liefert `omega.html` und `/api/<aktion>`; pywebview zeigt ihn als Fenster. Mitgelieferte Daten unter `app/daten/`, Nutzerdaten unter `%LOCALAPPDATA%\OmegaBibel\`.

**Tech Stack:** Python 3.12, pywebview, pysword 0.2.8 (MIT; SWORD zText/zCom lesen), pytest, Node nur für `node --check` der Seite, PowerShell-Installer wie bei W.

**Spec:** `C:\Users\jimme\Code\watson\docs\superpowers\specs\2026-12-23-omega-bibel-app-design.md`

## Global Constraints

- Nichts Unfreies im Projekt oder Installer: KingComments, GerStrongsGreek (CC BY-NC-ND 4.0), Schlachter 1951, NeÜ, Leonberger nur als Selbst-Download in `%LOCALAPPDATA%\OmegaBibel\module\`.
- GerStrongsGreek: Text nie verändern/übersetzen (keine Copy-Paste-/Übersetzungsknöpfe).
- Kein Aufruf von Claude Code, kein API-Schlüssel, kein Kontingent – KI nur über Copy-Paste.
- Walter (`C:\Users\jimme\Code\watson`, installiert in `AppData\Local\Programs\Watson`) bleibt unverändert, außer Task 11.
- Server hört nur auf 127.0.0.1; ohne gültigen Einmal-Schlüssel/Sitzungs-Cookie 401.
- Lizenzen: Code GPL v3; Omega-Bibel und eigene Übersetzungen CC BY-SA 4.0; CC BY/CC BY-SA-Quellen namentlich nennen (QUELLEN.md + „Über“-Seite).
- Kein GitHub-Upload ohne Jims ausdrückliches Ja.
- Alles UTF-8; Pfade mit Leerzeichen müssen funktionieren.
- Python im Projekt: `C:\Users\jimme\Code\omega-bibel\.venv` (eigene venv, ARM64-Windows).

## Review Focus

- Zweiter Start, während die App schon läuft → zweites Fenster öffnet ohne Portfehler (zufälliger Port). Test in Task 3.
- Erster Start ohne Walter oder mit kaputten JSON-Dateien in `%LOCALAPPDATA%\Watson` → App startet leer, keine Ausnahme. Test in Task 8.
- Modul-Download ohne Internet oder abgebrochen → klare Meldung, kein halbes Modul bleibt liegen. Test in Task 7.
- Notizen/Übersetzungen mit Hebräisch, Griechisch, Emoji, Anführungszeichen → unverändert gespeichert und angezeigt. Test in Task 2.
- Eingefügter KI-Text leer oder viel zu lang → verständliche Meldung (gibt es schon in `bibliothek.eigene_uebersetzung`), gilt auch für Lektionen. Test in Task 2.

---

### Task 1: Projekt anlegen, Bibel-Kern und Daten kopieren

**Files:**
- Create: `omega-bibel/app/orte.py`, `omega-bibel/app/bibel.py` (Kopie aus `watson/studio/bibel.py`), `omega-bibel/app/daten/bibel/*` (Kopie aus `watson/studio/bibel/` samt `kommentare/`), `omega-bibel/app/daten/bibel/omega/*.txt` (aus `%LOCALAPPDATA%\Watson\bibel_modern\*.txt`), `omega-bibel/app/daten/bibel/jesus_omega.json` (aus `...\bibel_modern\jesus.json`), `omega-bibel/app/daten/uebersetzt/lexikon_de.json` (aus `%LOCALAPPDATA%\Watson\bibel_lexikon_de.json`), `omega-bibel/requirements.txt`, `omega-bibel/.gitignore`, `omega-bibel/LICENSE` (GPL v3 aus watson)
- Test: `omega-bibel/tests/test_bibel.py` (Kopie aus watson, angepasst), `omega-bibel/tests/conftest.py`

**Interfaces:**
- Produces: `orte.INHALT: Path` (= `app/daten`), `orte.NUTZER: Path` (= `%LOCALAPPDATA%\OmegaBibel`, wird angelegt), `orte.nutzer(name: str) -> Path`.
- Produces: `bibel.ORDNER = orte.INHALT / "bibel"`, `bibel.OMEGA_ORDNER = ORDNER / "omega"` (ersetzt `WALTER_ORDNER`; interner Schlüssel bleibt `"walter"`), `bibel.MARK_DATEI = orte.nutzer("bibel_markierungen.json")`, `bibel.NOTIZ_DATEI = orte.nutzer("bibel_notizen.json")`; Lexikon-Deutsch liest zuerst `orte.nutzer("lexikon_de.json")`, dann `orte.INHALT/"uebersetzt"/"lexikon_de.json"`.

- [ ] **Step 1:** `git init C:\Users\jimme\Code\omega-bibel`, venv anlegen, `requirements.txt` = `pywebview`, `pysword==0.2.8`, `pytest`; `.gitignore` = `.venv/`, `__pycache__/`, `*.pyc`, `ausgabe/`.
- [ ] **Step 2:** Daten und `bibel.py` kopieren (Liste oben), `tests/test_bibel.py` aus Walter kopieren; `conftest.py` setzt `LOCALAPPDATA` auf `tmp_path` und fügt `app/` in `sys.path` ein.
- [ ] **Step 3: Failing test** in `tests/test_bibel.py`:

```python
def test_omega_kommt_aus_dem_app_ordner():
    import bibel, orte
    assert bibel.OMEGA_ORDNER == orte.INHALT / "bibel" / "omega"
    assert "Gott" in bibel.stelle("Joh 3,16", uebersetzung="walter")[0]["text"]
    assert "Watson" not in str(bibel.MARK_DATEI)
```

- [ ] **Step 4:** `.venv\Scripts\python -m pytest tests -q` → FAIL (kein `orte`).
- [ ] **Step 5:** `orte.py` schreiben, in `bibel.py` alle `LOCALAPPDATA/Watson`-Pfade auf `orte` umstellen.
- [ ] **Step 6:** Tests → alle PASS (auch die kopierten Walter-Tests).
- [ ] **Step 7:** Commit `Omega-Bibel: Projekt, Bibel-Kern und freie Daten`.

### Task 2: Bibliothek und Bibelschule ohne Walter-KI, EN|DE-Daten

**Files:**
- Create: `app/bibliothek.py`, `app/schule.py` (Kopien), `app/daten/uebersetzt/bibliothek_de.json` (aus `%LOCALAPPDATA%\Watson\bibliothek_de.json`)
- Test: `tests/test_bibliothek.py`, `tests/test_schule.py` (Kopien + neue Tests)

**Interfaces:**
- Consumes: `orte.INHALT`, `orte.nutzer()`.
- Produces: `bibliothek.kommentare(code, kap, vers, ue=None) -> list[dict]` mit zusätzlich `"text_en": str`, `"text_de": str | None` (bestehende Felder bleiben); `bibliothek.eintrag(...)` ebenso mit `text_en`/`text_de`.
- Produces: `bibliothek.kopiervorlage(schluessel) -> {"text"}|{"error"}`, `bibliothek.eigene_uebersetzung(schluessel, text) -> {"ok": True}|{"error"}` (wie in Walter, Commit 701b5cd); gespeichert in `orte.nutzer("bibliothek_de.json")`, mitgelieferte Übersetzungen aus `orte.INHALT/"uebersetzt"/"bibliothek_de.json"` (Nutzer schlägt Mitgeliefertes).
- Produces: `schule.lektion_vorlage(eingabe: str, zielgruppe: str, dauer: int) -> {"text": str}` (Anweisung + Bibeltexte für eigene KI, verlangt JSON im bestehenden Lektionsformat), `schule.lektion_einfuegen(text: str) -> {"id": str}|{"error"}`, `schule.aendern_vorlage(lek_id: str, wunsch: str) -> {"text"}|{"error"}`, `schule.aenderung_einfuegen(lek_id: str, text: str) -> {"ok": True}|{"error"}`.
- Entfernt: `bibliothek.uebersetzen_starten/uebersetzung_stand/_uebersetze`, `schule.lektion_starten/lektion_erstellen/aendern_starten`, jeder Import von `bibel_modern`.

- [ ] **Step 1: Failing tests:**

```python
def test_kommentar_hat_beide_sprachen():
    k = next(x for x in bibliothek.kommentare("JOH", 3, 16, "walter") if x["id"] == "tyndale")
    assert k["text_en"] and k["text_de"]            # Tyndale Joh 3 ist mitgeliefert übersetzt
    assert k["text"] == k["text_de"]

def test_sonderzeichen_bleiben(tmp_path):
    s = next(x for x in bibliothek.kommentare("JOH", 3, 16, "walter") if x["id"] == "jamieson-fausset-brown")["schluessel"]
    t = 'ἀγάπη – אהבה „Liebe“ 🙂'
    assert bibliothek.eigene_uebersetzung(s, t) == {"ok": True}
    assert next(x for x in bibliothek.kommentare("JOH", 3, 16, "walter") if x["schluessel"] == s)["text_de"] == t

def test_lektion_per_copy_paste():
    v = schule.lektion_vorlage("Joh 3,1-16", "Erwachsene", 60)
    assert "Nikodemus" in v["text"] or "Nicodemus" in v["text"]
    assert "error" in schule.lektion_einfuegen("   ")
    assert "error" in schule.lektion_einfuegen("kein json")
    r = schule.lektion_einfuegen('{"titel": "Neu geboren", "abschnitte": []}')
    assert schule.lektion_laden(r["id"])["titel"] == "Neu geboren"

def test_kein_claude_mehr():
    import pathlib
    for f in pathlib.Path("app").glob("*.py"):
        assert "bibel_modern" not in f.read_text(encoding="utf-8")
```

(Ist Tyndale Joh 3,16 nicht in `bibliothek_de.json`, im ersten Test einen vorhandenen Schlüssel aus der Datei nehmen.)
- [ ] **Step 2:** Tests → FAIL.
- [ ] **Step 3:** Umsetzen wie in Interfaces; Lektions-JSON wird mit dem bestehenden `schule._json_aus` geparst und mit `schule.lektion_speichern` gespeichert.
- [ ] **Step 4:** Tests → PASS.
- [ ] **Step 5:** Commit `Omega-Bibel: Bibliothek und Schule mit Copy-Paste statt Walter-KI`.

### Task 3: Server und Fenster

**Files:**
- Create: `app/server.py`, `omega.py` (Start)
- Test: `tests/test_server.py`

**Interfaces:**
- Consumes: alle Funktionen aus Task 1–2 (und später 6–8).
- Produces: `server.starten() -> tuple[ThreadingHTTPServer, str]` (Server auf `127.0.0.1:0`, gibt Einmal-Adresse `http://127.0.0.1:<port>/start?t=<schluessel>` zurück); `server.AKTIONEN: dict[str, Callable[[dict], dict]]` – Namen wie in Walter ohne Präfix-Wechsel: `bibel_inhalt, bibel_kapitel, bibel_springen, bibel_querverweise, bibel_parallel, bibel_grundtext, bibel_lexikon, bibel_lexsuche, bibel_kommentare, bibel_eintrag, bibel_kopiervorlage, bibel_eigene_uebersetzung, bibel_zeitleiste, bibel_karte, bibel_notiz, bibel_register, bibel_markieren, bibel_volltext, schule_lektionen, schule_laden, schule_speichern, schule_loeschen, schule_datei, schule_plaene, schule_plan_start, schule_plan_ende, schule_plan_haken, schule_plan_druck, schule_vorlage, schule_einfuegen, schule_aendern_vorlage, schule_aendern_einfuegen`. POST `/api/<aktion>` mit JSON; GET `/` liefert `omega.html`.
- `/start?t=` setzt Cookie `omega_sitzung` (HttpOnly, SameSite=Strict, 12 h) und leitet auf `/` um; Schlüssel einmalig, 60 s gültig (Logik wie `handy._laptop_eintritt` in Walter).
- `omega.py`: startet Server, öffnet `webview.create_window("Omega-Bibel", url, width=1100, height=900)`, Datenablage `orte.NUTZER/".webview"`.

- [ ] **Step 1: Failing tests** (echter Server auf zufälligem Port):

```python
def test_ohne_schluessel_401(): ...           # POST /api/bibel_inhalt ohne Cookie -> 401
def test_schluessel_einmalig(): ...           # /start?t=x -> 302 + Cookie; zweites Mal -> 403
def test_aktion_mit_cookie(): ...             # bibel_inhalt -> 66 Bücher in "buecher"
def test_zwei_server_gleichzeitig(): ...      # zweimal server.starten() -> zwei verschiedene Ports, beide antworten
def test_unbekannte_aktion_404(): ...
```

- [ ] **Step 2:** Tests → FAIL.
- [ ] **Step 3:** `server.py` umsetzen (Antwort-Logik der Bibel-/Schul-Zweige aus `watson/studio/handy.py` Zeilen ~615–720 übernehmen, ohne `schule_omega*`, `schule_nacht`, `bibel_offline`, `bibel_uebersetzen`, `bibel_uebersetzung`); `omega.py` schreiben.
- [ ] **Step 4:** Tests → PASS.
- [ ] **Step 5:** Commit `Omega-Bibel: lokaler Server mit Einmal-Schlüssel und Fenster`.

### Task 4: Oberfläche omega.html mit EN|DE-Schalter

**Files:**
- Create: `app/omega.html`, `app/assets/omega-logo.png` (eigenes, schlichtes Logo – kein W-Logo), `app/markdown.js` (Kopie, falls vom Bibel-Teil benutzt)
- Test: `tests/test_seite.py`

**Interfaces:**
- Consumes: `server.AKTIONEN`-Namen aus Task 3.
- Inhalt: aus `watson/studio/handy.html` herauslösen: CSS-Regeln für `#bibelSeite`, `#bb*`, `.bb*`, `.km*`, `.kmChips`, `.lx*`, `.gt*`, `.par*`, `.sk*`, Farbpunkte, Grundvariablen/Hell-Dunkel; HTML `#bibelSeite`; JS-Funktionen `bb*`, `km*`, `sk*`, `ki*`, `kiKnoepfe`, `herkunftText`, `esc`, `$`. Weglassen: Login, Chat, Menü, Video, Stimme, Service Worker, `ob*` (Offline-Handy), „Walter übersetzt“-Knöpfe, Omega-Vorschläge. `hx(aktion, daten)` ruft `/api/<aktion>`.
- Neu: Schalter `EN | DE` (id `bbSprache`) im Kommentar-/Lexikonbereich, Wahl in `localStorage["omega_sprache"]`, Standard `de`; DE zeigt `text_de`, sonst `text_en` mit `kiKnoepfe`. Schule: „Neue Lektion“/„Ändern“ zeigen Kopieren- und Einfügen-Felder (`schule_vorlage`/`schule_einfuegen` …). Seitentitel „Omega-Bibel“; Fußleiste „Über“ (Task 9).

- [ ] **Step 1: Failing tests:** `test_seite_ohne_walter_reste` (Datei enthält nicht `bibel_uebersetzen`, `obAntwort`, `serviceWorker`, `Walter übersetzt`, `/api/handy/`), `test_seite_hat_schalter` (enthält `id="bbSprache"`), `test_js_syntax` (Skripte extrahieren, `node --check` → Exit 0), `test_seite_wird_ausgeliefert` (GET `/` mit Cookie → 200, `text/html`).
- [ ] **Step 2:** Tests → FAIL.
- [ ] **Step 3:** `omega.html` bauen wie oben.
- [ ] **Step 4:** Tests → PASS; dann `omega.py` von Hand starten und prüfen: Joh 3 lesen, Markieren, Notiz, Kommentar EN↔DE, Kopieren, Karte, Lektion öffnen.
- [ ] **Step 5:** Commit `Omega-Bibel: eigene Oberfläche mit EN|DE`.

### Task 5: Prüf-Skript, Quellen und Über-Seite

**Files:**
- Create: `tools/pruefen.py`, `erlaubt.json`, `QUELLEN.md` (aus `watson/studio/bibel/QUELLE.txt`, ergänzt), `README.md` (Deutsch, kurz: was, Installieren, Lizenzen), `app/ueber.html`
- Test: `tests/test_pruefen.py`

**Interfaces:**
- Produces: `pruefen.unbekannte_dateien(wurzel: Path) -> list[str]` – jede Datei unter `app/daten/` muss in `erlaubt.json` stehen (`{"pfad-muster": {"quelle", "lizenz"}}`, Muster mit `*`); `python tools/pruefen.py` Exit 1 bei Funden, sonst 0. Später von Task 6 erweitert.
- `ueber.html`: Liste aller Quellen mit Lizenz und Link, Satz zu Selbst-Download-Modulen, Lizenz von Code und Omega-Bibel.

- [ ] **Step 1: Failing test:** fremde Datei `app/daten/bibel/kingcomments.json.gz` in einer Kopie (tmp) → `unbekannte_dateien` meldet sie; echtes Projekt → leere Liste.
- [ ] **Step 2–4:** FAIL → umsetzen → PASS.
- [ ] **Step 5:** Commit `Omega-Bibel: Lizenz-Prüfung, Quellen, Über-Seite`.

### Task 6: Weitere gemeinfreie deutsche Bibeln

**Files:**
- Create: `tools/bibeln_holen.py`, `app/sword.py`, `app/daten/bibel/<schluessel>.txt.gz` und `<schluessel>_zuordnung.txt.gz` (wo nötig)
- Modify: `app/bibel.py` (Fassungs-Liste), `erlaubt.json`, `QUELLEN.md`, `app/ueber.html`
- Test: `tests/test_bibeln.py`

**Interfaces:**
- Produces: `sword.bibel_zeilen(modul_ordner: Path, conf: dict) -> Iterator[str]` – Zeilen `"JOH 3:16 Text"` (Walter-Codes), Text ohne SWORD-Markup, über `pysword` (`SwordBible(..., module_type="ztext", versification=<conf Versification klein>)`); `sword.conf_lesen(pfad: Path) -> dict`.
- Produces: `bibel.FASSUNGEN: dict[str, dict]` = `{schluessel: {"titel", "datei", "gruppe"}}`, Gruppen `"heute"`, `"klassisch"`, `"katholisch"`, `"selbst geladen"`; `bibel.TITEL`/`DATEI` werden daraus abgeleitet. Neue Schlüssel: `elb1871, elb1905, textbibel, tafel, zuercher, albrecht, luther1545, reinhardt, allioli, gruenewald, offenebibel` (CrossWire: GerElb1871, GerElb1905, GerTextbibel, GerTafel, GerZurcher, GerAlbrecht, GerBoLut, GerReinhardt, GerAllioli1839, GerGruenewald, GerOffBiSt).
- `nach_luther/von_luther` lesen `<schluessel>_zuordnung.txt.gz`, wenn vorhanden (bisher nur Menge); Module mit `Versification=KJV` brauchen keine Zuordnung, andere bekommen sie über `_ausrichten` aus `watson/tools/bibel_daten.py` (nach `tools/` kopieren).
- `tools/bibeln_holen.py`: lädt `https://www.crosswire.org/ftpmirror/pub/sword/packages/rawzip/<Modul>.zip`, wandelt um, schreibt gz-Datei, prüft `DistributionLicense` ∈ {`Public Domain`, `Creative Commons: BY-SA 4.0`} sonst Abbruch.

- [ ] **Step 1: Failing tests:** jede neue Fassung lädt und hat Joh 3,16 bzw. (Teil-Bibeln) einen Vers ihres Umfangs; `bibel.parallel("JOH", 3, andere=("walter","elb1905","zuercher"))` liefert alle drei für Vers 16; Zürcher-Ps 51 steht nach `nach_luther` auf demselben Luther-Vers wie Luther Ps 51 (Überschrift-Verschiebung); `pruefen` meldet nichts.
- [ ] **Step 2:** FAIL.
- [ ] **Step 3:** `sword.py`, `bibeln_holen.py` umsetzen, Skript laufen lassen, Dateien einchecken, Fassungs-Auswahl in `omega.html` mit `<optgroup>` je Gruppe.
- [ ] **Step 4:** PASS.
- [ ] **Step 5:** Commit `Omega-Bibel: elf weitere freie deutsche Bibeln`.

### Task 7: Zusatz-Module zum Selbst-Herunterladen

**Files:**
- Create: `app/module.py`, `app/zld.py`
- Modify: `app/server.py` (Aktionen `module_liste`, `module_holen`, `module_entfernen`), `app/bibliothek.py` (Nutzer-Kommentare), `app/bibel.py` (Nutzer-Bibeln, Strong-Lexikon), `app/omega.html` (Seite „Zusatz-Module“)
- Test: `tests/test_module.py`

**Interfaces:**
- Produces: `module.KATALOG: list[dict]` = Einträge `{"id": "GerKingComments", "art": "kommentar"}`, `{"id": "GerStrongsGreek", "art": "lexikon"}`, `{"id": "GerSch", "art": "bibel"}`, `{"id": "GerNeUe", "art": "bibel"}`, `{"id": "GerLeoNA28", "art": "bibel"}`.
- `module.liste() -> list[dict]` (je Eintrag `id, art, titel, lizenz, about, installiert: bool`; Titel/Lizenz/About aus der CrossWire-conf, beim ersten Aufruf aus `mods.d.tar.gz` geholt und unter `orte.nutzer("module")` zwischengespeichert).
- `module.holen(mod_id: str, bestaetigt: bool) -> {"ok": True}|{"error": str}` – ohne `bestaetigt=True` Fehler „Bitte Lizenz bestätigen“; Download in Temp-Ordner, umwandeln, erst dann nach `orte.nutzer("module")/<id>/` verschieben (atomar); bei Netzfehler `{"error": "Keine Verbindung zu CrossWire – später noch einmal versuchen."}` und nichts bleibt liegen.
- Umwandlung: Kommentar → `kommentar.json.gz` im Format von `app/daten/bibel/kommentare/*.json.gz` (`{"kapitel": {"JOH 3": [[vers, text], …]}}`), erscheint in `bibliothek.verzeichnis()` mit `"lizenz": "nur persönlich – nicht weitergeben"`, `"selbst_geladen": True`; Bibel → `<id>.txt.gz` + Fassung in Gruppe „selbst geladen“; Lexikon → `zld.eintraege(ordner) -> dict[str, str]` (Schlüssel wie `G0025`), angezeigt in `bibel.lexikon()` als Feld `"kautz"`, ohne Bearbeitungs- oder KI-Knöpfe.
- `module.entfernen(mod_id) -> {"ok": True}`.

- [ ] **Step 1: Failing tests:** `holen` ohne Bestätigung → error; `holen` mit gesperrtem Netz (monkeypatch `urllib.request.urlopen` wirft `URLError`) → error und Ordner `module/GerKingComments` existiert nicht; mit kleinem Test-Modul (aus echtem GerKingComments-Zip einmal ein Buch in `tests/daten/` – NICHT ins Projekt, sondern beim Test frisch laden und `pytest.skip`, wenn offline) → Kommentar Joh 3,16 erscheint in `bibliothek.kommentare`; `pruefen` ignoriert `%LOCALAPPDATA%` (prüft nur `app/daten`).
- [ ] **Step 2:** FAIL.
- [ ] **Step 3:** Umsetzen; `zld.py` liest `.idx/.dat` und `.zdx/.zdt` (zlib-Blöcke) nach SWORD-zLD-Format.
- [ ] **Step 4:** PASS; von Hand: KingComments und Strong-Lexikon über die Seite laden, Lizenztext erscheint vorher.
- [ ] **Step 5:** Commit `Omega-Bibel: Zusatz-Module selbst herunterladen`.

### Task 8: Daten aus Walter einmal übernehmen

**Files:**
- Create: `app/uebernahme.py`
- Modify: `omega.py` (vor dem Fensterstart aufrufen)
- Test: `tests/test_uebernahme.py`

**Interfaces:**
- Produces: `uebernahme.einmal(walter: Path = Path(LOCALAPPDATA)/"Watson", ziel: Path = orte.NUTZER) -> dict` – kopiert, falls vorhanden: `bibel_markierungen.json`, `bibel_notizen.json`, `bibel_leseplaene.json`, `bibliothek_de.json`, `bibliothek_de_herkunft.json`, `bibelschule/` (ganzer Ordner); legt `ziel/"uebernommen.json"` mit Datum und Liste an; läuft nie zweimal; Rückgabe `{"uebernommen": [namen], "fehler": [namen]}`. Kaputte JSON-Datei → in `fehler`, Rest läuft weiter; vorhandene Ziel-Dateien werden nicht überschrieben.

- [ ] **Step 1: Failing tests:** alles vorhanden → kopiert + Marker; zweiter Aufruf → `{"uebernommen": []}`; Walter-Ordner fehlt → leeres Ergebnis, kein Fehler; kaputtes `bibel_notizen.json` → in `fehler`, Markierungen trotzdem übernommen.
- [ ] **Step 2–4:** FAIL → umsetzen → PASS.
- [ ] **Step 5:** Commit `Omega-Bibel: Daten aus Walter einmalig übernehmen`.

### Task 9: Installer und Startmenü

**Files:**
- Create: `installer/setup.ps1`, `installer/bauen.ps1`, `installer/deinstallieren.ps1` (nach Vorbild `watson/installer/`, aber ohne Walter-Teile)
- Test: Handprüfung (siehe Steps)

**Interfaces:**
- Installiert nach `%LOCALAPPDATA%\Programs\OmegaBibel`, legt venv an, installiert `requirements.txt` (ohne pytest), Startmenü-Verknüpfung „Omega-Bibel“ → `pythonw.exe omega.py`; `bauen.ps1` erzeugt `installer/Ausgabe/OmegaBibel-Setup-<version>.zip` und ruft vorher `tools/pruefen.py` auf (Abbruch bei Funden).

- [ ] **Step 1:** Skripte schreiben.
- [ ] **Step 2:** `bauen.ps1` laufen lassen → ZIP entsteht, `pruefen` meldet nichts.
- [ ] **Step 3:** In einen Test-Ordner installieren, Verknüpfung starten → Fenster „Omega-Bibel“, Joh 3,16 lesbar, deine Markierungen sind da; dann deinstallieren.
- [ ] **Step 4:** Commit `Omega-Bibel: Installer`.

### Task 10: Knopf in Walter

**Files:**
- Modify: `watson/studio/watson_studio.py` (`Api.omega_oeffnen`), `watson/studio/app.html` (in der Bibel-Leiste ein Eintrag „In Omega-App öffnen“, nur sichtbar, wenn installiert)
- Test: `watson/studio/tests/test_omega_app.py`

**Interfaces:**
- Produces: `Api.omega_status() -> {"installiert": bool}` (prüft `%LOCALAPPDATA%\Programs\OmegaBibel\omega.py`), `Api.omega_oeffnen() -> {"ok": True}|{"error": str}` (startet `pythonw.exe omega.py` versteckt, ohne `CLAUDE*`-Umgebungsvariablen).

- [ ] **Step 1: Failing test:** ohne Installation → `omega_status()["installiert"] is False` und `omega_oeffnen()` gibt `error`.
- [ ] **Step 2–4:** FAIL → umsetzen → PASS (ganze Walter-Testreihe grün).
- [ ] **Step 5:** Vor dem Einbau in Walter die Regeln aus der Erinnerung beachten (Walter-Patches prüfen, Sicherung, CLAUDE-Variablen entfernen), dann Commit `W: Omega-App aus Walter öffnen`.

### Task 11: Abschluss

- [ ] **Step 1:** Ganze Testreihe beider Projekte grün; `tools/pruefen.py` → 0 Funde.
- [ ] **Step 2:** Jim die App zeigen; GitHub-Upload (neues Repo `omega-bibel`) nur nach seinem Ja.

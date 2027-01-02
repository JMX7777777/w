"""Codeprüfer (02.01.2027, Wunsch des Nutzers): Qwen 4 hält Watsons Programm in Ordnung. Alles auf dem Laptop.

Es liest in ruhigen Zeiten Funktion für Funktion. Ein kleines Gehirn irrt sich oft, darum zählt nur, was bewiesen ist:
  1. FINDEN      Es spielt die Funktion mit Beispielen durch und prüft jede Bedingung (KOENNEN["finden"]).
  2. BEWEISEN    Es schreibt einen Test, der das richtige Verhalten verlangt. Er muss in einer Kopie des Programms rot sein.
  3. REPARIEREN  Es schreibt die Funktion neu. Der Test und alle verwandten Tests müssen grün sein (drei Versuche).
                 War der Test selbst falsch, darf es ihn berichtigen: vorher rot, danach grün, sonst gilt er nicht.
  4. EINBAUEN    macht selbstverbesserung.py wie immer: alle Tests, Alltagsprüfung, drei Prüfer, Probestart, Rückgängig.
Gelingt die Reparatur nicht, bekommt Claude den Beweis. Abgelehnte Funde liest es vor der nächsten Suche.
"""
import ast
import hashlib
import json
import os
import re
import subprocess
import tempfile
import threading
import time
from pathlib import Path

import gesundheit
import lernheft
import notaus
import pfade
import qwen_lokal
import schutz
import werkbank

DATEI = pfade.DATEN / "codepruefer.json"
DAUER = 10 * 60              # so lange am Stück
VERSUCHE = 3
ZEILEN = (4, 80)             # kürzere haben kaum Fehler, längere überfordern es
_lock = threading.Lock()

KOENNEN = {
    "finden": """Du bist ein sehr erfahrener Python-Prüfer. Geh so vor:
1. Sag in einem Satz, was die Funktion laut Name, Beschreibung und Kommentaren tun SOLL.
2. Spiel sie mit zwei bis drei kleinen Beispielen Zeile für Zeile durch: normale Eingabe, leere Eingabe, Grenzfall.
3. Prüf jede Bedingung einzeln: < oder <=, and oder or, in oder not in, + oder -, min oder max, erster und letzter Eintrag, None, leere Liste, vertauschte Zweige.
4. Passt ein Ergebnis nicht zu dem, was sie tun soll, ist das ein Fehler. Stil zählt nicht.
Halte dich kurz. Schreib am Ende genau eines von beiden:
KEIN FEHLER
oder
FEHLER: <ein Satz>
```python
<ein kleiner pytest-Test, der das RICHTIGE Verhalten verlangt und deshalb jetzt fehlschlägt; beginnt mit: from MODUL import FUNKTION>
```""",
    "reparieren": """Du bist ein sehr erfahrener Python-Entwickler. Die Funktion hat einen Fehler, der Test beweist ihn.
1. Such die URSACHE, nicht nur die Stelle, an der es auffällt.
2. Ändere so wenig wie möglich, oft genügt ein einziges Zeichen oder Wort. Lösch keinen Zweig und verschieb nichts zwischen den Zweigen. Name, Eingaben, Kommentare und alles, was schon stimmt, bleiben gleich.
3. Ändere nie den Test und bau keine Sonderfälle nur für den Test ein.
Antworte nur mit der ganzen Funktion:
```python
<die reparierte Funktion>
```""",
    "schneller": """Du bist ein sehr erfahrener Python-Entwickler. Diese Funktion kostet viel Zeit.
1. Such, was unnötig oft geschieht: dasselbe in einer Schleife neu berechnen, Listen durchsuchen statt Mengen, Muster jedes Mal neu übersetzen, mehrmals durchlaufen.
2. Mach sie schneller, aber das Ergebnis muss bei JEDER Eingabe genau gleich bleiben, auch bei leeren Listen, None und Sonderfällen.
3. Name, Eingaben und Kommentare bleiben gleich. Lösch keine Prüfung.
Bringt es nichts, schreib nur: SCHON GUT. Sonst nur die ganze Funktion:
```python
<die schnellere Funktion>
```""",
    "test": """Du bist ein sehr erfahrener Python-Prüfer. Eine Funktion wurde repariert, aber der Test ist immer noch rot. Oft ist dann der Test selbst falsch.
1. Spiel den Test mit der reparierten Funktion Zeile für Zeile durch: Was kommt heraus, und was SOLL laut Name und Beschreibung herauskommen?
2. Verlangt der Test das Richtige, schreib nur: TEST STIMMT
3. Sonst schreib einen berichtigten Test. Er muss mit der alten Funktion fehlschlagen und mit der reparierten grün sein, und er prüft denselben Fehler:
```python
<der berichtigte Test>
```""",
}

# ---------------- Was ein Test von Qwen darf ----------------
ERLAUBTE_MODULE = {"pytest", "datetime", "json", "re", "math", "time", "collections", "itertools", "types", "unittest", "pathlib"}
VERBOTENE_NAMEN = {"open", "eval", "exec", "compile", "__import__", "getattr", "setattr", "delattr", "globals", "locals", "vars", "input", "breakpoint"}
VERBOTENE_TEILE = {"system", "popen", "Popen", "run", "unlink", "remove", "rmdir", "rmtree", "rename", "replace_file", "home", "expanduser", "cwd", "absolute",
                   "resolve", "symlink_to", "hardlink_to", "chmod", "modules", "builtins"}
GEFAHR = re.compile(r"\b(subprocess|Popen|notaus\.(run|popen)|unlink|rmtree|rmdir|os\.(remove|replace|rename|startfile|system|kill)|shutil\.|urlopen|requests\.|socket|"
                    r"ctypes|winreg|webview|evaluate_js|sounddevice|keyboard|pyautogui|win32\w*|smtplib|finanzen\.)")
SPERRE = '''"""Beim Ausprobieren: kein Netz, keine Programme, nichts löschen."""
import os, shutil, socket, subprocess
import pytest


@pytest.fixture(autouse=True)
def _nur_probe(monkeypatch):
    def zu(*a, **k):
        raise PermissionError("in der Probe gesperrt")
    for wo, was in ((socket.socket, "connect"), (socket.socket, "connect_ex"), (subprocess.Popen, "__init__"), (os, "remove"), (os, "unlink"), (os, "rmdir"),
                    (os, "rename"), (os, "startfile"), (os, "system"), (shutil, "rmtree"), (shutil, "move")):
        if hasattr(wo, was):
            monkeypatch.setattr(wo, was, zu)
'''


def erlaubt(code, modul):
    """Nur harmlose Tests werden überhaupt ausgeführt: bekannte Module, keine Hintertüren, keine festen Pfade."""
    try:
        baum = ast.parse(code)
    except (SyntaxError, ValueError):
        return False
    module = ERLAUBTE_MODULE | {modul}
    for n in ast.walk(baum):
        if isinstance(n, ast.Import) and any(a.name.split(".")[0] not in module for a in n.names):
            return False
        if isinstance(n, ast.ImportFrom) and (n.level or (n.module or "").split(".")[0] not in module):
            return False
        if isinstance(n, ast.Name) and n.id in VERBOTENE_NAMEN:
            return False
        if isinstance(n, ast.Attribute) and (n.attr.startswith("__") or n.attr in VERBOTENE_TEILE):
            return False
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and re.match(r"[A-Za-z]:[\\/]|[\\/~]|.*\.\.[\\/]", n.value):
            return False
    return any(isinstance(n, ast.FunctionDef) and n.name.startswith("test") for n in baum.body)


def gefaehrlich(text, funktion):
    """Löscht, sendet oder startet die Funktion etwas, auch über Helfer derselben Datei? Dann wird sie nicht ausprobiert."""
    teile = {n.name: ast.get_source_segment(text, n) or "" for n in ast.parse(text).body if isinstance(n, (ast.FunctionDef, ast.ClassDef))}
    offen, gesehen = [funktion], set()
    while offen:
        f = offen.pop()
        if f in gesehen:
            continue
        gesehen.add(f)
        if GEFAHR.search(teile.get(f, "")):
            return True
        offen += [w for w in set(re.findall(r"\w+", teile.get(f, ""))) if w in teile]
    return False


def probe(ordner, dateien, *ziele, timeout=60):
    """Tests im Ordner laufen lassen, mit SPERRE. dateien = {Pfad: Inhalt} kommt nur für den Lauf dazu. -> (Rückgabewert, Text)"""
    ordner = Path(ordner)
    for rel, inhalt in dateien.items():
        (ordner / rel).write_text(inhalt, encoding="utf-8")
    try:
        with tempfile.TemporaryDirectory(prefix="watson-probe-", ignore_cleanup_errors=True) as t:
            (Path(t) / "watson_sperre.py").write_text(SPERRE, encoding="utf-8")
            env = gesundheit.testumgebung(t)
            env["PYTHONPATH"] = t + os.pathsep + env.get("PYTHONPATH", "")
            r = notaus.run([gesundheit._python(), "-m", "pytest", *(ziele or dateien), "-q", "-p", "no:cacheprovider", "-p", "watson_sperre", "--tb=short"],
                           cwd=str(ordner), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout,
                           env=env, creationflags=gesundheit.OHNE_FENSTER)
        return r.returncode, (r.stdout or "")[-2500:]
    except subprocess.TimeoutExpired:
        return 99, "Der Test dauerte zu lange."
    finally:
        for rel in dateien:
            (ordner / rel).unlink(missing_ok=True)


# ---------------- Merken ----------------
def _laden():
    try:
        d = json.loads(DATEI.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        d = {}
    return {"gelesen": {}, "funde": [], "naechste": 1, **d}


def _aendern(f):
    with _lock, pfade.dateisperre(DATEI):
        d = _laden()
        r = f(d)
        pfade.sicher_schreiben(DATEI, json.dumps(d, ensure_ascii=False, indent=1))
    return r


def offene():
    return [f for f in _laden()["funde"] if f["status"] == "offen"]


def abhaken(nr, status, grund=""):
    """Was aus einem Fund wurde. Angenommen oder abgelehnt: beides kommt ins Lernheft."""
    def f(d):
        for x in d["funde"]:
            if x["id"] == nr:
                x.update(status=status, grund=str(grund)[:300])
                return dict(x)
    x = _aendern(f)
    if x and x.get("alt") and x.get("art") != "tempo":
        if status == "eingebaut" and x["neu"]:
            lernheft.lernen("gelungen", x["datei"], x["funktion"], x["alt"], x["satz"], neu=x["neu"])
        elif status == "abgelehnt" and not x["neu"]:             # mit Reparatur abgelehnt heißt nicht, dass der Fehler keiner war
            lernheft.lernen("kein_fehler", x["datei"], x["funktion"], x["alt"], grund or x["satz"])


def ablegen(datei, funktion, quelle, satz, test, neu, **mehr):
    def merken(d):
        d["funde"] = (d["funde"] + [{"id": d["naechste"], "zeit": time.time(), "status": "offen", "datei": datei, "funktion": funktion, "hash": _hash(quelle),
                                     "alt": quelle, "satz": satz, "test": test, "neu": neu, **mehr}])[-200:]
        d["naechste"] += 1
    _aendern(merken)


def _hash(quelle):
    return hashlib.sha1(quelle.replace("\r\n", "\n").encode("utf-8")).hexdigest()[:12]


def _lesen(pfad):
    with open(pfad, encoding="utf-8", newline="") as h:          # Zeilenenden behalten, sonst gälte die ganze Datei als geändert
        return h.read()


def _funktionen(text):
    return {n.name: n for n in ast.parse(text).body if isinstance(n, ast.FunctionDef) and ZEILEN[0] <= n.end_lineno - n.lineno + 1 <= ZEILEN[1]}


def warteschlange(programm):
    """Alles, was seit der letzten Änderung noch nicht gelesen wurde, zuletzt geänderte Dateien zuerst. -> [(datei, funktion, quelle)]"""
    gelesen, out, fassung = _laden()["gelesen"], [], lernheft.fassung()
    dateien = [p for p in Path(programm).glob("*.py") if p.name not in schutz.GESCHUETZT and not p.name.startswith(("waechter", "test"))]
    for p in sorted(dateien, key=lambda p: -p.stat().st_mtime):
        try:
            text = _lesen(p)
            fs = _funktionen(text)
        except (OSError, SyntaxError, ValueError):
            continue
        for name, n in fs.items():
            quelle = ast.get_source_segment(text, n) or ""
            if gelesen.get(f"{p.name}:{name}") != _hash(quelle) + fassung:
                out.append((p.name, name, quelle))
    return out


def stand(programm):
    d, rest = _laden(), {f"{a}:{b}" for a, b, _ in warteschlange(programm)}
    return {"gelesen": len(set(d["gelesen"]) - rest), "rest": len(rest), "bewiesen": sum(f.get("art") != "tempo" for f in d["funde"]),
            "repariert": sum(f["status"] == "eingebaut" and f.get("art") != "tempo" for f in d["funde"]),
            "schneller": sum(f["status"] == "eingebaut" and f.get("art") == "tempo" for f in d["funde"])}


# ---------------- Arbeiten ----------------
def _umfeld(text, funktion, quelle):
    """Die Helfer und festen Werte derselben Datei, die die Funktion benutzt (gekürzt)."""
    namen, out = set(re.findall(r"\w+", quelle)) - {funktion}, []
    for n in ast.parse(text).body:
        name = n.name if isinstance(n, ast.FunctionDef) else n.targets[0].id if isinstance(n, ast.Assign) and isinstance(n.targets[0], ast.Name) else None
        if name in namen:
            out.append((ast.get_source_segment(text, n) or "")[:500])
    return "\n\n".join(out)[:2200]


def _code(antwort):
    bloecke = re.findall(r"```(?:python|py)?\s*\n(.*?)```", antwort or "", re.S)
    return bloecke[-1].strip() + "\n" if bloecke else ""


def _frage(koennen, text, laenge, regel=""):
    """regel: nur zum Ausprobieren, sie gilt noch nicht (uebung.py)."""
    return qwen_lokal.frage([{"role": "system", "content": KOENNEN[koennen] + (lernheft.regeln_text(regel) if koennen == "finden" else "")}, {"role": "user", "content": text}], max_tokens=laenge, timeout=300)[0]["content"]


def _lehren():
    nein = [f for f in _laden()["funde"] if f["status"] == "abgelehnt" and f.get("grund")][-4:]
    return "\n\nDAS WAREN KEINE FEHLER (lerne daraus):\n" + "\n".join(f"- {f['funktion']}: {f['satz'][:150]} Antwort: {f['grund'][:200]}" for f in nein) if nein else ""


def _suchen(datei, funktion, quelle, text, regel=""):
    """-> (Satz, Test) oder None"""
    a = _frage("finden", f"MODUL: {datei[:-3]}\nFUNKTION: {funktion}\n\nUMFELD (nur zum Verstehen):\n{_umfeld(text, funktion, quelle)}{_lehren()}{lernheft.passend(quelle, f'{datei}:{funktion}')}\n\nZU PRÜFEN:\n{quelle}", 1100, regel)
    saetze = re.findall(r"^\W*FEHLER:\W*(.+)$", a, re.M)
    test = _code(a)
    if not saetze or not erlaubt(test, datei[:-3]):
        return None
    return saetze[-1].strip()[:300], test


def _beweist(rc, text, modul):
    """Rot, weil ein Ergebnis nicht stimmt oder die Funktion abstürzt – nicht, weil der Test selbst kaputt ist."""
    if rc != 1 or "in der Probe gesperrt" in text:
        return False
    return "AssertionError" in text or bool(re.search(r"^E\s+assert ", text, re.M)) or f"{modul}.py:" in text


def _ersetzen(text, funktion, neu):
    n = _funktionen(text)[funktion]
    zeilen, ende = text.splitlines(keepends=True), "\r\n" if "\r\n" in text else "\n"
    return "".join(zeilen[:n.lineno - 1]) + neu.rstrip().replace("\r\n", "\n").replace("\n", ende) + ende + "".join(zeilen[n.end_lineno:])


def _passt(alt, neu):
    """Genau dieselbe Funktion: gleicher Name, gleiche Eingaben, sonst nichts."""
    try:
        a, b = ast.parse(alt).body, ast.parse(neu).body
    except (SyntaxError, ValueError):
        return False
    return len(b) == 1 and isinstance(b[0], ast.FunctionDef) and b[0].name == a[0].name and ast.dump(a[0].args) == ast.dump(b[0].args) and not b[0].decorator_list


def _testname(datei, funktion):
    return f"tests/test_fund_{datei[:-3]}_{funktion.strip('_')}.py"


def _reparieren(w, datei, funktion, quelle, test, ausgabe):
    """-> (neue Funktion oder None, Test). Arbeitet nur in der Werkbank w und lässt sie unverändert zurück."""
    original, modul = _lesen(w / datei), datei[:-3]
    verwandt = [f"tests/{p.name}" for p in sorted((w / "tests").glob("test_*.py")) if re.search(rf"\b{modul}\b", p.read_text(encoding="utf-8", errors="replace"))][:12]
    for _ in range(VERSUCHE):
        neu = _code(_frage("reparieren", f"FUNKTION aus {datei}:\n{quelle}\n\nTEST:\n{test}\n\nERGEBNIS DES TESTS:\n{ausgabe[-1200:]}{lernheft.passend(quelle, f'{datei}:{funktion}')}", 1600))
        if not _passt(quelle, neu) or (GEFAHR.search(neu) and not GEFAHR.search(quelle)):
            ausgabe = "Schick genau die eine Funktion mit demselben Namen und denselben Eingaben in einem ```python-Block."
            continue
        try:
            with open(w / datei, "w", encoding="utf-8", newline="") as h:
                h.write(_ersetzen(original, funktion, neu))
            name = _testname(datei, funktion)
            rc, ausgabe = probe(w, {name: test})
            if rc != 0 and (besser := _test_berichtigen(w, datei, funktion, quelle, neu, original, test, ausgabe)):
                rc, test = 0, besser
            if rc == 0 and verwandt:
                rc, ausgabe = probe(w, {}, *verwandt, timeout=240)
                if rc == 1 and _rote(ausgabe) and _rote(ausgabe) <= _schon_rot(w, datei, original, verwandt):
                    rc = 0                                   # genau diese waren vorher schon rot
        finally:
            with open(w / datei, "w", encoding="utf-8", newline="") as h:
                h.write(original)
        if rc == 0:
            return neu, test
    return None, test


def _test_berichtigen(w, datei, funktion, quelle, neu, original, test, ausgabe):
    """Auch Qwens Test kann falsch sein. Ein neuer gilt nur, wenn er vorher rot und mit der Reparatur grün ist."""
    besser = _code(_frage("test", f"ALTE FUNKTION aus {datei}:\n{quelle}\n\nREPARIERT:\n{neu}\n\nTEST:\n{test}\n\nERGEBNIS:\n{ausgabe[-1200:]}", 900))
    if besser == test or not erlaubt(besser, datei[:-3]):
        return None
    name, repariert = _testname(datei, funktion), _lesen(w / datei)
    if probe(w, {name: besser})[0] != 0:
        return None
    try:
        with open(w / datei, "w", encoding="utf-8", newline="") as h:
            h.write(original)
        return besser if _beweist(*probe(w, {name: besser}), datei[:-3]) else None
    finally:
        with open(w / datei, "w", encoding="utf-8", newline="") as h:
            h.write(repariert)


def _rote(ausgabe):
    return set(re.findall(r"^(?:FAILED|ERROR) (\S+)", ausgabe, re.M))


def _schon_rot(w, datei, original, verwandt):
    with open(w / datei, "w", encoding="utf-8", newline="") as h:
        h.write(original)
    return _rote(probe(w, {}, *verwandt, timeout=240)[1])


def schritt(programm, dauer=DAUER):
    """Ein Stück weiterlesen. Ändert am echten Programm nichts. -> {"gelesen", "bewiesen", "repariert", "abgebrochen"}"""
    programm, bis, w = Path(programm), time.time() + dauer, None
    r = {"gelesen": 0, "bewiesen": 0, "repariert": 0, "abgebrochen": False}
    with tempfile.TemporaryDirectory(prefix="watson-pruefer-", ignore_cleanup_errors=True) as t:
        try:
            for datei, funktion, quelle in warteschlange(programm):
                if time.time() > bis:
                    break
                text = _lesen(programm / datei)
                fund = _suchen(datei, funktion, quelle, text)
                if fund and not gefaehrlich(text, funktion):
                    satz, test = fund
                    w = w or werkbank.anlegen(programm, t)
                    rc, ausgabe = probe(w, {_testname(datei, funktion): test})
                    if _beweist(rc, ausgabe, datei[:-3]):
                        r["bewiesen"] += 1
                        neu, test = _reparieren(w, datei, funktion, quelle, test, ausgabe)
                        r["repariert"] += bool(neu)
                        ablegen(datei, funktion, quelle, satz, test, neu)
                _aendern(lambda d: d["gelesen"].update({f"{datei}:{funktion}": _hash(quelle) + lernheft.fassung()}))
                lernheft.zaehlen("gelesen")
                r["gelesen"] += 1
        except RuntimeError:                                 # der Nutzer ist da oder Not-Aus: später genau hier weiter
            r["abgebrochen"] = True
    return r


# ---------------- Übergabe an die Selbst-Verbesserung ----------------
def _bauen(fund):
    def bauen(w, auftrag, art):
        pfad = Path(w) / fund["datei"]
        text = _lesen(pfad)
        with open(pfad, "w", encoding="utf-8", newline="") as h:
            h.write(_ersetzen(text, fund["funktion"], fund["neu"]))
        if fund.get("art") == "tempo":
            return {"ok": True, "grund": "", "text": f"ERKLÄRUNG FÜR DEN NUTZER: {fund['satz']}"}
        (Path(w) / _testname(fund["datei"], fund["funktion"])).write_text(fund["test"], encoding="utf-8")
        return {"ok": True, "grund": "", "text": f"ERKLÄRUNG FÜR DEN NUTZER: Qwen hat einen Fehler gefunden und repariert: {fund['satz']}"}
    return bauen


def auftraege(programm):
    """Bewiesene Funde, die noch zum jetzigen Programm passen. Mit „bauen“, wenn Qwen die Reparatur schon hat."""
    out = []
    for f in offene():
        try:
            text = _lesen(Path(programm) / f["datei"])
            quelle = ast.get_source_segment(text, _funktionen(text)[f["funktion"]]) or ""
        except (OSError, SyntaxError, KeyError):
            quelle = ""
        if _hash(quelle) != f["hash"]:
            abhaken(f["id"], "veraltet")
            continue
        a = {"art": "verbesserung" if f.get("art") == "tempo" else "reparatur", "schluessel": f"qwen:{f['id']}", "fund": f["id"], "titel": f"{f['funktion']} in {f['datei']}: {f['satz'][:80]}",
             "auftrag": f"Ein kleines Gehirn hat in {f['datei']}, Funktion {f['funktion']}, diesen Fehler gemeldet:\n{f['satz']}\n\nDieser Test ist jetzt rot:\n{f['test']}\n\n"
                        "Prüf zuerst, ob der Test wirklich das gewollte Verhalten verlangt (lies die Aufrufer). Wenn nicht: ändere NICHTS."}
        out.append({**a, "bauen": _bauen(f)} if f["neu"] else a)
    return sorted(out, key=lambda a: "bauen" not in a)

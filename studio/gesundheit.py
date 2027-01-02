"""Gesundheits-Check (20.12.2026): Ist das Programm in einem Ordner gesund?

Kostenlos und ohne KI: alle Tests (pytest), Pyflakes (Tippfehler, vergessene Namen) und eine Syntax-Prüfung der
JavaScript-Teile der Oberflächen (node --check). Läuft jede Nacht für das echte Programm und für jede Werkbank,
bevor Walter eine Änderung einbaut (selbstverbesserung.py).
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import notaus

# ohne Fenster und mit niedriger Priorität (0x4000): die Tests bremsen den Nutzer nicht
OHNE_FENSTER = 0x08004000 if sys.platform == "win32" else 0
SCHLIMM = re.compile(r"undefined name|invalid syntax|unexpected|expected|indent|syntax", re.I)
FUND = re.compile(r"^(?P<datei>[^:\s]+\.py):\d+:\d+:? (?P<text>.*)$")


def _python():
    """Für Unterprozesse python.exe statt pythonw.exe (sonst keine Ausgabe)."""
    exe = Path(sys.executable)
    if exe.name.lower() == "pythonw.exe" and (exe.parent / "python.exe").exists():
        return str(exe.parent / "python.exe")
    return str(exe)


def testumgebung(daten, env=None):
    """Umgebung für Testläufe: eigener Datenordner UND eigener pytest-Zwischenordner. Ohne das Erste landen Watsons Daten
    in der Werkbank, ohne das Zweite scheitern Tests am gemeinsamen Ordner pytest-of-<Nutzer> („Zugriff verweigert“).
    An beidem ist bis 25.12.2026 jede nächtliche Selbst-Verbesserung gescheitert."""
    return {**(os.environ if env is None else env), "WATSON_DATEN": str(daten), "PYTEST_DEBUG_TEMPROOT": str(daten)}


def _tests(ordner, timeout):
    if not (ordner / "tests").is_dir():
        return {"bestanden": 0, "fehlgeschlagen": 0, "ausgabe": "keine Tests"}
    try:
        with tempfile.TemporaryDirectory(prefix="watson-testdaten-", ignore_cleanup_errors=True) as daten:
            # eigener Datenordner: Tests berühren nie die echten Daten des Nutzers (pfade.py liest WATSON_DATEN)
            r = notaus.run([_python(), "-m", "pytest", "tests", "-q", "-p", "no:cacheprovider"], cwd=str(ordner),
                               capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout,
                               creationflags=OHNE_FENSTER, env=testumgebung(daten))
        ausgabe = (r.stdout or "") + (r.stderr or "")
    except subprocess.TimeoutExpired:
        return {"bestanden": 0, "fehlgeschlagen": 1, "ausgabe": "Tests dauerten zu lange"}
    if r.returncode == 5:                                # Ordner tests/ da, aber kein einziger Test -> nicht grün
        return {"bestanden": 0, "fehlgeschlagen": 1, "ausgabe": "Keine Tests gefunden"}
    # Zusammenfassung von pytest suchen (letzte Zeile mit „passed/failed/error“) – nicht einfach die letzte Zeile:
    # danach können noch Warnungen auf stderr kommen (Fund 23.12.2026)
    zusammen = next((z for z in reversed((r.stdout or "").splitlines()) if re.search(r"\d+ (passed|failed|error)", z)), "")
    zahl = lambda wort: sum(int(m) for m in re.findall(r"(\d+) " + wort, zusammen))
    bestanden, fehl = zahl("passed"), zahl("failed") + zahl("error")
    if r.returncode != 0 and not fehl:          # Abbruch beim Sammeln o. Ä.
        fehl = 1
    rot = re.findall(r"^(?:FAILED|ERROR) (\S+)", r.stdout or "", re.M)
    return {"bestanden": bestanden, "fehlgeschlagen": fehl, "ausgabe": ausgabe[-3000:], "rot": rot}


def _pyflakes(ordner):
    dateien = sorted(p.name for p in ordner.glob("*.py"))
    if not dateien:
        return []
    r = subprocess.run([_python(), "-m", "pyflakes", *dateien], cwd=str(ordner), capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=120, creationflags=OHNE_FENSTER)
    return [z.strip() for z in ((r.stdout or "") + (r.stderr or "")).splitlines() if FUND.match(z.strip())]


def _js(ordner):
    """-> (funde, geprueft). Ohne node kann nichts geprüft werden (geprueft False, wenn es html/js gibt)."""
    dateien = sorted(ordner.glob("*.html")) + sorted(ordner.glob("*.js"))
    node = shutil.which("node")
    if not node:
        return [], not dateien
    funde = []
    for f in dateien:
        text = f.read_text(encoding="utf-8", errors="replace")
        if f.suffix.lower() == ".html":
            bloecke = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", text, re.S | re.I)
            if not bloecke:
                continue
            text = "\n;\n".join(bloecke)
        with tempfile.TemporaryDirectory() as t:
            datei = Path(t) / (f.stem + ".js")
            datei.write_text(text, encoding="utf-8")
            r = subprocess.run([node, "--check", str(datei)], capture_output=True, text=True, encoding="utf-8",
                               errors="replace", timeout=60, creationflags=OHNE_FENSTER)
            if r.returncode != 0:
                funde.append(f"{f.name}: " + " ".join((r.stderr or "").split())[:300])
    return funde, True


def pruefen(ordner, timeout=1500):
    """-> {"ok", "tests": {"bestanden", "fehlgeschlagen", "ausgabe"}, "pyflakes": [...], "js": [...]}"""
    ordner = Path(ordner)
    tests, flakes, (js, js_geprueft) = _tests(ordner, timeout), _pyflakes(ordner), _js(ordner)
    ok = tests["fehlgeschlagen"] == 0 and not any(SCHLIMM.search(FUND.match(f).group("text")) for f in flakes) \
        and not js
    return {"ok": ok, "tests": tests, "pyflakes": flakes, "js": js, "js_geprueft": js_geprueft}


def _ohne_zeile(fund):
    m = FUND.match(fund)
    return f"{m.group('datei')}: {m.group('text')}" if m else fund


def neue_rote(vorher, nachher):
    """Welche Tests sind erst durch die Änderung rot? Was schon vorher rot war, darf eine gute Änderung nicht aufhalten
    (daran scheiterte bis 01.01.2027 jede nächtliche Verbesserung). -> Liste; leer = nichts Neues kaputt"""
    alt, t = set(vorher["tests"].get("rot") or []), nachher["tests"]
    if not t["fehlgeschlagen"]:
        return []
    rot = t.get("rot") or []
    if len(rot) != t["fehlgeschlagen"]:                  # Abbruch, Zeitüberschreitung: nicht zuzuordnen -> nie in Ordnung
        return ["Testlauf nicht vollständig"]
    return [x for x in rot if x not in alt]


def schlimme(stand):
    """Schwere Funde der Prüfprogramme (z. B. undefinierter Name, kaputtes JavaScript)."""
    return [f for f in stand.get("pyflakes") or [] if (m := FUND.match(f)) and SCHLIMM.search(m.group("text"))] + list(stand.get("js") or [])


def neue_funde(vorher, nachher):
    """Funde (Pyflakes/JS), die vorher nicht da waren – Zeilennummern zählen nicht."""
    alt = {_ohne_zeile(f) for f in (vorher.get("pyflakes") or []) + (vorher.get("js") or [])}
    return [f for f in (nachher.get("pyflakes") or []) + (nachher.get("js") or []) if _ohne_zeile(f) not in alt]

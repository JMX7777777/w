"""Gesundheits-Check (20.12.2026): Ist das Programm in einem Ordner gesund?

Kostenlos und ohne KI: alle Tests (pytest), Pyflakes (Tippfehler, vergessene Namen) und eine Syntax-Prüfung der
JavaScript-Teile der Oberflächen (node --check). Läuft jede Nacht für das echte Programm und für jede Werkbank,
bevor Walter eine Änderung einbaut (selbstverbesserung.py).
"""
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

OHNE_FENSTER = 0x08000000 if sys.platform == "win32" else 0
SCHLIMM = re.compile(r"undefined name|invalid syntax|unexpected|expected|indent|syntax", re.I)
FUND = re.compile(r"^(?P<datei>[^:\s]+\.py):\d+:\d+:? (?P<text>.*)$")


def _python():
    """Für Unterprozesse python.exe statt pythonw.exe (sonst keine Ausgabe)."""
    exe = Path(sys.executable)
    if exe.name.lower() == "pythonw.exe" and (exe.parent / "python.exe").exists():
        return str(exe.parent / "python.exe")
    return str(exe)


def _tests(ordner, timeout):
    if not (ordner / "tests").is_dir():
        return {"bestanden": 0, "fehlgeschlagen": 0, "ausgabe": "keine Tests"}
    try:
        r = subprocess.run([_python(), "-m", "pytest", "tests", "-q", "-p", "no:cacheprovider"], cwd=str(ordner),
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout,
                           creationflags=OHNE_FENSTER)
        ausgabe = (r.stdout or "") + (r.stderr or "")
    except subprocess.TimeoutExpired:
        return {"bestanden": 0, "fehlgeschlagen": 1, "ausgabe": "Tests dauerten zu lange"}
    zahl = lambda wort: sum(int(m) for m in re.findall(r"(\d+) " + wort, ausgabe.splitlines()[-1] if ausgabe.strip() else ""))
    bestanden, fehl = zahl("passed"), zahl("failed") + zahl("error")
    if r.returncode not in (0, 5) and not fehl:          # Abbruch beim Sammeln o. Ä.
        fehl = 1
    return {"bestanden": bestanden, "fehlgeschlagen": fehl, "ausgabe": ausgabe[-3000:]}


def _pyflakes(ordner):
    dateien = sorted(p.name for p in ordner.glob("*.py"))
    if not dateien:
        return []
    r = subprocess.run([_python(), "-m", "pyflakes", *dateien], cwd=str(ordner), capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=120, creationflags=OHNE_FENSTER)
    return [z.strip() for z in ((r.stdout or "") + (r.stderr or "")).splitlines() if FUND.match(z.strip())]


def _js(ordner):
    node = shutil.which("node")
    if not node:
        return []
    funde = []
    for html in sorted(ordner.glob("*.html")):
        text = html.read_text(encoding="utf-8", errors="replace")
        bloecke = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", text, re.S | re.I)
        if not bloecke:
            continue
        with tempfile.TemporaryDirectory() as t:
            datei = Path(t) / (html.stem + ".js")
            datei.write_text("\n;\n".join(bloecke), encoding="utf-8")
            r = subprocess.run([node, "--check", str(datei)], capture_output=True, text=True, encoding="utf-8",
                               errors="replace", timeout=60, creationflags=OHNE_FENSTER)
            if r.returncode != 0:
                funde.append(f"{html.name}: " + " ".join((r.stderr or "").split())[:300])
    return funde


def pruefen(ordner, timeout=600):
    """-> {"ok", "tests": {"bestanden", "fehlgeschlagen", "ausgabe"}, "pyflakes": [...], "js": [...]}"""
    ordner = Path(ordner)
    tests, flakes, js = _tests(ordner, timeout), _pyflakes(ordner), _js(ordner)
    ok = tests["fehlgeschlagen"] == 0 and not any(SCHLIMM.search(FUND.match(f).group("text")) for f in flakes) \
        and not js
    return {"ok": ok, "tests": tests, "pyflakes": flakes, "js": js}


def _ohne_zeile(fund):
    m = FUND.match(fund)
    return f"{m.group('datei')}: {m.group('text')}" if m else fund


def neue_funde(vorher, nachher):
    """Funde (Pyflakes/JS), die vorher nicht da waren – Zeilennummern zählen nicht."""
    alt = {_ohne_zeile(f) for f in (vorher.get("pyflakes") or []) + (vorher.get("js") or [])}
    return [f for f in (nachher.get("pyflakes") or []) + (nachher.get("js") or []) if _ohne_zeile(f) not in alt]

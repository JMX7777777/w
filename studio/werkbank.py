"""Werkbank (20.12.2026): Walter verbessert sich nie direkt im laufenden Programm, sondern in einer Kopie.

anlegen()      – Kopie der Programm-Dateien (oberste Ebene + tests/), ohne .venv, assets, Zwischenspeicher
aenderungen()  – was ist in der Werkbank anders als im Programm (neu / geändert / gelöscht, Zeilen)
patch()        – dieselben Unterschiede als Text (für die Ratgeber und die Werkstatt-Kopie)
uebertragen()  – geänderte Dateien ins Programm; vorher wird alles Betroffene gesichert
zurueck()      – Sicherung zurückholen (auch neu hinzugekommene Dateien wieder weg)
"""
import difflib
import json
import os
import shutil
import time
from pathlib import Path

ENDUNGEN = {".py", ".html", ".js", ".json", ".md", ".txt", ".css"}
WEG = {"__pycache__", ".pytest_cache"}
NIE = {"installiert.txt"}             # sonst zeigen Tests in der Werkbank auf die echten Daten
NEU_LISTE = "_neu_hinzugekommen.json"


def _dateien(ordner):
    """Relative Pfade (mit /) aller Programm-Dateien: oberste Ebene + tests/ (rekursiv)."""
    ordner = Path(ordner)
    out = [p.name for p in ordner.iterdir() if p.is_file() and p.suffix.lower() in ENDUNGEN and p.name not in NIE]
    t = ordner / "tests"
    if t.is_dir():
        for p in t.rglob("*"):
            if p.is_file() and not WEG.intersection(p.relative_to(ordner).parts):
                out.append(p.relative_to(ordner).as_posix())
    return sorted(out)


def anlegen(quelle, ziel_ober):
    w = Path(ziel_ober) / time.strftime("%Y-%m-%d_%H%M%S")
    n = 0
    while w.exists():
        n += 1
        w = Path(ziel_ober) / (time.strftime("%Y-%m-%d_%H%M%S") + f"_{n}")
    for rel in _dateien(quelle):
        z = w / rel
        z.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(Path(quelle) / rel, z)
    w.mkdir(parents=True, exist_ok=True)
    return w


# Dateien, die beim Probelauf von selbst entstehen (Protokolle, Datenbank) – harmlos, werden nie eingebaut.
# Ohne diese Ausnahme wurde jede nächtliche Selbst-Verbesserung abgelehnt (21./22.12.2026).
LAUFZEIT = {".pyc", ".log", ".db", ".db-shm", ".db-wal", ".db-journal"}


def unbekannte(werkbank):
    """Dateien in der Werkbank, die nicht zum Programm gehören können (z. B. pytest.ini, neue Unterordner) –
    sie würden die Prüfung beeinflussen, aber nie eingebaut. -> Liste relativer Pfade"""
    werkbank = Path(werkbank)
    bekannt = set(_dateien(werkbank))
    return sorted(p.relative_to(werkbank).as_posix() for p in werkbank.rglob("*")
                  if p.is_file() and not WEG.intersection(p.relative_to(werkbank).parts)
                  and p.suffix not in LAUFZEIT and p.relative_to(werkbank).as_posix() not in bekannt)


def _atomar(quelle, ziel):
    """Erst daneben schreiben, dann in einem Schritt ersetzen – nie eine halb geschriebene Datei."""
    ziel.parent.mkdir(parents=True, exist_ok=True)
    tmp = ziel.with_name(ziel.name + ".einbau-neu")
    shutil.copy2(quelle, tmp)
    os.replace(tmp, ziel)


def _lesen(p):
    try:
        return p.read_text(encoding="utf-8").splitlines(keepends=True)
    except (OSError, UnicodeDecodeError):
        return []


def aenderungen(quelle, werkbank):
    quelle, werkbank = Path(quelle), Path(werkbank)
    alt, neu = set(_dateien(quelle)), set(_dateien(werkbank))
    out = []
    for rel in sorted(alt | neu):
        if rel not in alt:
            out.append({"datei": rel, "art": "neu", "zeilen": len(_lesen(werkbank / rel))})
        elif rel not in neu:
            out.append({"datei": rel, "art": "geloescht", "zeilen": len(_lesen(quelle / rel))})
        elif (quelle / rel).read_bytes() != (werkbank / rel).read_bytes():
            diff = difflib.unified_diff(_lesen(quelle / rel), _lesen(werkbank / rel), n=0)
            zeilen = sum(1 for z in diff if z[:1] in "+-" and not z.startswith(("+++", "---")))
            out.append({"datei": rel, "art": "geaendert", "zeilen": max(zeilen, 1)})
    return out


def patch(quelle, werkbank):
    quelle, werkbank = Path(quelle), Path(werkbank)
    teile = []
    for a in aenderungen(quelle, werkbank):
        rel = a["datei"]
        vorher = [] if a["art"] == "neu" else _lesen(quelle / rel)
        nachher = [] if a["art"] == "geloescht" else _lesen(werkbank / rel)
        teile.append("".join(difflib.unified_diff(vorher, nachher,
                                                  "/dev/null" if a["art"] == "neu" else f"a/{rel}",
                                                  "/dev/null" if a["art"] == "geloescht" else f"b/{rel}")))
    return "".join(t if t.endswith("\n") else t + "\n" for t in teile if t)


def uebertragen(werkbank, ziel, dateien, sicherung):
    werkbank, ziel, sicherung = Path(werkbank), Path(ziel), Path(sicherung)
    sicherung.mkdir(parents=True, exist_ok=True)
    neu = []
    for rel in dateien:                      # zuerst ALLES sichern, dann erst ändern
        if (ziel / rel).exists():
            (sicherung / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ziel / rel, sicherung / rel)
        else:
            neu.append(rel)
    (sicherung / NEU_LISTE).write_text(json.dumps(neu), encoding="utf-8")
    for rel in dateien:
        if (werkbank / rel).exists():
            _atomar(werkbank / rel, ziel / rel)
        elif (ziel / rel).exists():
            (ziel / rel).unlink()


def zurueck(sicherung, ziel, dateien):
    sicherung, ziel = Path(sicherung), Path(ziel)
    try:
        neu = set(json.loads((sicherung / NEU_LISTE).read_text(encoding="utf-8")))
    except (OSError, ValueError):
        neu = set()
    for rel in dateien:
        if (sicherung / rel).exists():
            _atomar(sicherung / rel, ziel / rel)
        elif rel in neu and (ziel / rel).exists():
            (ziel / rel).unlink()


def wegwerfen(werkbank):
    shutil.rmtree(werkbank, ignore_errors=True)

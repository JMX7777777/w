"""Einbau-Retter (20.12.2026): läuft als ALLERERSTES beim Start – noch bevor Watsons eigene Programmteile geladen werden.

Wurde Watson mitten in einer Selbst-Verbesserung beendet (Laptop aus, Absturz), können Programm-Dateien halb kopiert
oder nicht zueinander passend sein – dann würde schon das Laden der Programmteile scheitern und die normale Rettung
käme nie dran. Darum nutzt dieses Modul NUR die Standardbibliothek (kein pfade, kein werkbank) und holt anhand der
Marke einbau-laeuft.json die Sicherung zurück.
"""
import json
import os
import shutil
import time
from pathlib import Path

MARKE = "einbau-laeuft.json"
NEU_LISTE = "_neu_hinzugekommen.json"


def _daten_ordner(programm):
    if os.environ.get("WATSON_DATEN"):
        return Path(os.environ["WATSON_DATEN"])
    if (programm / "installiert.txt").exists() and programm.name.lower() == "programm":      # alles in einem Ordner (pfade.py)
        return programm.parent / "Daten"
    if (programm / "installiert.txt").exists():
        return Path(os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData" / "Local"))) / "Watson"
    return programm


def _atomar(quelle, ziel):
    ziel.parent.mkdir(parents=True, exist_ok=True)
    tmp = ziel.with_name(ziel.name + ".retter-neu")
    shutil.copy2(quelle, tmp)
    os.replace(tmp, ziel)


def retten(programm, daten):
    """Marke vorhanden -> Sicherung zurück, Eintrag als zurückgenommen markieren, Marke weg. -> True/False"""
    programm, daten = Path(programm), Path(daten)
    marke = daten / MARKE
    if not marke.exists():
        return False
    m = json.loads(marke.read_text(encoding="utf-8"))
    sicherung = Path(m["sicherung"])
    try:
        neu = set(json.loads((sicherung / NEU_LISTE).read_text(encoding="utf-8")))
    except (OSError, ValueError):
        neu = set()
    for rel in m.get("dateien") or []:
        if (sicherung / rel).exists():
            _atomar(sicherung / rel, programm / rel)
        elif rel in neu and (programm / rel).exists():
            (programm / rel).unlink()
    try:                                     # Eintrag in selbstverbessert.json nachtragen (darf scheitern)
        p = daten / "selbstverbessert.json"
        d = json.loads(p.read_text(encoding="utf-8"))
        for e in d.get("eintraege", []):
            if e.get("nr") == m.get("nr"):
                e["status"] = "zurueckgenommen"
                e["grund"] = "Watson wurde während des Einbaus beendet – alter Stand zurück (" + \
                             time.strftime("%d.%m.%Y %H:%M") + ")."
        p.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    except (OSError, ValueError):
        pass
    marke.unlink()                           # erst NACH dem Zurückholen
    return True


def retten_beim_start():
    if os.environ.get("WATSON_PROBESTART"):   # Ladetest WÄHREND des Einbaus: die neuen Dateien sind gewollt (Fund 23.12.2026)
        return False
    programm = Path(__file__).resolve().parent
    try:
        return retten(programm, _daten_ordner(programm))
    except Exception:
        return False

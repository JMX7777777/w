"""Die Helferin (02.01.2027, Wunsch des Nutzers): ein eigenes Programm neben Watson. Sie arbeitet auch, wenn Watson aus ist.

  IMMER             Startet Watson nicht mehr, holt sie den letzten guten Stand zurück (notfall.py).
  IN RUHIGEN ZEITEN (niemand am Laptop, Netzteil steckt) mit ihrem eigenen Gehirn (qwen_lokal.py) und Gedächtnis (lernheft.py):
                    Prüfung schreiben -> neue Regel erproben -> Programm lesen, dazwischen üben und Langsames messen.
Sie baut nie selbst etwas ein. Was sie findet, geht durch die Tests und die drei Prüfer (selbstverbesserung.py).
Not-Aus und der Schalter für die Dauerarbeit gelten auch für sie.

Oben steht nur die Standardbibliothek: Ist ein Programmteil kaputt, muss sie trotzdem starten können.
"""
import ctypes
import json
import os
import subprocess
import sys
import threading
import time
import traceback
from pathlib import Path

import notfall

TAKT = 20
UEBEN_AM_TAG = 6
TEMPO_ALLE = 3 * 86400
MARKE = "helferin.json"                  # was sie gerade tut, für die Anzeige
_stand = {"tut": "", "zeit": 0, "fehler": "", "arbeitet": False, "warten_bis": 0}


def _an():
    """Der Schalter in den Einstellungen."""
    import pfade
    try:
        return json.loads((pfade.DATEN / "einstellungen.json").read_text(encoding="utf-8")).get("dauerarbeit", True) is not False
    except (OSError, ValueError):
        return True


def arbeiten(programm):
    """Eine Aufgabe. -> Text oder None (darf gerade nicht oder wurde unterbrochen)"""
    import codepruefer
    import lernheft
    import notaus
    import qwen_lokal
    import tempo
    import uebung
    if notaus.an() or not _an() or not qwen_lokal.darf():
        return None
    try:
        if uebung.pruefung_faellig():
            return uebung.pruefen(programm)
        if uebung.regel_faellig():
            return uebung.regel_schritt(programm)
        gelesen, geuebt = lernheft.heute("gelesen"), lernheft.heute("geuebt")
        if time.time() - lernheft.laden().get("tempo_zeit", 0) > TEMPO_ALLE:
            lernheft.aendern(lambda d: d.update(tempo_zeit=time.time()))
            return "Tempo: " + tempo.schritt(programm)
        if geuebt < UEBEN_AM_TAG and gelesen > 2 * geuebt:
            lernheft.zaehlen("geuebt")
            return uebung.ueben(programm)
        r = codepruefer.schritt(programm)
        lernheft.zaehlen("gelesen")
        if r["gelesen"] or r["abgebrochen"]:
            return f"{r['gelesen']} Stellen geprüft, {r['bewiesen']} Fehler bewiesen, {r['repariert']} davon repariert"
        if geuebt < UEBEN_AM_TAG:                     # alles gelesen: üben statt warten
            lernheft.zaehlen("geuebt")
            return uebung.ueben(programm)
        _stand["warten_bis"] = time.time() + 3600
        return "alles gelesen und geübt"
    except (RuntimeError, notaus.Angehalten):         # der Nutzer kam dazwischen
        return None


# ---------------- Das Programm drumherum ----------------
def _fassung(programm):
    return max((p.stat().st_mtime for p in Path(programm).glob("*.py")), default=0)


def _schreiben(daten):
    try:
        notfall._schreib(Path(daten) / MARKE, {**{k: _stand[k] for k in ("tut", "zeit", "fehler", "arbeitet")}, "pid": os.getpid(), "lebt": time.time()})
    except OSError:
        pass


def _erinnern(daten):
    alt = notfall._lies(Path(daten) / MARKE)
    _stand.update({k: alt[k] for k in ("tut", "zeit") if alt.get(k)})


def lebt(daten):
    """Für Watson: Läuft sie? -> Stand oder None"""
    d = notfall._lies(Path(daten) / MARKE)
    return d if d and time.time() - d.get("lebt", 0) < 10 * TAKT and notfall._lebt(d.get("pid")) else None


def _arbeiter(programm, daten):
    while True:
        try:
            if time.time() >= _stand["warten_bis"]:
                _stand["arbeitet"] = True
                text = arbeiten(programm)
                if text:
                    _stand.update(tut=text, zeit=time.time(), fehler="")
        except Exception as e:
            _stand.update(fehler=f"{type(e).__name__}: {str(e)[:160]}", warten_bis=time.time() + 1800)
            with open(Path(daten) / "helferin.log", "a", encoding="utf-8") as h:
                h.write(time.strftime("%Y-%m-%d %H:%M ") + traceback.format_exc()[-1500:] + "\n")
        finally:
            _stand["arbeitet"] = False
        time.sleep(TAKT)


def _notaus_waechter():
    """Der Not-Aus wird in Watson gedrückt. Hier enden dann Gehirn und Hilfsprogramme dieses Programms."""
    while True:
        try:
            import notaus
            import qwen_lokal
            if notaus.an():
                qwen_lokal.beenden()
                for p in list(notaus._laufend):
                    notaus._beenden(p)
        except Exception:
            pass
        time.sleep(1)


def main():
    programm = Path(__file__).resolve().parent
    if not (programm / "installiert.txt").exists():
        return
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateMutexW.restype = ctypes.c_void_p
    for _ in range(10):                              # nach einem Neustart ist die alte vielleicht noch nicht ganz weg
        mutex = k.CreateMutexW(None, False, "Local\\WatsonHelferin")
        if ctypes.get_last_error() != 183:
            break
        k.CloseHandle(ctypes.c_void_p(mutex))
        time.sleep(1)
    else:
        return
    daten, fassung = notfall.daten_ordner(programm), _fassung(programm)
    _erinnern(daten)
    threading.Thread(target=_arbeiter, args=(programm, daten), daemon=True).start()
    threading.Thread(target=_notaus_waechter, daemon=True).start()
    while True:
        try:
            text = notfall.pruefen(programm, daten)
            if text:
                _stand.update(tut=text, zeit=time.time())
            notfall.gut_merken(programm, daten)
            neu = _fassung(programm)
            if neu != fassung and time.time() - neu > 60 and not _stand["arbeitet"] and not notfall._schreibfehler(programm, 0):
                subprocess.Popen([notfall.pythonw(), str(programm / "qwen_dienst.py")], cwd=str(programm), creationflags=notfall.LOSGELOEST)
                os._exit(0)                          # das Programm ist neu: mit der neuen Fassung weiter
        except Exception as e:
            _stand["fehler"] = f"{type(e).__name__}: {str(e)[:160]}"
        _schreiben(daten)
        time.sleep(TAKT)


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    main()

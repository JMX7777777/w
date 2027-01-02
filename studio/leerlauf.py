"""Leerlauf (25.12.2026, Wunsch des Nutzers): Wird Watson nicht gebraucht, erledigt er seine Aufgaben. Kommt eine Frage, hat sie
Vorrang – die Aufgaben laufen im Hintergrund weiter, warten aber mit ihrer nächsten Gehirn-Anfrage, bis die Antwort da ist
(die Gratis-Gehirne haben Grenzen, und der Laptop soll frei sein).
"""
import contextlib
import threading
import time

import pfade

RUHE = 15 * 60                      # so lange nach der letzten Frage gilt Watson als „nicht gebraucht“
HOECHSTENS_WARTEN = 240             # hängt eine Antwort, gehen die Aufgaben trotzdem irgendwann weiter
MARKE = pfade.DATEN / "gespraech.txt"                # damit auch die Helferin (qwen_dienst.py) merkt, dass der Nutzer gerade schreibt
_lock = threading.Lock()
_stand = {"gespraeche": 0, "zuletzt": time.time()}
_ort = threading.local()


def _marke(n):
    try:
        MARKE.write_text(str(n), encoding="utf-8")
    except OSError:
        pass


def _anderswo():
    """Beantwortet das andere Programm gerade eine Frage? Nach HOECHSTENS_WARTEN gilt die Marke als vergessen (Absturz)."""
    try:
        return MARKE.read_text(encoding="utf-8").strip() not in ("", "0") and time.time() - MARKE.stat().st_mtime < HOECHSTENS_WARTEN
    except OSError:
        return False


@contextlib.contextmanager
def gespraech():
    """Um jede Antwort an den Nutzer legen."""
    with _lock:
        _stand["gespraeche"] += 1
        _marke(_stand["gespraeche"])
    try:
        yield
    finally:
        with _lock:
            _stand["gespraeche"] -= 1
            _stand["zuletzt"] = time.time()
            _marke(_stand["gespraeche"])


def ist_frei(ruhe=RUHE):
    with _lock:
        return _stand["gespraeche"] == 0 and time.time() - _stand["zuletzt"] >= ruhe and not _anderswo()


@contextlib.contextmanager
def aufgabe():
    """Alles darin (in diesem Thread) ist Hintergrund-Arbeit und lässt Fragen den Vortritt."""
    vorher = getattr(_ort, "an", False)
    _ort.an = True
    try:
        yield
    finally:
        _ort.an = vorher


def im_hintergrund():
    """Läuft dieser Thread gerade als Hintergrund-Arbeit?"""
    return getattr(_ort, "an", False)


def vortritt(pause=0.5):
    """Vor jeder Gehirn-Anfrage: Hintergrund-Arbeit wartet, solange gerade eine Frage beantwortet wird."""
    if not getattr(_ort, "an", False):
        return
    bis = time.time() + HOECHSTENS_WARTEN
    while _stand["gespraeche"] > 0 and time.time() < bis:
        time.sleep(pause)

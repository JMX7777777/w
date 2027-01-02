"""Not-Aus (02.01.2027, Wunsch des Nutzers): ein Knopf am Handy und am Laptop, und Watson tut nichts mehr.

„■ Stopp“ beendet nur die laufende Antwort. Der Not-Aus gilt für alles: Antworten, Aufträge, Werkstatt, Abläufe,
Hintergrund-Arbeit. Er bleibt an, auch nach einem Neustart, bis der NUTZER „Weiter“ tippt. Watson hat dafür kein Werkzeug.
Jede Stelle, an der Watson handelt oder ein Gehirn fragt, ruft vorher sperre() auf.
"""
import ctypes
import json
import subprocess
import threading
import time

import pfade

DATEI = pfade.DATEN / "notaus.json"
TEXT = "Watson ist angehalten. Tippe auf „Weiter“, dann arbeitet er wieder."
_halt = {}                   # Zwischenspeicher; die Datei gilt
_lock = threading.Lock()
_laufend = set()             # Hilfsprogramme, die Watson gerade benutzt


class Angehalten(RuntimeError):
    def __init__(self, text=TEXT):
        super().__init__(text)


def stand():
    try:
        st = DATEI.stat()
        marke = (st.st_mtime_ns, st.st_size)
    except FileNotFoundError:
        return {"an": False}
    except OSError:
        return _halt.get("d") or {"an": True}
    if _halt.get("marke") != marke:
        try:
            d = json.loads(DATEI.read_text(encoding="utf-8"))
            d = d if isinstance(d, dict) and isinstance(d.get("an"), bool) else {"an": True}
        except (OSError, ValueError):
            d = {"an": True}            # im Zweifel lieber stehen bleiben
        _halt.update(marke=marke, d=d)
    return dict(_halt["d"])


def an():
    return stand()["an"]


def sperre():
    if an():
        raise Angehalten()


def _schreiben(d):
    pfade.sicher_schreiben(DATEI, json.dumps(d, ensure_ascii=False))
    _halt.clear()


def ziehen(von=""):
    with _lock:
        if not an():
            _schreiben({"an": True, "von": str(von)[:20], "seit": time.time()})
    for p in list(_laufend):
        _beenden(p)
    return stand()


def weiter(von=""):
    with _lock:
        _schreiben({"an": False, "von": str(von)[:20], "seit": time.time()})
    return stand()


def _beenden(p):
    """Nur Programme, die Watson selbst gestartet hat, samt ihren Kindern."""
    if p.poll() is not None:
        return
    try:
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True, timeout=10,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.SubprocessError):
        pass
    if p.poll() is None:
        try:
            p.kill()
        except OSError:
            pass


_job = None


def _anbinden(p):
    """Windows-Job: Endet Watson, auch durch einen Absturz, enden seine Hilfsprogramme mit."""
    global _job
    try:
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.CreateJobObjectW.restype = ctypes.c_void_p
        k.SetInformationJobObject.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_uint32]
        k.AssignProcessToJobObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        with _lock:
            if _job is None:
                grenzen = (ctypes.c_byte * 144)()
                ctypes.c_uint32.from_buffer(grenzen, 16).value = 0x2000          # beim Schließen des Jobs beenden
                j = k.CreateJobObjectW(None, None)
                if not j or not k.SetInformationJobObject(j, 9, ctypes.byref(grenzen), 144):
                    return
                _job = j
        k.AssignProcessToJobObject(_job, int(p._handle))
    except (AttributeError, OSError, TypeError, ValueError):
        pass


def popen(*a, **k):
    """Wie subprocess.Popen, aber der Not-Aus kann es beenden, und es überlebt Watson nicht."""
    sperre()
    p = subprocess.Popen(*a, **k)
    _anbinden(p)
    for alt in [x for x in list(_laufend) if x.poll() is not None]:
        _laufend.discard(alt)
    _laufend.add(p)
    if an():                             # genau dazwischen gedrückt
        _beenden(p)
    return p


def run(args, input=None, capture_output=False, timeout=None, **k):
    """Wie subprocess.run, aber der Not-Aus beendet es sofort."""
    if capture_output:
        k.update(stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if input is not None:
        k["stdin"] = subprocess.PIPE
    p = popen(args, **k)
    try:
        aus, fehler = p.communicate(input, timeout=timeout)
    except subprocess.TimeoutExpired:
        _beenden(p)
        p.communicate()
        raise
    finally:
        _laufend.discard(p)
    sperre()
    return subprocess.CompletedProcess(args, p.returncode, aus, fehler)

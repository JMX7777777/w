"""Qwen 4 auf dem Laptop (01.01.2027, Wunsch des Nutzers): der fleißige Helfer für ruhige Zeiten. Nichts verlässt den Laptop.

Gemessen am 01.01.2027 auf einem Windows-11-ARM-Laptop (Qwen4-35B-A3B, UD-IQ2_XXS, llama.cpp b13880):
  - 8 Kerne 18,9 und 6 Kerne 18,6 Wortstücke pro Sekunde -> 6, dann bleiben zwei frei. Lesen 50 bis 57 pro Sekunde.
  - Ohne Grenze füllte es den ganzen Arbeitsspeicher (0,1 GB frei). Mit DECKEL 7,5 GB bleibt es gleich schnell, 6 GB bleiben frei.
  - Alltagsprüfung 22 von 26, Reparaturen 3 von 3, gutes Deutsch. Bibelverse sagt es aus dem Kopf und dabei falsch auf ->
    für Glaubensfragen und Antworten an den Nutzer wird es nicht benutzt.
Es läuft nur, wenn niemand am Laptop ist, das Netzteil steckt und genug Speicher frei ist – und geht sofort, wenn der Nutzer kommt.
"""
import ctypes
import json
import os
import subprocess
import threading
import time
import urllib.request
from pathlib import Path
import notaus

import leerlauf

ORDNER = Path(os.environ.get("LOCALAPPDATA", ".")) / "Watson-Gehirn"
ADRESSE = "http://127.0.0.1:11435"
MODELL = "lokal/qwen4-35b"
DECKEL = 7.5                 # GB Arbeitsspeicher, mehr bekommt es nie
MINDESTENS_FREI = 6.0        # GB, sonst startet es nicht
HAND_WEG = 10 * 60           # so lange hat niemand Maus oder Tastatur berührt
OHNE_ARBEIT = 5 * 60         # danach gibt es den Speicher wieder her
_lock = threading.RLock()
_p, _job, _zuletzt = None, None, 0.0


# ---------------- Darf es gerade? ----------------
def _server():
    return ORDNER / "llama" / "llama-server.exe"


def _modell():
    return next(iter(sorted((ORDNER / "qwen4").glob("*-00001-of-*.gguf"))), None)


def da():
    return _server().exists() and _modell() is not None


def frei_gb():
    class M(ctypes.Structure):
        _fields_ = [("n", ctypes.c_ulong), ("last", ctypes.c_ulong)] + [(f"x{i}", ctypes.c_ulonglong) for i in range(7)]
    m = M()
    m.n = ctypes.sizeof(m)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return m.x1 / 2 ** 30


def hand_am_laptop():
    """Sekunden seit der letzten Maus- oder Tasten-Berührung."""
    class L(ctypes.Structure):
        _fields_ = [("n", ctypes.c_uint), ("t", ctypes.c_uint)]
    e = L()
    e.n = ctypes.sizeof(e)
    ctypes.windll.user32.GetLastInputInfo(ctypes.byref(e))
    return ((ctypes.windll.kernel32.GetTickCount() - e.t) & 0xFFFFFFFF) / 1000


def darf():
    import dauerarbeit
    return not notaus.an() and da() and leerlauf.ist_frei(0) and hand_am_laptop() >= HAND_WEG and dauerarbeit.am_netz() and (_laeuft() or frei_gb() >= MINDESTENS_FREI)


# ---------------- Starten und beenden ----------------
def _befehl():
    return [str(_server()), "-m", str(_modell()), "--host", "127.0.0.1", "--port", ADRESSE.rsplit(":", 1)[1], "-c", "32768", "-np", "1",
            "-t", "6", "-tb", "8", "--no-repack", "--load-mode", "mmap", "--lazy-mode", "on", "-ctk", "q8_0", "-ctv", "q8_0", "--reasoning", "off"]


def _laeuft():
    return _p is not None and _p.poll() is None


def _begrenzen(p):
    """Speicher-Deckel setzen; und endet Watson, endet auch Qwen (Windows-Job)."""
    global _job
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.SetProcessWorkingSetSizeEx.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_size_t, ctypes.c_ulong]

    class Grenzen(ctypes.Structure):
        _fields_ = [("zeit", ctypes.c_int64 * 2), ("flags", ctypes.c_uint32), ("ws", ctypes.c_size_t * 2), ("n", ctypes.c_uint32),
                    ("aff", ctypes.c_size_t), ("prio", ctypes.c_uint32 * 2), ("io", ctypes.c_uint64 * 6), ("mem", ctypes.c_size_t * 4)]
    k.CreateJobObjectW.restype = ctypes.c_void_p
    k.CreateJobObjectW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p]
    k.SetInformationJobObject.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_uint32]
    k.AssignProcessToJobObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    g = Grenzen()
    g.flags = 0x2000                                     # beim Schließen des Jobs beenden
    _job = k.CreateJobObjectW(None, None)
    if not (_job and k.SetInformationJobObject(_job, 9, ctypes.byref(g), ctypes.sizeof(g)) and k.AssignProcessToJobObject(_job, int(p._handle))):
        return False
    # Der Deckel kommt NACH dem Job, sonst hebt Windows ihn wieder auf. 4 = harte Obergrenze
    return bool(k.SetProcessWorkingSetSizeEx(int(p._handle), 200 << 20, int(DECKEL * 2 ** 30), 4))


def starten(warten=90):
    """-> True, wenn es bereit ist."""
    global _p, _zuletzt
    with _lock:
        if not darf():
            return False
        _zuletzt = time.time()
        if not _laeuft():
            p = subprocess.Popen(_befehl(), cwd=str(ORDNER / "llama"), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                 creationflags=0x08000000 | 0x00004000)          # ohne Fenster, niedrige Priorität
            _p = p
            if not _begrenzen(p):
                beenden()
                return False
            threading.Thread(target=_wache, args=(p,), daemon=True).start()
    bis = time.time() + warten
    while _laeuft() and time.time() < bis:
        try:
            urllib.request.urlopen(ADRESSE + "/health", timeout=2).close()
            return True
        except OSError:
            time.sleep(0.5)
    beenden()
    return False


def beenden():
    global _p
    with _lock:
        p, _p = _p, None
        if p is not None and p.poll() is None:
            p.terminate()
            p.wait(20)


def aufpassen():
    """Kommt der Nutzer (Chat, Maus, Tastatur, Akku) oder gibt es nichts mehr zu tun -> sofort weg."""
    if _laeuft() and (not darf() or time.time() - _zuletzt > OHNE_ARBEIT):
        beenden()


def _wache(p):
    while _p is p and p.poll() is None:
        aufpassen()
        time.sleep(1)


def frage(messages, tools=None, max_tokens=700, timeout=240):
    """-> (msg, MODELL). Wirft RuntimeError, wenn es gerade nicht darf oder der Nutzer dazwischenkommt."""
    global _zuletzt
    if not darf() or not starten():
        raise RuntimeError("Qwen 4 darf gerade nicht arbeiten.")
    d = {"messages": messages, "max_tokens": max_tokens, "temperature": 0.3, "top_p": 0.8, "top_k": 20, "min_p": 0, **({"tools": tools} if tools else {})}
    _zuletzt = time.time() + timeout                     # während der Antwort zählt es nicht als untätig
    try:
        anfrage = urllib.request.Request(ADRESSE + "/v1/chat/completions", json.dumps(d).encode("utf-8"), {"Content-Type": "application/json"})
        with urllib.request.urlopen(anfrage, timeout=timeout) as r:
            msg = json.loads(r.read())["choices"][0]["message"]
    except Exception as e:
        raise RuntimeError(f"Qwen 4 musste aufhören ({type(e).__name__}).") from None
    finally:
        _zuletzt = time.time()
    return {"role": "assistant", "content": msg.get("content") or "", **({"tool_calls": msg["tool_calls"]} if msg.get("tool_calls") else {})}, MODELL

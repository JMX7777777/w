"""Watsons Logo an jedem Fenster.

Das Programm läuft über pythonw.exe. Ohne diese Angaben nimmt Windows deshalb manchmal das Python-Symbol.
Jedes Fenster bekommt darum selbst gesagt, zu welchem Programm es gehört, wie es heißt und welches Bild gilt;
das gilt auch nach einem Neustart der Taskleiste und beim Anheften.
"""
import ctypes, os, sys, threading, time
from pathlib import Path

HIER = Path(__file__).resolve().parent
ICO = str(HIER / "assets" / "watson.ico")
KENNUNG = "Watson.Assistent"
START_FELD, BILD_FELD, NAME_FELD, KENNUNG_FELD = 2, 3, 4, 5      # Felder von System.AppUserModel


class _Guid(ctypes.Structure):
    _fields_ = [("a", ctypes.c_uint32), ("b", ctypes.c_uint16), ("c", ctypes.c_uint16), ("d", ctypes.c_ubyte * 8)]


class _Feld(ctypes.Structure):
    _fields_ = [("gruppe", _Guid), ("nr", ctypes.c_uint32)]


class _Wert(ctypes.Structure):
    _fields_ = [("art", ctypes.c_uint16), ("r1", ctypes.c_uint16), ("r2", ctypes.c_uint16), ("r3", ctypes.c_uint16),
                ("text", ctypes.c_void_p), ("rest", ctypes.c_void_p)]


_STORE = _Guid(0x886D8EEB, 0x8CF2, 0x4446, (ctypes.c_ubyte * 8)(0x8D, 0x02, 0xCD, 0xBA, 0x1D, 0xBD, 0xCF, 0x99))
_GRUPPE = _Guid(0x9F4C2855, 0x9F79, 0x4B39, (ctypes.c_ubyte * 8)(0xA8, 0xD0, 0xE1, 0xD4, 0x2D, 0xE1, 0xD5, 0xF3))
_TEXT = 31      # VT_LPWSTR


def _ruf(store, nr, *args):
    tabelle = ctypes.cast(ctypes.cast(store, ctypes.POINTER(ctypes.c_void_p))[0], ctypes.POINTER(ctypes.c_void_p))
    return ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *[ctypes.c_void_p] * len(args))(tabelle[nr])(store, *args)


def _store(hwnd):
    ctypes.windll.ole32.CoInitializeEx(None, 0)
    f = ctypes.windll.shell32.SHGetPropertyStoreForWindow
    f.argtypes, f.restype = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p], ctypes.c_long
    s = ctypes.c_void_p()
    return s if f(hwnd, ctypes.byref(_STORE), ctypes.byref(s)) == 0 and s.value else None


def lesen(hwnd, nr):
    s = _store(hwnd)
    if not s:
        return ""
    wert = _Wert()
    try:
        _ruf(s, 5, ctypes.byref(_Feld(_GRUPPE, nr)), ctypes.byref(wert))
        return ctypes.wstring_at(wert.text) if wert.art == _TEXT and wert.text else ""
    finally:
        ctypes.windll.ole32.PropVariantClear(ctypes.byref(wert))
        _ruf(s, 2)


def _symbol(hwnd):
    u = ctypes.windll.user32
    u.LoadImageW.restype = ctypes.c_void_p
    u.LoadImageW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_uint, ctypes.c_int, ctypes.c_int, ctypes.c_uint]
    u.SendMessageW.restype = ctypes.c_void_p
    u.SendMessageW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_void_p]
    for art, groesse in ((1, 256), (0, 32)):
        bild = u.LoadImageW(None, ICO, 1, groesse, groesse, 0x10 | 0x8000)      # aus Datei, von Windows verwaltet
        if bild:
            u.SendMessageW(hwnd, 0x80, art, bild)


def anwenden(hwnd, name):
    """Logo, Name und Kennung an ein Fenster hängen. Rückgabe: hat Windows es angenommen?"""
    s = _store(hwnd) if hwnd else None
    if not s:
        return False
    try:
        start = f'"{Path(sys.executable).with_name("pythonw.exe")}" "{HIER / "watson_studio.py"}"'
        gut = True
        for nr, text in ((START_FELD, start), (NAME_FELD, name), (BILD_FELD, f"{ICO},0"), (KENNUNG_FELD, KENNUNG)):
            puffer = ctypes.create_unicode_buffer(text)
            wert = _Wert(art=_TEXT, text=ctypes.addressof(puffer))
            gut &= _ruf(s, 6, ctypes.byref(_Feld(_GRUPPE, nr)), ctypes.byref(wert)) == 0
        _ruf(s, 7)
    finally:
        _ruf(s, 2)
    _symbol(hwnd)
    return gut


def eigene_fenster():
    """Alle sichtbaren Hauptfenster dieses Programms."""
    u, da = ctypes.windll.user32, []
    art = ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p)

    def eins(h, _):
        pid = ctypes.c_ulong()
        u.GetWindowThreadProcessId(ctypes.c_void_p(h), ctypes.byref(pid))
        if pid.value == os.getpid() and u.IsWindowVisible(ctypes.c_void_p(h)) and u.GetWindowTextLengthW(ctypes.c_void_p(h)):
            da.append(h)
        return 1
    u.EnumWindows(art(eins), None)
    return da


def wache(name):
    """Läuft mit, solange Watson läuft: auch später geöffnete Fenster bekommen das Logo."""
    def schleife():
        while True:
            try:
                for h in eigene_fenster():
                    if lesen(h, KENNUNG_FELD) != KENNUNG:
                        anwenden(h, name())
            except Exception:
                pass
            time.sleep(2)
    threading.Thread(target=schleife, daemon=True, name="logo").start()

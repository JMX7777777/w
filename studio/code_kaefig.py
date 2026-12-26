"""Führt fremden Test-Code abgeschirmt aus (25.12.2026, KI-Test). Mehrere Riegel hintereinander:
  1. Der Code wird vor dem Start gelesen: nur harmlose Module, keine versteckten Zugriffe (_…, Rahmen-Objekte), kein open/eval.
  2. Eigener Prozess ohne Watsons Umgebung (keine Schlüssel), in einem leeren Ordner, ohne Datei- und Internet-Funktionen.
  3. Windows begrenzt ihn: 400 MB Speicher, 5 s Rechenzeit, keine weiteren Programme. Geht das nicht, läuft er gar nicht.
"""
import ast
import json
import os
import subprocess
import tempfile

import gesundheit

MODULE = ("math", "heapq", "collections", "itertools", "functools", "bisect")
EINGEBAUT = ("abs all any bool chr dict divmod enumerate filter float frozenset int isinstance iter len list map max min next object "
             "ord pow print range repr reversed round set slice sorted str sum tuple zip Exception ValueError KeyError IndexError "
             "TypeError ZeroDivisionError StopIteration RuntimeError ArithmeticError LookupError AssertionError True False None").split()
RAHMEN = ("gi_", "f_", "tb_", "cr_", "ag_", "co_", "func_")

LAEUFER = r'''
import sys, json, ctypes, importlib, types
from ctypes import wintypes as w
class Grund(ctypes.Structure):
    _fields_ = [("a", ctypes.c_int64), ("b", ctypes.c_int64), ("flags", w.DWORD), ("mi", ctypes.c_size_t), ("ma", ctypes.c_size_t),
                ("prozesse", w.DWORD), ("aff", ctypes.c_size_t), ("prio", w.DWORD), ("sched", w.DWORD)]
class Voll(ctypes.Structure):
    _fields_ = [("g", Grund), ("io", ctypes.c_uint64 * 6), ("speicher", ctypes.c_size_t), ("job", ctypes.c_size_t),
                ("p1", ctypes.c_size_t), ("p2", ctypes.c_size_t)]
k = ctypes.WinDLL("kernel32", use_last_error=True)
k.CreateJobObjectW.restype = w.HANDLE; k.CreateJobObjectW.argtypes = [w.LPVOID, w.LPCWSTR]
k.SetInformationJobObject.argtypes = [w.HANDLE, ctypes.c_int, w.LPVOID, w.DWORD]
k.GetCurrentProcess.restype = w.HANDLE; k.AssignProcessToJobObject.argtypes = [w.HANDLE, w.HANDLE]
auftrag = json.load(sys.stdin)
v = Voll(); v.g.a = 5 * 10**7; v.g.flags = 0x2 | 0x8 | 0x100 | 0x400; v.g.prozesse = 1; v.speicher = 400 * 2**20
j = k.CreateJobObjectW(None, None)
if not (j and k.SetInformationJobObject(j, 9, ctypes.byref(v), ctypes.sizeof(v)) and k.AssignProcessToJobObject(j, k.GetCurrentProcess())):
    sys.exit(3)
import builtins
def harmlos(name):
    m = importlib.import_module(name)
    return types.SimpleNamespace(**{n: x for n, x in vars(m).items() if not n.startswith("_") and not isinstance(x, types.ModuleType)})
M = {n: harmlos(n) for n in auftrag["module"]}
def holen(name, *a, **kw):
    if name not in M: raise ImportError(name)
    return M[name]
b = {n: getattr(builtins, n) for n in auftrag["eingebaut"]}
b.update(__import__=holen, __build_class__=builtins.__build_class__, print=lambda *a, **kw: None)
welt = {"__builtins__": b, "__name__": "aufgabe"}
out = []
try:
    exec(compile(auftrag["code"], "aufgabe", "exec"), welt)
except BaseException as e:
    out = None
if out is not None:
    for args in auftrag["faelle"]:
        try:
            r = welt[auftrag["name"]](*json.loads(json.dumps(args)))
            out.append(json.loads(json.dumps(r)))
        except BaseException:
            out.append({"fehler": 1})
sys.stdout.write("ERGEBNIS" + json.dumps(out))
'''


def bedenken(code):
    """None = darf laufen, sonst der Grund."""
    try:
        baum = ast.parse(code)
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return "kein gültiges Python"
    for k in ast.walk(baum):
        namen = []
        if isinstance(k, ast.Import):
            if any(a.name not in MODULE for a in k.names):
                return "fremdes Modul"
        elif isinstance(k, ast.ImportFrom):
            if k.level or k.module not in MODULE:
                return "fremdes Modul"
            namen = [a.name for a in k.names]
        elif isinstance(k, ast.Attribute):
            namen = [k.attr]
        elif isinstance(k, ast.Name) and k.id.startswith("__"):
            return "versteckter Zugriff"
        elif isinstance(k, (ast.Match, ast.AsyncFunctionDef, ast.Await)):
            return "nicht erlaubte Schreibweise"
        if any(n.startswith("_") or n.startswith(RAHMEN) for n in namen):
            return "versteckter Zugriff"
    return None


def laufen(code, name, faelle):
    """-> Liste der Ergebnisse je Fall oder None (abgelehnt, abgestürzt, zu langsam)."""
    if len(code) > 20000 or bedenken(code):
        return None
    auftrag = {"code": code, "name": name, "faelle": faelle, "module": MODULE, "eingebaut": EINGEBAUT}
    umgebung = {k: os.environ[k] for k in ("SYSTEMROOT", "PATHEXT") if k in os.environ}
    try:
        with tempfile.TemporaryDirectory(prefix="ki-test-", ignore_cleanup_errors=True) as leer:
            r = subprocess.run([gesundheit._python(), "-I", "-S", "-c", LAEUFER], input=json.dumps(auftrag), capture_output=True,
                               text=True, encoding="utf-8", errors="replace", timeout=25, cwd=leer, env=umgebung,
                               creationflags=gesundheit.OHNE_FENSTER)
    except (subprocess.TimeoutExpired, OSError):
        return None
    if not r.stdout.startswith("ERGEBNIS"):
        return None
    try:
        return json.loads(r.stdout[8:])
    except ValueError:
        return None

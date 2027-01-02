"""Notfall (02.01.2027, Wunsch des Nutzers): Startet Watson nicht mehr, holt seine Helferin den letzten guten Stand zurück.

NUR Standardbibliothek und keine anderen Programmteile: Die könnten ja gerade das sein, was kaputt ist.
Watson meldet „startet“, „laeuft“ und „beendet“ in start.json. Bleibt es bei „startet“ und das Programm ist weg, ist der Start
gescheitert. Dann ein zweiter Versuch, danach die Dateien von dem Stand, der zuletzt lief. Das Kaputte wird aufgehoben.
Die Daten des Nutzers (Gespräche, Finanzen, Einstellungen) fasst dieses Modul nie an.
"""
import ctypes
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

START, BERICHT, GUT = "start.json", "notfall.json", "guter-stand"
ENDUNGEN = {".py", ".html", ".js", ".css"}
DAZU = {"i18n_en.json", "mcp-vorlage.json", "n8n_bausteine.json"}
GEDULD = 20                          # Sekunden; so lange darf ein Start dauern, bevor das Programm weg sein darf
OHNE_FENSTER = 0x08000000
LOSGELOEST = 0x00000008 | 0x00000200


def _lies(p):
    try:
        d = json.loads(Path(p).read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _schreib(p, d):
    tmp = Path(p).with_name(Path(p).name + f".{os.getpid()}.neu")
    tmp.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, p)


def _dateien(ordner):
    return sorted(p.name for p in Path(ordner).iterdir() if p.is_file() and (p.suffix.lower() in ENDUNGEN or p.name in DAZU))


def _abdruck(ordner):
    h = hashlib.sha1()
    for n in _dateien(ordner):
        h.update(n.encode("utf-8") + (Path(ordner) / n).read_bytes())
    return h.hexdigest()[:16]


def _lebt(pid):
    k = ctypes.windll.kernel32
    k.OpenProcess.restype = ctypes.c_void_p
    h = k.OpenProcess(0x1000, False, int(pid or 0))
    if not h:
        return False
    code = ctypes.c_ulong()
    k.GetExitCodeProcess(ctypes.c_void_p(h), ctypes.byref(code))
    k.CloseHandle(ctypes.c_void_p(h))
    return code.value == 259


def pythonw():
    p = Path(sys.executable).with_name("pythonw.exe")
    return str(p if p.exists() else sys.executable)


def daten_ordner(programm):
    import einbau_retter                                 # auch nur Standardbibliothek
    return einbau_retter._daten_ordner(Path(programm))


def _schreibfehler(programm, ruhe=60):
    """Dateien, die Python gar nicht lesen kann. Was gerade erst kopiert wurde, zählt noch nicht."""
    out = []
    for n in _dateien(programm):
        p = Path(programm) / n
        if n.endswith(".py") and time.time() - p.stat().st_mtime > ruhe:
            try:
                compile(p.read_bytes(), n, "exec")
            except (SyntaxError, ValueError):
                out.append(n)
    return out


def _watson_starten(programm):
    subprocess.Popen([pythonw(), str(Path(programm) / "watson_studio.py")], cwd=str(programm), creationflags=LOSGELOEST)


# ---------------- Watsons Seite ----------------
def melden(daten, was, jetzt=None, programm=None):
    try:
        alt = _lies(Path(daten) / START)
        stand = _abdruck(programm) if programm and was == "startet" else alt.get("stand") or (_abdruck(programm) if programm else "")
        _schreib(Path(daten) / START, {"was": was, "zeit": jetzt or time.time(), "pid": os.getpid(), "stand": stand, "versuche": alt.get("versuche", 0) if was == "startet" else 0,
                                       "geholt": alt.get("geholt", "") if was == "startet" else ""})
    except OSError:
        pass


def bericht(daten):
    """Beim Start: War etwas? -> Text, einmal."""
    p = Path(daten) / BERICHT
    b = _lies(p)
    if not b or b.get("gelesen"):
        return ""
    _schreib(p, {**b, "gelesen": True})
    return b.get("text", "")


# ---------------- Die Seite der Helferin ----------------
def laeuft_seit(daten):
    """Sekunden, seit denen Watson gut läuft (0 = läuft nicht)."""
    s = _lies(Path(daten) / START)
    return time.time() - s["zeit"] if s.get("was") == "laeuft" and _lebt(s.get("pid")) else 0


def merken(programm, daten):
    """Dieser Stand läuft: als guten Stand aufheben."""
    programm, gut = Path(programm), Path(daten) / GUT
    if gut.is_dir() and _abdruck(gut) == _abdruck(programm):
        return False
    neu, alt = gut.with_name(GUT + "-neu"), gut.with_name(GUT + "-alt")
    for p in (neu, alt):
        shutil.rmtree(p, ignore_errors=True)
    neu.mkdir(parents=True)
    for n in _dateien(programm):
        shutil.copy2(programm / n, neu / n)
    if gut.exists():
        os.replace(gut, alt)
    os.replace(neu, gut)
    shutil.rmtree(alt, ignore_errors=True)
    return True


def gut_merken(programm, daten, nach=600):
    """Läuft Watson lange genug und ist das Programm noch genau das, mit dem er gestartet ist? Dann aufheben."""
    s = _lies(Path(daten) / START)
    return laeuft_seit(daten) >= nach and s.get("stand") == _abdruck(programm) and merken(programm, daten)


_geprueft = {}


def pruefen(programm, daten):
    """-> Text, wenn etwas getan wurde, sonst None"""
    programm, daten = Path(programm), Path(daten)
    s = _lies(daten / START)
    jetzt = _abdruck(programm)
    if _geprueft.get("stand") != jetzt and not (daten / "einbau-laeuft.json").exists() and not laeuft_seit(daten):
        if _schreibfehler(programm) and (daten / GUT).is_dir() and not _schreibfehler(daten / GUT, 0):
            return _zurueckholen(programm, daten, s, jetzt, starten=s.get("was") == "startet")
        if not _schreibfehler(programm, 0):
            _geprueft["stand"] = jetzt
    if s.get("was") != "startet" or time.time() - s["zeit"] < GEDULD or _lebt(s.get("pid")) or (daten / "einbau-laeuft.json").exists():
        return None
    versuche = s.get("versuche", 0) + 1
    if versuche > 3:
        return None                                      # alles versucht, jetzt ist der Mensch dran
    _schreib(daten / START, {**s, "versuche": versuche, "zeit": time.time()})
    if versuche == 1:
        _watson_starten(programm)
        return None
    gut = daten / GUT
    if not gut.is_dir() or _abdruck(gut) == jetzt or s.get("geholt"):
        text = "Watson startet nicht, es liegt aber nicht am Programm."
        _schreib(daten / BERICHT, {"zeit": time.time(), "text": text, "dateien": []})
        _schreib(daten / START, {**s, "versuche": 9})
        return text
    return _zurueckholen(programm, daten, {**s, "versuche": versuche}, jetzt)


def _zurueckholen(programm, daten, s, jetzt, starten=True):
    gut = daten / GUT
    kaputt = daten / "notfall" / time.strftime("%Y-%m-%d_%H%M%S")
    kaputt.mkdir(parents=True, exist_ok=True)
    anders = [n for n in _dateien(programm) if not (gut / n).exists() or (gut / n).read_bytes() != (programm / n).read_bytes()]
    for n in anders:
        shutil.copy2(programm / n, kaputt / n)
    for n in _dateien(gut):
        if not (programm / n).exists() or (gut / n).read_bytes() != (programm / n).read_bytes():
            shutil.copy2(gut / n, programm / (n + ".neu"))
            os.replace(programm / (n + ".neu"), programm / n)
    text = f"Watson startete nicht mehr. Der letzte gute Stand wurde zurückgeholt ({len(anders)} Dateien). Das Kaputte liegt in {kaputt}."
    _schreib(daten / BERICHT, {"zeit": time.time(), "text": text, "dateien": anders, "kaputt": str(kaputt)})
    _schreib(daten / START, {**s, "zeit": time.time(), "geholt": jetzt})
    if starten:
        _watson_starten(programm)
    return text


# ---------------- Die Helferin starten ----------------
def helferin_starten(programm):
    """Sie ist ein eigenes Programm. Läuft sie schon, beendet sich die zweite sofort."""
    programm = Path(programm)
    if (programm / "installiert.txt").exists() and (programm / "qwen_dienst.py").exists():
        try:
            subprocess.Popen([pythonw(), str(programm / "qwen_dienst.py")], cwd=str(programm), creationflags=LOSGELOEST | OHNE_FENSTER)
        except OSError:
            pass


def watson_startet(programm, daten):
    melden(daten, "startet", programm=programm)
    helferin_starten(programm)

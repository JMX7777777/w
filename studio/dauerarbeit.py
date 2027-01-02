"""Dauerarbeit (01.01.2027, Wunsch des Nutzers): Watson arbeitet an sich, sobald er nicht gebraucht wird – Tag und Nacht.

Statt einer langen Runde pro Nacht gibt es eine Liste kleiner Aufgaben. Nach 15 Minuten Ruhe (leerlauf.py) nimmt er die
wichtigste fällige, danach die nächste. Schreibt der Nutzer, wartet alles andere.
Grenzen: Claude höchstens CLAUDE_AM_TAG-mal am Tag (das Abo gehört zuerst dem Nutzer), Schweres nur am Netzteil,
nach Fehlern werden die Pausen länger. Abschalten geht mit der Einstellung „dauerarbeit“: false.
"""
import ctypes
import json
import threading
import time
from dataclasses import dataclass
from typing import Callable
import notaus

import leerlauf
import pfade

DATEI = pfade.DATEN / "dauerarbeit.json"
H = {}                          # fehler_melden, an() -> bool
CLAUDE_AM_TAG = 4
PAUSE = 60                      # Sekunden zwischen zwei Aufgaben
GESTARTET = time.time()
_lock = threading.Lock()


@dataclass
class Aufgabe:
    name: str
    text: str                   # so steht es in der Anzeige
    alle: float                 # Sekunden bis zum nächsten Mal
    f: Callable                 # darf {"weiter": Sekunden} (früher wieder) und {"claude": 0} (nichts verbraucht) zurückgeben
    vorrang: int = 5            # 1 = am wichtigsten
    netzteil: bool = False
    claude: bool = False
    faellig: Callable = None    # gibt es gerade überhaupt etwas zu tun?
    dringend: Callable = None   # wartet dann nicht mehr auf Ruhe


AUFGABEN = []


def init(aufgaben=None, **helfer):
    H.update(helfer)
    if aufgaben is not None:
        AUFGABEN[:] = aufgaben


def am_netz():
    """Steckt der Laptop am Strom? (Unbekannt zählt als ja, z. B. ohne Akku.)"""
    class Stand(ctypes.Structure):
        _fields_ = [("netz", ctypes.c_ubyte), ("a", ctypes.c_ubyte), ("prozent", ctypes.c_ubyte), ("b", ctypes.c_ubyte),
                    ("c", ctypes.c_ulong), ("d", ctypes.c_ulong)]
    s = Stand()
    try:
        return not ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(s)) or s.netz != 0
    except Exception:
        return True


def _laden():
    try:
        d = json.loads(DATEI.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        d = {}
    return {"aufgaben": {}, "tage": {}, "letzte": [], **d}


def _speichern(d):
    tmp = DATEI.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    tmp.replace(DATEI)


def _tag(jetzt):
    return time.strftime("%Y-%m-%d", time.localtime(jetzt))


def _an():
    try:
        return bool(H["an"]()) if "an" in H else True
    except Exception:
        return True


def _ja(f, sonst):
    try:
        return sonst if f is None else bool(f())
    except Exception:
        return False


def _naechste(d, jetzt):
    frei, netz = leerlauf.ist_frei(), None
    claude = d["tage"].get(_tag(jetzt), {}).get("claude", 0)
    faellig = []
    for a in AUFGABEN:
        e = d["aufgaben"].get(a.name, {})
        if jetzt < e.get("naechstes", 0) or (a.claude and claude >= CLAUDE_AM_TAG):
            continue
        if not frei and not _ja(a.dringend, False):
            continue
        if a.netzteil:
            netz = am_netz() if netz is None else netz
            if not netz:
                continue
        if not _ja(a.faellig, True):
            continue
        faellig.append((a.vorrang, e.get("naechstes", 0), len(faellig), a))
    return min(faellig)[3] if faellig else None


def schritt(jetzt=None):
    """Die wichtigste fällige Aufgabe erledigen. -> Eintrag oder None (nichts zu tun oder der Nutzer ist da)"""
    jetzt = jetzt or time.time()
    if not _an() or notaus.an():
        return None
    with _lock:
        d = _laden()
        a = _naechste(d, jetzt)
    if a is None:
        return None
    t0, r, fehler = time.time(), None, ""
    try:
        with leerlauf.aufgabe():
            leerlauf.vortritt()
            r = a.f()
    except notaus.Angehalten:             # kein Fehler: später von vorn
        return None
    except Exception as e:
        fehler = f"{type(e).__name__}: {str(e)[:200]}"
        if "fehler_melden" in H:
            H["fehler_melden"]("Dauerarbeit/" + a.name, e)
    r = r if isinstance(r, dict) else {}
    eintrag = {"name": a.name, "text": a.text, "zeit": time.strftime("%d.%m.%Y %H:%M"), "dauer": round(time.time() - t0, 1),
               "ok": not fehler, "ergebnis": fehler or str(r.get("text") or "")[:300]}
    with _lock:
        d = _laden()
        e = d["aufgaben"].setdefault(a.name, {})
        e["fehler"] = e.get("fehler", 0) + 1 if fehler else 0
        pause = a.alle * min(2 ** (max(1, e["fehler"]) - 1), 16) if fehler else r.get("weiter", a.alle)
        if fehler:
            pause = max(pause, 180 * e["fehler"])
        e.update(zuletzt=jetzt, naechstes=jetzt + pause)
        t = d["tage"].setdefault(_tag(jetzt), {"schritte": 0, "sek": 0, "claude": 0})
        t["schritte"] += 1
        t["sek"] = round(t["sek"] + eintrag["dauer"])
        if a.claude:
            t["claude"] += int(r.get("claude", 1))
        d["tage"] = dict(sorted(d["tage"].items())[-60:])
        d["letzte"] = (d["letzte"] + [eintrag])[-60:]
        _speichern(d)
    return eintrag


def stand():
    d = _laden()
    return {"an": _an(), "heute": d["tage"].get(_tag(time.time()), {"schritte": 0, "sek": 0, "claude": 0}),
            "letzte": list(reversed(d["letzte"]))[:15], "tage": d["tage"]}


# ---------------- Die Aufgaben ----------------
# Diese Tests sagen etwas über das Programm. Kein Internet oder ein überlastetes Gehirn ist kein Programmfehler.
REPARIERBAR = {"Gedächtnis", "Datenbank", "Handy-Seite", "Handy-Menü", "Handy-Bedienung", "Finanzen", "Kalender", "Datenschutz-Wächter"}


def selbstkontrolle():
    """Watson bedient sich selbst (selbsttest.py). Geht zweimal hintereinander etwas nicht, kommt es als Reparatur nach oben."""
    import selbsttest
    r = selbsttest.lauf()
    with _lock:
        d = _laden()
        vorher = d.get("kaputt") or []
        d["kaputt"] = r["kaputt"]
        _speichern(d)
    sicher = sorted(set(r["kaputt"]) & set(vorher) & REPARIERBAR)
    if sicher and "fehler_melden" in H:
        texte = {e["name"]: e["text"] for e in (selbsttest.letzter() or {}).get("ergebnisse", [])}
        H["fehler_melden"]("Selbst-Kontrolle", text="Geht zweimal hintereinander nicht: " +
                           "; ".join(f"{n} ({texte.get(n, '')})" for n in sicher))
    text = f"{r['ok']} Dinge gehen" + (", nicht: " + ", ".join(r["kaputt"]) if r["kaputt"] else "")
    return {"text": text, **({"weiter": 900} if set(r["kaputt"]) - set(vorher) else {})}


def alltag_fest():
    """Feste Alltagsaufgaben. Geht etwas verloren, das sicher ging, nimmt Watson seine letzte Verbesserung zurück."""
    import alltag
    import selbstverbesserung
    alltag.merken(alltag.fest_pruefen())
    weg = [x for x in alltag.rueckschritte() if x["fest"]]
    s = alltag.stand()
    text = f"{s['richtig']} von {s['gesamt']} Alltagsaufgaben richtig"
    if weg:
        seit = min(x["zuletzt_ok"] for x in weg)
        neu = next((e for e in selbstverbesserung.liste(14) if e["status"] == "eingebaut" and e.get("fertig", 0) > seit), None)
        namen = ", ".join(x["name"] for x in weg)
        if neu and selbstverbesserung.rueckgaengig(neu["nr"]).get("ok"):
            return {"text": f"{text}. Verloren: {namen}. Verbesserung „{neu['titel']}“ zurückgenommen"}
        if "fehler_melden" in H:
            H["fehler_melden"]("Alltagsprüfung", text=f"Ging früher und geht jetzt nicht mehr: {namen}. Zu sehen mit: python alltag.py")
        return {"text": f"{text}. Verloren: {namen}"}
    return {"text": text, **({"weiter": 900} if s["falsch"] else {})}


def alltag_ki():
    import alltag
    r = alltag.ki_pruefen(4)
    return {"text": f"{r['richtig']} von {r['geprueft']} Aufgaben ans Gehirn richtig" + (f" ({r['abgebrochen']})" if r["abgebrochen"] else "")}


def reparieren():
    import selbstverbesserung
    r = selbstverbesserung.nachtlauf(1)
    if not r["gemacht"]:
        return {"claude": 0, "text": r["grund"] or "nichts zu reparieren"}
    e = r["gemacht"][0]
    gesperrt = e["status"] == "fehlgeschlagen" and any(a in e["grund"] for a in selbstverbesserung.ABBRUCH)
    return {"claude": 0 if gesperrt else 1, "text": f"{e['titel']}: {e['status']}", **({"weiter": 6 * 3600} if gesperrt else {})}


def code_pruefen():
    """Qwen 4 liest, beweist und repariert in einer Kopie (codepruefer.py). Eingebaut wird nur über „reparieren“."""
    import codepruefer
    r = codepruefer.schritt(pfade.PROGRAMM)
    if not r["gelesen"] and not r["abgebrochen"]:
        return {"text": "alles gelesen", "weiter": 12 * 3600}
    return {"text": f"{r['gelesen']} Stellen geprüft, {r['bewiesen']} Fehler bewiesen, {r['repariert']} davon repariert" + (" (unterbrochen)" if r["abgebrochen"] else "")}


def helferin_fehlt():
    """Programm lesen und reparieren macht die Helferin (qwen_dienst.py). Läuft sie nicht, wird sie gestartet, und Watson macht es solange selbst."""
    import notfall
    import qwen_dienst
    import qwen_lokal
    if qwen_dienst.lebt(pfade.DATEN):
        return False
    notfall.helferin_starten(pfade.PROGRAMM)
    return qwen_lokal.darf()


def standard(wachstum, neustarten):
    """Alles, was Watson in ruhigen Zeiten tut, das Wichtigste zuerst."""
    import selbstverbesserung

    def runde_eilt():
        letzte = wachstum._laden().get("letzte_runde")
        return bool(letzte) and time.time() - letzte > 30 * 3600

    def runde():
        r = wachstum.abendrunde("nachts" if time.localtime().tm_hour < 6 else "im Leerlauf", pausieren=not runde_eilt())
        return {"text": "Pause, der Nutzer war da" if r.get("pause") else "fertig", "weiter": 60}

    def forschen():
        r = wachstum.neugier(1)
        return {"text": "; ".join(f"{x['frage'][:80]}: {'gefunden' if x['gefunden'] else 'nichts gefunden'}" for x in r)}

    def lernen():
        r = wachstum.selbststudium(1)
        return {"text": "; ".join(f"{x['frage'][:80]}: {'gelernt' if x['gefunden'] else 'nichts gefunden'}" for x in r) or "kein neues Thema"}

    return [
        Aufgabe("neustart", "Neues aktivieren (Neustart)", 3600, neustarten, 0,
                faellig=lambda: neustart_noetig(time.time(), GESTARTET, selbstverbesserung.neu_seit())),
        Aufgabe("selbstkontrolle", "Sich selbst bedienen und prüfen", 3 * 3600, selbstkontrolle, 1),
        Aufgabe("alltag_fest", "Alltagsprüfung ohne Gehirn", 12 * 3600, alltag_fest, 2),
        Aufgabe("tagesrunde", "Tagesrunde: nachdenken und lernen", 1800, runde, 3, dringend=runde_eilt,
                faellig=lambda: wachstum.runde_faellig(wachstum._laden())),
        Aufgabe("forschen", "Offene Fragen nachforschen", 3 * 3600, forschen, 4,
                faellig=lambda: any(q["versuche"] < 2 for q in wachstum._laden()["offene_fragen"])),
        Aufgabe("reparieren", "Fehler suchen und reparieren", 4 * 3600, reparieren, 5, netzteil=True, claude=True),
        Aufgabe("alltag_ki", "Alltagsprüfung mit Gehirn", 4 * 3600, alltag_ki, 6),
        Aufgabe("lernen", "Neues lernen", 8 * 3600, lernen, 7),
        Aufgabe("verdacht", "Programm prüfen und reparieren (Qwen 4, auf dem Laptop)", 300, code_pruefen, 8, netzteil=True, faellig=helferin_fehlt),
    ]


def neustart_noetig(jetzt, gestartet, eingebaut):
    """Neues wirkt erst nach einem Neustart. Den macht Watson selbst, aber nur zwischen 2 und 5 Uhr."""
    return bool(eingebaut) and eingebaut > gestartet and 2 <= time.localtime(jetzt).tm_hour < 5


def schleife():
    """Läuft im Hintergrund, solange Watson an ist."""
    time.sleep(600)                      # nach dem Start erst Ruhe
    try:
        import pythoncom                 # Kalender (Outlook/COM) braucht das in eigenen Threads
        pythoncom.CoInitialize()
    except Exception:
        pass
    while True:
        try:
            schritt()
        except Exception as e:
            if "fehler_melden" in H:
                H["fehler_melden"]("Dauerarbeit", e)
        time.sleep(PAUSE)

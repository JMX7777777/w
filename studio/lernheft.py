"""Lernheft (02.01.2027, Wunsch des Nutzers): das eigene Gedächtnis der Prüferin.

Ein Gehirn auf dem Laptop lernt beim Arbeiten nicht von selbst dazu. Darum steht hier alles, was sie erlebt hat: gelungene
Reparaturen, falsche Verdächtigungen mit dem Grund, verpasste Übungen, Noten und die Regeln, die sich bewährt haben.
Vor jeder Aufgabe bekommt sie, was dazu passt. Nichts davon hängt am Gehirn: Kommt ein besseres, liest es dasselbe Heft.
"""
import hashlib
import json
import math
import re
import threading
import time

import pfade
import qwen_lokal

DATEI = pfade.DATEN / "qwen-gedaechtnis.json"
HOECHSTENS = 400             # Erfahrungen; die ältesten Übungen gehen zuerst
REGELN = 8
AEHNLICH = 0.18
_lock = threading.Lock()
_ALLTAG = {"def", "return", "if", "else", "for", "in", "not", "and", "or", "none", "true", "false", "is", "import", "from", "self", "str", "int", "the"}


def laden():
    try:
        d = json.loads(DATEI.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        d = {}
    return {"faelle": [], "regeln": [], "noten": [], "verworfen": [], "tage": {}, **(d if isinstance(d, dict) else {})}


def aendern(f):
    with _lock, pfade.dateisperre(DATEI):
        d = laden()
        r = f(d)
        pfade.sicher_schreiben(DATEI, json.dumps(d, ensure_ascii=False, indent=1))
    return r


# ---------------- Erfahrungen ----------------
def _worte(quelle):
    return {w for x in re.findall(r"[A-Za-zäöüÄÖÜß_]+|<=|>=|==|!=|[<>+\-*/%]", quelle) for w in x.lower().strip("_").split("_") if w and w not in _ALLTAG}


def lernen(art, datei, funktion, alt, satz, neu="", was=""):
    """art: gelungen | kein_fehler | verpasst"""
    fall = {"art": art, "wo": f"{datei}:{funktion}", "alt": alt[:1600], "neu": (neu or "")[:1600], "satz": str(satz)[:300], "was": was[:120], "zeit": time.time()}

    def f(d):
        gleich = lambda x: (x["art"], x["wo"], x["alt"]) == (art, fall["wo"], fall["alt"])
        d["faelle"] = [x for x in d["faelle"] if not gleich(x)] + [fall]
        while len(d["faelle"]) > HOECHSTENS:
            d["faelle"].remove(next((x for x in d["faelle"] if x["art"] == "verpasst"), d["faelle"][0]))
    aendern(f)


def _unterschied(alt, neu):
    a, b = alt.splitlines(), neu.splitlines()
    weg, dazu = [z.strip() for z in a if z not in b][:4], [z.strip() for z in b if z not in a][:4]
    return "\n".join(["  vorher:  " + z for z in weg] + ["  richtig: " + z for z in dazu])


def passend(quelle, ohne="", anzahl=3):
    """Die ähnlichsten Erfahrungen als Text für die Aufgabe. Seltene Wörter zählen mehr. "" wenn nichts passt."""
    faelle, hier = laden()["faelle"], _worte(quelle)
    if not faelle or not hier:
        return ""
    alle = [(_worte(x["alt"]), x) for x in faelle if x["wo"] != ohne]
    wie_oft = {w: sum(w in ws for ws, _ in alle) for w in hier}
    wert = lambda w: math.log(1 + (len(alle) + 1) / (1 + wie_oft.get(w, 0)))
    punkte = lambda ws: sum(map(wert, ws & hier)) / max(0.1, sum(map(wert, ws | hier)))
    nah = sorted(((punkte(ws), x) for ws, x in alle), key=lambda t: -t[0])[:anzahl]
    zeilen = []
    for p, x in nah:
        if p < AEHNLICH:
            continue
        if x["art"] == "kein_fehler":
            zeilen.append(f"- {x['wo']}: sah verdächtig aus, war aber KEIN Fehler. {x['satz']}")
        else:
            zeilen.append(f"- {x['wo']}: {x['satz']}\n{_unterschied(x['alt'], x['neu'])}".rstrip())
    return ("\n\nAUS DEINEM GEDÄCHTNIS (ähnliche Stellen von früher):\n" + "\n".join(zeilen))[:2200] if zeilen else ""


# ---------------- Regeln, die sich bewährt haben ----------------
def regeln_text(dazu=""):
    r = [x["text"] for x in laden()["regeln"]] + ([dazu] if dazu else [])
    return "\n\nREGELN AUS DEINER ÜBUNG:\n" + "\n".join("- " + x for x in r) if r else ""


def regel_dazu(text):
    aendern(lambda d: d.update(regeln=(d["regeln"] + [{"text": text, "zeit": time.time()}])[-REGELN:]))


def regel_weg():
    """Die jüngste Regel zurücknehmen."""
    def f(d):
        if d["regeln"]:
            d["verworfen"] = (d["verworfen"] + [d["regeln"].pop()["text"]])[-30:]
    aendern(f)


def fassung():
    """Gehirn und Regeln zusammen. Ändert sich etwas, lohnt es sich, das Programm noch einmal zu lesen."""
    return hashlib.sha1((qwen_lokal.kennung() + regeln_text()).encode("utf-8")).hexdigest()[:6]


# ---------------- Was heute war ----------------
def zaehlen(was, n=1):
    tag = time.strftime("%Y-%m-%d")

    def f(d):
        t = d["tage"].setdefault(tag, {})
        t[was] = t.get(was, 0) + n
        d["tage"] = dict(sorted(d["tage"].items())[-60:])
    aendern(f)


def heute(was):
    return laden()["tage"].get(time.strftime("%Y-%m-%d"), {}).get(was, 0)

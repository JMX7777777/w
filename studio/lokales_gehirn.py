"""Eigenes Gehirn auf dem Laptop (20.12.2026, Wunsch des Besitzers: Walter soll von keiner fremden KI abhängig sein).

Läuft über Ollama (kostenlos, offline) auf diesem PC – kein Internet, keine fremde Firma, keine Kosten.
Stufe 1: NOTFALL-GEHIRN. Es hängt hinten an jeder Gehirn-Reihe (mit_notfall) und springt ein, wenn alle fremden
Gehirne ausfallen (kein Internet, Grenzen erreicht, überlastet). Es ist schwächer und langsamer als die großen KIs,
aber Walter ist damit nie mehr hilflos. Weil nichts den Laptop verlässt, braucht es keinen Datenschutz-Wächter.
"""
import json
import socket
import urllib.parse
import urllib.request

PREFIX = "lokal/"
STANDARD = "qwen3.5:4b"      # gemessen 20.12.2026: 9 von 10, ~8 s (das 9b: 8 von 10, ~15 s)
ADRESSE = "http://127.0.0.1:11434"


def ist_lokal(model):
    return str(model or "").startswith(PREFIX)


def modell_id(name):
    return PREFIX + name


def _name(cfg):
    return (cfg or {}).get("lokales_modell") or STANDARD


def _holen(pfad, daten=None, timeout=5):
    ziel = urllib.parse.urlsplit(ADRESSE)
    # Erst kurz anklopfen: läuft Ollama nicht, wartet Windows sonst 2 s – vor jeder Antwort (gemessen 31.12.2026)
    socket.create_connection((ziel.hostname, ziel.port), timeout=0.3).close()
    body = json.dumps(daten).encode("utf-8") if daten is not None else None
    req = urllib.request.Request(ADRESSE + pfad, body, {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


def bereit(cfg=None):
    """Läuft Ollama und ist das gewählte Modell heruntergeladen?"""
    try:
        namen = {m.get("name") for m in _holen("/api/tags").get("models", [])}
    except Exception:
        return False
    n = _name(cfg)
    return n in namen or (":" not in n and n + ":latest" in namen)


def mit_notfall(reihe, cfg=None):
    """Das eigene Gehirn hinten an die Reihe hängen (wenn es bereit ist und noch nicht drin)."""
    reihe = list(reihe)
    if any(ist_lokal(m) for m in reihe) or not bereit(cfg):
        return reihe
    return reihe + [modell_id(_name(cfg))]


def nachricht(model, messages, tools=None, timeout=300, max_tokens=None):
    """-> (msg, used) wie die anderen Gehirne. Fehler beginnen mit „Eigenes Gehirn:“."""
    # ohne lange Nachdenk-Phase: auf diesem Laptop 13 s statt 87 s, gleiche Qualität (gemessen 20.12.2026)
    daten = {"model": str(model)[len(PREFIX):], "messages": messages, "stream": False, "reasoning_effort": "none"}
    if tools:
        daten["tools"] = tools
    if max_tokens:
        daten["max_tokens"] = max_tokens
    try:
        d = _holen("/v1/chat/completions", daten, timeout=timeout)
        msg = d["choices"][0]["message"]
    except Exception as e:
        raise RuntimeError(f"Eigenes Gehirn: antwortet nicht ({type(e).__name__}). Läuft Ollama?")
    return {"role": "assistant", "content": msg.get("content") or "", **(
        {"tool_calls": msg["tool_calls"]} if msg.get("tool_calls") else {})}, model


# ---------- Stufe 2 (20.12.2026): selbst messen, wie gut das eigene Gehirn ist – und Einfaches zuerst selbst ----------
import re as _re
import threading as _threading
import time as _time
from pathlib import Path as _Path

WETTER = [{"type": "function", "function": {"name": "wetter", "description": "Wetter für eine Stadt holen",
           "parameters": {"type": "object", "properties": {"stadt": {"type": "string"}}, "required": ["stadt"]}}}]
SYSTEM = "Du bist Watson, ein freundlicher, ehrlicher Assistent. Antworte kurz auf Deutsch."


def _text(msg):
    return (msg.get("content") or "").strip()


def _a(text):
    return {"role": "assistant", "content": text}


def _werkzeug(msg, name, **args):
    for c in msg.get("tool_calls") or []:
        f = c.get("function") or {}
        if f.get("name") == name:
            try:
                got = json.loads(f.get("arguments") or "{}")
            except ValueError:
                return False
            return all(str(v).lower() in str(got.get(k, "")).lower() for k, v in args.items())
    return False


def _json_anna(msg):
    m = _re.search(r"\{.*\}", _text(msg), _re.S)
    try:
        d = json.loads(m.group(0)) if m else {}
    except ValueError:
        return False
    return str(d.get("name", "")).lower() == "anna" and str(d.get("alter", "")) == "31"


DEUTSCH = _re.compile(r"\b(und|ist|die|der|das|den|dem|nicht|ein|eine|ich|du|mit|sie|weil|für|ihre|sich|auch|zu)\b", _re.I)

AUFGABEN = [
    {"kategorie": "gespraech", "frage": "Was ist die Hauptstadt von Frankreich? Antworte mit einem Wort.",
     "muster": _a("Paris"), "pruefen": lambda m: "paris" in _text(m).lower()},
    {"kategorie": "gespraech", "frage": "Was ist 17 mal 23? Antworte nur mit der Zahl.",
     "muster": _a("391"), "pruefen": lambda m: "391" in _text(m)},
    {"kategorie": "gespraech", "frage": "In welcher Stadt wurde Jesus geboren? Antworte mit einem Wort.",
     "muster": _a("Bethlehem"), "pruefen": lambda m: "bethlehem" in _text(m).lower()},
    {"kategorie": "gespraech", "frage": "Antworte nur mit Ja oder Nein: Ist Eis kalt?",
     "muster": _a("Ja"), "pruefen": lambda m: _text(m).lower().strip(" .!") == "ja"},
    {"kategorie": "gespraech", "frage": "Erkläre in einem Satz, warum Pflanzen Licht brauchen.",
     "muster": _a("Pflanzen brauchen Licht, weil sie damit durch Photosynthese ihre Nahrung herstellen."),
     "pruefen": lambda m: len(_text(m)) > 20 and len(DEUTSCH.findall(_text(m))) >= 2
     and _text(m).count(".") <= 2},
    {"kategorie": "gespraech",
     "frage": "Fasse in einem Satz zusammen: Maria kauft Brot beim Bäcker, weil morgen Besuch kommt und sie "
              "Frühstück machen will.",
     "muster": _a("Maria kauft Brot für das Frühstück mit ihrem Besuch."),
     "pruefen": lambda m: "brot" in _text(m).lower() and len(_text(m)) < 200},
    {"kategorie": "werkzeuge", "frage": "Wie ist das Wetter gerade in Köln?", "tools": WETTER,
     "muster": {"role": "assistant", "content": "", "tool_calls": [
         {"id": "1", "type": "function", "function": {"name": "wetter", "arguments": "{\"stadt\": \"Köln\"}"}}]},
     "pruefen": lambda m: _werkzeug(m, "wetter", stadt="köln")},
    {"kategorie": "werkzeuge", "frage": "Wie geht es dir heute?", "tools": WETTER,
     "muster": _a("Mir geht es gut, danke!"), "pruefen": lambda m: not m.get("tool_calls") and len(_text(m)) > 3},
    {"kategorie": "format",
     "frage": "Gib nur JSON mit den Feldern name und alter zurück, für Anna, 31 Jahre.",
     "muster": _a("{\"name\": \"Anna\", \"alter\": 31}"), "pruefen": _json_anna},
    {"kategorie": "format", "frage": "Zähle drei Farben auf, jede in einer eigenen Zeile, ohne weiteren Text.",
     "muster": _a("Rot\nGrün\nBlau"),
     "pruefen": lambda m: len([z for z in _text(m).splitlines() if z.strip()]) == 3},
]


def kurz_system(voll):
    """Schlanker Auftrag fürs eigene Gehirn: nur der erste Absatz (wer Walter ist, ehrlich, Maßstab Jesus).
    Das eigene Gehirn liest nur ~29 Wörter pro Sekunde – der ganze Auftrag allein kostete 34 s (gemessen 20.12.)."""
    return ((voll or "").split("\n\n")[0].strip() or SYSTEM) + \
        "\nAntworte kurz und klar, ohne Begrüßung. Wenn die Frage Internet, die aktuelle Uhrzeit, Dateien oder " \
        "Werkzeuge braucht oder du dir nicht sicher bist, antworte nur mit: WEITERGEBEN"


def eichen(speicher, cfg=None, system=None, nachschlagen=None):
    """Alle Prüf-Aufgaben stellen, Treffer und Zeit messen und speichern. system = derselbe Auftrag wie im Alltag
    (damit die gemessene Zeit stimmt). -> Ergebnis"""
    model = modell_id(_name(cfg))
    ergebnisse = []
    for a in AUFGABEN:
        t0 = _time.time()
        try:
            extra = (nachschlagen(a["frage"]) if nachschlagen else "") or ""
            msg, _ = nachricht(model, [{"role": "system", "content": (system or SYSTEM) + extra},
                                       {"role": "user", "content": a["frage"]}], a.get("tools"), 300)
            ok = bool(a["pruefen"](msg))
        except Exception:
            ok = False
        ergebnisse.append({"frage": a["frage"][:80], "kategorie": a["kategorie"], "ok": ok,
                           "sekunden": round(_time.time() - t0, 1)})
    kategorien = {}
    for e in ergebnisse:
        k = kategorien.setdefault(e["kategorie"], {"ok": 0, "alle": 0, "zeit": 0.0})
        k["ok"] += e["ok"]; k["alle"] += 1; k["zeit"] += e["sekunden"]
    kategorien = {n: {"quote": round(k["ok"] / k["alle"], 2), "sekunden": round(k["zeit"] / k["alle"], 1)}
                  for n, k in kategorien.items()}
    r = {"modell": _name(cfg), "zeit": _time.strftime("%d.%m.%Y %H:%M"), "bestanden": sum(e["ok"] for e in ergebnisse),
         "aufgaben": len(ergebnisse), "kategorien": kategorien, "ergebnisse": ergebnisse}
    speicher = _Path(speicher)
    tmp = speicher.with_suffix(".tmp")
    tmp.write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(speicher)
    return r


def ergebnis(speicher):
    try:
        return json.loads(_Path(speicher).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def geladen(cfg=None):
    """Ist das Gehirn schon im Arbeitsspeicher? (Sonst dauert die erste Antwort Minuten.)"""
    try:
        return any(m.get("name") == _name(cfg) for m in _holen("/api/ps").get("models", []))
    except Exception:
        return False


def aufwaermen(cfg=None, minuten=None):
    """Gehirn im Hintergrund laden und bereithalten. Standard seit 23.12.2026 (Wunsch des Nutzers): dauerhaft geladen
    (Einstellung "lokal_bereithalten" in Minuten, -1 = immer; vorher fiel es nach 60 Minuten aus dem Speicher
    und kam bis zum nächsten Neustart nicht wieder). qwen3.5:4b belegt dabei etwa 4 GB Arbeitsspeicher."""
    if minuten is None:
        minuten = (cfg or {}).get("lokal_bereithalten", -1)
    halten = -1 if minuten < 0 else f"{minuten}m"

    def lauf():
        try:
            _holen("/api/generate", {"model": _name(cfg), "keep_alive": halten}, timeout=600)
        except Exception:
            pass
    _threading.Thread(target=lauf, daemon=True).start()


MIN_QUOTE, MAX_SEKUNDEN = 0.8, 25


def zuerst_erlaubt(cfg, erg):
    """Einfaches zuerst selbst: nur wenn eingeschaltet, die Prüfung gut bestanden und das Gehirn schon geladen ist."""
    if (cfg or {}).get("lokal_zuerst", True) is False or not erg:
        return False
    g = (erg.get("kategorien") or {}).get("gespraech") or {}
    if g.get("quote", 0) < MIN_QUOTE or g.get("sekunden", 999) > MAX_SEKUNDEN:
        return False
    return geladen(cfg)


BRAUCHT_MEHR = _re.compile(
    r"https?://|www\.|\b(such|suche|google|internet|recherch|research|nachricht|news|aktuell|neueste|heute|morgen|"
    r"wetter|preis|kurs|öffne|oeffne|datei|ordner|pdf|mail|e-mail|kalender|termin|erinner|video|youtube|bild|foto|"
    r"screenshot|bildschirm|klick|programm|code|skript|installier|download|herunterlad|schick|send|team|auftrag|"
    r"merk dir|gedächtnis|notiz|plan|werkzeug|skill|uhr|wie spät|datum|wochentag|welcher tag|jetzt|gerade|"
    r"zurzeit|derzeit|momentan|kostet)", _re.I)


# Fragen nach Sinn, Deutung oder Rat brauchen ein starkes Gehirn – das kleine erklärte Vergebung falsch (20.12.2026)
TIEFGANG = _re.compile(r"\b(was sagt|was lehrt|bedeut|warum|wieso|weshalb|sinn|soll ich|darf ich|sollte ich|"
                       r"sünde|vergeb|vergib|gnade|erlösung|gerecht|moral|richtig oder falsch)", _re.I)


def einfach(text):
    """Kurze Frage, die weder Internet noch Werkzeuge noch Gedächtnis noch tiefes Nachdenken braucht?"""
    t = (text or "").strip()
    return 0 < len(t) <= 300 and not BRAUCHT_MEHR.search(t) and not TIEFGANG.search(t)

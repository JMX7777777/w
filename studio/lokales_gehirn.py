"""Eigenes Gehirn auf dem Laptop (20.12.2026, Wunsch des Besitzers: Walter soll von keiner fremden KI abhängig sein).

Läuft über Ollama (kostenlos, offline) auf diesem PC – kein Internet, keine fremde Firma, keine Kosten.
Stufe 1: NOTFALL-GEHIRN. Es hängt hinten an jeder Gehirn-Reihe (mit_notfall) und springt ein, wenn alle fremden
Gehirne ausfallen (kein Internet, Grenzen erreicht, überlastet). Es ist schwächer und langsamer als die großen KIs,
aber Walter ist damit nie mehr hilflos. Weil nichts den Laptop verlässt, braucht es keinen Datenschutz-Wächter.
"""
import json
import urllib.request

PREFIX = "lokal/"
STANDARD = "qwen3.5:9b"
ADRESSE = "http://127.0.0.1:11434"


def ist_lokal(model):
    return str(model or "").startswith(PREFIX)


def modell_id(name):
    return PREFIX + name


def _name(cfg):
    return (cfg or {}).get("lokales_modell") or STANDARD


def _holen(pfad, daten=None, timeout=5):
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


def nachricht(model, messages, tools=None, timeout=300):
    """-> (msg, used) wie die anderen Gehirne. Fehler beginnen mit „Eigenes Gehirn:“."""
    # ohne lange Nachdenk-Phase: auf diesem Laptop 13 s statt 87 s, gleiche Qualität (gemessen 20.12.2026)
    daten = {"model": str(model)[len(PREFIX):], "messages": messages, "stream": False, "reasoning_effort": "none"}
    if tools:
        daten["tools"] = tools
    try:
        d = _holen("/v1/chat/completions", daten, timeout=timeout)
        msg = d["choices"][0]["message"]
    except Exception as e:
        raise RuntimeError(f"Eigenes Gehirn: antwortet nicht ({type(e).__name__}). Läuft Ollama?")
    return {"role": "assistant", "content": msg.get("content") or "", **(
        {"tool_calls": msg["tool_calls"]} if msg.get("tool_calls") else {})}, model

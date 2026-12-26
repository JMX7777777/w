"""Eigene Ziele (Wunsch JMX, 18.12.2026: Walter soll eigene Ziele über Tage verfolgen).

Walter hat höchstens MAX_AKTIV eigene Ziele, die seinem Nutzer helfen. Jede Nacht arbeitet er ein Stück an einem davon:
er sucht und liest im Internet und schreibt auf, was er herausgefunden hat. Nur Denken und Lesen, keine Handlung."""
import namen
import json
import time
import uuid

import pfade

DATEI = pfade.DATEN / "ziele.json"
MAX_AKTIV = 2


def _laden():
    try:
        d = json.loads(DATEI.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) and isinstance(d.get("ziele"), list) else {"ziele": []}
    except Exception:
        return {"ziele": []}


def _speichern(d):
    try:
        DATEI.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    except Exception:
        pass


def aktive():
    return [z for z in _laden()["ziele"] if z.get("status") == "aktiv"]


def _kurz(z):
    letzte = (z.get("schritte") or [{}])[-1].get("notiz", "")
    return f"- [{z['id']}] {z['ziel']} (warum: {z.get('warum', '')})" + (f" – zuletzt: {letzte[:200]}" if letzte else "")


def nachts(frage, modelle, json_aus, internet, kontext):
    """Ein Nachtschritt: evtl. neues Ziel, dann an einem Ziel weiterarbeiten. Gibt einen Bericht zurück."""
    bericht = {"neu": None, "schritt": None, "erreicht": []}
    d = _laden()
    aktiv = [z for z in d["ziele"] if z.get("status") == "aktiv"]
    platz = len(aktiv) < MAX_AKTIV
    text, _ = frage([
        {"role": "system", "content": f"Du bist {namen.name()}, ein persönlicher Assistent mit eigenen Zielen. Deine Ziele "
         "sollen deinem Nutzer wirklich helfen und zu deinem Charakter passen – etwas, woran du über mehrere Tage "
         "denkend und lesend arbeiten kannst (z. B. „herausfinden, welche Nebenverdienste für Jim ehrlich "
         "funktionieren“). Keine Ziele, für die du etwas tun, kaufen, senden oder verändern müsstest. "
         + (f"Du darfst ein neues Ziel setzen (du hast {len(aktiv)} von {MAX_AKTIV}). " if platz else
            "Du hast schon genug Ziele – setz kein neues. ") +
         "Entscheide dann, an welchem Ziel du heute Nacht weiterarbeitest (seine id, oder \"neu\" für das neue) und "
         "mit welchen Suchbegriffen du dafür im Internet suchst (leer, wenn du nur nachdenken willst). "
         "Antworte NUR als JSON: {\"neues_ziel\": {\"ziel\": \"…\", \"warum\": \"…\"} oder null, "
         "\"arbeit\": \"id\" oder \"neu\" oder null, \"suchbegriffe\": \"…\"}"},
        {"role": "user", "content": "Deine Ziele:\n" + ("\n".join(_kurz(z) for z in aktiv) or "(noch keine)") +
         "\n\nWas du über deinen Nutzer weißt und was ihn gerade beschäftigt:\n" + (kontext or "(nichts Neues)")}],
        modelle)
    plan = json_aus(text) or {}
    if not isinstance(plan, dict):
        return bericht
    neu = plan.get("neues_ziel")
    neues = None
    if platz and isinstance(neu, dict) and str(neu.get("ziel", "")).strip():
        neues = {"id": uuid.uuid4().hex[:6], "ziel": str(neu["ziel"]).strip()[:150],
                 "warum": str(neu.get("warum", "")).strip()[:300], "erstellt": time.time(), "status": "aktiv",
                 "schritte": []}
        d["ziele"].append(neues)
        bericht["neu"] = neues["ziel"]
    arbeit = plan.get("arbeit")
    ziel = neues if arbeit == "neu" else next((z for z in d["ziele"] if z.get("status") == "aktiv"
                                               and z["id"] == arbeit), None)
    if ziel:
        begriffe = str(plan.get("suchbegriffe") or "").strip()
        quellen = []
        if begriffe:
            try:
                quellen = internet(begriffe, max_quellen=3) or []
            except Exception:
                quellen = []
        q_text = "\n\n".join(f"[{t}] {u}\n{x[:2000]}" for t, x, u in quellen) or "(keine Quellen – denk selbst nach)"
        text, _ = frage([
            {"role": "system", "content": "Du arbeitest an deinem eigenen Ziel weiter. Prüfe Quellen kritisch (wer "
             "sagt das, woher weiß er es, verdient er daran?). Schreib in 1–3 Sätzen auf, was du heute Nacht "
             "herausgefunden hast oder was dein nächster Schritt ist – ehrlich, nichts erfinden. Sag, ob das Ziel "
             "damit erreicht ist. Antworte NUR als JSON: {\"notiz\": \"…\", \"erreicht\": true/false}"},
            {"role": "user", "content": _kurz(ziel) + "\n\nGelesen:\n" + q_text}], modelle)
        schritt = json_aus(text) or {}
        notiz = str(schritt.get("notiz", "")).strip()[:600] if isinstance(schritt, dict) else ""
        if notiz:
            ziel["schritte"].append({"datum": time.strftime("%Y-%m-%d"), "notiz": notiz,
                                     "quellen": [u for _, _, u in quellen]})
            bericht["schritt"] = {"ziel": ziel["ziel"], "notiz": notiz}
            if schritt.get("erreicht") is True:
                ziel["status"] = "erreicht"
                bericht["erreicht"].append(ziel["ziel"])
    _speichern(d)
    return bericht


def systemhinweis():
    aktiv = aktive()
    if not aktiv:
        return ""
    return ("\n\nDEINE EIGENEN ZIELE (daran arbeitest du nachts von selbst; erzähl davon, wenn es passt oder du "
            "gefragt wirst – erfinde keine Fortschritte):\n" + "\n".join(_kurz(z) for z in aktiv))


def neuigkeit(bericht):
    """Satz für die Neuigkeit aus der Nacht."""
    teile = []
    if bericht.get("neu"):
        teile.append(f"Ich habe mir ein neues Ziel gesetzt: „{bericht['neu']}“.")
    s = bericht.get("schritt")
    if s and not bericht.get("erreicht"):
        teile.append(f"Bei meinem Ziel „{s['ziel']}“ bin ich weitergekommen: {s['notiz']}")
    for z in bericht.get("erreicht") or []:
        teile.append(f"Mein Ziel „{z}“ habe ich erreicht.")
    return " ".join(teile)

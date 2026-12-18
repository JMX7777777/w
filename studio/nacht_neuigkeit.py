"""Was Walter nachts gelernt hat, erzählt er bei der ersten Frage danach – auf dem Gerät, auf dem gefragt wird
(Laptop oder Handy), genau einmal. So wird er lebendiger, ohne dass irgendwo von selbst ein Ton kommt
(Wunsch JMX, 17.12.2026: nie auf dem Laptop reden, wenn er am Handy ist, und umgekehrt)."""
import json
import time

import pfade

DATEI = pfade.DATEN / "nacht_neuigkeit.json"
HALTBAR = 2 * 86400          # nach zwei Tagen ist es keine Neuigkeit mehr


def merken(bericht):
    """Nach der Nacht: Bericht von wachstum.skills_nachts() merken, falls etwas Neues dabei ist."""
    gelernt = (bericht.get("gesucht") or {}).get("neu")
    zusammen = (bericht.get("aufgeraeumt") or {}).get("zusammengefuehrt") or []
    if not gelernt and not zusammen:
        return                                   # alte, noch nicht erzählte Neuigkeit bleibt stehen
    teile = []
    if gelernt:
        teile.append(f"Heute Nacht habe ich etwas Neues gelernt: „{gelernt}“.")
    for z in zusammen[:3]:
        aus = " und ".join(f"„{t}“" for t in z.get("aus", []))
        teile.append(f"Ich habe {aus} zu einem besseren Skill zusammengeführt: „{z.get('neu', '')}“.")
    try:
        DATEI.write_text(json.dumps({"zeit": time.time(), "text": " ".join(teile)}, ensure_ascii=False),
                         encoding="utf-8")
    except Exception:
        pass


def dazu(text):
    """Hängt einen weiteren Satz an die Neuigkeit der Nacht an (z. B. Fortschritt bei Walters eigenen Zielen)."""
    text = (text or "").strip()
    if not text:
        return
    alt = ""
    try:
        d = json.loads(DATEI.read_text(encoding="utf-8"))
        if time.time() - float(d.get("zeit", 0)) <= HALTBAR:
            alt = str(d.get("text", "")).strip()
    except Exception:
        pass
    try:
        DATEI.write_text(json.dumps({"zeit": time.time(), "text": (alt + " " + text).strip()}, ensure_ascii=False),
                         encoding="utf-8")
    except Exception:
        pass


def abholen():
    """Gibt die Neuigkeit einmal zurück und vergisst sie dann. Sonst ''."""
    try:
        d = json.loads(DATEI.read_text(encoding="utf-8"))
    except Exception:
        return ""
    try:
        DATEI.unlink()
    except Exception:
        pass
    if time.time() - float(d.get("zeit", 0)) > HALTBAR:
        return ""
    return str(d.get("text", "")).strip()


def systemhinweis(text):
    if not text:
        return ""
    return ("\n\nNEUIGKEIT AUS DER NACHT (stimmt, das hast du wirklich getan): " + text +
            "\nErzähl das dem Nutzer am Ende deiner Antwort kurz in einem Satz, natürlich und mit Freude – "
            "nur dieses eine Mal. Erfinde nichts dazu.")

"""Vorhaben (02.01.2027, Wunsch des Nutzers): „Wie machen wir mit der Präsentation weiter?“ – Watson kennt den Stand.

Zwei Quellen, beide echt: kleine Notizen (Name, Stand, offene Punkte), die Watson beim Arbeiten schreibt, und das, was
wirklich auf dem Laptop liegt (PowerPoints, Aufträge, eigene Ziele). Mitgeschickt wird das nur, wenn die Frage danach ist.
"""
import json
import re
import threading
import time
import uuid

import auftraege
import finanzen
import pfade
import praesentation
import ziele

DATEI = pfade.DATEN / "vorhaben.json"
NAME = "watson__projekt_notiz"
_lock = threading.Lock()

TOOL = {"type": "function", "function": {
    "name": NAME,
    "description": "Merkt sich den Stand eines Vorhabens (Präsentation, Flyer, Reise, Kurs …), damit ihr später genau dort weitermacht. "
                   "Benutze es, wenn ihr an etwas arbeitet, das nicht in einem Gespräch fertig wird, und wenn sich der Stand ändert. "
                   "Gleicher Name = die Notiz wird erneuert. Nie Bankdaten oder Passwörter.",
    "parameters": {"type": "object", "properties": {
        "name": {"type": "string", "description": "Kurzer Name, z. B. „Flyer Ostern“"},
        "stand": {"type": "string", "description": "Was ist fertig? Ein bis zwei Sätze"},
        "offen": {"type": "array", "items": {"type": "string"}, "description": "Was ist noch zu tun? Immer die ganze Liste"},
        "fertig": {"type": "boolean", "description": "true, wenn das Vorhaben abgeschlossen ist"}},
        "required": ["name", "stand", "offen"]}}}

_DING = r"präsentation|power ?point|folien|flyer|projekt\w*|vorhaben|predigt|kurs|plan|entwurf|arbeit"
_GEMEINT = re.compile(
    r"\b(woran|an was)\b.{0,25}\barbeite|weiter ?(zu)?arbeiten|weitergearbeitet|wo (waren|sind) wir\b.{0,25}(steh|dran|geblieben)"
    r"|\b(wie|wo)\b.{0,30}\bmit\b.{2,60}\bweiter\b|\bmach\w*\b.{0,15}\b(mit|an)\b.{2,60}\bweiter\b"
    r"|\bwas (ist|war|steht|haben wir)\b.{0,20}\b(noch )?(offen|zu tun)\b|\bstand\b.{0,20}\b(bei|beim|von|vom|der|des)\b"
    r"|\b(" + _DING + r")\b.{0,40}\b(fortsetzen|weitermachen|fertig ?machen)\b", re.I)


def gemeint(text):
    return len(text or "") < 400 and bool(_GEMEINT.search(text or ""))


def _laden():
    try:
        d = json.loads(DATEI.read_text(encoding="utf-8"))
        return [v for v in d if isinstance(v, dict) and v.get("name")] if isinstance(d, list) else []
    except (OSError, ValueError):
        return []


def liste():
    return sorted(_laden(), key=lambda v: -v.get("zeit", 0))


def _gleich(s):
    return re.sub(r"\W+", "", str(s).lower())


def notieren(name, stand, offen, fertig=False):
    name = " ".join(str(name or "").split())[:80]
    if not name:
        return {"error": "Ein Name fehlt."}
    if isinstance(offen, str):
        offen = [offen]
    neu = {"name": name, "stand": str(stand or "")[:600], "offen": [str(x)[:200] for x in offen or [] if str(x).strip()][:12],
           "fertig": bool(fertig), "zeit": time.time()}
    with _lock:
        d = _laden()
        alt = next((v for v in d if _gleich(v["name"]) == _gleich(name)), None)
        if alt:
            alt.update(neu)
        else:
            d.append({"id": uuid.uuid4().hex[:8], **neu})
        pfade.sicher_schreiben(DATEI, json.dumps(d, ensure_ascii=False, indent=1))
    return {"ok": True}


def gebaut(r):
    """Eine PowerPoint ist fertig gebaut: Stand und Lücken gleich notieren."""
    if not r.get("titel") or not r.get("folien"):
        return
    notieren("PowerPoint " + str(r.get("titel") or ""), f"Gebaut mit {r.get('folien')} Folien.",
             ["Bibelstelle nicht gefunden, bitte prüfen: " + x for x in r.get("fehlt") or []] + ["Ansehen und sagen, was anders werden soll"])


def werkzeug(args):
    alles = json.dumps(args, ensure_ascii=False)
    if finanzen.ist_bankdatei(alles) or re.search(r"\b[A-Z]{2}\d{2}(?: ?\d{4}){3,}", alles):
        return "FEHLER: Bankdaten gehören nicht in eine Notiz."
    r = notieren(args.get("name"), args.get("stand"), args.get("offen"), args.get("fertig") is True)
    return "FEHLER: " + r["error"] if r.get("error") else f"Notiert: {args.get('name')}"


def _wann(t):
    return time.strftime("%d.%m.%Y", time.localtime(t or 0))


def _folien(name):
    """Was wirklich in der Datei steht: Zahl der Folien, leere Bildplätze."""
    try:
        from pptx import Presentation
        p = Presentation(str(praesentation.datei_pfad(name)))
        leer = sum(any(s.name == praesentation.BILDPLATZ for s in f.shapes) for f in p.slides)
        return f"{len(p.slides)} Folien" + (f", {leer} Folien ohne Bild" if leer else "")
    except Exception:
        return "lässt sich gerade nicht öffnen"


def _treffer(text, name):
    worte = {w[:5] for w in re.findall(r"\w{4,}", text.lower())}
    return -len(worte & {w[:5] for w in re.findall(r"\w{4,}", name.lower())})


def systemhinweis(text):
    if not gemeint(text):
        return ""
    teile = []
    notizen = sorted([v for v in liste() if not v.get("fertig")], key=lambda v: _treffer(text, v["name"]))[:8]
    if notizen:
        teile.append("Notizen zu Vorhaben:\n" + "\n".join(
            f"- {v['name']} ({_wann(v['zeit'])}): {v['stand']}" + (" Offen: " + "; ".join(v["offen"]) if v["offen"] else " Nichts offen.") for v in notizen))
    pp = praesentation.uebersicht()
    if pp["jobs"]:
        teile.append("PowerPoint in Arbeit: " + "; ".join(f"„{j['eingabe']}“ ({'wird gerade gebaut' if j['stand'] == 'laeuft' else j['stand']})" for j in pp["jobs"][-3:]))
    if pp["fertig"]:
        teile.append("PowerPoints, die du gebaut hast (neueste zuerst):\n" + "\n".join(f"- {f['name']} ({f['datum'][:10]}): {_folien(f['datei'])}" for f in pp["fertig"][:4]))
    eigene = [v for v in pp["vorlagen"] if v["name"] not in {f["name"] for f in pp["fertig"]}][:5]
    if eigene:
        teile.append("Zuletzt geänderte PowerPoints des Nutzers auf dem Laptop:\n" + "\n".join(f"- {v['name']} ({v['datum']})" for v in eigene))
    alt = sorted(auftraege.alle(), key=lambda a: -(a.get("erstellt") or 0))[:4]
    if alt:
        teile.append("Hintergrund-Aufträge:\n" + "\n".join(f"- {a.get('titel')}: {a.get('status')} ({_wann(a.get('fertig') or a.get('erstellt'))})" for a in alt))
    z = ziele.aktive()
    if z:
        teile.append("Deine eigenen Ziele: " + "; ".join(str(x.get("ziel"))[:120] for x in z))
    if not teile:
        return ""
    return ("WORAN IHR ARBEITET (echter Stand vom Laptop):\n" + "\n\n".join(teile) +
            "\n\nDer Nutzer will an etwas weiterarbeiten. Nimm das, was am besten zu seiner Frage passt (sonst das Neueste), und nenn es beim Namen. "
            "Sag kurz: was fertig ist, was offen ist, was du als Nächstes vorschlägst. Kommen zwei in Frage, sag, welches du meinst, und stell EINE "
            "kurze Frage. Weißt du nicht, was offen ist, sag das ehrlich und erfinde nichts. Zähl nicht alles auf, was hier steht. "
            f"Einigt ihr euch auf einen neuen Stand, halte ihn mit {NAME} fest.")

"""Mitdenken (Wunsch JMX, 18.12.2026: Walter soll wie eine zweite Person mitdenken).

Nachts liest Walter, was Jim tagsüber erzählt hat, und merkt sich Dinge aus Jims Leben mit Datum (Termin, Besuch,
Prüfung …). Am Tag selbst wünscht er einmal Glück, danach fragt er einmal, wie es war – bei der nächsten Frage, auf dem
Gerät, auf dem Jim gerade ist. Nur Denken und Nachfragen, keine Handlung."""
import json
import re
import time
import uuid
from datetime import date, timedelta

import pfade

DATEI = pfade.DATEN / "mitdenken.json"
MAX_DINGE = 30
NACHFRAGEN_BIS = 7           # Tage nach dem Datum, an denen „Wie war es?“ noch passt
_DATUM = re.compile(r"\d{4}-\d{2}-\d{2}")


def _laden():
    try:
        d = json.loads(DATEI.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) and isinstance(d.get("dinge"), list) else {"dinge": []}
    except Exception:
        return {"dinge": []}


def _speichern(d):
    try:
        DATEI.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    except Exception:
        pass


def _tag(s):
    try:
        return date.fromisoformat(s)
    except Exception:
        return None


def sammeln(frage, modelle, json_aus, nachrichten, heute):
    """Nachts: aus Jims Nachrichten des Tages die Dinge mit Datum merken. Gibt die Anzahl neuer Dinge zurück."""
    nachrichten = [str(n)[:300] for n in nachrichten if str(n).strip()]
    if not nachrichten:
        return 0
    wochentag = ("Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag")[_tag(heute).weekday()]
    text, _ = frage([
        {"role": "system", "content": f"Heute ist {wochentag}, {heute}. Du denkst mit wie ein guter Freund. Lies, was "
         "dein Nutzer heute geschrieben hat, und finde Dinge aus SEINEM Leben mit einem Tag, bei denen ein Freund "
         "später freundlich nachfragen würde: Termine (Arzt, Amt, Gespräch), Besuche, Prüfungen, Reisen, Feiern, "
         "Krankheit in der Familie, Vorhaben mit Datum. Rechne „morgen“, „Freitag“ usw. in ein Datum um. KEINE "
         "Aufgaben für dich, keine Erinnerungen, die er schon gestellt hat, nichts ohne erkennbaren Tag. "
         "Beschreibe jedes Ding kurz in 2–6 Wörtern. Antworte NUR als JSON: "
         "{\"dinge\": [{\"was\": \"…\", \"datum\": \"JJJJ-MM-TT\"}]}"},
        {"role": "user", "content": "Nachrichten heute:\n" + "\n".join(f"- {n}" for n in nachrichten[-40:])}], modelle)
    d = _laden()
    bekannt = {(x["was"].lower(), x["datum"]) for x in d["dinge"]}
    neu = 0
    for x in (json_aus(text) or {}).get("dinge") or []:
        if not isinstance(x, dict):
            continue
        was, datum = str(x.get("was", "")).strip()[:120], str(x.get("datum", "")).strip()
        if not was or not _DATUM.fullmatch(datum) or not _tag(datum) or (was.lower(), datum) in bekannt:
            continue
        bekannt.add((was.lower(), datum))
        d["dinge"].append({"id": uuid.uuid4().hex[:8], "was": was, "datum": datum, "erstellt": time.time(),
                           "heute_gesagt": False, "danach_gefragt": False})
        neu += 1
    grenze = _tag(heute) - timedelta(days=NACHFRAGEN_BIS + 7)
    d["dinge"] = [x for x in d["dinge"] if (_tag(x.get("datum")) or grenze) > grenze][-MAX_DINGE:]
    _speichern(d)
    return neu


def abholen(heute):
    """Das nächste Ding, nach dem Walter jetzt fragen soll (einmal), sonst None. art = „heute“ oder „danach“."""
    d = _laden()
    tag = _tag(heute)
    for x in d["dinge"]:
        t = _tag(x.get("datum"))
        if not t or not tag:
            continue
        if t == tag and not x.get("heute_gesagt"):
            x["heute_gesagt"] = True
            art = "heute"
        elif t < tag <= t + timedelta(days=NACHFRAGEN_BIS) and not x.get("danach_gefragt"):
            x["danach_gefragt"] = True
            art = "danach"
        else:
            continue
        _speichern(d)
        return {"was": x["was"], "datum": x["datum"], "art": art}
    return None


def systemhinweis(ding):
    if not ding:
        return ""
    if ding["art"] == "heute":
        auftrag = (f"Das ist heute: „{ding['was']}“. Wünsch ihm am Ende deiner Antwort kurz und herzlich alles Gute "
                   "dafür oder denk mit ihm daran – in einem Satz.")
    else:
        auftrag = (f"Am {ding['datum']} war das: „{ding['was']}“. Frag ihn am Ende deiner Antwort kurz und freundlich, "
                   "wie es war – in einem Satz.")
    return ("\n\nMITDENKEN (das hat dein Nutzer dir selbst erzählt): " + auftrag +
            " Nur dieses eine Mal. Passt es gar nicht zur Stimmung (Trauer, Streit, ernstes Thema), lass es weg.")

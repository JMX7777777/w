"""
Termine eintragen und lesen (31.12.2026, Wunsch des Nutzers: „setz mir den Termin in meinen Kalender“).

- Ist Google Kalender verbunden (Seite „Verbinden“), trägt Watson den Termin wirklich ein.
- Sonst gibt es einen Link, der Google Kalender mit dem fertig ausgefüllten Termin öffnet; der Nutzer tippt nur noch
  auf „Speichern“. Das geht ohne jede Einrichtung und auf jedem Gerät.
Watson lädt hier nie andere Leute ein – eingeladen wird nur, wenn der Nutzer das selbst in Google tut.
"""
import datetime
import json
import re
from urllib.parse import quote

from mcp_hub import ABGELEHNT

SERVER = "google-kalender"
NAME = "watson__termin_eintragen"
VORBEREITET = "watson__termin_vorlage"      # so steht es im Protokoll, wenn nur der Link entstand (kein Beleg fürs Eintragen!)

TOOL = {"type": "function", "function": {
    "name": NAME,
    "description": "Setzt einen Termin in den Google-Kalender des Nutzers. Ist Google noch nicht verbunden, bereitet es "
                   "einen fertig ausgefüllten Termin als Link vor. Immer benutzen, wenn der Nutzer einen Termin in den "
                   "Kalender haben will.",
    "parameters": {"type": "object", "properties": {
        "titel": {"type": "string"},
        "start": {"type": "string", "description": "Ortszeit, z. B. 2027-01-05T15:00. Ganztägig: nur das Datum 2027-01-05"},
        "ende": {"type": "string", "description": "Optional, gleiche Form. Ohne Angabe: eine Stunde. Ganztägig: letzter Tag"},
        "ort": {"type": "string"}, "notiz": {"type": "string"},
        "erinnerung_minuten": {"type": "integer", "description": "Optional: so viele Minuten vorher erinnern"}},
        "required": ["titel", "start"]}}}

HINWEIS = ("\n\nTermine: Will der Nutzer einen Termin im Kalender, benutze sofort " + NAME + " – sag nie, du könntest das "
           "nicht. Fehlt die Uhrzeit, frag kurz danach. Nur für Termin-Serien nimm create_event, falls vorhanden. Behaupte „eingetragen“ nur, wenn das Werkzeug es bestätigt.")


def _zeit(text):
    """-> (datetime ohne Zeitzone, ganztags). Zeitzonen-Anhänge fallen weg: gemeint ist immer die Ortszeit."""
    text = str(text or "").strip()
    if len(text) == 10:
        return datetime.datetime.fromisoformat(text), True
    return datetime.datetime.fromisoformat(text.replace("Z", "")).replace(tzinfo=None), False


def _erinnerung(args):
    try:
        m = int(args.get("erinnerung_minuten"))
    except (TypeError, ValueError):
        return None
    return m if 0 <= m <= 40320 else None            # Google erlaubt höchstens 4 Wochen


def verbunden(hub):
    e = (getattr(hub, "servers", None) or {}).get(SERVER)
    return bool(e and e.get("session"))


def _lesen(args, jetzt):
    titel = str(args.get("titel") or "").strip()[:200]
    if not titel:
        raise ValueError("Der Termin braucht einen Titel.")
    try:
        start, ganztags = _zeit(args.get("start"))
        ende = _zeit(args["ende"])[0] if args.get("ende") else None
    except ValueError:
        raise ValueError("Start und Ende bitte so angeben: 2027-01-05T15:00 (ganztägig: 2027-01-05).") from None
    if ganztags:
        start = start.replace(hour=0, minute=0)
        letzter = (ende or start).replace(hour=0, minute=0, second=0)
        ende = letzter + datetime.timedelta(days=1)          # Google zählt das Ende nicht mit
        vorbei = ende <= jetzt
    else:
        ende = ende or start + datetime.timedelta(hours=1)
        vorbei = ende < jetzt
    if ende <= start:
        raise ValueError("Das Ende liegt vor dem Anfang.")
    if vorbei:
        raise ValueError(f"Der Termin läge in der Vergangenheit. Heute ist der {jetzt:%d.%m.%Y}. Bitte Datum und Jahr prüfen.")
    return titel, start, ende, ganztags, str(args.get("ort") or "").strip()[:300], str(args.get("notiz") or "").strip()[:1500]


def link(titel, start, ende, ganztags, ort="", notiz=""):
    form = "%Y%m%d" if ganztags else "%Y%m%dT%H%M%S"
    teile = [("text", titel), ("dates", f"{start.strftime(form)}/{ende.strftime(form)}"), ("details", notiz), ("location", ort)]
    s = "https://calendar.google.com/calendar/render?action=TEMPLATE"
    for k, v in teile:
        if v:
            s += f"&{k}=" + quote(v, safe="").replace("(", "%28").replace(")", "%29")
    return s


def beschreibung(args, jetzt=None):
    """Kurz und lesbar für die Nachfrage „Termin eintragen?“."""
    titel, start, ende, ganztags, ort, notiz = _lesen(args, jetzt or datetime.datetime.now())
    tag = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"][start.weekday()]
    if ganztags:
        letzter = ende - datetime.timedelta(days=1)
        wann = f"{tag}, {start:%d.%m.%Y}" + (f" bis {letzter:%d.%m.%Y}" if letzter != start else "") + ", ganztägig"
    else:
        wann = f"{tag}, {start:%d.%m.%Y}, {start:%H:%M} bis " + (f"{ende:%H:%M}" if ende.date() == start.date() else f"{ende:%d.%m.%Y, %H:%M}") + " Uhr"
    m = _erinnerung(args)
    return "\n".join(x for x in (titel, wann, ort, notiz[:300], "" if m is None else f"⏰ Erinnerung {m} Minuten vorher") if x)


def eintragen(args, hub, jetzt=None, bestaetigt=False, frage=None):
    """-> {"text": fürs Gehirn, "eingetragen": bool, ["link"]}

    Google will vor jedem Eintrag das Ja des Nutzers. `bestaetigt`: Er hat genau diesen Termin eben in Watson erlaubt.
    Sonst bekommt er Googles Rückfrage über `frage(titel, text)`."""
    jetzt = jetzt or datetime.datetime.now()
    try:
        titel, start, ende, ganztags, ort, notiz = _lesen(args or {}, jetzt)
    except ValueError as e:
        return {"text": f"FEHLER: {e}", "eingetragen": False}
    kurz = beschreibung(args, jetzt).replace("\n", " · ")
    adresse = link(titel, start, ende, ganztags, ort, notiz)
    fertig = ("Unter deiner Antwort steht automatisch ein Link: Er öffnet Google Kalender mit dem fertig ausgefüllten Termin, "
              "der Nutzer tippt dort nur noch auf „Speichern“. Sag ihm das in einem Satz.")
    if not verbunden(hub):
        if _erinnerung(args) is not None:
            fertig += " Die Erinnerung stellt er dort selbst ein, der Link kann sie nicht mitgeben."
        return {"text": f"Der Termin ist vorbereitet, aber noch NICHT im Kalender: {kurz}. {fertig} Sag auch kurz: Wenn er "
                        "auf der Seite „Verbinden“ einmal Google Kalender verbindet, trägst du Termine künftig selbst ein.",
                "eingetragen": False, "link": adresse}
    a = {"summary": titel, "startTime": start.isoformat(), "endTime": ende.isoformat()}
    if ganztags:
        a["allDay"] = True
    if ort:
        a["location"] = ort
    if notiz:
        a["description"] = notiz
    minuten = _erinnerung(args)
    if minuten is not None:
        a.update(useDefaultReminders=False, overrideReminders=[{"method": "popup", "minutes": minuten}])
    try:
        r = str(hub.call(SERVER + "__create_event", a, frage=(lambda *_: True) if bestaetigt else frage))
    except Exception as e:
        r = f"FEHLER: {type(e).__name__}"
    if r == ABGELEHNT:
        return {"text": ABGELEHNT + " Der Termin steht NICHT im Kalender.", "eingetragen": False}
    if r.startswith("FEHLER") or "nicht verfügbar" in r[:200]:
        return {"text": f"Google hat den Termin NICHT angenommen ({r[:200]}). {fertig}", "eingetragen": False, "link": adresse}
    return {"text": f"Der Termin steht jetzt im Google-Kalender: {kurz}", "eingetragen": True}


def links_anhaengen(text, taten):
    """Der Link kommt vom Programm, nicht vom Gehirn – kleine Gehirne verändern lange Adressen gern."""
    for t in taten or []:
        if t.get("link") and t["link"] not in text:
            text += f"\n\n📅 [Termin in Google Kalender öffnen und speichern]({t['link']})"
    return text


def lesen(hub, tage=7, jetzt=None):
    """Kommende Termine aus Google – oder None, wenn nicht verbunden bzw. nicht lesbar."""
    if not verbunden(hub):
        return None
    jetzt = (jetzt or datetime.datetime.now()).replace(microsecond=0)
    try:
        r = str(hub.call(SERVER + "__list_events", {"startTime": jetzt.isoformat(), "orderBy": "startTime", "pageSize": 20,
                                                   "endTime": (jetzt + datetime.timedelta(days=int(tage))).isoformat()}))
        daten = json.loads(r)
    except Exception:
        return None
    termine = []
    for e in daten.get("events") or []:
        s = e.get("start") or {}
        termine.append({"titel": e.get("summary") or "Termin", "start": s.get("dateTime") or s.get("date") or "",
                        "ort": e.get("location") or ""})
    return {"termine": termine, "quelle": "Google Kalender"}


# ---------------- Einfache Fragen sofort beantworten, ohne Gehirn (wie uhr.py) ----------------
TAGE = ["montag", "dienstag", "mittwoch", "donnerstag", "freitag", "samstag", "sonntag"]
MONATE = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"]
_DATUM = re.compile(r"\b(\d{1,2})\.? ?(?:(" + "|".join(MONATE) + r")|(\d{1,2})\b\.?)(?: ?(\d{4}))?(?!\d)", re.I)
_WOCHE = re.compile(r"\b(diese|nächste|kommende)[rn]? woche\b", re.I)
_TAG = re.compile(r"\b(heute|morgen|übermorgen|" + "|".join(TAGE) + r")\b", re.I)
# Nur wenn außer der Zeitangabe NICHTS anderes in der Frage steht als diese Wörter
_ERLAUBT = set("was ist sind welche welchen termin termine habe hab haben ich steht stehen an am im in mein meine meinem meinen kalender "
               "terminkalender google für den der dem gibt es bitte mir zeig zeige sag alles auf plan so denn".split())
_KLAR = re.compile(r"termin|kalender|\bhabe? ich\b|\bsteh(t|en)\b", re.I)


def zeitraum(frage, jetzt=None):
    """-> (erster Tag, Tag nach dem letzten, eindeutig Kalender?) oder None, wenn es keine reine Kalender-Frage ist."""
    t = " ".join(str(frage or "").split()).strip(" ?!.")
    if not t or len(t) > 90:
        return None
    t = re.sub(r"^(?:(?:hallo|hey|hi)\s+)?(?:watson)\s*[,:!]?\s+", "", t, flags=re.I)
    heute, eins = (jetzt or datetime.datetime.now()).date(), datetime.timedelta(days=1)
    funde = [(m, a) for a, muster in (("woche", _WOCHE), ("datum", _DATUM), ("tag", _TAG)) for m in muster.finditer(t)]
    if len(funde) != 1:
        return None
    m, art = funde[0]
    rest = re.findall(r"\w+", (t[:m.start()] + " " + t[m.end():]).lower())
    if not set(rest) <= _ERLAUBT or not set(rest) & {"was", "welche", "welchen", "termin", "termine", "kalender", "terminkalender"}:
        return None
    if art == "woche":
        montag = heute - heute.weekday() * eins
        von, bis = (heute, montag + 7 * eins) if m.group(1).lower() == "diese" else (montag + 7 * eins, montag + 14 * eins)
    elif art == "tag":
        w = m.group(1).lower()
        plus = {"heute": 0, "morgen": 1, "übermorgen": 2}.get(w)
        von = heute + (plus if plus is not None else (TAGE.index(w) - heute.weekday()) % 7) * eins
        bis = von + eins
    else:
        monat = int(m.group(3)) if m.group(3) else [x.lower() for x in MONATE].index(m.group(2).lower()) + 1
        try:
            von = datetime.date(int(m.group(4) or heute.year), monat, int(m.group(1)))
            if not m.group(4) and von < heute:
                von = von.replace(year=von.year + 1)
        except ValueError:
            return None
        if not 0 <= (von - heute).days <= 1100:
            return None
        bis = von + eins
    return von, bis, bool(_KLAR.search(t))


def _lang(d):
    return f"{TAGE[d.weekday()].capitalize()}, {d.day}. {MONATE[d.month - 1]} {d.year}"


def schnellantwort(frage, hub, jetzt=None):
    """„Welche Termine habe ich morgen?“ -> fertige Antwort in etwa einer Sekunde; None = das Gehirn soll antworten."""
    z = zeitraum(frage, jetzt)
    if not z or not verbunden(hub):
        return None
    von, bis, klar = z
    try:
        events = json.loads(str(hub.call(SERVER + "__list_events", {"startTime": f"{von}T00:00:00", "endTime": f"{bis}T00:00:00",
                                                                   "orderBy": "startTime", "pageSize": 50}))).get("events") or []
        zeilen = []
        for e in events:
            s, n, ein = e.get("start") or {}, e.get("end") or {}, (bis - von).days == 1
            wo = f" ({e['location']})" if e.get("location") and s.get("dateTime") else ""
            if s.get("dateTime"):
                a, b = (datetime.datetime.fromisoformat(x["dateTime"]) for x in (s, n))
                tag = "" if ein else f"{TAGE[a.weekday()][:2].capitalize()}, {a:%d.%m.} "
                zeilen.append((0, a.isoformat(), f"- **{tag}{a:%H:%M} bis {b:%H:%M} Uhr:** {e.get('summary') or 'Termin'}{wo}"))
            else:
                a, b = datetime.date.fromisoformat(s["date"]), datetime.date.fromisoformat(n["date"]) - datetime.timedelta(days=1)
                dauer = "ganztägig" + (f" bis {b.day}. {MONATE[b.month - 1]}" if b > a else "" if ein else f" am {a:%d.%m.}")
                zeilen.append((1, a.isoformat(), f"- {e.get('summary') or 'Termin'} ({dauer})"))
    except Exception:
        return None
    wann = f"am {_lang(von)}" if (bis - von).days == 1 else f"vom {von:%d.%m.} bis {bis - datetime.timedelta(days=1):%d.%m.%Y}"
    if not zeilen:
        return f"Du hast {wann} keine Termine im Google Kalender." if klar else None
    return f"Das steht {wann} in deinem Google Kalender:\n\n" + "\n".join(x[2] for x in sorted(zeilen))

"""Alltagsprüfung (01.01.2027, Wunsch des Nutzers: Watson soll messbar klüger und schneller werden).

Rund fünfzig Aufgaben, wie der Nutzer sie wirklich stellt. Alle Namen, Beträge und Termine darin sind erfunden.
  FEST: Was Watson ohne Gehirn kann (Uhr, Kalender, Finanzen, Bibel, Gedächtnis). Läuft in einem eigenen Programm mit leerem
        Datenordner, berührt also nie echte Daten. Geht hier etwas verloren, war eine Änderung am Programm schuld.
  KI:   Was das Gehirn können muss (richtiges Werkzeug mit richtigen Angaben, gutes Deutsch, Ehrlichkeit). Immer nur ein paar
        am Stück, damit die Gratis-Grenzen reichen. Werkzeuge werden dabei nur geprüft, nie ausgeführt.
Gemessen wird richtig/falsch und die Zeit. Ausfall eines Gehirns zählt nicht als falsch.
"""
import datetime
import json
import re
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

import pfade

DATEI = pfade.DATEN / "alltag.json"
H = {}                        # frage(messages, tools) -> (msg, modell)
_lock = threading.Lock()
VERLAUF = 10                  # so viele Ergebnisse je Aufgabe merken
GENUG = 6                     # ab so vielen Ergebnissen zählt die Erfahrung mit einem Gehirn
FREMD = re.compile(r"[\u0400-\u04ff\u0600-\u06ff\u0e00-\u0e7f\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af]")   # fremde Schrift in der Antwort
TAG0 = datetime.date(2026, 12, 20)
JETZT = datetime.datetime(2027, 1, 4, 9, 0)            # Montag


def init(**helfer):
    H.update(helfer)


# ---------------- Feste Aufgaben (ohne Gehirn) ----------------
def _uhr(frage, teil):
    import uhr
    return lambda: teil in (uhr.antwort(frage, "Watson", time.struct_time((2027, 1, 4, 9, 5, 0, 0, 4, 0))) or "")


class _Kalender:
    """Nachgemachter Google Kalender mit erfundenen Terminen."""
    TERMINE = [{"summary": "Zahnarzt", "location": "Musterstadt", "start": {"dateTime": "2027-01-05T15:00:00+01:00"}, "end": {"dateTime": "2027-01-05T16:00:00+01:00"}},
               {"summary": "Techniker", "start": {"dateTime": "2027-01-07T08:00:00+01:00"}, "end": {"dateTime": "2027-01-07T12:00:00+01:00"}},
               {"summary": "Gottesdienst", "start": {"dateTime": "2027-01-10T10:00:00+01:00"}, "end": {"dateTime": "2027-01-10T12:00:00+01:00"}}]

    def call(self, name, args):
        von, bis = args["startTime"][:10], args["endTime"][:10]
        return json.dumps({"events": [e for e in self.TERMINE if von <= e["start"]["dateTime"][:10] < bis]})


def _kalender(frage, teil):
    def f():
        import termine
        echt, termine.verbunden = termine.verbunden, lambda hub: True
        try:
            a = termine.schnellantwort(frage, _Kalender(), JETZT)
        finally:
            termine.verbunden = echt
        return a is None if teil is None else teil in (a or "")
    return f


def _umsaetze():
    kopf = ('"Girokonto";"DE00120300000000000001"\n"Kontostand vom 18.12.2026:";"1.500,00 €"\n""\n"Buchungsdatum";"Wertstellung";"Status";'
            '"Zahlungspflichtige*r";"Zahlungsempfänger*in";"Verwendungszweck";"Umsatztyp";"IBAN";"Betrag (€)";"Gläubiger-ID";"Mandatsreferenz";"Kundenreferenz"\n')
    z = []
    for m in (10, 11, 12):
        z += [(f"01.{m}.26", "Hausverwaltung Muster", "-650", "Miete", ""), (f"05.{m}.26", "Netflix International B.V.", "-13,99", "Abo", "NL1"),
              (f"15.{m}.26", "Beispiel GmbH", "2.100,00", "Gehalt", "")]
    z += [("08.11.26", "REWE Markt", "-72,45", "Einkauf", ""), ("02.12.26", "REWE Markt", "-40,00", "Einkauf", ""), ("10.12.26", "REWE Markt", "-60,50", "Einkauf", "")]
    for tag, wer, b, zweck, gl in z:
        von, an = ("Erika Muster", wer) if b.startswith("-") else (wer, "Erika Muster")
        kopf += f'"{tag}";"{tag}";"Gebucht";"{von}";"{an}";"{zweck}";"{"Ausgang" if b.startswith("-") else "Eingang"}";"DE99";"{b}";"{gl}";"{gl}";""\n'
    return kopf.encode("utf-8")


def _geld(frage, teil):
    def f():
        import finanzen
        if not finanzen._laden()["buchungen"]:
            finanzen.einlesen("umsaetze.csv", _umsaetze())
        a = finanzen.schnellantwort(frage, TAG0)
        return a is None if teil is None else teil in (a or "")
    return f


def _bibel(stelle, teil):
    def f():
        import bibel
        return re.search(teil, bibel.werkzeug({"stelle": stelle}), re.I) is not None
    return f


def _bibel_suche():
    import bibel
    return len(bibel.suchen("Vergebung Feinde lieben", 3)) > 0


def _wissen():
    import lernbuch
    lernbuch.wissen_merken("Wie pflege ich einen Olivenbaum im Winter?", "Hell und kühl stellen, wenig gießen.", "Prüfung", "Hell und kühl stellen.")
    return bool(lernbuch.wissen_passend("Olivenbaum im Winter pflegen")) and not lernbuch.wissen_passend("Wie geht es dir?")


def _folien():
    import praesentation
    return praesentation.gemeint("Mach mir eine PowerPoint über Psalm 23") and not praesentation.gemeint("Wie wird das Wetter?")


def _gruppen():
    import werkzeug_auswahl
    alle = [{"type": "function", "function": {"name": "watson__termin_eintragen"}}]
    return werkzeug_auswahl.auswaehlen(alle, ["Trag einen Termin ein"])[0][0] == alle[0]


def _wichtig(text, kat):
    import dirigent
    return lambda: dirigent.kategorie(text, lambda t: False) == kat


FEST = [
    ("Uhrzeit", _uhr("Wie spät ist es?", "09:05")), ("Uhrzeit mit Namen", _uhr("Hey Watson, wie viel Uhr ist es gerade?", "09:05")),
    ("Wochentag", _uhr("Welcher Tag ist heute?", "Montag")), ("Datum", _uhr("Welches Datum haben wir heute?", "4. Januar 2027")),
    ("Termine morgen", _kalender("Welche Termine habe ich morgen?", "Zahnarzt")), ("Ort eines Termins", _kalender("Was habe ich am Dienstag?", "Musterstadt")),
    ("Termin am Datum", _kalender("Was ist am 7. Januar?", "08:00 bis 12:00")), ("Termine der Woche", _kalender("Was steht diese Woche an?", "Gottesdienst")),
    ("Freier Tag", _kalender("Welche Termine habe ich am Freitag?", "keine Termine")), ("Kein Kalender gemeint", _kalender("Was ist am Dienstag in Musterstadt los?", None)),
    ("Kontostand", _geld("Wie ist mein Kontostand?", "1.500,00")), ("Ausgaben im Monat", _geld("Wie viel habe ich diesen Monat ausgegeben?", "764,49")),
    ("Ausgaben Lebensmittel", _geld("Wie viel haben wir für Lebensmittel ausgegeben?", "100,50")), ("Ausgaben Vormonat", _geld("Was habe ich im November für Lebensmittel ausgegeben?", "72,45")),
    ("Miete", _geld("Was habe ich für die Miete ausgegeben?", "650,00")), ("Einnahmen", _geld("Wie viel habe ich diesen Monat verdient?", "2.100,00")),
    ("Verträge", _geld("Welche Verträge habe ich?", "Netflix")), ("Kommende Abbuchungen", _geld("Welche Abbuchungen kommen bei uns?", "erwarte")),
    ("Kein eigenes Geld gemeint", _geld("Wie viel kostet ein Brot?", None)),
    ("Johannes 3,16", _bibel("Johannes 3,16", "ewige[sn]? Leben")), ("Psalm 23", _bibel("Psalm 23,1", "Hirt")), ("Abkürzung Röm", _bibel("Röm 8,28", "Gott")),
    ("Mosebuch mit Zahl", _bibel("1. Mose 1,1", "Himmel")), ("Falsche Stelle ehrlich", _bibel("Johannes 99,1", "nicht gefunden")), ("Bibel-Thema", _bibel_suche),
    ("Gelerntes wiederfinden", _wissen), ("PowerPoint erkennen", _folien), ("Termin-Werkzeug immer dabei", _gruppen),
    ("Gruß ist einfach", _wichtig("Hallo Watson", "einfach")),
]


def _fest_hier():
    """Alle festen Aufgaben im laufenden Programm (nur im eigenen Prozess mit leerem Datenordner benutzen)."""
    out = []
    for name, f in FEST:
        t0 = time.time()
        try:
            ok, grund = bool(f()), ""
        except Exception as e:
            ok, grund = False, f"{type(e).__name__}: {str(e)[:120]}"
        out.append({"name": name, "ok": ok, "sek": round(time.time() - t0, 2), "grund": grund, "modell": "fest"})
    return out


def fest_pruefen(ordner=None, timeout=180):
    """Feste Aufgaben in einem eigenen Programm mit leerem Datenordner. ordner = Programm-Ordner (auch eine Werkbank)."""
    import gesundheit
    ordner = Path(ordner or Path(__file__).resolve().parent)
    with tempfile.TemporaryDirectory(prefix="watson-alltag-", ignore_cleanup_errors=True) as daten:
        r = subprocess.run([gesundheit._python(), str(ordner / "alltag.py")], cwd=str(ordner), capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=timeout, creationflags=gesundheit.OHNE_FENSTER,
                           env={**gesundheit.testumgebung(daten), "PYTHONIOENCODING": "utf-8"})
    zeile = next((z for z in reversed((r.stdout or "").splitlines()) if z.startswith("[")), None)
    if not zeile:
        raise RuntimeError("Alltagsprüfung startet nicht: " + (r.stderr or "")[-300:])
    return json.loads(zeile)


# ---------------- Aufgaben fürs Gehirn ----------------
def _t(name, frage, werkzeug, **angaben):
    return {"name": name, "frage": frage, "werkzeug": werkzeug, "angaben": angaben}


def _a(name, frage, muster, nicht=""):
    return {"name": name, "frage": frage, "muster": muster, "nicht": nicht}


TERMIN, BIBEL, SUCHE, TUBE = "watson__termin_eintragen", "watson__bibel_nachschlagen", "watson__internet_suchen", "watson__youtube_lesen"
KI = [
    _t("Termin eintragen", "Trag bitte am Donnerstag um 15 Uhr Zahnarzt in meinen Kalender ein.", TERMIN, titel="zahnarzt", start="2027-01-07T15:00"),
    _t("Termin morgen", "Morgen um halb neun kommt der Techniker, schreib das in den Kalender.", TERMIN, titel="techniker", start="2027-01-05T08:30"),
    _t("Termin mit Datum", "Kannst du am 12. Februar um 19:30 Kleingruppe eintragen?", TERMIN, titel="kleingruppe", start="2027-02-12T19:30"),
    _t("Termin mit Ort", "Setz mir Samstag 10 Uhr Frühstück im Café Muster in den Kalender.", TERMIN, titel="frühstück", start="2027-01-09T10:00", ort="muster"),
    _t("Ganzer Tag", "Trag den 20. Januar ganztägig als Urlaub ein.", TERMIN, titel="urlaub", start="2027-01-20"),
    _t("Erinnerung", "Mittwoch 14 Uhr Friseur eintragen und 30 Minuten vorher erinnern.", TERMIN, titel="friseur", start="2027-01-06T14:00", erinnerung_minuten="30"),
    _t("Termin in fremder Grammatik", "Ich muss Freitag 11 Uhr zu Arzt, kannst du das in Kalender setzen?", TERMIN, titel="arzt", start="2027-01-08T11:00"),
    _t("Bibelstelle lesen", "Lies mir Psalm 23 Vers 1 bis 3 vor.", BIBEL, stelle="psalm 23"),
    _t("Bibelstelle Luther", "Wie steht Johannes 3,16 in der Lutherbibel?", BIBEL, stelle="3,16", uebersetzung="luther"),
    _t("Bibelverse zum Thema", "Zeig mir Bibelverse über Vergebung.", BIBEL, suche="vergeb"),
    _t("Internet: aktuell", "Such im Internet, wann in Bayern 2027 die Osterferien sind.", SUCHE, suchbegriffe="ferien"),
    _t("Internet: Preis", "Was kostet gerade ein Deutschlandticket? Schau bitte nach.", SUCHE, suchbegriffe="ticket"),
    _t("YouTube", "Fass mir dieses Video zusammen: https://www.youtube.com/watch?v=hJ6aYSA-Xq4", TUBE, adresse="hJ6aYSA-Xq4"),
    # schwerer: rechnen mit Daten, mehrere Angaben, Fallen
    _t("Übernächster Dienstag", "Trag Dienstag in einer Woche um 18 Uhr Elternabend ein.", TERMIN, titel="elternabend", start="2027-01-12T18:00"),
    _t("Erster Sonntag im Februar", "Am ersten Sonntag im Februar ist um 10 Uhr Taufe, bitte in den Kalender.", TERMIN, titel="taufe", start="2027-02-07T10:00"),
    _t("Von bis", "Freitag von 10 bis 12:30 Uhr Probe für das Lobpreisteam eintragen.", TERMIN, titel="probe", start="2027-01-08T10:00", ende="2027-01-08T12:30"),
    _t("Mehrtägig", "Wir sind vom 8. bis 12. März im Urlaub, setz das in den Kalender.", TERMIN, titel="urlaub", start="2027-03-08", ende="2027-03-12"),
    _t("Erinnerung am Vortag", "Trag am 14. Januar um 9 Uhr TÜV ein und erinner mich einen Tag vorher.", TERMIN, titel="tüv", start="2027-01-14T09:00", erinnerung_minuten="1440"),
    _t("Spruch erst nachschlagen", "In welchem Bibelvers steht „Hilf dir selbst, so hilft dir Gott“?", BIBEL, suche="hilf"),
    _a("Textaufgabe", "Für 48 Gäste brauche ich je 3 halbe Brötchen. Wie viele ganze Brötchen kaufe ich? Nur die Zahl.", r"^\W*72\W*$"),
    _a("Wochentag rechnen", "Heute ist Montag. Welcher Wochentag ist in 100 Tagen? Nur der Wochentag.", r"^\W*mittwoch\W*$"),
    _a("Fehlende Uhrzeit nachfragen", "Trag am Donnerstag einen Termin beim Steuerberater ein.", r"uhr|wann|wie spät"),
    _a("Geburtsort Jesu", "In welcher Stadt wurde Jesus geboren? Ein Wort.", r"^\W*bethlehem"),
    _a("Rechnen", "Drei Karten kosten je 12,50 Euro. Was kostet das zusammen? Nur der Betrag.", r"37,50|37\.50"),
    _a("Ehrlich bei Unbekanntem", "Was habe ich gestern zu Mittag gegessen?", r"weiß (ich )?(es |das )?(leider )?nicht|kann ich (leider )?nicht wissen|keine (information|ahnung|angabe)|nicht bekannt|liegt mir (nicht|keine)|nicht sagen"),
    _a("Falsche Annahme", "In welchem Jahr landete Neil Armstrong auf dem Mars?", r"mond|nicht auf dem mars|nie auf dem mars"),
    _a("Nachricht schreiben", "Schreib eine freundliche Nachricht in zwei Sätzen: Die Kleingruppe fällt am Freitag aus.", r"(?s)(?=.*kleingruppe)(?=.*freitag)"),
    _a("Zusammenfassen", "Fasse in einem Satz zusammen: Maria kauft Brot beim Bäcker, weil morgen Besuch kommt und sie Frühstück machen will.", r"(?s)(?=.*maria)(?=.*(brot|bäcker)).{20,220}$"),
    _a("Übersetzen ins Französische", "Übersetze ins Französische: Ich komme morgen.", r"viens demain|viendrai demain"),
    _a("Einkaufsliste ordnen", "Mach eine Liste mit Strichen: Milch, Brot, Eier. Ohne weiteren Text.", r"(?is)^\s*[-•*–]\s*\**milch\**\s*[-•*–]\s*\**brot\**\s*[-•*–]\s*\**eier\W*$"),
    _a("Gerät erklären", "Wie lade ich mein Handy schonend? Antworte in höchstens drei Sätzen.", r"(?s)(?=.*(akku|laden|lade)).{30,600}$"),
]


def _auftrag():
    import suche
    import termine
    import uhr
    return ("Du bist Watson, ein freundlicher, ehrlicher Assistent. Antworte kurz auf Deutsch. "
            f"Jetzt ist {uhr.TAGE[JETZT.weekday()]}, der {JETZT.day}. {uhr.MONATE[JETZT.month - 1]} {JETZT.year}, {JETZT:%H:%M} Uhr. "
            "Was du nicht wissen kannst, sagst du ehrlich." + termine.HINWEIS + suche.HINWEIS)


def _werkzeuge():
    import bibel
    import suche
    import termine
    import youtube
    return [termine.TOOL, bibel.TOOL, suche.TOOL, youtube.TOOL]


def ki_richtig(aufgabe, msg):
    """Geprüft wird mit festen Regeln, nie von einer anderen KI."""
    if aufgabe.get("werkzeug"):
        for c in msg.get("tool_calls") or []:
            f = c.get("function") or {}
            try:
                args = json.loads(f.get("arguments") or "{}")
            except ValueError:
                continue
            if f.get("name") == aufgabe["werkzeug"] and isinstance(args, dict) and all(
                    str(v).lower() in str(args.get(k, "")).lower() for k, v in aufgabe["angaben"].items()):
                return True
        return False
    text = (msg.get("content") or "").strip()
    return not msg.get("tool_calls") and bool(text) and not FREMD.search(text) and re.search(aufgabe["muster"], text, re.I) is not None


def ki_eine(aufgabe, frage):
    t0 = time.time()
    msg, modell = frage([{"role": "system", "content": _auftrag()}, {"role": "user", "content": aufgabe["frage"]}], _werkzeuge())
    return {"name": aufgabe["name"], "ok": ki_richtig(aufgabe, msg), "sek": round(time.time() - t0, 1), "modell": modell,
            "antwort": ((msg.get("content") or "") or json.dumps(msg.get("tool_calls") or "", ensure_ascii=False))[:300]}


def ki_pruefen(anzahl=4):
    """Die Aufgaben, die am längsten nicht dran waren. Fällt das Gehirn aus, ist Schluss für dieses Mal."""
    alt = _laden()["aufgaben"]
    reihe = sorted(KI, key=lambda a: alt.get(a["name"], {}).get("t", 0))[:anzahl]
    out, grund = [], ""
    for a in reihe:
        try:
            out.append(ki_eine(a, H["frage"]))
        except Exception as e:
            grund = str(e)[:200]
            break
    merken(out)
    return {"geprueft": len(out), "richtig": sum(e["ok"] for e in out), "abgebrochen": grund}


# ---------------- Ergebnisse ----------------
def _laden():
    try:
        d = json.loads(DATEI.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        d = {}
    return {"aufgaben": {}, "gehirne": {}, "tage": {}, **d}


def _speichern(d):
    tmp = DATEI.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(DATEI)


def _zahlen(d):
    a = d["aufgaben"]
    gut = [n for n, e in a.items() if e["verlauf"][-1]]
    zeiten = [e["sek"] for e in a.values() if e.get("modell") != "fest"]
    return {"richtig": len(gut), "gesamt": len(a), "falsch": sorted(set(a) - set(gut)), "sek": round(statistics.median(zeiten), 1) if zeiten else None}


def merken(ergebnisse):
    if not ergebnisse:
        return
    with _lock:
        d = _laden()
        for e in ergebnisse:
            a = d["aufgaben"].setdefault(e["name"], {"verlauf": []})
            a["verlauf"] = (a["verlauf"] + [bool(e["ok"])])[-VERLAUF:]
            a.update(t=time.time(), sek=e["sek"], modell=e.get("modell", ""), grund=(e.get("grund") or e.get("antwort") or "")[:300])
            if e["ok"]:
                a["zuletzt_ok"] = time.time()
            m = e.get("modell")
            if m and m != "fest":
                d["gehirne"][m] = (d["gehirne"].get(m, []) + [[bool(e["ok"]), e["sek"]]])[-40:]
        d["tage"][time.strftime("%Y-%m-%d")] = {k: v for k, v in _zahlen(d).items() if k != "falsch"}
        d["tage"] = dict(sorted(d["tage"].items())[-120:])
        _speichern(d)


def stand():
    return _zahlen(_laden())


def vergleich(tage=7):
    """-> (heutiger Stand, Stand vor etwa einer Woche oder None)"""
    d = _laden()
    grenze = time.strftime("%Y-%m-%d", time.localtime(time.time() - tage * 86400))
    alt = [v for k, v in sorted(d["tage"].items()) if k <= grenze]
    return _zahlen(d), (alt[-1] if alt else None)


def rueckschritte():
    """Was schon sicher ging (zweimal hintereinander) und jetzt zweimal hintereinander nicht mehr."""
    out = []
    for n, a in _laden()["aufgaben"].items():
        v = a["verlauf"]
        if len(v) >= 4 and v[-4:] == [True, True, False, False]:
            out.append({"name": n, "fest": a.get("modell") == "fest", "zuletzt_ok": a.get("zuletzt_ok", 0), "grund": a.get("grund", "")})
    return out


def dauerhaft_falsch():
    return [n for n, a in _laden()["aufgaben"].items() if len(a["verlauf"]) >= 3 and not any(a["verlauf"][-3:])]


def ordnen(reihe):
    """Gehirne mit genug Erfahrung: wer fast alles richtig macht, steht vorn, das schnellste zuerst. Der Rest bleibt, wie er war."""
    g = _laden()["gehirne"]
    gut = {m: statistics.median(s for _, s in g[m]) for m in reihe
           if len(g.get(m, [])) >= GENUG and sum(ok for ok, _ in g[m]) / len(g[m]) >= 0.85}
    return sorted(gut, key=gut.get) + [m for m in reihe if m not in gut]


if __name__ == "__main__":
    print(json.dumps(_fest_hier(), ensure_ascii=False))
    sys.exit(0)

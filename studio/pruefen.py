"""Seite „Prüfen“ (01.01.2027, aus Watsons Ideenbuch, vom Nutzer ausgewählt): Geldversprechen, Bibelverse, Wochen-Zettel.

Alles rechnet der Laptop selbst, ohne Gehirn und ohne Internet. Darum wird auch nichts gedeutet: Warnzeichen sind feste Muster,
Verse kommen wörtlich aus den Bibeln, die Watson hat.
"""
import base64
import difflib
import html
import io
import math
import os
import re
import subprocess
import tempfile
import threading
from pathlib import Path

import bibel

# ---------------- Geldversprechen ----------------
# (id, Warnzeichen, warum, Bibelstellen, Muster, gilt auch verneint)
ZEICHEN = [
    ("phishing", "Angebliches Problem mit Konto oder Paket", "Banken und Paketdienste fragen so nicht nach Daten oder Geld. Tippe nicht auf den Link, sondern öffne die echte Seite selbst.", ["Sprüche 14,15"],
     r"(?:konto|karte|zugang|depot|paypal)\b[^.!?]{0,40}(?:gesperrt|eingeschränkt|läuft ab|deaktiviert)|bestätige?n? (?:sie )?(?:ihre|deine) (?:\w+ )?(?:daten|identität|zahlung|konto\w*)|zoll(?:gebühr|kosten)\w*|"
     r"(?:paket|sendung|lieferung)\b[^!?]{0,90}(?:zahle|bezahl|gebühr|link|klick)|(?:account|card) (?:has been |is )?(?:suspended|locked)|verify your", False),
    ("familie", "Angeblich ein Verwandter mit neuer Nummer", "So beginnt ein sehr häufiger Betrug. Ruf die Person unter der alten, bekannten Nummer an, bevor du etwas tust.", ["Sprüche 14,15"],
     r"(?:hallo|hi|hey) (?:mama|papa|oma|opa|mutti|vati)\b.{0,120}(?:nummer|handy)|(?:das ist )?meine neue (?:handy|telefon)?nummer|(?:handy|telefon) (?:ist )?(?:kaputt|verloren|ins wasser)", False),
    ("amt", "Angeblich Polizei, Bank oder Computer-Hilfe", "Die echte Polizei holt nie Geld ab, und Microsoft ruft niemanden an. Leg auf und ruf selbst unter der bekannten Nummer an.", ["Sprüche 14,15"],
     r"(?:polizei|kripo|staatsanwalt\w*|europol|interpol)\b.{0,120}(?:geld|schmuck|wertsachen|konto|überweis\w*|kaution)[^.!?]{0,60}(?:nicht sicher|übergeb|abhol|überweis|zahl|sicher)|(?:microsoft|windows|apple)[- ]?(?:support|hilfe|service)|"
     r"(?:computer|pc|handy|gerät)\b[^.!?]{0,30}(?:virus|viren|infiziert|gehackt)[^?]{0,40}(?:ruf|anruf|klick)", False),
    ("liebe", "Jemand aus dem Internet braucht Geld von dir", "Erst Nähe, dann Geldnot: So läuft der Liebesbetrug. Schick nie Geld an jemanden, den du noch nicht getroffen hast.", ["Sprüche 14,15"],
     r"(?:brauche|benötige|fehlen mir|leih\w* mir|schick\w* mir|überweis\w* mir)[^.!?]{0,40}(?:€|euro|geld|dollar)[^.!?]{0,60}(?:flug|visum|ticket|krankenhaus|operation|zoll|zu dir|schatz|liebling)", False),
    ("gewinn", "Angeblich hast du gewonnen oder geerbt", "Wer bei nichts mitgemacht hat, kann nichts gewinnen.", ["Sprüche 14,15"],
     r"(?:sie haben|du hast|you(?:'ve| have)?) (?:\w+ ){0,3}(?:gewonnen|won)\b|gewinnbenachrichtigung|(?:erbschaft|nachlass|erbe)\b[^.!?]{0,60}(?:millionen|million|euro|dollar)", False),
    ("zugriff", "Will an dein Konto, deine TAN oder deinen Computer", "Keine Bank und kein ehrlicher Anbieter fragt danach. Gib nie PIN, TAN oder Fernzugriff weiter.", ["Sprüche 22,3"],
     r"\bTANs?\b|\bPIN\b|anydesk|teamviewer|fernzugriff|fernwartung|zugangsdaten|passwort (?:schicken|senden|nennen)|seed ?phrase|wiederherstellungswörter", True),
    ("vorkasse", "Du sollst zuerst bezahlen", "Wer erst Geld schicken muss, um Geld zu bekommen, sieht es meistens nie wieder.", ["Sprüche 14,15"],
     r"(?:zahle?n?|überweise?n?|schicke?n?) (?:\w+ ){0,3}(?:zuerst|vorab|vorher|im voraus)|(?:zuerst|vorab|vorher|im voraus) (?:\w+ ){0,4}(?:gebühr|zahlen|überweisen|euro)|gutscheinkarten?|geschenkkarten?|guthabenkarten?|"
     r"western union|freischalt(?:ungs)?gebühr|bearbeitungsgebühr|steuer vorab|(?:kaution|miete|anzahlung)\b[^.!?]{0,30}(?:vor der besichtigung|vorab|vor dem termin)|einzahlung (?:von|ab) \d+|um (?:\w+ ){1,5}zu (?:erhalten|bekommen|aktivieren)[^.!?]{0,20}(?:überweis|zahl)\w*|gift ?cards?", False),
    ("geheim", "Du sollst es geheim halten", "Ehrliche Angebote darf man deiner Familie und deiner Bank zeigen.", ["Epheser 5,11"],
     r"(?:erzähl|sag|verrate?)\w* (?:\w+ ){0,4}(?:niemand\w*|nichts|keinem)|geheim(?:e[nrs]?)? (?:methode|trick|system|strategie|formel)|was (?:die )?banken (?:dir )?(?:nicht|verschweigen)", True),
    ("reich", "Viel Geld, schnell und ohne Mühe", "Schnelles Geld ohne Arbeit ist das häufigste Lockmittel.", ["Sprüche 13,11", "Sprüche 28,20", "2. Thessalonicher 3,10"],
     r"schnell(?:es|em)? (?:reich|geld)|über nacht|ohne (?:arbeit|aufwand|mühe|vorkenntnisse|erfahrung)|im schlaf|passives? einkommen|finanziell(?:e[rn]?)? frei(?:heit)?|geld ?maschine|"
     r"\d[\d.]* ?(?:€|euro|\$|dollar) (?:am|pro|jeden|im) tag|\d[\d.]* ?(?:€|euro|\$|dollar) (?:in|pro) (?:einer|der|nur \w+) (?:stunde|woche)|\d[\d.]* ?(?:€|euro|\$|dollar) täglich|(?:geld|einsatz|erspartes)\b[^.!?]{0,25}(?:verdoppel|verdreifach|vervielfach)\w*|(?:verdoppel|verdreifach|vervielfach)\w* (?:\w+ ){0,3}(?:geld|einsatz)|"
     r"(?:€|\$) ?\d[\d.,]* (?:a|per|every) (?:day|week|hour)|no experience|passive income|get rich|double your money", False),
    ("garantie", "Sicherer Gewinn wird versprochen", "Gewinn ohne Risiko gibt es nicht. Wer ihn garantiert, sagt nicht die Wahrheit.", ["Sprüche 14,15", "Sprüche 22,3"],
     r"garantiert\w* (?:\w+ )?(?:gewinn|rendite|einkommen|einnahmen|erfolg|geld)|(?:gewinn|rendite|erfolg) (?:ist )?garantiert|risikofrei|risikolos|(?:ohne|kein|null|0 ?%) (?:jedes )?risiko|100 ?% sicher|guaranteed (?:\w+ )?(?:profit|returns?|income)|risk[- ]free", True),
    ("druck", "Du sollst dich sofort entscheiden", "Zeitdruck soll verhindern, dass du nachdenkst oder jemanden fragst.", ["Sprüche 21,5"],
     r"nur (?:noch )?(?:heute|jetzt|\d+ (?:plätze|stunden|minuten|tage))|letzte chance|(?:sofort|jetzt) (?:handeln|zuschlagen|sichern|einsteigen)|angebot endet|läuft (?:heute|gleich) ab|bevor es zu spät", False),
    ("messenger", "Weiter soll es über einen Link, WhatsApp oder Telegram gehen, oder ein „Berater“ wird empfohlen", "So arbeiten viele Betrüger: erst ein Kommentar, dann ein privates Gespräch.", ["Sprüche 14,15"],
     r"(?:whats ?app|telegram|signal)(?:[- ]?(?:gruppe|kanal|nummer))?|link in (?:der |meiner )?bio|(?:klick\w*|tippe?) (?:\w+ ){0,3}link|(?:mein|meinem|meinen|ihr|dieser) (?:finanz|anlage|krypto)?-?(?:berater|trader|broker|mentor|coach)\w*", False),
    ("krypto", "Krypto oder Handels-Programm", "Hier verschwindet Geld besonders leicht und kommt kaum zurück. Prüfe den Anbieter bei der BaFin.", ["Sprüche 13,11"],
     r"trading[- ]?(?:bot|signale|plattform)|(?:bitcoin|krypto|crypto|forex)\w*|ki[- ](?:trading|handel)", False),
    ("werben", "Du sollst andere anwerben", "Kommt das Geld von neuen Leuten statt von einer Arbeit, bricht es irgendwann zusammen.", ["2. Thessalonicher 3,10"],
     r"(?:wirb|werbe|anwerben|einladen|lade) (?:\w+ ){0,3}(?:freunde|leute|partner|mitglieder)|(?:freunde|leute|partner) (?:an)?werben|downline|network ?marketing|schneeball|pyramide", False),
    ("promi", "Ein bekannter Mensch soll es empfehlen", "Gesichter und Stimmen lassen sich heute mit KI fälschen.", ["1. Johannes 4,1"],
     r"elon musk|(?:bekannt aus|wie in) (?:höhle der löwen|der höhle|dem fernsehen)|höhle der löwen|promis? (?:nutzen|empfehlen)|von (?:stars|promis) empfohlen", False),
]
RAT = ["Schlaf eine Nacht darüber und frag jemanden, dem du vertraust.", "Such den Firmennamen zusammen mit dem Wort „Betrug“ und schau, ob es ein Impressum gibt.",
       "Bei Geldanlagen: Sieh bei der BaFin nach, ob der Anbieter erlaubt ist.", "Hast du schon bezahlt? Ruf sofort deine Bank an und geh zur Polizei."]
_MUSTER = [(z, re.compile(z[4], re.I if z[0] != "zugriff" else 0)) for z in ZEICHEN]          # PIN und TAN nur groß geschrieben, sonst passt auch „der Pin am Brett“
_ZUGRIFF_KLEIN = re.compile(next(z[4] for z in ZEICHEN if z[0] == "zugriff").split("|", 2)[2], re.I)
# Diese Zeichen sind allein ganz alltäglich und zählen nur, wenn es auch um Geld geht.
SCHWACH = {"druck", "messenger", "werben"}
_GELD = re.compile(r"verdien|geld|euro|€|\$|dollar|gewinn|rendite|invest|einkommen|bitcoin|krypto|profit", re.I)
_WARNT = re.compile(r"\b(?:nie|niemals|nicht|niemandem|keinem)\b[^.!?]{0,30}(?:weiter|heraus|nennen|geben|schicken|verraten|preis)", re.I)
_NEIN = re.compile(r"\b(?:kein(?:e[nrms]?)?|nicht|nie|niemals)\b[^.!?]{0,25}$", re.I)


def _schoen(text):
    """Die Menge-Bibel beendet manche Verse mit einem Gedankenstrich; allein gezeigt sieht das nach einem Fehler aus."""
    return text.rstrip(" –")


def geldversprechen(text):
    text = re.sub(r"\s+", " ", str(text or "")).strip()[:20000]
    if len(text) < 8:
        raise ValueError("Bitte füge das Versprechen oder den Kommentar ein.")
    funde, geld = [], bool(_GELD.search(text))
    for z, muster in _MUSTER:
        for m in list(muster.finditer(text)) + (list(_ZUGRIFF_KLEIN.finditer(text)) if z[0] == "zugriff" else []):
            satz = re.split(r"[.!?]", text[:m.start()])[-1] + re.split(r"[.!?]", text[m.start():])[0]
            if (z[0] in SCHWACH and not geld and "berater" not in m.group().lower()) or (z[0] == "zugriff" and _WARNT.search(satz)):
                continue
            if z[5] or not _NEIN.search(text[:m.start()]):
                funde.append({"id": z[0], "titel": z[1], "fund": m.group().strip(), "warum": z[2], "stellen": z[3]})
                break
    ids = {f["id"] for f in funde}
    stufe = "stopp" if ids & {"zugriff", "vorkasse", "geheim", "phishing", "familie", "gewinn", "amt", "liebe"} else "warnung" if len(ids) >= 2 else "vorsicht" if ids else "ruhig"
    urteil = {"stopp": "Stopp! Das ist ein typisches Zeichen für Betrug. Bezahle nichts und gib nichts weiter.",
              "warnung": "Sei sehr vorsichtig. Hier stehen mehrere typische Warnzeichen.",
              "vorsicht": "Sei vorsichtig. Hier steht ein typisches Warnzeichen.",
              "ruhig": "Ich habe keines der typischen Warnzeichen gefunden. Das heißt aber nicht, dass es sicher ist: Betrüger erfinden ständig Neues. Frag Watson im Gespräch danach oder jemanden, dem du vertraust."}[stufe]
    verse = []
    for s in dict.fromkeys(s for f in funde for s in f["stellen"]):
        if len(verse) < 3:
            verse += [{"stelle": v["stelle"], "text": _schoen(v["text"])} for v in bibel.stelle(s)]
    return {"stufe": stufe, "urteil": urteil, "zeichen": [{k: f[k] for k in ("id", "titel", "fund", "warum")} for f in funde], "verse": verse, "rat": RAT}


# ---------------- Ist der Vers echt? ----------------
UEBERSETZUNGEN = {"menge": "Menge 1939", "luther": "Luther 1912", "walter": "Omega-Bibel"}
_STELLE = re.compile(r"\(?\s*((?:[1-3]\.?\s*)?[A-ZÄÖÜ][a-zäöü]+\.?)\s+(\d+)\s*[,:.]\s*(\d+)(?:\s*[-–]\s*(\d+))?\s*\)?")


def _w(text):
    return re.findall(r"[a-z0-9]+", bibel._norm(text))


_BESTAND = {}
_sperre = threading.Lock()


def _bestand(ue):
    with _sperre:                       # sonst bereiten Handy und Laptop dieselbe Bibel gleichzeitig vor
        if ue not in _BESTAND:
            _BESTAND[ue] = _vorbereiten(ue)
        return _BESTAND[ue]


def vorbereiten():
    """Beim Öffnen der Seite: die Bibeln schon laden, damit die erste Prüfung schnell ist."""
    for ue in UEBERSETZUNGEN:
        _bestand(ue)


def _vorbereiten(ue):
    verse = bibel.laden(uebersetzung=ue)
    worte = [_w(v["text"]) for v in verse]
    index = {}
    for i, w in enumerate(worte):
        for x in set(w):
            index.setdefault(x, []).append(i)
    return verse, worte, index


def _fenster(i, worte, laenge, erster):
    """Welche Verse hintereinander könnten gemeint sein?"""
    yield from ((i, i), (i, i + 1), (i - 1, i), (i, i + 2), (i - 1, i + 1), (i - 2, i))
    if erster and laenge > len(worte[i]) + 12:               # ein ganzer Abschnitt
        for a in range(max(0, i - 25), i + 1):
            summe, b = len(worte[a]), a
            while summe < laenge * 0.97 and b + 1 < len(worte):
                b += 1
                summe += len(worte[b])
            if b >= i and b - a > 2:
                yield a, b


def _vergleich(eigen, ue):
    """-> beste Übereinstimmung: (Anteil, -Lücken, Verse, fehlende Wörter, zusätzliche Wörter)"""
    verse, worte, index = _bestand(ue)
    punkte = {}
    for x in set(eigen):
        for i in index.get(x, []):
            punkte[i] = punkte.get(i, 0) + math.log(1 + len(verse) / len(index[x]))
    bestes = None
    for platz, i in enumerate(sorted(punkte, key=lambda i: -punkte[i] / math.sqrt(8 + len(worte[i])))[:25]):
        for a, b in _fenster(i, worte, len(eigen), platz < 3):
            if a < 0 or b >= len(verse) or verse[a]["buch"] != verse[b]["buch"]:
                continue
            ziel = [w for j in range(a, b + 1) for w in worte[j]]
            bl = [m for m in difflib.SequenceMatcher(None, eigen, ziel, False).get_matching_blocks() if m.size]
            if not bl:
                continue
            drin = sum(m.size for m in bl)
            von, bis = bl[0].b, bl[-1].b + bl[-1].size
            gleich = {m.b + k for m in bl for k in range(m.size)}
            fehlt = [ziel[k] for k in range(von, bis) if k not in gleich]
            habe = {m.a + k for m in bl for k in range(m.size)}
            dazu = [eigen[k] for k in range(len(eigen)) if k not in habe]
            note = (drin / (len(eigen) + len(fehlt)), a - b, -len(ziel))
            if bestes is None or note > bestes[0]:
                bestes = (note, verse[a:b + 1], fehlt, dazu)
    return bestes


# Sehr bekannte Sätze, die fast immer falsch zitiert werden
BEKANNT = [(re.compile(r"geld\b.*\bwurzel\b.*(?:übel|bösen)", re.I), "1. Timotheus 6,10")]


def vers_echt(text):
    for muster, stelle in BEKANNT:
        if muster.search(str(text or "")[:300]) and not re.search(r"liebe|gier|geiz|habsucht", str(text), re.I):
            v = bibel.stelle(stelle)[0]
            return {"stand": "aehnlich", "urteil": "So steht es nicht da. Gemeint ist meistens dieser Vers. Lies genau, was dort steht:", "stelle": v["stelle"], "text": v["text"],
                    "uebersetzung": UEBERSETZUNGEN["menge"], "andere_stelle": "", "fehlt": [], "dazu": []}
    roh = re.sub(r"\s+", " ", str(text or "")).strip()[:3000]
    genannt = next((m for m in _STELLE.finditer(roh) if bibel._buch(m.group(1))), None)
    eigen = _w(roh[:genannt.start()] + " " + roh[genannt.end():] if genannt else roh)
    dort = bibel.stelle(genannt.group().strip(" ()"), uebersetzung="menge") if genannt else []

    def an_der_stelle(urteil):
        return {"stand": "stelle", "urteil": urteil, "stelle": dort[0]["stelle"] + (f"-{dort[-1]['vers']}" if len(dort) > 1 else ""), "text": _schoen(" ".join(v["text"] for v in dort)),
                "uebersetzung": UEBERSETZUNGEN["menge"], "andere_stelle": "", "fehlt": [], "dazu": []}
    if len(eigen) < 2:
        if dort:
            return an_der_stelle("Das steht an dieser Stelle:")
        raise ValueError("Bitte füge den ganzen Vers ein.")
    alle = []
    for ue in UEBERSETZUNGEN:
        r = _vergleich(eigen, ue)
        if r:
            alle.append((r[0], ue, r))
            if not r[2] and not r[3]:                        # wörtlich gefunden
                break
    if not alle:
        return {"stand": "nicht", "urteil": _NICHT, "stelle": "", "text": "", "uebersetzung": "", "andere_stelle": "", "fehlt": [], "dazu": []}
    (note, _, _), ue, (_, verse, fehlt, dazu) = max(alle, key=lambda x: x[0])
    stand = "genau" if not fehlt and not dazu else "fast" if note >= 0.7 else "aehnlich" if note >= 0.55 else "nicht"
    if stand in ("aehnlich", "nicht") and dort:
        return an_der_stelle("Die Stelle gibt es, aber meine drei Bibeln haben einen anderen Wortlaut. Vielleicht ist es eine andere Übersetzung, vielleicht ist der Satz verändert. Vergleiche selbst, hier steht:")
    erster, letzter = verse[0], verse[-1]
    stelle = erster["stelle"] + (f"-{letzter['vers']}" if len(verse) > 1 and letzter["kapitel"] == erster["kapitel"] else f" bis {letzter['stelle']}" if len(verse) > 1 else "")
    andere = ""
    if genannt and stand in ("genau", "fast"):
        von, bis = int(genannt.group(3)), int(genannt.group(4) or genannt.group(3))
        # Psalmen zählen in manchen Bibeln einen Vers weiter
        if not any(v["buch"] == bibel._buch(genannt.group(1)) and v["kapitel"] == int(genannt.group(2)) and von - 1 <= v["vers"] <= bis + 1 for v in verse):
            andere = genannt.group().strip(" ()")
    name = UEBERSETZUNGEN[ue]
    urteil = {"genau": f"Ja, so steht es in der Bibel ({name}).", "fast": f"Fast. In der Bibel ({name}) steht es etwas anders.",
              "aehnlich": "So steht es nicht da. Am nächsten kommt dieser Vers:", "nicht": _NICHT}[stand]
    if andere:
        urteil += f" Aber nicht in {andere}, sondern in {stelle}."
    if genannt and not dort:
        urteil += f" Die Stelle {genannt.group().strip(' ()')} gibt es nicht."
    zeigen = stand != "nicht"
    return {"stand": stand, "urteil": urteil, "stelle": stelle if zeigen else "", "text": _schoen(" ".join(v["text"] for v in verse)) if zeigen else "", "uebersetzung": name if zeigen else "",
            "andere_stelle": andere, "fehlt": fehlt[:12] if zeigen else [], "dazu": dazu[:12] if zeigen else []}


_NICHT = ("In Menge, Luther 1912 und der Omega-Bibel finde ich das nicht. Entweder steht es nicht in der Bibel, oder es ist eine andere Übersetzung, die freier formuliert. "
          "Schau die Stelle selbst nach, bevor du es weitergibst.")


# ---------------- Wochen-Zettel ----------------
FRAGEN = [("Steht das wirklich so in der Bibel?", "Apostelgeschichte 17,11"), ("Was steht davor und danach?", "Lies das ganze Kapitel"), ("Habe ich es geprüft, bevor ich es weitergebe?", "1. Thessalonicher 5,21")]
MAX_ZEICHEN = 330


def _zettel_vers(stelle, ue):
    ue = ue if ue in UEBERSETZUNGEN else "menge"
    verse = bibel.stelle(str(stelle or "").strip()[:60], uebersetzung=ue)
    if not verse:
        raise ValueError("Diese Bibelstelle finde ich nicht. Schreib sie zum Beispiel so: Psalm 23,1")
    text = _schoen(" ".join(v["text"] for v in verse))
    if len(text) > MAX_ZEICHEN:
        raise ValueError("Das ist zu lang für eine kleine Karte. Nimm am besten ein bis zwei Verse.")
    name = verse[0]["stelle"] + (f"-{verse[-1]['vers']}" if len(verse) > 1 else "")
    return text, name, UEBERSETZUNGEN[ue], 12 if len(text) < 110 else 10 if len(text) < 200 else 8.5


def zettel_html(stelle, ue, gemeinde, rueckseite):
    text, name, bibelname, pt = _zettel_vers(stelle, ue)
    e = html.escape
    vorne = f'<div class="k"><p style="font-size:{pt}pt">{e(text)}</p><b>{e(name)}</b><small>{e(" · ".join(x for x in (str(gemeinde or "").strip()[:50], bibelname) if x))}</small></div>'
    hinten = '<div class="k h"><b>Bevor ich etwas weitergebe</b>' + "".join(f"<p>{i}. {e(f)}<br><small>{e(s)}</small></p>" for i, (f, s) in enumerate(FRAGEN, 1)) + "</div>"
    blatt = lambda k: f'<section>{k * 10}</section>'
    return ("<!doctype html><html lang=\"de\"><meta charset=\"utf-8\"><style>@page{size:A4;margin:0}*{box-sizing:border-box}body{margin:0;font-family:'Segoe UI',Arial,sans-serif;color:#12324a}"
            "section{width:210mm;height:296.5mm;padding:10.75mm 20mm;display:grid;grid-template-columns:85mm 85mm;grid-auto-rows:55mm;break-after:page}section:last-child{break-after:auto}"
            ".k{border:.2mm dashed #c9d3da;padding:5mm 6mm;display:flex;flex-direction:column;justify-content:center;text-align:center;overflow:hidden;position:relative}"
            ".k:before{content:'';position:absolute;left:0;top:0;bottom:0;width:2mm;background:linear-gradient(#0e7490,#7c3aed);-webkit-print-color-adjust:exact}"
            ".k p{margin:0 0 2.5mm;line-height:1.32}.k b{font-size:10pt;color:#0e7490}.k small{font-size:6.5pt;color:#64748b;margin-top:1mm}.h{text-align:left}.h p{font-size:8.5pt;margin:1.6mm 0 0}</style>"
            + blatt(vorne) + (blatt(hinten) if rueckseite else "") + "</html>")


def _pdf(seite):
    edge = next((p for w in ("ProgramFiles(x86)", "ProgramFiles") if (p := Path(os.environ.get(w, "")) / "Microsoft/Edge/Application/msedge.exe").exists()), None)
    if not edge:
        raise ValueError("Für die PDF fehlt Microsoft Edge. Nimm solange die Word-Datei.")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
        quelle, ziel = Path(t) / "z.html", Path(t) / "z.pdf"
        quelle.write_text(seite, encoding="utf-8")
        try:
            subprocess.run([str(edge), "--headless", "--disable-gpu", "--no-first-run", f"--user-data-dir={t}\\profil", "--no-pdf-header-footer", f"--print-to-pdf={ziel}", quelle.as_uri()],
                           timeout=60, capture_output=True, creationflags=0x08000000)
            return ziel.read_bytes()
        except (OSError, subprocess.TimeoutExpired):
            raise ValueError("Die PDF ließ sich nicht erstellen. Nimm solange die Word-Datei.") from None


def _word(stelle, ue, gemeinde, rueckseite):
    import docx
    from docx.enum.table import WD_ROW_HEIGHT_RULE, WD_TABLE_ALIGNMENT
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Mm, Pt, RGBColor
    text, name, bibelname, pt = _zettel_vers(stelle, ue)
    d = docx.Document()
    s = d.sections[0]
    s.page_width, s.page_height, s.left_margin, s.right_margin, s.top_margin, s.bottom_margin = Mm(210), Mm(297), Mm(20), Mm(20), Mm(9), Mm(5)
    vorne = [(text, pt, False, "12324A"), (name, 10, True, "0E7490"), (" · ".join(x for x in (re.sub(r"[\x00-\x1f]", "", str(gemeinde or "")).strip()[:50], bibelname) if x), 6.5, False, "64748B")]
    hinten = [("Bevor ich etwas weitergebe", 10, True, "0E7490")] + [(f"{i}. {f} ({q})", 8, False, "12324A") for i, (f, q) in enumerate(FRAGEN, 1)]
    for nr, zeilen in enumerate([vorne, hinten] if rueckseite else [vorne]):
        t = d.add_table(5, 2, style="Table Grid")
        t.alignment, t.autofit = WD_TABLE_ALIGNMENT.CENTER, False
        for reihe in t.rows:
            reihe.height, reihe.height_rule = Mm(54), WD_ROW_HEIGHT_RULE.EXACTLY
            for z in reihe.cells:
                z.width, z.vertical_alignment = Mm(85), 1
                for i, (inhalt, groesse, fett, farbe) in enumerate(zeilen):
                    a = z.paragraphs[0] if i == 0 else z.add_paragraph()
                    a.alignment = WD_ALIGN_PARAGRAPH.LEFT if nr else WD_ALIGN_PARAGRAPH.CENTER
                    a.paragraph_format.space_after = Pt(4)
                    r = a.add_run(inhalt)
                    r.font.size, r.font.bold, r.font.name, r.font.color.rgb = Pt(groesse), fett, "Segoe UI", RGBColor.from_string(farbe)
        a = d.add_paragraph()                            # Word verlangt einen Absatz nach jeder Tabelle; winzig, damit keine leere Seite entsteht
        a.paragraph_format.space_after, a.paragraph_format.line_spacing = Pt(0), Pt(1)
    puffer = io.BytesIO()
    d.save(puffer)
    return puffer.getvalue()


def wochenzettel(stelle, ue="menge", gemeinde="", rueckseite=True, art="pdf"):
    """-> {"name", "inhalt" (base64), "typ"}"""
    name = _zettel_vers(stelle, ue)[1]
    roh = _word(stelle, ue, gemeinde, rueckseite) if art == "docx" else _pdf(zettel_html(stelle, ue, gemeinde, rueckseite))
    return {"name": f"Wochen-Zettel {name}.{'docx' if art == 'docx' else 'pdf'}", "inhalt": base64.b64encode(roh).decode(),
            "typ": "application/vnd.openxmlformats-officedocument.wordprocessingml.document" if art == "docx" else "application/pdf"}


# ---------------- Im Gespräch ----------------
TOOL = {"type": "function", "function": {
    "name": "watson__pruefen",
    "description": "Prüft offline einen Text. art „geld“: Ist das Geldversprechen, der Kurs, der Kommentar oder die Nachricht vermutlich eine Falle (typische Warnzeichen)? "
                   "art „vers“: Steht dieser Bibelvers wirklich so in der Bibel? Gib das Ergebnis ehrlich weiter und behaupte nicht mehr, als darin steht.",
    "parameters": {"type": "object", "properties": {"art": {"type": "string", "enum": ["geld", "vers"]}, "text": {"type": "string", "description": "der ganze Text, unverändert"}},
                   "required": ["art", "text"]}}}
NAME = TOOL["function"]["name"]


def werkzeug(args):
    try:
        if args.get("art") == "vers":
            r = vers_echt(args.get("text"))
            return r["urteil"] + (f"\n\n**{r['stelle']}** ({r['uebersetzung']})\n\n{r['text']}" if r["text"] else "") + (f"\n\nEs fehlt: {', '.join(r['fehlt'])}" if r["fehlt"] else "") \
                + (f"\n\nSteht dort nicht: {', '.join(r['dazu'])}" if r["dazu"] else "")
        r = geldversprechen(args.get("text"))
        return r["urteil"] + "".join(f"\n- {z['titel']} („{z['fund']}“): {z['warum']}" for z in r["zeichen"]) + "".join(f"\n\n**{v['stelle']}**\n\n{v['text']}" for v in r["verse"]) + "\n\nRat:\n- " + "\n- ".join(r["rat"])
    except ValueError as e:
        return str(e)

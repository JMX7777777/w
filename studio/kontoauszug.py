"""
Kontoauszug der DKB als PDF lesen (01.01.2027, Wunsch des Nutzers: auch 2023 und 2024).

Zwei Formate: bis Sommer 2023 („Bu.Tag Wert Wir haben für Sie gebucht“) und seither („Datum Erläuterung Betrag Soll Betrag Haben“),
dazu die Abrechnung der Kreditkarte. Gelesen wird nur auf diesem Laptop.
Wichtigste Regel: Alter Kontostand + alle Buchungen muss auf den Cent den neuen Kontostand ergeben. Sonst wird nichts übernommen.
"""
import datetime
import io
import itertools
import logging
import re

KEIN_TEXT = "In dem PDF steht kein lesbarer Text. Vermutlich ist es ein Foto oder Scan."
KEIN_AUSZUG = "Das ist kein Kontoauszug der DKB oder der Renault Bank, den Watson lesen kann."
GEHT_NICHT_AUF = "Die gelesenen Buchungen passen nicht genau zum Kontostand auf dem Auszug. Zur Sicherheit wurde nichts übernommen."
ANDERES = (("Steuerbescheinigung", r"steuerbescheinigung"), ("Entgeltaufstellung", r"entgeltaufstellung"), ("Depot- oder Wertpapier-Abrechnung", r"depotauszug|wertpapierabrechnung|ertragsabrechnung|depotnummer"),
           ("Kreditkarten-Abrechnung", r"kreditkarte|visa[- ]card"), ("Mitteilung der Bank", r"geschäftsbedingungen|preis- und leistungsverzeichnis|information"))
MAX_SEITEN = 80
BETRAG = re.compile(r"[-−]?\d[\d.]*,\d\d")
FUSS = re.compile(r"Deutsche Kreditbank AG\s+(Vorsitz|IBAN)|^Kontoauszug\s|^Gesamtumsatzsummen|^Ihr Dispositionskredit|^Seite \d", re.I)
IBAN = re.compile(r"\b([A-Z]{2}\d{2}(?: ?\d{4}){4} ?\d{2})\b")


def _cent(t):
    t = t.replace("−", "-")
    wert = int(re.sub(r"\D", "", t))
    return -wert if t.startswith("-") else wert


def _tag(t):
    try:
        return datetime.datetime.strptime(t, "%d.%m.%Y" if len(t) == 10 else "%d.%m.%y").date()
    except ValueError:
        raise ValueError(KEIN_AUSZUG) from None


def _zeilen(seite, luft=2):
    """Wörter einer Seite zu Zeilen zusammenfassen: [(Höhe, [Wörter von links nach rechts])]"""
    out = []
    for w in sorted(seite.extract_words(x_tolerance=luft, y_tolerance=2), key=lambda w: w["top"]):
        if out and abs(out[-1][0] - w["top"]) <= 2:
            out[-1][1].append(w)
        else:
            out.append((w["top"], [w]))
    return [(y, sorted(l, key=lambda w: w["x0"])) for y, l in out]


def _text(woerter):
    return " ".join(w["text"] for w in woerter)


# Fachwörter, die in einem abgelehnten PDF verraten, was für ein Schreiben es ist, ohne etwas über den Nutzer zu sagen
FACHWORT = re.compile(r"(?i)\b(kontoauszug|saldenmitteilung|saldenbestätigung|rechnungsabschluss|kreditkarte|kreditkartenabrechnung|debitkarte|visa|tagesgeld|girokonto|"
                      r"sparkonto|festgeld|depot|darlehen|kredit|zinsen|umsätze|umsatzübersicht|buchungsdatum|wertstellung|abrechnung|saldo|belastung|gutschrift|soll|haben|betrag|"
                      r"erläuterung|datum|mitteilung|preise|entgelt|steuer|bescheinigung|vertrag|kündigung|auszug|nummer|iban|eur)\b")


class NichtAufgegangen(ValueError):
    """bauplan: Wortformen und Lage ohne Inhalt (jeder Buchstabe x, jede Ziffer 9), damit sich der Fehler finden lässt."""
    bauplan = None


def _form(t):
    return re.sub(r"\d", "9", re.sub(r"[^\W\d_]", "x", t))


BEKANNT = re.compile(r"^(Datum|Erläuterung|Betrag|Soll|Haben|EUR|Kontostand|KONTOSTAND|ALTER|NEUER|Auszug|Kontoauszug|Seite|Gesamtumsatzsummen|Summe|Anzahl|Wert:|Uhr|Bu\.Tag|Wert)$")


def _bauplan(seiten, r):
    summen = re.search(r"Gesamtumsatzsummen[^\n]*\n\D{0,4}(-?[\d.]+,\d\d) (\d+) (-?[\d.]+,\d\d) (\d+)", "\n".join(_text(l) for s in seiten for _, l in s))
    soll, haben = [b["cent"] for b in r["buchungen"] if b["cent"] < 0], [b["cent"] for b in r["buchungen"] if b["cent"] >= 0]
    out = {"gelesen": [len(soll), len(haben)], "seiten": [[[round(y, 1), [[round(w["x0"], 1), round(w["x1"], 1), w["text"] if BEKANNT.match(w["text"]) else _form(w["text"])] for w in l]]
                                                           for y, l in s] for s in seiten]}
    if summen:
        out["erwartet"] = [int(summen.group(2)), int(summen.group(4))]
        out["summe_stimmt"] = [abs(_cent(summen.group(1))) == -sum(soll), abs(_cent(summen.group(3))) == sum(haben)]
    return out


def _ueberschrift(p):
    """Die größte Zeile der ersten Seite: nur zur Anzeige für den Nutzer."""
    w = p.pages[0].extract_words(extra_attrs=["size"])
    gross = max((x["size"] for x in w), default=0)
    return " ".join(x["text"] for x in w if x["size"] >= gross - 0.5)[:80]


def lesen(roh):
    """-> {"nummer", "karte", "name", "von", "bis", "anfang", "ende", "buchungen": [{"tag", "cent", "art", "text"}]}"""
    logging.getLogger("pdfminer").setLevel(logging.ERROR)
    import pdfplumber                                        # erst beim ersten PDF laden (dauert etwa eine Sekunde)
    try:
        with pdfplumber.open(io.BytesIO(roh)) as p:
            if len(p.pages) > MAX_SEITEN:
                raise ValueError("Das PDF hat zu viele Seiten.")
            erster = None                                    # mehrere Lesarten versuchen: gültig ist nur, was auf den Cent aufgeht
            for luft in (2, 1, 3):                            # Abstand, ab dem ein neues Wort beginnt: erst das Übliche, dann enger und weiter
                seiten = [_zeilen(s, luft) for s in p.pages]
                for locker, streng, gedruckt in itertools.product((False, True), (False, True), (False, True)):
                    try:
                        r = _auswerten(seiten, streng, gedruckt, locker)
                    except ValueError as e:
                        if str(e).startswith(KEIN_AUSZUG) and not erster:
                            fremd = {"unbekannt": sorted({w.lower() for s in seiten for _, l in s for w in FACHWORT.findall(_text(l))}), **_bauplan(seiten[:3], {"buchungen": []})}
                            titel = _ueberschrift(p) if len(str(e)) == len(KEIN_AUSZUG) else ""
                            fehler = NichtAufgegangen(f"{KEIN_AUSZUG} Überschrift: „{titel}“." if titel else str(e))
                            fehler.bauplan = fremd
                            raise fehler from None
                        if erster:
                            continue
                        raise
                    if r.get("stimmt"):
                        return r
                    erster = erster or (seiten, r)
            seiten, r = erster
    except ValueError:
        raise
    except Exception:
        raise ValueError("Das PDF lässt sich nicht öffnen. Vielleicht ist es beschädigt oder mit einem Passwort geschützt. Lade den Kontoauszug bei der DKB noch einmal herunter.") from None
    koepfe = sum(any(re.search(r"Betrag Soll|Belastung in", _text(l)) for _, l in s) for s in seiten)
    wo = ("" if r["anfang"] is not None else "A") + ("" if r["ende"] is not None else "E")
    fehler = NichtAufgegangen(f"{GEHT_NICHT_AUF} (Prüfcode: {len(seiten)}-{koepfe}-{len(r['buchungen'])}{wo})")       # nur Anzahlen, keine Beträge
    fehler.bauplan = _bauplan(seiten, r)
    raise fehler


def _auswerten(seiten, streng=False, gedruckt=False, locker=False):
    if not any(seiten):
        raise ValueError(KEIN_TEXT)
    text = "\n".join(_text(l) for s in seiten for _, l in s)
    if re.search(r"Ihre Abrechnung vom [\d.]+ bis", text) and "Saldo letzte Abrechnung" in text:
        r = _karte(text)
    elif re.search(r"Renault\s*Bank|305 ?200 ?37", text) and re.search(r"(?m)^\s*alter Kontostand|alt \(\d\d\.", text):
        r = _renault(text)
    elif re.search(r"Wir haben für Sie gebucht|Betrag Soll EUR", text):
        r = _konto(seiten, text, streng, gedruckt, locker)
    else:
        art = next((n for n, muster in ANDERES if re.search(muster, text, re.I)), "")
        raise ValueError(KEIN_AUSZUG + (f" Es sieht nach etwas anderem aus: {art}." if art else ""))
    r["stimmt"] = r["anfang"] is not None and r["ende"] is not None and r["anfang"] + sum(b["cent"] for b in r["buchungen"]) == r["ende"]
    return r


def _loesen(l, links, kanten):
    """Klebt der Betrag am Buchungstext, wird er abgetrennt (nur wenn er genau an der Kante der Betrags-Spalte endet)."""
    w = l[-1]
    m = re.fullmatch(r"(.*?[^\d.,])([-−]?\d{1,3}(?:\.\d{3})*,\d\d)", w["text"])
    if not m or not any(abs(w["x1"] - k) <= 3 for k in kanten):
        return l
    breite = (w["x1"] - w["x0"]) / len(w["text"]) * len(m.group(2))
    return l[:-1] + [{**w, "text": m.group(1), "x1": w["x1"] - breite}, {**w, "text": m.group(2), "x0": w["x1"] - breite}]


def _kanten(seiten, links):
    """Rechte Kanten, an denen die Beträge stehen (mindestens zwei Beträge genau untereinander)."""
    x = [w["x1"] for s in seiten for _, l in s for w in l if BETRAG.fullmatch(w["text"]) and w["x1"] > links + 5]
    return {k for k in x if sum(abs(k - a) <= 1.5 for a in x) >= 2}


def _konto(seiten, text, streng=False, gedruckt=False, locker=False):
    """locker: eine Zeile am linken Rand mit Betrag ist auch ohne lesbares Datum eine Buchung (dann gilt der Tag der Buchung davor).
    streng: nur Beträge genau an den Kanten der Spalten zählen. gedruckt: das gedruckte Vorzeichen gilt, nicht die Spalte."""
    iban = IBAN.search(text)
    zeit = re.search(r"Kontoauszug Nummer .*?vom (\d\d\.\d\d\.\d{4}) bis (\d\d\.\d\d\.\d{4})", text)
    r = {"nummer": iban.group(1).replace(" ", "") if iban else "", "karte": False, "anfang": None, "ende": None, "buchungen": [],
         "name": "Tagesgeld" if re.search(r"Tagesgeld(konto)? ?\d", text) else "Girokonto",
         "von": _tag(zeit.group(1)) if zeit else None, "bis": _tag(zeit.group(2)) if zeit else None}
    spalten, fertig = None, False
    for zeilen in seiten:
        start = next((i for i, (_, l) in enumerate(zeilen) if re.search(r"Datum.*Betrag Soll|Bu\. ?Tag.*Belastung", _text(l))), None)
        if start is not None:
            kopf = zeilen[start][1]
            euro = [w["x1"] for w in kopf if w["text"] == "EUR"]
            links = next(w["x0"] for w in kopf if w["text"] in ("Betrag", "Belastung"))
            if len(euro) != 2:
                raise ValueError(KEIN_AUSZUG)
            spalten = (kopf[0]["x0"], links, *euro)
            kanten = _kanten(seiten, links) | set(euro)
            zeilen = zeilen[start + 1:]
        if spalten is None:
            continue
        rand, links, soll, haben = spalten
        anker, betraege, texte = [], [], []                  # anker: Zeilen, zu denen ein Betrag gehört
        for y, l in zeilen:
            t = _text(l)
            if FUSS.search(t) and l[0]["x0"] < rand + 15:        # eingerückt ist es Buchungstext
                if y < 200:
                    continue                                 # Kopf einer Folgeseite ohne Spaltenüberschrift
                break
            m = re.search(r"(ALTER|NEUER) KONTOSTAND\s+([\d.]+,\d\d)\s*([HS])\b", t)
            if m:
                r["anfang" if m.group(1) == "ALTER" else "ende"] = _cent(m.group(2)) * (1 if m.group(3) == "H" else -1)
                if m.group(1) == "NEUER":
                    fertig = True
                    break
                continue
            l = _loesen(l, links, kanten)
            geld = [w for w in l if BETRAG.fullmatch(w["text"]) and w["x1"] > links + 5 and (not streng or any(abs(w["x1"] - k) <= 3 for k in kanten))]
            if geld:
                w = geld[-1]
                l = [x for x in l if x is not w]
                minus = bool(l) and l[-1]["text"] in "-−" and l[-1]["x0"] > links
                l = l[:-1] if minus else l
                c = _cent(w["text"])
                if c > 0 and (minus or not gedruckt and abs(w["x1"] - soll) < abs(w["x1"] - haben)):
                    c = -c
                betraege.append((y, c))
            if not l:
                continue
            t = _text(l)
            stand = re.match(r"Kontostand am (\d\d\.\d\d\.\d{4})(, Auszug| um \d)", t)
            # manchmal zerreißt die Bank das Datum („0 8.01.2024Kartenzahlung“): einzelne Lücken zwischen den Ziffern sind erlaubt
            tag = re.match(r"(\d ?\d ?\. ?\d ?\d ?\.(?:\d ?\d ?\d ?\d)?)\s*(?:\d\d\.\d\d\.(?!\d)\s*)?", t) if l[0]["x0"] < rand + 15 else None
            if stand:
                anker.append([y, "anfang" if "Auszug" in stand.group(2) else "ende", _tag(stand.group(1)), ""])
            elif tag:
                anker.append([y, "buchung", tag.group(1).replace(" ", ""), t[tag.end():]])
            elif locker and geld and l[0]["x0"] < rand + 15:
                anker.append([y, "buchung", "", re.sub(r"^\S*\d\S*\s*", "", t)])
            else:
                texte.append((y, t))
        paare = sorted((abs(a[0] - y), i, j) for i, a in enumerate(anker) for j, (y, _) in enumerate(betraege) if abs(a[0] - y) <= 9)
        zu, weg = {}, set()
        for _, i, j in paare:
            if i not in zu and j not in weg:
                zu[i] = betraege[j][1]
                weg.add(j)
        offen = []
        for i, (y, was, tag, art) in enumerate(anker):
            if i not in zu:
                continue                                     # Datum mitten im Text, keine eigene Buchung
            if was != "buchung":
                stand = zu[i]
                r[was] = stand
                r["von" if was == "anfang" else "bis"] = tag
                if was == "ende":
                    fertig = True
                    grenze = y
                    offen = [o for o in offen if o[0] < grenze]
                    texte = [x for x in texte if x[0] < grenze]
                    break
                continue
            offen.append((y, {"tag": tag, "cent": zu[i], "art": art, "text": []}))
        for y, t in texte:
            davor = [b for h, b in offen if h < y]
            if davor:
                davor[-1]["text"].append(t)
        r["buchungen"] += [b for _, b in offen]
        if fertig:
            break
    if r["von"] is None and r["bis"] and r["anfang"] is None and r["buchungen"] and len(r["buchungen"][0]["tag"]) == 10:
        r["anfang"], r["von"] = 0, _tag(r["buchungen"][0]["tag"])        # allererster Auszug eines neuen Kontos: es begann bei null
    if r["von"] is None or r["bis"] is None:
        raise ValueError(KEIN_AUSZUG)
    davor = r["von"]
    for b in r["buchungen"]:
        if not b["tag"]:
            b["tag"] = davor
        elif len(b["tag"]) == 6:                             # altes Format: das Jahr ergibt sich aus dem Zeitraum
            moeglich = []
            for jahr in (r["bis"].year, r["bis"].year - 1):
                try:
                    moeglich.append(datetime.datetime.strptime(b["tag"] + str(jahr), "%d.%m.%Y").date())
                except ValueError:
                    pass
            if not moeglich:
                raise ValueError(KEIN_AUSZUG)
            b["tag"] = next((t for t in moeglich if t <= r["bis"] + datetime.timedelta(days=7)), moeglich[-1])
        else:
            b["tag"] = _tag(b["tag"])
        davor = b["tag"]
        b["art"] = re.sub(r"\s*/? ?Wert: ?[\d.]+\s*$", "", b["art"]).strip()
        b["text"] = "\n".join(b["text"])
    return r


_R_BETRAG = r"(\d[\d.]*,\d\d) ?([HS+-])$"
_R_KLEIN = re.compile(r"Habenzins|^Abschluss vom|^für Konto|^Rechnung Nr|^USt|^>|^EUR .* per |^-{5}|^[_─ ]+$")


def _renault(text):
    """Tagesgeld und Festgeld der Renault Bank direkt: seit 2021 mit H und S hinter dem Betrag, davor mit + und -."""
    geld = lambda m: _cent(m.group(1)) * (1 if m.group(2) in "H+" else -1)
    zeilen = [re.sub(r"\s+", " ", z).strip() for z in text.split("\n")]
    iban = re.search(r"IBAN: ?((?:[A-Z]{2}\d{2})(?: ?\d{2,4}){4,6})", text)
    art = "Festgeld" if re.search(r"(?m)^\s*Festgeld\b", text) else "Tagesgeld"
    r = {"nummer": iban.group(1).replace(" ", "") if iban else "", "karte": False, "name": f"Renault {art}", "anfang": None, "ende": None, "buchungen": [], "von": None, "bis": None}
    offen = None
    for i, z in enumerate(zeilen):
        stand = re.match(r"(alter|neuer) Kontostand(?: vom (\d\d\.\d\d\.\d{4}))?", z) or re.search(r"\b(alt|neu) \((\d\d\.\d\d\.\d{4})\)", z)
        if stand:
            was = "anfang" if stand.group(1).startswith("alt") else "ende"
            m = re.search(_R_BETRAG, z) or next((x for x in (re.fullmatch(_R_BETRAG, y) for y in zeilen[i + 1:i + 5]) if x), None)
            if m and r[was] is None:
                r[was] = geld(m)
                r["von" if was == "anfang" else "bis"] = _tag(stand.group(2)) if stand.group(2) else None
            offen = None
            if was == "ende" and stand.group(1) == "neuer":
                break
            continue
        b = re.match(r"(\d\d\.\d\d\.)(?!\d|-) ?(?:(?:Wertstellung: ?)?\d\d\.\d\d\. )?(.+?) ?" + _R_BETRAG, z)
        if b:
            name = re.sub(r"^(Storno )?(Abschluss|Zinsen/Kontoführung)$", r"\1Zinsen", b.group(2))
            offen = {"tag": b.group(1), "cent": _cent(b.group(3)) * (1 if b.group(4) in "H+" else -1), "art": name, "text": []}
            r["buchungen"].append(offen)
        elif re.search(r"GESAMTUMSATZ|^MITTEILUNG|[A_ ]b[_ ]*r[_ ]*e[_ ]*c[_ ]*h[_ ]*n", z):
            offen = None
        elif offen and z and not _R_KLEIN.search(z):
            offen["text"].append(z)
    if r["bis"] is None:
        raise ValueError(KEIN_AUSZUG)
    for b in r["buchungen"]:
        tag, monat = int(b["tag"][:2]), int(b["tag"][3:5])
        b["tag"] = _tag(f"{tag:02}.{monat:02}.{r['bis'].year - ((monat, tag) > (r['bis'].month, r['bis'].day))}")
        b["text"] = "\n".join(b["text"])
    r["von"] = r["von"] or min((b["tag"] for b in r["buchungen"]), default=r["bis"])
    r["stimmt"] = None not in (r["anfang"], r["ende"]) and r["anfang"] + sum(b["cent"] for b in r["buchungen"]) == r["ende"]
    return r


def _karte(text):
    zeit = re.search(r"Ihre Abrechnung vom (\d\d\.\d\d\.\d{4}) bis (\d\d\.\d\d\.\d{4})", text)
    nummer = re.search(r"Card(?:-Nummer)?: *([\dX*•]{4}(?: ?[\dX*•]{4}){3})", text)
    if not zeit:
        raise ValueError(KEIN_AUSZUG)
    r = {"nummer": nummer.group(1) if nummer else "", "karte": True, "name": "Kreditkarte", "anfang": None, "ende": None, "buchungen": [],
         "von": _tag(zeit.group(1)), "bis": _tag(zeit.group(2))}
    for z in text.split("\n"):
        m = re.search(r"(?<![\d.,])([\d.]+,\d\d) ?([+-])$", z)
        if not m:
            continue
        c = _cent(m.group(1)) * (1 if m.group(2) == "+" else -1)
        if "Saldo letzte Abrechnung" in z and r["anfang"] is None:
            r["anfang"] = c
        elif z.startswith("Neuer Saldo"):
            r["ende"] = c
            break
        else:
            d = re.match(r"(\d\d\.\d\d\.\d\d) ?(\d\d\.\d\d\.\d\d) ?(.+)", z[:m.start()])
            if d:
                wer = d.group(3).strip()
                r["buchungen"].append({"tag": _tag(d.group(1)), "cent": c, "art": "Ausgleich Kreditkarte" if wer.startswith("Einzahlung") else "Kreditkarte", "text": wer})
    return r


MARKEN = r"(?:EREF|KREF|MREF|CRED|DEBT|SVWZ|ABWA|ABWE|IBAN|BIC)\+"
ENDE = re.compile(MARKEN + r"|DATUM \d|Gläubiger-ID|Mandatsref|\d{4}-\d\d-\d\d|Debitk\.|//|/|\b(?:Januar|Februar|März|April|Mai|Juni|Juli|August|September|Oktober|November|Dezember)\b", re.I)


def wer(b, bekannt, norm):
    """Name des Empfängers oder Absenders. bekannt: {norm(Name): Name} aus der CSV, denn im PDF gehen Name und Zweck ineinander über."""
    flach = re.sub(r"\s+", " ", b["text"]).strip()
    n = norm(flach)
    for k in sorted(bekannt, key=len, reverse=True):
        if len(k) >= 4 and (n == k or n.startswith(k + " ")):
            return bekannt[k]
    m = ENDE.search(b["text"], 1)
    kurz = re.sub(r"\s+", " ", b["text"][:m.start()] if m else b["text"].split("\n")[0]).strip()
    woerter = []
    for w in kurz.split(" "):
        if woerter and re.search(r"\d.*\d.*\d.*\d", w):       # ab hier kommen Kunden- oder Rechnungsnummern
            break
        woerter.append(w)
    return " ".join(woerter).strip(" ,;-")[:60] or b["art"] or "Unbekannt"


def lastschrift(text):
    """-> (Gläubiger-ID, Mandat)"""
    eng = re.sub(r"\s+", "", text)
    gl = re.search(r"CRED\+([A-Z]{2}\d{2}[A-Z0-9]{3,31}?)(?=(?:EREF|KREF|MREF|DEBT|SVWZ|ABWA|ABWE)\+|$)", eng) or re.search(r"Gläubiger-ID:\s*([A-Z]{2}\d{2}[A-Z0-9]{3,31})", text)
    ma = re.search(r"MREF\+(.{1,35}?)(?=(?:EREF|KREF|CRED|DEBT|SVWZ|ABWA|ABWE)\+|$)", eng)
    return gl.group(1) if gl else "", ma.group(1) if ma else ""

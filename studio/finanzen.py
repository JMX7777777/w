"""
Finanzen (31.12.2026, Wunsch des Nutzers: „wie Finanzguru, nur besser“).

Watson liest Umsatz-Dateien (CSV) und Kontoauszüge (PDF) der DKB und der Renault Bank und rechnet alles hier auf dem Laptop: Monat, Verträge, Budgets, Vorschau.
Feste Regeln:
- Nur lesen. Watson überweist nichts und braucht keine Bank-Anmeldung.
- Beträge gehen an kein KI-Gehirn, nicht ins Protokoll, nicht in den Gesprächsverlauf und nicht in die Sicherung (OneDrive).
- Die Daten liegen verschlüsselt auf diesem PC (Windows-Schutz DPAPI: nur dieses Windows-Konto kann sie lesen).

Aufbau der DKB-Datei und ein Teil der Erkennungsregeln: Kontolupe (MIT, Copyright (c) 2026 nicococo), siehe THIRD_PARTY.md.
"""
import calendar
import csv
import ctypes
import datetime
import hashlib
import io
import json
import re
import statistics
import threading
import zipfile
import zlib

import kontoauszug
import pfade
import termine

DATEI = pfade.DATEN / "finanzen.dat"
_lock = threading.RLock()
PLATZHALTER = "🔒 Finanz-Antwort: nur im Moment der Frage angezeigt. Beträge speichert Watson nicht im Gespräch."

AUSGABEN = ["Wohnen", "Lebensmittel", "Strom & Wasser", "Handy & Internet", "Versicherung", "Abos & Medien", "Auto & Reise", "Einkaufen",
            "Essen gehen", "Haushalt", "Geschenke", "Freizeit", "Gesundheit", "Kinder & Schule", "Spenden & Gemeinde", "Kredite", "Bargeld", "Steuern & Gebühren", "Sonstiges"]
NICHT_GEZAEHLT = ["Umbuchung", "Sparen", "Hauskauf"]          # Hauskauf steht in einer eigenen Karte, sonst wäre kein Monat mehr vergleichbar
KEIN_VERTRAG = {"Lebensmittel", "Essen gehen", "Bargeld", *NICHT_GEZAEHLT}

# (Kategorie, Richtung: "ein"/"aus"/"" = beide, Muster) – die erste passende Regel gilt
REGELN = [(k, r, re.compile(m, re.I)) for k, r, m in (
    ("Hauskauf", "aus", r"grunderwerb|\bnotar|grundbuch|\bmakler|immobilienkauf|hauskauf|kaufpreis"),
    ("Zinsen", "ein", r"\bzinsen\b|habenzins"),
    ("Sparen", "", r"trade republic|scalable capital|baader bank|flatex|smartbroker|wertpapier|\bdepot\b|etf[- ]?spar|fondsspar|sparplan"),
    ("Umbuchung", "", r"umbuchung|übertrag\b|uebertrag\b|eigenes konto|tagesgeld|ausgleich kreditkarte"),
    ("Erstattung", "ein", r"erstattung|rückzahlung|rueckzahlung|gutschrift retoure|finanzamt|finanzkasse"),
    ("Kindergeld", "ein", r"familienkasse|kindergeld"),
    ("Gehalt", "ein", r"\bgehalt|\blohn|\bbezüge|\bbezuege|\brente\b|salary"),
    ("Spenden & Gemeinde", "aus", r"\bspende|\bzehnt|kirche\b|church|missions|freie evangelische|christliche"),
    ("Wohnen", "aus", r"\bmiete\b|hausgeld|nebenkosten|hausverwaltung|wohnungsbau|wohnbau"),
    ("Kredite", "aus", r"\bkredit(?!karte)|\bdarlehen|ratenzahlung|\bklarna rate|finanzierung"),
    ("Lebensmittel", "aus", r"\brewe\b|\bedeka\b|\baldi\b|\blidl\b|\bpenny\b|\bnetto\b|kaufland|\bnorma\b|\btegut\b|alnatura|\bcombi\b|famila|\bdm\b|dm-drogerie|rossmann"),
    ("Kinder & Schule", "aus", r"\bkita\b|kindergarten|krippe|\bschule|\bhort\b|musikschule|schulverein"),
    ("Auto & Reise", "aus", r"autohaus|werkstatt|\breifen|\besso\b|\baral\b|\bshell\b|\bjet[- ]tank|totalenergies|\bagip\b|\bomv\b|\btankstelle|deutsche bahn|\bdb vertrieb|logpay|flixbus|\bparken|parkhaus|ladesäule|deutschlandticket|\badac\b"),
    ("Handy & Internet", "aus", r"telekom|vodafone|\bo2\b|telefonica|1&1|1und1|congstar|fraenk|winsim|ewe tel|drillisch"),
    ("Strom & Wasser", "aus", r"tibber|stadtwerke|\be\.?on\b|vattenfall|\benbw\b|\bewe\b|\bgew\b|lichtblick|\bstrom\b|\bgas\b|\bwasser|rundfunk"),
    ("Abos & Medien", "aus", r"netflix|spotify|disney|\bapple\b|itunes|google|youtube|audible|\bdazn\b|openai|chatgpt|anthropic|amazon prime|prime video|canva|microsoft|adobe"),
    ("Versicherung", "aus", r"versicherung|allianz|\bhuk\b|\bergo\b|\baxa\b|debeka|signal iduna|continentale|\bvgh\b|\blvm\b|\bdevk\b"),
    ("Freizeit", "aus", r"schwimmbad|\bkino|museum|theater|fitness|\bsport|eventim|\bzoo\b|aquarium"),
    ("Einkaufen", "aus", r"amazon|amzn|kleinanzeigen|\bebay|zalando|\bikea\b|\botto\b|decathlon|media ?markt|saturn|\bobi\b|bauhaus|hornbach|thalia|\baction\b|\btedi\b|\bkik\b|\bh&m\b"),
    ("Essen gehen", "aus", r"restaurant|pizz|\bcaf[eé]\b|bäcker|baecker|mcdonald|burger|\bkfc\b|subway|lieferando|\bwolt\b|imbiss|döner|doener"),
    ("Gesundheit", "aus", r"apotheke|\barzt|praxis|klinik|optik|\bzahn|fielmann|krankenkasse"),
    ("Bargeld", "aus", r"bargeld|geldautomat|\batm\b|auszahlung"),
    ("Steuern & Gebühren", "aus", r"finanzamt|finanzkasse|kapitalertragsteuer|solid\.-zuschlag|bundeskasse|rathaus|gebühr|kfz-steuer|bürgeramt|abrechnung entgelt"),
)]
RHYTHMEN = (("monatlich", 1, 26, 35, 3), ("vierteljährlich", 3, 84, 98, 2), ("halbjährlich", 6, 175, 192, 2), ("jährlich", 12, 350, 380, 2))
MONATE = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"]


# ---------- verschlüsselt speichern ----------
class _Blob(ctypes.Structure):
    _fields_ = [("n", ctypes.c_uint32), ("p", ctypes.POINTER(ctypes.c_char))]


def _dpapi(daten, zu):
    puffer = ctypes.create_string_buffer(daten, len(daten))
    ein, aus = _Blob(len(daten), ctypes.cast(puffer, ctypes.POINTER(ctypes.c_char))), _Blob()
    rufe = ctypes.windll.crypt32.CryptProtectData if zu else ctypes.windll.crypt32.CryptUnprotectData
    if not rufe(ctypes.byref(ein), None, None, None, None, 1, ctypes.byref(aus)):       # 1 = nie ein Fenster zeigen
        raise OSError("DPAPI")
    try:
        return ctypes.string_at(aus.p, aus.n)
    finally:
        ctypes.windll.kernel32.LocalFree(ctypes.cast(aus.p, ctypes.c_void_p))


def _laden():
    leer = {"buchungen": [], "konten": {}, "eigene": {}, "budgets": {}, "vertraege": {}, "ziele": [], "ok": [], "amazon": {}, "eigene_zweck": {}, "alle_ok": [], "gemerkt": []}
    if not DATEI.exists():
        return leer
    try:
        return {**leer, **json.loads(_dpapi(DATEI.read_bytes(), False))}       # ältere Dateien kennen neue Fächer noch nicht
    except (OSError, ValueError):
        raise ValueError("Die gespeicherten Finanz-Daten lassen sich nicht lesen. Es wurde nichts verändert.") from None


def _speichern(d):
    tmp = DATEI.with_suffix(".tmp")
    tmp.write_bytes(_dpapi(json.dumps(d, ensure_ascii=False).encode("utf-8"), True))
    tmp.replace(DATEI)


def loeschen(umfang="alles", konto="", von="", bis=""):
    """alles: die ganze Datei. umsaetze: nur Buchungen (wahlweise ein Konto, ein Zeitraum). Zuordnungen, Notizen, Budgets und Ziele bleiben
    und passen wieder, sobald dieselben Umsätze neu eingelesen werden."""
    if umfang == "alles":
        with _lock:
            DATEI.unlink(missing_ok=True)
            DATEI.with_name("finanzen-bauplan.json").unlink(missing_ok=True)
        return {"ok": True}
    if umfang != "umsaetze":
        raise ValueError("Bitte wählen, was gelöscht werden soll.")
    try:
        von = datetime.date.fromisoformat(von).isoformat() if von else "0000"
        bis = datetime.date.fromisoformat(bis).isoformat() if bis else "9999"
    except ValueError:
        raise ValueError("Bitte ein Datum wählen.") from None
    if von > bis:
        raise ValueError("Das erste Datum muss vor dem zweiten liegen.")
    with _lock:
        d = _laden()
        if konto and konto not in d["konten"]:
            raise ValueError("Dieses Konto finde ich nicht mehr.")
        weg = [b for b in d["buchungen"] if (not konto or b["konto"] == konto) and von <= b["tag"] <= bis]
        ids = {id(b) for b in weg}
        d["buchungen"] = [b for b in d["buchungen"] if id(b) not in ids]
        d["gemerkt"] = (d["gemerkt"] + [b for b in weg if b.get("eigen") or b.get("notiz")])[-5000:]
        for kid in [konto] if konto else list(d["konten"]):
            k = d["konten"][kid]
            k["auszuege"] = {q: z for q, z in (k.get("auszuege") or {}).items() if z[1] < von or z[0] > bis}       # lassen sich wieder einlesen
            if not any(b["konto"] == kid for b in d["buchungen"]):
                del d["konten"][kid]
            elif k.get("saldo") and von <= k["saldo"]["tag"] <= bis:
                k["saldo"] = None
        _speichern(d)
    return {"ok": True, "anzahl": len(weg)}


def _wiedererkennen(d, neu):
    """Gelöschte und neu eingelesene Buchungen bekommen ihre einzelne Zuordnung und Notiz zurück."""
    for b in neu:
        for g in d["gemerkt"]:
            if (g["tag"], g["cent"]) == (b["tag"], b["cent"]) and (g["konto"] == b["konto"] or _name(g["wer"]) == _name(b["wer"])):
                _uebernehmen(b, g)
                d["gemerkt"].remove(g)
                break


def _uebernehmen(b, alt):
    b.update({k: alt[k] for k in ("eigen", "notiz") if alt.get(k)})


# ---------- DKB-Datei lesen ----------
_BESTELLUNG = re.compile(r"(?<![\w-])[D\d]\d{2}-\d{7}-\d{7}(?!\d)")
FALSCH = ("Das sieht nicht nach einer Umsatz-Datei oder einem Kontoauszug der DKB aus. Bitte im DKB-Banking im Browser die Umsatzliste öffnen, "
          "auf „Exportieren“ tippen und „CSV“ wählen.")


def cent(text):
    t = re.sub(r"[^\d,.\-−]", "", str(text or "")).replace("−", "-")
    minus, t = t.startswith("-"), t.replace("-", "")
    if "," not in t and re.fullmatch(r"\d+\.\d{1,2}", t):       # „12.50“ meint 12,50 – nicht 1.250
        t = t.replace(".", ",")
    t = t.replace(".", "")
    ganz, _, rest = t.partition(",")
    if not (ganz + rest).isdigit():
        raise ValueError("kein Betrag")
    wert = int(ganz or 0) * 100 + int((rest + "00")[:2])
    return -wert if minus else wert


def euro(c):
    s = f"{abs(c) / 100:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return ("-" if c < 0 else "") + s + " €"


def _tag(text):
    t = str(text or "").strip()
    for form in ("%d.%m.%y", "%d.%m.%Y"):
        try:
            return datetime.datetime.strptime(t, form).date()
        except ValueError:
            pass
    raise ValueError("kein Datum")


def _schluessel(*teile):
    return hashlib.sha256("|".join(str(t) for t in teile).encode("utf-8")).hexdigest()[:16]


def _paare(a, b):
    """Dieselben Buchungen in zwei Listen finden: gleicher Betrag, erst gleicher Tag, dann bis zu vier Tage daneben -> {Platz in a: Platz in b}"""
    nach = {}
    for j, y in enumerate(b):
        nach.setdefault(y["cent"], []).append((datetime.date.fromisoformat(y["tag"]).toordinal(), j))
    zu, weg = {}, set()
    for weit in (0, 1, 2, 3, 4):
        for i, x in enumerate(a):
            if i not in zu:
                t = datetime.date.fromisoformat(x["tag"]).toordinal()
                j = next((j for s, j in nach.get(x["cent"], []) if abs(s - t) == weit and j not in weg), None)
                if j is not None:
                    zu[i] = j
                    weg.add(j)
    return zu


def _konto_id(d, nummer, name, karte, neu, aus_pdf):
    """Dasselbe Konto wiedererkennen, auch wenn CSV und PDF die Nummer verschieden schreiben."""
    eng = re.sub(r"\s+", "", nummer)
    iban = re.match(r"[A-Z]{2}\d{20}", eng)
    eng = iban.group() if iban else eng
    weit = " ".join(eng[i:i + 4] for i in range(0, len(eng), 4))
    for form in (nummer, eng, weit, f"{eng} / {name}", f"{weit} / {name}"):
        if form and _schluessel("konto", form) in d["konten"]:
            return _schluessel("konto", form)
    for kid, konto in d["konten"].items():
        andere = [b for b in d["buchungen"] if b["konto"] == kid and bool(b.get("q")) != aus_pdf]
        if bool(konto.get("karte")) == karte and andere and neu:
            von, bis = max(andere[0]["tag"], min(b["tag"] for b in neu)), min(andere[-1]["tag"], max(b["tag"] for b in neu))
            drin = [b for b in (neu if aus_pdf else andere) if von <= b["tag"] <= bis]
            if len(drin) >= 3 and len(_paare(drin, andere if aus_pdf else neu)) >= 0.8 * len(drin):
                return kid
    return _schluessel("konto", eng or name)


def _einlesen_pdf(roh):
    try:
        a = kontoauszug.lesen(roh)
    except kontoauszug.NichtAufgegangen as e:
        DATEI.with_name("finanzen-bauplan.json").write_text(json.dumps(e.bauplan, ensure_ascii=False), encoding="utf-8")       # ohne Inhalte, nur auf diesem PC
        raise
    von, bis = a["von"].isoformat(), a["bis"].isoformat()
    with _lock:
        d = _laden()
        bekannt = {_name(b["wer"]): b["wer"] for b in d["buchungen"] if not b.get("q")}
        neu = []
        for b in a["buchungen"]:
            gl, ma = kontoauszug.lastschrift(b["text"])
            neu.append({"tag": b["tag"].isoformat(), "cent": b["cent"], "wer": kontoauszug.wer(b, bekannt, _name), "zweck": re.sub(r"\s+", " ", b["text"])[:200],
                        "art": b["art"][:60], "gl": gl[:60], "ma": ma[:60]})
        kid = _konto_id(d, a["nummer"], a["name"], a["karte"], neu, True)
        q = _schluessel("auszug", kid, von, bis, a["anfang"], a["ende"])
        konto = d["konten"].setdefault(kid, {"name": a["name"], "karte": a["karte"], "saldo": None})
        auszuege = konto.setdefault("auszuege", {})
        dazu = []
        if q not in auszuege:
            schon = _paare(neu, [b for b in d["buchungen"] if b["konto"] == kid and b.get("q") in (None, "", q)])
            dazu = [{"konto": kid, "q": q, **b} for i, b in enumerate(neu) if i not in schon]
            _wiedererkennen(d, dazu)
            auszuege[q] = [von, bis]
            d["buchungen"] = sorted(d["buchungen"] + dazu, key=lambda b: b["tag"])
            if (konto.get("saldo") or {}).get("tag", "") < bis:
                konto["saldo"] = {"tag": bis, "cent": a["ende"]}
            _speichern(d)
    return {"neu": len(dazu), "doppelt": len(neu) - len(dazu), "vorgemerkt": 0, "unlesbar": 0, "konto": konto["name"], "von": von, "bis": bis}


def _amazon(roh):
    """Bestellungen aus Amazons Datenauskunft (CSV oder ZIP): {Bestellnummer: [Artikel]} – oder None, wenn es etwas anderes ist."""
    if roh[:4] == b"PK\x03\x04":
        try:
            with zipfile.ZipFile(io.BytesIO(roh)) as z:
                teile = [z.read(i) for i in z.infolist() if i.filename.lower().endswith(".csv") and i.file_size <= 50_000_000][:40]
        except (zipfile.BadZipFile, RuntimeError, NotImplementedError, OSError, zlib.error):
            raise ValueError("Die ZIP-Datei ist beschädigt oder mit einem Passwort geschützt.") from None
    else:
        teile = [roh]
    alle, gefunden = {}, False
    for teil in teile:
        text = teil.decode("utf-8-sig", "replace").replace("\x00", "")
        kopf = text[:5000].split("\n", 1)[0]
        if not re.search(r"order id|bestellnummer", kopf, re.I) or not re.search(r"product name|produktname", kopf, re.I):
            continue
        gefunden, je = True, {}
        try:
            for z in csv.DictReader(io.StringIO(text), delimiter=";" if kopf.count(";") > kopf.count(",") else ","):
                z = {str(k).strip().lower(): v for k, v in z.items() if isinstance(v, str)}
                nr, was = z.get("order id") or z.get("bestellnummer") or "", z.get("product name") or z.get("produktname") or ""
                if _BESTELLUNG.fullmatch(nr.strip()) and was.strip():
                    je.setdefault(nr.strip(), []).append(re.sub(r"\s+", " ", was).strip()[:120])
        except csv.Error:
            raise ValueError("Die Amazon-Datei lässt sich nicht lesen.") from None
        alle.update(je)
    if roh[:4] == b"PK\x03\x04" and not gefunden:
        raise ValueError("In dieser ZIP-Datei sind keine Amazon-Bestellungen. Gesucht wird eine Datei mit „OrderHistory“ im Namen.")
    return alle if gefunden else None


def _einlesen_amazon(bestellungen):
    with _lock:
        d = _laden()
        d["amazon"].update(bestellungen)
        _speichern(d)
    passt = sum(1 for b in d["buchungen"] if any(n in d["amazon"] for n in _BESTELLUNG.findall(b["zweck"])))
    return {"neu": 0, "doppelt": 0, "vorgemerkt": 0, "unlesbar": 0, "konto": "Amazon", "amazon": len(bestellungen), "zugeordnet": passt}


def ist_bankdatei(text):
    """Umsatzliste, Kontoauszug oder Bestell-Liste? So etwas darf nie an ein Gehirn im Internet gehen."""
    t = str(text or "")
    anfang = t[:6000]
    return bool((re.search(r"Betrag \((€|EUR)\)", anfang) and re.search(r"Buchungsdatum|Buchungstag|Belegdatum", anfang))
                or (re.search(r"\border id\b", anfang, re.I) and re.search(r"total owed", anfang, re.I))
                or (re.search(r"kontoauszug", anfang, re.I) and re.search(r"\bIBAN\b|kontonummer", anfang, re.I) and re.search(r"kontostand|\bsaldo\b", t, re.I)))


def einlesen(name, roh):
    """Umsatz-Datei (CSV) oder Kontoauszug (PDF) übernehmen. Überschneiden sich zwei Dateien, zählt jede Buchung nur einmal."""
    if b"%PDF-" in roh[:1024]:
        return _einlesen_pdf(roh)
    bestellungen = _amazon(roh)
    if bestellungen is not None:
        return _einlesen_amazon(bestellungen)
    try:
        text = roh.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = roh.decode("cp1252", "replace")
    try:
        zeilen = list(csv.reader(io.StringIO(text.replace("\x00", "")), delimiter=";"))
    except csv.Error:
        raise ValueError(FALSCH) from None
    kopf_nr = next((i for i, z in enumerate(zeilen[:30]) if any(s.strip().startswith("Betrag (") for s in z)), None)
    if kopf_nr is None:
        raise ValueError(FALSCH)
    kopf = {s.strip(): i for i, s in enumerate(zeilen[kopf_nr])}
    spalte = lambda *namen: next((kopf[n] for n in namen if n in kopf), None)
    s_tag, s_betrag = spalte("Buchungsdatum", "Buchungstag", "Belegdatum"), spalte("Betrag (€)", "Betrag (EUR)")
    s_von, s_an = spalte("Zahlungspflichtige*r"), spalte("Zahlungsempfänger*in")
    s_wer = spalte("Auftraggeber / Begünstigter", "Beschreibung")
    if s_tag is None or s_betrag is None or (s_wer is None and (s_von is None or s_an is None)):
        raise ValueError(FALSCH)
    s_zweck, s_art, s_status = spalte("Verwendungszweck"), spalte("Umsatztyp", "Buchungstext"), spalte("Status")
    s_gl, s_ma = spalte("Gläubiger-ID"), spalte("Mandatsreferenz")
    karte = "Belegdatum" in kopf
    konto, nummer, saldo = "Kreditkarte" if karte else "Girokonto", "", None
    for i, z in enumerate(zeilen[:kopf_nr]):
        erste = (z[0] if z else "").strip()
        m = re.search(r"(?:Kontostand|Saldo) vom ([\d.]+)", erste)
        if m and len(z) > 1:
            try:
                saldo = {"tag": _tag(m.group(1)).isoformat(), "cent": cent(z[1])}
            except ValueError:
                pass
        elif i == 0 and len(z) > 1:
            nummer = z[1].strip()
            konto = nummer if karte or erste.rstrip(":") in ("Kontonummer", "Konto") else erste or konto
    if karte and "debit" in konto.lower():
        raise ValueError("Das sind die Umsätze der Debitkarte. Bei der DKB stehen sie schon beim Girokonto und würden sonst doppelt "
                         "zählen. Bitte nur das Girokonto exportieren.")
    if re.search(r"\d{6}", konto):                       # nie eine Kontonummer als Namen zeigen
        konto = "Kreditkarte" if karte else "Girokonto"
    neu, unlesbar, vorgemerkt = [], 0, 0
    for z in zeilen[kopf_nr + 1:]:
        if not any(s.strip() for s in z):
            continue
        hol = lambda i: re.sub(r"\s+", " ", z[i]).strip() if i is not None and i < len(z) else ""
        if "vorgemerkt" in hol(s_status).lower():
            vorgemerkt += 1
            continue
        try:
            tag, betrag = _tag(hol(s_tag)), cent(hol(s_betrag))
        except ValueError:
            unlesbar += 1
            continue
        wer = hol(s_wer) if s_wer is not None else hol(s_von if betrag > 0 else s_an)
        neu.append({"tag": tag.isoformat(), "cent": betrag, "wer": (wer or hol(s_art) or "Unbekannt")[:120],
                    "zweck": hol(s_zweck)[:200], "art": hol(s_art)[:60], "gl": hol(s_gl)[:60], "ma": hol(s_ma)[:60]})
    if not neu and unlesbar:
        raise ValueError(FALSCH)
    fingerabdruck = lambda b: (b["konto"], b["tag"], b["cent"], b["wer"], b["zweck"])
    with _lock:
        d = _laden()
        kid = _schluessel("konto", nummer or konto)
        if kid not in d["konten"]:
            kid = _konto_id(d, nummer, konto, karte, neu, False)
        neu = [{"konto": kid, **b} for b in neu]
        da = {}
        for b in d["buchungen"]:
            da[fingerabdruck(b)] = da.get(fingerabdruck(b), 0) + 1
        dazu = []
        for b in neu:                                    # zwei gleiche Käufe am selben Tag bleiben zwei
            if da.get(fingerabdruck(b), 0) > 0:
                da[fingerabdruck(b)] -= 1
            else:
                dazu.append(b)
        aus_pdf = [b for b in d["buchungen"] if b["konto"] == kid and b.get("q")]
        _wiedererkennen(d, dazu)
        paare = _paare(dazu, aus_pdf)
        for i, j in paare.items():
            _uebernehmen(dazu[i], aus_pdf[j])
        ersetzt = {id(aus_pdf[j]) for j in paare.values()}          # die CSV kennt Namen und Mandat genauer als das PDF
        d["buchungen"] = sorted([b for b in d["buchungen"] if id(b) not in ersetzt] + dazu, key=lambda b: b["tag"])
        alt = d["konten"].get(kid) or {}
        if not saldo or (alt.get("saldo") or {}).get("tag", "") > saldo["tag"]:
            saldo = alt.get("saldo")
        d["konten"][kid] = {**alt, "name": konto, "karte": karte, "saldo": saldo}
        _speichern(d)
    return {"neu": len(dazu) - len(ersetzt), "doppelt": len(neu) - len(dazu) + len(ersetzt), "vorgemerkt": vorgemerkt, "unlesbar": unlesbar, "konto": konto}


# ---------- auswerten ----------
def _name(wer):
    return re.sub(r"[^a-zäöüß&]+", " ", wer.lower()).strip() or wer.lower()


def _haendler(b):
    """Bei PayPal steht der echte Händler im Verwendungszweck: „…/. Händler, Ihr Einkauf bei Händler“."""
    if "paypal" not in f"{b['wer']} {b['zweck']}".lower():
        return None
    m = re.search(r"(?:^|[\s/])\.\s*([^,]{2,60}?)\s*,\s*Ihr\s*Einkauf\s*bei", b["zweck"], re.I) or re.search(r"Ihr\s*Einkauf\s*bei\s+([^,]{2,60})", b["zweck"], re.I)
    return f"{m.group(1).strip()} (PayPal)" if m and re.search(r"[^\W\d_]{2}", m.group(1)) else None


def _einkauf(d, b):
    """Zum Anzeigen und Auswerten: Händler statt „PayPal“ und die Artikel einer Amazon-Bestellung. Gespeichert bleibt, was die Bank schrieb."""
    out = dict(b)
    haendler = _haendler(b)
    if haendler:
        out.update(wer=haendler, bank=b["wer"], gl="", ma="")          # alle PayPal-Käufe haben dasselbe Mandat, sind aber nicht derselbe Vertrag
    kauf = [a for n in dict.fromkeys(_BESTELLUNG.findall(b["zweck"])) for a in d["amazon"].get(n, [])]
    if kauf:
        out["kauf"] = kauf[:20]
    return out


def _bestellungen(b):
    return list(dict.fromkeys(_BESTELLUNG.findall(b["zweck"]))) if re.search(r"amazon|amzn|prime video|audible", f"{b['wer']} {b['zweck']}", re.I) else []


_OHNE_ZWECK = re.compile(r"amazon|amzn|paypal|klarna|\bvisa\b|debit|kreditkarte|girocard|kartenzahlung|lastschrift|geldautomat", re.I)
_FUELLWORT = {"sepa", "überweisung", "ueberweisung", "dauerauftrag", "echtzeit", "gutschrift", "datum", "uhr", "tan", "iban", "bic", "eref", "svwz", "kref", "abwa", "abwe",
              "notprovided", "vom", "von", "für", "fuer", "und", "the", "verwendungszweck", "internet", "euro"} | {m.lower() for m in MONATE} | {m[:3].lower() for m in MONATE} | {"maerz"}


def _zweck(b):
    """Worum ging es bei dieser Überweisung? „Miete Januar 2027“ -> „Miete“. Bei Karten, Lastschriften und Online-Käufen leer: dort sagt der Name genug."""
    if b["gl"] or b.get("bank") or _OHNE_ZWECK.search(f"{b['wer']} {b['zweck']} {b['art']}"):
        return ""
    name, out = set(_name(b["wer"]).split()), []
    for w in re.sub(r"\b(?:EREF|KREF|MREF|SVWZ|ABWA|ABWE|IBAN|BIC)\+", " ", b["zweck"]).split():
        w = w.strip(".,;:/()-+*\"'")
        if len(w) >= 3 and not re.search(r"\d", w) and re.search(r"[^\W\d_]{3}", w) and w.lower() not in _FUELLWORT and w.lower() not in name and w not in out:
            out.append(w)
    return " ".join(out[:3])


def _zweck_schluessel(b):
    z = _zweck(b)
    return f"{_name(b['wer'])}|{z.lower()}" if z else ""


def _kategorie(d, b, mit_karte):
    if b.get("eigen") or _zweck_schluessel(b) in d["eigene_zweck"]:
        return b.get("eigen") or d["eigene_zweck"][_zweck_schluessel(b)]
    eigen = d["eigene"].get(_name(b["wer"]))
    if eigen:
        return eigen
    text = f"{b['wer']} | {b['zweck']} | {b['art']}"
    if mit_karte and re.search(r"kreditkarten?-?abrechnung", text, re.I):
        return "Umbuchung"                               # die einzelnen Käufe stehen schon in der Karten-Datei
    richtung = "ein" if b["cent"] > 0 else "aus"
    for kat, r, muster in REGELN:
        if r in ("", richtung) and muster.search(text):
            return kat
    if b.get("bank") and _name(b["bank"]) in d["eigene"]:
        return d["eigene"][_name(b["bank"])]
    return "Sonstige Einnahmen" if b["cent"] > 0 else "Sonstiges"


def _plus_monate(tag, n):
    y, m = divmod(tag.month - 1 + n, 12)
    y, m = tag.year + y, m + 1
    return datetime.date(y, m, min(tag.day, calendar.monthrange(y, m)[1]))


def _rhythmus(liste, spielraum):
    """Kommen diese Zahlungen regelmäßig und in ähnlicher Höhe? -> (Name, Monate) oder None"""
    if len(liste) < 2:
        return None
    mitte = statistics.median(abs(b["cent"]) for b in liste)
    if any(abs(abs(b["cent"]) - mitte) > mitte * spielraum for b in liste):
        return None
    tage = [datetime.date.fromisoformat(b["tag"]) for b in liste]
    abstand = [(b - a).days for a, b in zip(tage, tage[1:])]
    for name, monate, von, bis, mind in RHYTHMEN:
        if len(liste) >= mind and sum(von <= x <= bis for x in abstand) >= 0.7 * len(abstand):
            if len(liste) == 2 and not liste[-1]["gl"]:       # zwei Zahlungen sind nur bei einer Lastschrift ein Beleg
                continue
            return name, monate
    return None


def _regelmaessig(d, buchungen, ein):
    """Gesucht wird in den letzten 13 Monaten, für jährliche Verträge in den letzten 26. Noch Älteres sagt nichts über heute."""
    if not buchungen:
        return []
    letzter_tag = datetime.date.fromisoformat(buchungen[-1]["tag"])
    out = []
    for tage in (400, 800):
        ab = (letzter_tag - datetime.timedelta(days=tage)).isoformat()
        da = {v["id"] for v in out}
        namen = {v["name"] for v in out}
        out += [v for v in _regelmaessig_in(d, [b for b in buchungen if b["tag"] >= ab], ein, letzter_tag)
                if tage == 400 or (v["monate"] >= 6 and v["id"] not in da and v["name"] not in namen)]
    return sorted(out, key=lambda v: (not v["aktiv"], -v["pro_monat"]))


def _regelmaessig_in(d, buchungen, ein, letzter_tag):
    gruppen = {}
    gleich = lambda b: (b["gl"], b["ma"]) if b["gl"] and b["ma"] else (_name(b["wer"]),)
    zu = {_name(b["wer"]): gleich(b) for b in buchungen if not b.get("q")}      # Buchungen aus dem PDF gehören zum selben Vertrag wie die aus der CSV
    for b in buchungen:
        if (b["cent"] > 0) != ein or b["kat"] in KEIN_VERTRAG:
            continue
        gruppen.setdefault(zu.get(_name(b["wer"]), gleich(b)) if b.get("q") else gleich(b), []).append(b)
    out = []
    for key, liste in gruppen.items():
        teile = [(key, liste, _rhythmus(liste, 0.4 if ein else 0.25))]
        if not teile[0][2]:                              # mehrere Abos über einen Zahlungsdienst: nach Betrag trennen
            nach = {}
            for b in liste:
                nach.setdefault(b["cent"], []).append(b)
            teile = [(key + (c,), l, _rhythmus(l, 0)) for c, l in nach.items() if len(l) >= 3]
        for k, l, r in teile:
            if not r:
                continue
            vid = _schluessel("vertrag", *k)
            eigen = d["vertraege"].get(vid) or {}
            if eigen.get("weg"):
                continue
            zuletzt = datetime.date.fromisoformat(l[-1]["tag"])
            jetzt = abs(l[-1]["cent"])
            davor = next((abs(b["cent"]) for b in reversed(l[-4:]) if abs(b["cent"]) != jetzt), None)
            naechste = _plus_monate(zuletzt, r[1])
            out.append({"id": vid, "name": l[-1]["wer"], "kategorie": l[-1]["kat"], "cent": jetzt, "rhythmus": r[0], "monate": r[1],
                        "pro_monat": round(jetzt / r[1]), "zuletzt": l[-1]["tag"], "naechste": naechste.isoformat(),
                        "aktiv": naechste + datetime.timedelta(days=12) >= letzter_tag, "frist": eigen.get("frist", ""),
                        "vorher": davor if davor and davor < jetzt and not ein else None, "mandat": l[-1]["ma"]})
    return out


def _faellig(posten, nach, bis):
    """(Tag, Posten) für jede erwartete Zahlung nach `nach` bis einschließlich `bis`."""
    for p in posten:
        if p["aktiv"]:
            tag, n = datetime.date.fromisoformat(p["naechste"]), 1
            start = datetime.date.fromisoformat(p["zuletzt"])
            while tag <= bis:
                if tag > nach:
                    yield tag, p
                n += 1
                tag = _plus_monate(start, p["monate"] * n)


def _eigene_konten(d, b):
    """Geld, das nur von einem eigenen Konto aufs andere ging, ist weder Einnahme noch Ausgabe.
    Zeichen dafür: gleicher Betrag, höchstens drei Tage Abstand und ein gemeinsamer Name auf beiden Seiten."""
    if len(d["konten"]) < 2:
        return
    woerter = lambda x: {w for w in _name(f"{x['wer']} {x['zweck']}").split() if len(w) >= 4}
    spar, ein = {kid for kid, k in d["konten"].items() if _sparkonto(k)}, {}
    for x in b:                                          # ein Sparkonto zahlt nur ans eigene Konto aus
        if x["konto"] in spar and x["kat"] in ("Sonstiges", "Sonstige Einnahmen", "Bargeld") and not x.get("eigen") and _zweck_schluessel(x) not in d["eigene_zweck"]:
            x["kat"] = "Umbuchung"
    for x in b:
        if x["cent"] > 0 and (x["kat"] not in NICHT_GEZAEHLT or x["konto"] in spar):
            ein.setdefault(x["cent"], []).append(x)
    for x in b:
        if x["cent"] >= 0 or -x["cent"] not in ein:
            continue
        tag = datetime.date.fromisoformat(x["tag"])
        for y in ein[-x["cent"]]:
            if y["konto"] != x["konto"] and abs((datetime.date.fromisoformat(y["tag"]) - tag).days) <= 3 and woerter(x) & woerter(y):
                for z in (x, y):
                    if _name(z["wer"]) not in d["eigene"] and not z.get("eigen") and _zweck_schluessel(z) not in d["eigene_zweck"]:       # was der Nutzer selbst zugeordnet hat, bleibt
                        z["kat"] = "Umbuchung"
                ein[-x["cent"]].remove(y)
                break


def _alles(heute):
    d = _laden()
    karten = {k for k, v in d["konten"].items() if v.get("karte")}
    monate = {x["tag"][:7] for x in d["buchungen"] if x["konto"] in karten}            # nur hier sind die einzelnen Käufe bekannt
    davor = lambda t: _plus_monate(datetime.date.fromisoformat(t[:7] + "-01"), -1).isoformat()[:7]
    b = [dict(x, kat=_kategorie(d, x, bool(monate) and (x["tag"][:7] in monate or davor(x["tag"]) in monate))) for x in (_einkauf(d, y) for y in d["buchungen"])]
    _eigene_konten(d, b)
    je = {}
    for x in b:                                          # gleicht sich alles, entscheidet die Reihenfolge
        kern = (x["konto"], x["tag"], x["cent"], x["wer"], x["zweck"])
        je[kern] = je.get(kern, 0) + 1
        x["id"] = _schluessel("buchung", *kern, je[kern])
    return d, b, _regelmaessig(d, b, False), _regelmaessig(d, b, True)


def _sparkonto(k):
    return bool(re.search(r"tagesgeld|festgeld|sparkonto", k["name"], re.I))


def _konten(d):
    out = []
    for kid, k in d["konten"].items():
        tage = [b["tag"] for b in d["buchungen"] if b["konto"] == kid]
        out.append({"id": kid, "name": k["name"], "sparen": _sparkonto(k), "cent": (k.get("saldo") or {}).get("cent"), "tag": (k.get("saldo") or {}).get("tag", ""),
                    "anzahl": len(tage), "von": min(tage, default=""), "bis": max(tage, default="")})
    for name in {k["name"] for k in out}:                 # zwei Girokonten unterscheidbar machen, ohne die Kontonummer zu zeigen
        gleiche = sorted((k for k in out if k["name"] == name), key=lambda k: (-k["anzahl"], k["id"]))
        for i, k in enumerate(gleiche if len(gleiche) > 1 else [], 1):
            k["name"] = f"{name} {i}"
    return sorted(out, key=lambda k: (k["sparen"], k["name"]))


def _kontostand(d, sparen=False):
    """Geld für den Alltag. Was auf Sparkonten liegt, ist nicht „frei“ und zählt nur mit sparen=True."""
    salden = [k["saldo"] for k in d["konten"].values() if k.get("saldo") and (sparen or not _sparkonto(k))]
    neuester = max((datetime.date.fromisoformat(s["tag"]) for s in salden), default=None)
    salden = [s for s in salden if (neuester - datetime.date.fromisoformat(s["tag"])).days <= 62]       # ein Stand von 2024 gehört nicht zu heute
    return (sum(s["cent"] for s in salden), max(s["tag"] for s in salden)) if salden else (None, "")


def _offen(d, vertraege, heute):
    _, vom = _kontostand(d)
    ab = datetime.date.fromisoformat(vom) if vom else heute
    ende = heute.replace(day=calendar.monthrange(heute.year, heute.month)[1])
    return sum(p["cent"] for _, p in _faellig(vertraege, ab, ende))


def _hinweise(d, b, vertraege, vorschau, budgets, monat, heute):
    """Was der Nutzer wissen sollte – höchstens acht, das Wichtigste zuerst. Mit „Passt so“ verschwindet ein Hinweis für immer."""
    out = []
    def dazu(art, text, *schluessel, zeige=()):
        hid = _schluessel(art, *schluessel)
        if hid not in d["ok"]:
            out.append({"id": hid, "art": art, "text": text, "buchungen": [_ansehen(d, x) for x in zeige]})
    bis = datetime.date.fromisoformat(b[-1]["tag"])
    lang = lambda s: f"{datetime.date.fromisoformat(s):%d.%m.%Y}"
    if vorschau:
        tief = min(vorschau, key=lambda x: x["cent"])
        if tief["cent"] < 0:
            dazu("minus", f"Dein Konto könnte am {lang(tief['tag'])} ins Minus rutschen, auf etwa {euro(tief['cent'])}.", tief["tag"][:7])
    for v in vertraege:
        if v["aktiv"] and v["frist"]:
            rest = (datetime.date.fromisoformat(v["frist"]) - heute).days
            if 0 <= rest <= 45:
                dazu("frist", f"{v['name']}: Du kannst nur noch bis {lang(v['frist'])} kündigen.", v["id"], v["frist"])
    ab = (bis - datetime.timedelta(days=60)).isoformat()
    gruppen = {}
    for x in b:
        if x["cent"] < 0 and x["kat"] not in NICHT_GEZAEHLT:
            gruppen.setdefault((_name(x["wer"]), _zweck(x).lower()), []).append(x)       # Miete nicht mit Taschengeld vergleichen
    for (name, _), liste in gruppen.items():
        gleich = {}
        for x in liste:
            gleich.setdefault(x["cent"], []).append(x)
        for c, l in gleich.items():
            paare = [(x, y) for x, y in zip(l, l[1:]) if (datetime.date.fromisoformat(y["tag"]) - datetime.date.fromisoformat(x["tag"])).days <= 3
                     and not (_bestellungen(x) and _bestellungen(y) and not set(_bestellungen(x)) & set(_bestellungen(y)))]      # zwei verschiedene Bestellungen
            if c <= -500 and len(paare) == 1 and paare[0][1]["tag"] >= ab and paare[0][1]["kat"] != "Bargeld":
                x, y = paare[0]
                wann = f"am {lang(x['tag'])}" if x["tag"] == y["tag"] else f"am {lang(x['tag'])} und am {lang(y['tag'])}"
                dazu("doppelt", f"{y['wer']} hat zweimal {euro(-c)} abgebucht, {wann}. Stimmt das?", name, c, x["tag"], y["tag"], zeige=(x, y))
        for i, x in enumerate(liste):
            if i >= 5 and x["tag"] >= ab:
                mitte = statistics.median(-y["cent"] for y in liste[:i])
                if -x["cent"] > 2.5 * mitte and -x["cent"] - mitte >= 3000:
                    dazu("hoch", f"{x['wer']}: {euro(-x['cent'])} am {lang(x['tag'])} ist viel mehr als sonst (meist etwa {euro(round(mitte))}).", name, x["tag"], x["cent"], zeige=(x,))
    for x in b:
        if x["cent"] < 0 and x["tag"] >= ab and re.search(r"rücklastschrift|ruecklastschrift|mahngebühr|überziehung", f"{x['wer']} {x['zweck']} {x['art']}", re.I):
            dazu("bank", f"Am {lang(x['tag'])} kostete eine Rücklastschrift, Mahnung oder Überziehung {euro(-x['cent'])}.", x["tag"], x["cent"], zeige=(x,))
    for v in vertraege:
        if v["aktiv"] and v["vorher"]:
            dazu("teurer", f"{v['name']} ist teurer geworden: {euro(v['cent'])} statt {euro(v['vorher'])}.", v["id"], v["cent"])
    if monat == heute.isoformat()[:7]:
        for x in budgets:
            if x["benutzt"] >= 0.9 * x["grenze"]:
                dazu("budget", f"Budget {x['kategorie']}: {euro(x['benutzt'])} von {euro(x['grenze'])} sind ausgegeben.", x["kategorie"], monat, x["benutzt"] > x["grenze"])
    return out[:8]


def _verlauf(b, heute, giro=""):
    """Einnahmen und Ausgaben je Monat. teil = der Monat ist nicht vollständig."""
    je = {}
    for x in b:
        m = je.setdefault(x["tag"][:7], {"monat": x["tag"][:7], "ein": 0, "aus": 0})
        if x["kat"] not in NICHT_GEZAEHLT:
            m["ein" if x["cent"] > 0 else "aus"] += abs(x["cent"])
    erster, letzter = b[0]["tag"], b[-1]["tag"]
    for k, m in je.items():
        m["teil"] = k < giro[:7] or (k == erster[:7] and int(erster[8:]) > 5) or k == heute.isoformat()[:7] or (k == letzter[:7] and int(letzter[8:]) < 25)
    return [je[k] for k in sorted(je)]


def _luecken(d):
    """Zeiträume zwischen den Kontoauszügen, für die nichts eingelesen ist."""
    out = []
    for kid, k in d["konten"].items():
        if k.get("karte") or not k.get("auszuege"):
            continue
        csv_tage = [b["tag"] for b in d["buchungen"] if b["konto"] == kid and not b.get("q")]
        zeiten = sorted([list(z) for z in k["auszuege"].values()] + ([[csv_tage[0], csv_tage[-1]]] if csv_tage else []))
        ende = zeiten[0][1]
        for von, bis in zeiten[1:]:
            if (datetime.date.fromisoformat(von) - datetime.date.fromisoformat(ende)).days > 7:
                out.append(f"{datetime.date.fromisoformat(ende):%d.%m.%Y} bis {datetime.date.fromisoformat(von):%d.%m.%Y}")
            ende = max(ende, bis)
    return out


def _jahre(verlauf):
    je = {}
    for m in verlauf:
        j = je.setdefault(m["monat"][:4], {"jahr": m["monat"][:4], "ein": 0, "aus": 0, "monate": 0})
        j["ein"] += m["ein"]
        j["aus"] += m["aus"]
        j["monate"] += 1
    return [je[j] for j in sorted(je, reverse=True)]


def _spenden(b):
    jahre = {}
    for x in b:
        if x["kat"] == "Spenden & Gemeinde" and x["cent"] < 0:
            w = jahre.setdefault(x["tag"][:4], {}).setdefault(_name(x["wer"]), {"name": x["wer"], "cent": 0, "anzahl": 0})
            w["cent"] -= x["cent"]
            w["anzahl"] += 1
    return [{"jahr": j, "cent": sum(w["cent"] for w in l.values()), "wer": sorted(l.values(), key=lambda w: -w["cent"])} for j, l in sorted(jahre.items(), reverse=True)]


def _ansehen(d, x):
    """Alles, was zu einer Buchung bekannt ist – damit man erkennt, wofür sie war."""
    konto = d["konten"].get(x["konto"]) or {}
    return {"id": x["id"], "notiz": x.get("notiz", ""), "bestellung": _bestellungen(x), "zweck_name": _zweck(x), "einzeln": bool(x.get("eigen")), "tag": x["tag"], "wer": x["wer"], "zweck": x["zweck"], "cent": x["cent"], "kat": x["kat"], "kauf": x.get("kauf", []), "art": x["art"],
            "bank": x.get("bank", ""), "konto": konto.get("name", ""), "auszug": (konto.get("auszuege") or {}).get(x.get("q"), [])}


def _alte_sammler(d, b):
    """Namen, bei denen früher eine Antwort für ganz verschiedene Überweisungen galt. Dort lohnt sich ein zweiter Blick."""
    je = {}
    for x in b:
        n = _name(x["wer"])
        if x["cent"] < 0 and n in d["eigene"] and n not in d["alle_ok"] and not x.get("eigen") and _zweck_schluessel(x) not in d["eigene_zweck"]:
            je.setdefault(n, set()).add(_zweck(x).lower())
    return {n for n, z in je.items() if len(z) >= 2}


def _unsortiert(d, b):
    je, alt = {}, _alte_sammler(d, b)
    for x in reversed(b):
        frei = not x.get("eigen") and _zweck_schluessel(x) not in d["eigene_zweck"]
        if frei and x["cent"] < 0 and (x["kat"] == "Sonstiges" or _name(x["wer"]) in alt):
            w = je.setdefault(_name(x["wer"]), {"wer": x["wer"], "anzahl": 0, "cent": 0, "buchungen": [], "bisher": d["eigene"].get(_name(x["wer"]), ""), "gruppen": {}})
            z = _zweck(x)
            g = w["gruppen"].setdefault(z.lower(), {"name": z, "anzahl": 0, "cent": 0, "id": x["id"]})
            g["anzahl"] += 1
            g["cent"] -= x["cent"]
            if len(w["buchungen"]) < 12:
                w["buchungen"].append(_ansehen(d, x))
            w["anzahl"] += 1
            w["cent"] -= x["cent"]
    for w in je.values():
        w["gruppen"] = sorted(w["gruppen"].values(), key=lambda g: -g["cent"])[:12]
    return sorted(je.values(), key=lambda w: -w["cent"])[:10]


def _kaeufe(d, b):
    """Amazon-Käufe der letzten 90 Tage, bei denen noch niemand gesagt hat, was es war."""
    ab = (datetime.date.fromisoformat(b[-1]["tag"]) - datetime.timedelta(days=90)).isoformat()
    return [_ansehen(d, x) for x in reversed(b) if x["tag"] >= ab and x["cent"] < 0 and _bestellungen(x) and not x.get("eigen") and not x.get("notiz")][:8]


def _haus(d, b):
    l = [x for x in reversed(b) if x["kat"] == "Hauskauf"]
    return {"cent": -sum(x["cent"] for x in l), "buchungen": [_ansehen(d, x) for x in l[:40]]}


def _gemerkt(d):
    out = [{"id": "n" + _schluessel("name", n), "wer": n, "zweck": "", "kategorie": k} for n, k in d["eigene"].items()]
    out += [{"id": "z" + _schluessel("zweck", s), "wer": s.split("|")[0], "zweck": s.split("|")[1], "kategorie": k} for s, k in d["eigene_zweck"].items()]
    return sorted(out, key=lambda x: (x["wer"], x["zweck"]))


def _kommend(vertraege, eingaenge, heute, tage=42):
    out = [{"tag": t.isoformat(), "name": p["name"], "cent": z * p["cent"]} for liste, z in ((vertraege, -1), (eingaenge, 1))
           for t, p in _faellig(liste, heute, heute + datetime.timedelta(days=tage))]
    return sorted(out, key=lambda x: (x["tag"], x["cent"]))


def _ziele(d, heute):
    out = []
    for z in d["ziele"]:
        monate = None
        if z.get("bis"):
            bis = datetime.date.fromisoformat(z["bis"])
            monate = max(1, (bis.year - heute.year) * 12 + bis.month - heute.month)
        rest = max(0, z["ziel"] - z["gespart"])
        out.append({**z, "pro_monat": -(-rest // monate) if monate else None})
    return out


def stand(monat=None, heute=None):
    heute = heute or datetime.date.today()
    with _lock:
        d, b, vertraege, eingaenge = _alles(heute)
    if not b:
        return {"leer": True, "kategorien_liste": AUSGABEN + NICHT_GEZAEHLT, "budget_liste": AUSGABEN}
    monate = sorted({x["tag"][:7] for x in b}, reverse=True)
    monat = monat if monat in monate else monate[0]
    im = [x for x in b if x["tag"].startswith(monat) and x["kat"] not in NICHT_GEZAEHLT]
    je = {}
    for x in im:
        if x["cent"] < 0:
            je[x["kat"]] = je.get(x["kat"], 0) - x["cent"]
    geld, vom = _kontostand(d)
    offen = _offen(d, vertraege, heute)
    vorschau = []
    if geld is not None:
        start = datetime.date.fromisoformat(vom)
        ende = start + datetime.timedelta(days=30)
        fest = {v["name"] for v in vertraege}
        ab = max(start - datetime.timedelta(days=90), datetime.date.fromisoformat(b[0]["tag"]))
        alltag = sum(-x["cent"] for x in b if x["cent"] < 0 and x["kat"] not in NICHT_GEZAEHLT and x["wer"] not in fest
                     and ab.isoformat() <= x["tag"] <= vom) / max(1, (start - ab).days + 1)
        bewegung = {}
        for liste, zeichen in ((vertraege, -1), (eingaenge, 1)):
            for tag, p in _faellig(liste, start, ende):
                bewegung[tag] = bewegung.get(tag, 0) + zeichen * p["cent"]
        summe = geld
        for i in range(31):
            tag = start + datetime.timedelta(days=i)
            summe += bewegung.get(tag, 0) - (alltag if i else 0)
            vorschau.append({"tag": tag.isoformat(), "cent": round(summe)})
    girokonten = {k for k, v in d["konten"].items() if not v.get("karte") and not _sparkonto(v)}
    verlauf_alle = _verlauf(b, heute, next((x["tag"] for x in b if x["konto"] in girokonten), ""))
    verlauf = verlauf_alle[-12:]
    voll = [m for m in verlauf if not m["teil"]]
    ein_voll = sum(m["ein"] for m in voll)
    zurueck = _plus_monate(datetime.date.fromisoformat(monat + "-01"), -12).isoformat()[:7]
    davor = {m["monat"] for m in verlauf_alle if not m["teil"] and zurueck <= m["monat"] < monat}
    davor = set(sorted(davor)[-6:])
    ueblich = {}
    for x in b:
        if x["cent"] < 0 and x["tag"][:7] in davor:
            ueblich[x["kat"]] = ueblich.get(x["kat"], 0) - x["cent"]
    frei = None if geld is None else geld - offen
    tage = calendar.monthrange(heute.year, heute.month)[1] - heute.day + 1
    frisch = bool(vom) and (heute - datetime.date.fromisoformat(vom)).days <= 7
    budgets = [{"kategorie": k, "grenze": g, "benutzt": je.get(k, 0)} for k, g in d["budgets"].items()]
    return {"leer": False, "monat": monat, "hinweise": _hinweise(d, b, vertraege, vorschau, budgets, monat, heute), "verlauf": verlauf, "verlauf_alle": verlauf_alle,
            "jahre": _jahre(verlauf_alle), "luecken": _luecken(d),
            "sparquote": round(100 * (ein_voll - sum(m["aus"] for m in voll)) / ein_voll) if ein_voll else None,
            "pro_tag": frei // tage if frisch and frei and frei > 0 else None, "kommend": _kommend(vertraege, eingaenge, heute),
            "ziele": _ziele(d, heute), "spenden": _spenden(b), "unsortiert": _unsortiert(d, b), "kaeufe": _kaeufe(d, b), "haus": _haus(d, b), "gemerkt": _gemerkt(d),
            "konten": _konten(d), "zusammen": _kontostand(d, True)[0], "budget_liste": AUSGABEN, "monate": monate, "von": b[0]["tag"], "bis": b[-1]["tag"], "alt_tage": (heute - datetime.date.fromisoformat(b[-1]["tag"])).days,
            "einnahmen": sum(x["cent"] for x in im if x["cent"] > 0), "ausgaben": sum(je.values()),
            "kategorien": [{"name": k, "cent": c, "schnitt": round(ueblich.get(k, 0) / len(davor)) if davor else None} for k, c in sorted(je.items(), key=lambda x: -x[1])],
            "kontostand": geld, "kontostand_vom": vom, "offen": offen, "frei": frei,
            "vertraege": [{k: v[k] for k in ("id", "name", "kategorie", "cent", "rhythmus", "pro_monat", "naechste", "aktiv", "frist", "vorher")} for v in vertraege],
            "fix_pro_monat": sum(v["pro_monat"] for v in vertraege if v["aktiv"]),
            "budgets": budgets,
            "vorschau": vorschau, "kategorien_liste": AUSGABEN + NICHT_GEZAEHLT,
            "buchungen": [_ansehen(d, x)
                          for x in reversed(b) if x["tag"].startswith(monat)][:600]}


# ---------- einstellen ----------
def _gespeicherte(bid):
    """-> (Daten, gespeicherte Buchung, angezeigte Buchung)"""
    d, b, _, _ = _alles(datetime.date.today())
    nr = next((i for i, x in enumerate(b) if x["id"] == bid), None)
    if nr is None:
        raise ValueError("Diese Buchung finde ich nicht mehr.")
    return d, d["buchungen"][nr], b[nr]


def kategorie_setzen(wer, kategorie, umfang="alle", bid=""):
    """umfang: „nur“ diese Buchung, alle mit demselben „zweck“ oder „alle“ mit diesem Namen. Das Genauere gilt immer zuerst. Leere Kategorie = zurücknehmen."""
    if kategorie and kategorie not in AUSGABEN + NICHT_GEZAEHLT:
        raise ValueError("Diese Kategorie gibt es nicht.")
    if umfang not in ("nur", "zweck", "alle"):
        raise ValueError("Bitte wählen, wofür das gelten soll.")
    with _lock:
        if umfang == "alle":
            d, fach, schluessel = _laden(), "eigene", _name(str(wer)[:120])
            d["alle_ok"] = sorted({*d["alle_ok"], schluessel})
        else:
            d, roh, b = _gespeicherte(str(bid))
            fach, schluessel = "eigene_zweck", _zweck_schluessel(b)
            if umfang == "nur" or not schluessel:
                roh["eigen"] = kategorie
                fach = ""
            else:
                roh.pop("eigen", None)
        if fach and kategorie:
            d[fach][schluessel] = kategorie
        elif fach:
            d[fach].pop(schluessel, None)
        _speichern(d)
    return {"ok": True}


def zuordnung_weg(zid):
    with _lock:
        d = _laden()
        d["eigene"] = {n: k for n, k in d["eigene"].items() if "n" + _schluessel("name", n) != zid}
        d["eigene_zweck"] = {s: k for s, k in d["eigene_zweck"].items() if "z" + _schluessel("zweck", s) != zid}
        _speichern(d)
    return {"ok": True}


def notiz_setzen(bid, text):
    """Was war das? Der Nutzer schreibt es selbst dazu, zum Beispiel nach einem Blick in die Amazon-Bestellung."""
    with _lock:
        d, roh, _ = _gespeicherte(str(bid))
        roh["notiz"] = re.sub(r"\s+", " ", str(text or "")).strip()[:120]
        _speichern(d)
    return {"ok": True}


def budget_setzen(kategorie, betrag):
    if kategorie not in AUSGABEN:
        raise ValueError("Diese Kategorie gibt es nicht.")
    try:
        grenze = abs(cent(betrag)) if str(betrag or "").strip() else 0
    except ValueError:
        raise ValueError("Bitte einen Betrag eintragen, zum Beispiel 300.") from None
    with _lock:
        d = _laden()
        d["budgets"].pop(kategorie, None)
        if grenze:
            d["budgets"][kategorie] = grenze
        _speichern(d)
    return {"ok": True}


def hinweis_ok(hid):
    with _lock:
        d = _laden()
        d["ok"] = (d["ok"] + [str(hid)[:40]])[-500:]
        _speichern(d)
    return {"ok": True}


def ziel_setzen(was):
    name, bis = str(was.get("name") or "").strip()[:60], str(was.get("bis") or "").strip()
    if not name:
        raise ValueError("Wofür möchtest du sparen? Bitte einen Namen eintragen.")
    try:
        ziel, gespart = cent(was.get("ziel")), abs(cent(was["gespart"])) if str(was.get("gespart") or "").strip() else 0
    except ValueError:
        ziel = gespart = 0
    if ziel <= 0:
        raise ValueError("Bitte einen Betrag eintragen, zum Beispiel 1200.")
    try:
        bis = datetime.date.fromisoformat(bis).isoformat() if bis else ""
    except ValueError:
        raise ValueError("Bitte ein Datum wählen.") from None
    with _lock:
        d = _laden()
        d["ziele"].append({"id": _schluessel("ziel", name, len(d["ziele"]), datetime.datetime.now()), "name": name, "ziel": ziel, "gespart": gespart, "bis": bis})
        _speichern(d)
    return {"ok": True}


def ziel_dazu(zid, betrag):
    try:
        plus = cent(betrag)
    except ValueError:
        raise ValueError("Bitte einen Betrag eintragen, zum Beispiel 50.") from None
    with _lock:
        d = _laden()
        for z in d["ziele"]:
            if z["id"] == zid:
                z["gespart"] = max(0, z["gespart"] + plus)
        _speichern(d)
    return {"ok": True}


def ziel_weg(zid):
    with _lock:
        d = _laden()
        d["ziele"] = [z for z in d["ziele"] if z["id"] != zid]
        _speichern(d)
    return {"ok": True}


def export(art, jahr, heute=None):
    """Tabelle für Excel: alle Umsätze oder nur die Spenden eines Jahres."""
    jahr = str(jahr or "")
    if not re.fullmatch(r"20\d\d", jahr) or art not in ("umsaetze", "spenden"):
        raise ValueError("Bitte ein Jahr wählen.")
    _, b, _, _ = _alles(heute or datetime.date.today())
    sicher = lambda s: "'" + s if s[:1] in "=+-@\t" else s              # sonst könnte Excel fremden Text als Formel ausführen
    aus = io.StringIO()
    w = csv.writer(aus, delimiter=";", lineterminator="\r\n")
    w.writerow(["Datum", "Empfänger oder Absender", "Verwendungszweck", "Kategorie", "Betrag in Euro"])
    for x in b:
        if x["tag"].startswith(jahr) and (art == "umsaetze" or (x["kat"] == "Spenden & Gemeinde" and x["cent"] < 0)):
            w.writerow([f"{datetime.date.fromisoformat(x['tag']):%d.%m.%Y}", sicher(x["wer"]), sicher(x["zweck"]), x["kat"], f"{x['cent'] / 100:.2f}".replace(".", ",")])
    return {"name": f"{'Spenden' if art == 'spenden' else 'Umsaetze'}-{jahr}.csv", "text": "\ufeff" + aus.getvalue()}


def _vertrag(vid, heute):
    d, _, vertraege, _ = _alles(heute)
    v = next((x for x in vertraege if x["id"] == vid), None)
    if not v:
        raise ValueError("Diesen Vertrag finde ich nicht mehr.")
    return v


def vertrag_setzen(vid, was):
    with _lock:
        d = _laden()
        eigen = d["vertraege"].setdefault(str(vid)[:40], {})
        if "frist" in was:
            frist = str(was["frist"] or "").strip()
            try:
                eigen["frist"] = datetime.date.fromisoformat(frist).isoformat() if frist else ""
            except ValueError:
                raise ValueError("Bitte ein Datum wählen.") from None
        if "weg" in was:
            eigen["weg"] = bool(was["weg"])
        _speichern(d)
    return {"ok": True}


def kuendigung(vid, heute=None):
    heute = heute or datetime.date.today()
    v = _vertrag(vid, heute)
    nummer = v["mandat"] or "[steht auf deiner Rechnung]"
    return {"name": v["name"], "text": f"""[Dein Name]
[Deine Straße und Hausnummer]
[Postleitzahl und Ort]

An
{v['name']}
[Anschrift oder E-Mail-Adresse des Anbieters]

{heute:%d.%m.%Y}

Kündigung meines Vertrags
Kunden- oder Vertragsnummer: [bitte eintragen]
SEPA-Mandatsreferenz: {nummer}

Guten Tag,

hiermit kündige ich den oben genannten Vertrag fristgerecht zum nächstmöglichen Zeitpunkt.

Bitte bestätigen Sie mir die Kündigung und das Datum, an dem der Vertrag endet, schriftlich. Eine erteilte Einzugsermächtigung widerrufe ich zum Vertragsende.

Mit freundlichen Grüßen

[Dein Name]"""}


def erinnerung(vid, heute=None):
    """Link, der Google Kalender mit dem Termin 14 Tage vor der Frist öffnet (ohne Beträge)."""
    heute = heute or datetime.date.today()
    v = _vertrag(vid, heute)
    if not v["frist"]:
        raise ValueError("Trag zuerst ein, bis wann du kündigen musst.")
    frist = datetime.date.fromisoformat(v["frist"])
    tag = max(frist - datetime.timedelta(days=14), heute + datetime.timedelta(days=1))
    return {"link": termine.link(f"Kündigungsfrist: {v['name']}", tag, tag + datetime.timedelta(days=1), True, "",
                                 f"Kündigen bis spätestens {frist:%d.%m.%Y}. In Watson unter „Finanzen“ liegt das Schreiben bereit.")}


# ---------- Fragen im Gespräch: ohne KI beantworten ----------
_WORTE = {"essen": "Lebensmittel", "lebensmitteln": "Lebensmittel", "einkäufe": "Lebensmittel", "supermarkt": "Lebensmittel", "miete": "Wohnen", "strom": "Strom & Wasser",
          "internet": "Handy & Internet", "handy": "Handy & Internet", "telefon": "Handy & Internet", "versicherungen": "Versicherung", "abos": "Abos & Medien",
          "auto": "Auto & Reise", "tanken": "Auto & Reise", "benzin": "Auto & Reise", "spenden": "Spenden & Gemeinde", "restaurants": "Essen gehen", "kinder": "Kinder & Schule"}


def _zeitraum(t, heute):
    """-> (von, bis, Name) als ISO-Tage"""
    def monat(y, m):
        return f"{y}-{m:02}-01", f"{y}-{m:02}-31", f"{MONATE[m - 1]} {y}"
    if re.search(r"(letzt|vorig|vergangen)\w* monat", t):
        v = heute.replace(day=1) - datetime.timedelta(days=1)
        return monat(v.year, v.month)
    jahr = re.search(r"\b(20\d\d)\b", t)
    for i, name in enumerate(MONATE):
        if re.search(rf"\b{name.lower()}\b", t):
            y = int(jahr.group(1)) if jahr else heute.year - (i + 1 > heute.month)
            return monat(y, i + 1)
    y = int(jahr.group(1)) if jahr else heute.year if re.search(r"dieses jahr|in diesem jahr", t) else \
        heute.year - 1 if re.search(r"(letzt|vorig|vergangen)\w* jahr", t) else None
    return (f"{y}-01-01", f"{y}-12-31", f"Jahr {y}") if y else monat(heute.year, heute.month)


def schnellantwort(frage, heute=None):
    """Fertige Antwort auf eine Frage zum eigenen Geld – oder None, wenn die Frage etwas anderes meint."""
    heute = heute or datetime.date.today()
    t = re.sub(r"[?!.]+$", "", str(frage or "").lower().strip())
    if len(t) > 160 or not re.search(r"\b(ich|wir|mir|uns|mein\w*|unser\w*)\b", t):
        return None
    aus = re.search(r"\b(wie ?viel|was)\b.*\b(ausgegeben|bezahlt|gezahlt)\b", t)
    ein = re.search(r"\bwie ?viel\b.*\b(verdient|eingenommen)\b", t)
    geld = re.search(r"\bkontostand\b|\bwie ?viel geld (habe|haben) (ich|wir)\b", t) and not aus
    vertrag = re.fullmatch(r"(bitte )?(welche|zeig\w*|was sind|liste)\b.*\b(verträge|abos|fixkosten)( (habe|haben|laufen)( ich| wir)?)?( an| auf)?", t)
    spende = re.search(r"\bwie ?viel\b.*\bgespendet\b", t)
    sparen = re.fullmatch(r"(wo|wie|was) (kann|könnte|können) (ich|wir) (geld |noch |etwas |mehr )*(ein)?sparen", t)
    kommt = re.search(r"\b(welche|was)\b.*\b(abbuchungen|zahlungen)\b.*\b(kommen|kommt|stehen)\b", t)
    doppelt = re.search(r"\b(doppelt|zweimal) abgebucht\b", t)
    if not (aus or ein or geld or vertrag or spende or sparen or kommt or doppelt):
        return None
    try:
        d, b, vertraege, eingaenge = _alles(heute)
    except ValueError as e:
        return str(e)
    if not b:
        return "Ich habe noch keine Umsätze von dir. Öffne „Finanzen“ und lies dort deine Umsatz-Datei von der DKB ein."
    if doppelt:
        h = [x["text"] for x in _hinweise(d, b, vertraege, [], [], "", heute) if x["art"] == "doppelt"]
        return "Das ist mir aufgefallen:\n\n" + "\n".join("- " + x for x in h) if h else "In den letzten 60 Tagen ist mir nichts Doppeltes aufgefallen."
    if kommt:
        k = [x for x in _kommend(vertraege, eingaenge, heute, 31) if x["cent"] < 0]
        if not k:
            return "Ich erkenne noch keine regelmäßigen Abbuchungen."
        return "In den nächsten 31 Tagen erwarte ich etwa:\n\n" + "\n".join(
            f"- **{x['tag'][8:]}.{x['tag'][5:7]}.** {x['name']}: {euro(-x['cent'])}" for x in k) + f"\n\nZusammen **{euro(-sum(x['cent'] for x in k))}**."
    if sparen:
        abos = [v for v in vertraege if v["aktiv"] and v["kategorie"] in ("Abos & Medien", "Handy & Internet", "Versicherung", "Freizeit", "Strom & Wasser")][:6]
        if not abos:
            return "Ich erkenne noch keine Verträge, bei denen sich ein Blick lohnt. Dafür brauche ich meist drei Monate Umsätze."
        return "Bei diesen Verträgen lohnt sich ein Blick. Brauchst du sie noch, oder geht es günstiger?\n\n" + "\n".join(
            f"- **{v['name']}:** {euro(v['pro_monat'] * 12)} im Jahr" + (f", zuletzt teurer geworden (vorher {euro(v['vorher'])})" if v["vorher"] else "") for v in abos) + \
            "\n\nKündigungen schreibe ich dir unter „Finanzen“, „Verträge“."
    if geld:
        summe, vom = _kontostand(d)
        if summe is None:
            return "In deiner Umsatz-Datei stand kein Kontostand."
        offen = _offen(d, vertraege, heute)
        a = f"Dein Kontostand war am {datetime.date.fromisoformat(vom):%d.%m.%Y}: **{euro(summe)}**."
        return a + (f"\n\nBis Monatsende werden voraussichtlich noch {euro(offen)} abgebucht. Dann bleiben **{euro(summe - offen)}**." if offen else "")
    if vertrag:
        aktiv = [v for v in vertraege if v["aktiv"]]
        if "abos" in t:
            aktiv = [v for v in aktiv if v["kategorie"] == "Abos & Medien"] or aktiv
        if not aktiv:
            return "In deinen Umsätzen habe ich noch keine regelmäßigen Verträge erkannt. Dafür brauche ich meist drei Monate."
        return "Diese laufenden Verträge erkenne ich:\n\n" + "\n".join(f"- **{v['name']}:** {euro(v['cent'])} {v['rhythmus']}" for v in aktiv) + \
            f"\n\nZusammen etwa **{euro(sum(v['pro_monat'] for v in aktiv))} im Monat**."
    von, bis, wann = _zeitraum(t, heute)
    im = [x for x in b if von <= x["tag"] <= bis and x["kat"] not in NICHT_GEZAEHLT]
    hinweis = ""
    if von < b[0]["tag"]:
        hinweis = f"\n\nMeine Umsätze beginnen erst am {datetime.date.fromisoformat(b[0]['tag']):%d.%m.%Y}."
    if min(bis, heute.isoformat()) > b[-1]["tag"]:
        hinweis += f"\n\nDie letzte eingelesene Buchung ist vom {datetime.date.fromisoformat(b[-1]['tag']):%d.%m.%Y}."
    if spende:
        weg = [x for x in im if x["kat"] == "Spenden & Gemeinde" and x["cent"] < 0]
        return f"Spenden im {wann}: **{euro(-sum(x['cent'] for x in weg))}** ({len(weg)} Buchung{'' if len(weg) == 1 else 'en'})." + hinweis
    if ein:
        return f"Eingänge im {wann}: **{euro(sum(x['cent'] for x in im if x['cent'] > 0))}**." + hinweis
    wofuer = re.search(r"\b(?:für|bei|an)\s+(?!diese|letzte)(.+?)\s+(?:ausgegeben|bezahlt|gezahlt)", t)
    weg = [x for x in im if x["cent"] < 0]
    worin = ""
    if wofuer:
        s = re.sub(r"\b(im|in|diesen|diesem|letzten|letztes|dieses|monat|jahr|20\d\d|insgesamt|" + "|".join(m.lower() for m in MONATE) + r")\b", " ", wofuer.group(1))
        s = re.sub(r"^((der|die|das|den|dem|unsere?n?|meine?n?)\s+)+", "", re.sub(r"\s+", " ", s).strip())
        kat = _WORTE.get(s) or next((k for k in AUSGABEN if k.lower() == s or s in k.lower().split(" & ")), None)
        weg = [x for x in weg if (x["kat"] == kat if kat else s in x["wer"].lower())]
        worin = f" für {kat}" if kat else f" bei „{s}“"
    return f"Ausgaben{worin} im {wann}: **{euro(-sum(x['cent'] for x in weg))}** ({len(weg)} Buchung{'' if len(weg) == 1 else 'en'})." + hinweis

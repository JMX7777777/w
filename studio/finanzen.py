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
import functools
import hashlib
import io
import json
import re
import shutil
import statistics
import threading
import zipfile
import zlib

import kontoauszug
import finanzen_worte
import hypothek
import pfade
import termine

DATEI = pfade.DATEN / "finanzen.dat"
_lock = threading.RLock()
PLATZHALTER = "🔒 Finanz-Antwort: nur im Moment der Frage angezeigt. Beträge speichert Watson nicht im Gespräch."

AUSGABEN = ["Wohnen", "Lebensmittel", "Strom & Wasser", "Handy & Internet", "Versicherung", "Abos & Medien", "Auto & Reise", "Einkaufen",
            "Essen gehen", "Haushalt", "Geschenke", "Freizeit", "Gesundheit", "Kinder & Schule", "Spenden & Gemeinde", "Kredite", "Bargeld", "Steuern & Gebühren", "Sonstiges"]
NICHT_GEZAEHLT = ["Umbuchung", "Sparen", "Hauskauf"]          # Hauskauf steht in einer eigenen Karte, sonst wäre kein Monat mehr vergleichbar
EINKOMMEN = ["Gehalt", "Kindergeld", "Lohnersatz"]            # nur das sind Einnahmen; jeder andere Eingang zählt nie von allein
KEIN_GELD_ZURUECK = ("Erstattung", "Zinsen", "Andere Eingänge")  # Eingänge, die keine Ausgabe senken
SPARBANKEN = {"30520000", "30520037"}                            # Renault Bank direkt: nur Tages- und Festgeld, kein Girokonto
ANDERES = "Andere Eingänge"
EINGANG_KURZ = [*EINKOMMEN, "Umbuchung", "Sparen", "Gesundheit", "Erstattung", ANDERES]      # nur danach wird gefragt
EINTRAEGE = [*EINKOMMEN, *NICHT_GEZAEHLT, "Erstattung", ANDERES]      # stehen auch in der Auswahl; löschen nimmt sie nur aus der Liste
ANZEIGE = {"Lohnersatz": "Elterngeld, Arbeitslosengeld", "Umbuchung": "Eigenes Konto", "Erstattung": "Geld zurück", "Hauskauf": "Hauskauf und Nebenkosten", ANDERES: "Anderes Geld"}
KEIN_VERTRAG = {"Lebensmittel", "Essen gehen", "Bargeld", *NICHT_GEZAEHLT}

# (Kategorie, Richtung: "ein"/"aus"/"" = beide, Muster) – die erste passende Regel gilt
REGELN = [(k, r, re.compile(m, re.I)) for k, r, m in (
    ("Hauskauf", "aus", r"grunderwerb|\bnotar|grundbuch|\bmakler|immobilienkauf|hauskauf|kaufpreis"),
    ("Lohnersatz", "ein", r"arbeitslosengeld|elterngeld|krankengeld|mutterschaftsgeld|kurzarbeitergeld"),
    ("Kindergeld", "ein", r"familienkasse|kindergeld|bundesagentur.{0,20}famil"),
    ("Lohnersatz", "ein", r"bundesagentur f(?:ü|ue)r arbeit"),
    ("Gesundheit", "ein", r"\bbeihilfe|kranken-? ?versicherung|krankenkasse"),       # Arztkosten, die zurückkommen
    ("Sparen", "ein", r"bauspar"),                                # eigenes Erspartes, kein Einkommen
    ("Zinsen", "ein", r"\bzinsen\b|habenzins"),
    ("Sparen", "", r"trade republic|scalable capital|union investment|deka(?:bank| invest)|\bdws\b|baader bank|flatex|smartbroker|wertpapier|\bdepot\b|etf[- ]?spar|fondsspar|sparplan"),
    ("Umbuchung", "", r"umbuchung|übertrag\b|uebertrag\b|eigenes konto|tagesgeld|ausgleich kreditkarte"),
    ("Erstattung", "ein", r"erstattung|rückzahlung|rueckzahlung|gutschrift retoure|finanzamt|finanzkasse|\bfa [a-zäöü]{3,}"),
    ("Gehalt", "ein", r"\bgehalt|\blohn|\bbezüge|\bbezuege|\brente\b|salary"),
    ("Spenden & Gemeinde", "aus", r"\bspende|\bzehnt|kirche\b|church|missions|freie evangelische|christliche"),
    ("Wohnen", "aus", r"\bmiete\b|hausgeld|nebenkosten|hausverwaltung|wohnungsbau|wohnbau"),
    ("Kredite", "aus", r"\bkredit(?!karte)|\bdarlehen|ratenzahlung|\bklarna rate|finanzierung"),
    ("Auto & Reise", "aus", r"tankstelle|\btankst"),               # vor den Supermärkten: „Edeka Tankstelle“
    ("Lebensmittel", "aus", r"\brewe\b|\bedeka\b|\baldi\b|\blidl\b|\bpenny\b|\bnetto\b|kaufland|\bnorma\b|\btegut\b|alnatura|\bcombi\b|famila|\bdm\b|dm-drogerie|rossmann"),
    ("Kinder & Schule", "aus", r"\bkita\b|kindergarten|krippe|\bschule|\bhort\b|musikschule|schulverein"),
    ("Auto & Reise", "aus", r"autohaus|werkstatt|\breifen|\besso\b|\baral\b|\bshell\b|\bjet[- ]tank|totalenergies|\bagip\b|\bomv\b|\btankstelle|deutsche bahn|\bdb vertrieb|logpay|flixbus|\bparken|parkhaus|ladesäule|deutschlandticket|\badac\b"),
    ("Handy & Internet", "aus", r"telekom|vodafone|\bo2\b|telefonica|1&1|1und1|congstar|fraenk|winsim|ewe tel|drillisch"),
    ("Strom & Wasser", "aus", r"tibber|stadtwerke|\be\.?on\b|vattenfall|\benbw\b|\bewe\b|\bgew\b|lichtblick|\bstrom\b|\bgas\b|\bwasser|rundfunk"),
    ("Abos & Medien", "aus", r"netflix|spotify|disney|\bapple\b|itunes|google|youtube|audible|\bdazn\b|openai|chatgpt|anthropic|amazon prime|prime video|canva|microsoft|adobe"),
    ("Versicherung", "aus", r"versicherung|allianz|\bhuk\b|\bergo\b|\baxa\b|debeka|signal iduna|continentale|\bvgh\b|\blvm\b|\bdevk\b"),
    ("Freizeit", "aus", r"schwimmbad|\bkino|museum|theater|fitness|\bsport|eventim|\bzoo\b|aquarium"),
    ("Einkaufen", "aus", r"amazon|amzn|kleinanzeigen|\bebay|zalando|\botto\b|decathlon|media ?markt|saturn|thalia|\bkik\b|\bh&m\b"),
    ("Essen gehen", "aus", r"restaurant|pizz|\bcaf[eé]\b|bäcker|baecker|mcdonald|burger|\bkfc\b|subway|lieferando|\bwolt\b|imbiss|döner|doener"),
    ("Gesundheit", "aus", r"apotheke|\barzt|(?:haus|kinder|frauen|fach|augen|haut|tier)(?<!tier)arzt|ärztliche|praxis|\blabor\b|\bmvz\b|\bpvs\b|psychotherap|klinik|optik|\bzahn|fielmann|krankenkasse"),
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
    leer = {"buchungen": [], "konten": {}, "eigene": {}, "budgets": {}, "vertraege": {}, "ziele": [], "ok": [], "amazon": {}, "eigene_zweck": {}, "alle_ok": [], "gemerkt": [], "paypal": [], "geprueft": {}, "eigene_ein": {}, "haushalt": [], "liste_weg": [], "gruppen_neu": [], "gruppen_name": {}, "gruppen_weg": {}, "kredite": [], "hauswert": 0}
    if not DATEI.exists():
        return leer
    try:
        return {**leer, **json.loads(_dpapi(DATEI.read_bytes(), False))}       # ältere Dateien kennen neue Fächer noch nicht
    except (OSError, ValueError):
        raise ValueError("Die gespeicherten Finanz-Daten lassen sich nicht lesen. Es wurde nichts verändert.") from None


_schritt = {"nr": 0, "davor": None}


def mit_zurueck(tat, *was):
    """Führt eine Zuordnung aus und merkt sich den Stand davor, damit ein falscher Tipp sich zurücknehmen lässt."""
    with _lock:
        davor = _laden()
        r = tat(*was)
        _schritt["davor"] = davor
        return {**(r if isinstance(r, dict) else {"ok": True}), "zurueck": _schritt["nr"]}


def zurueck(nr):
    with _lock:
        if _schritt["davor"] is None or nr != _schritt["nr"]:            # seitdem ist etwas Neueres gespeichert
            raise ValueError("Das lässt sich nicht mehr zurücknehmen.")
        _speichern(_schritt["davor"])
    return {"ok": True}


def _speichern(d):
    _schritt.update(nr=_schritt["nr"] + 1, davor=None)
    if DATEI.exists() and not any(_kopien_ordner().glob(f"tag_{datetime.date.today().isoformat()}_*.dat")):
        try:
            _kopieren("tag")
        except OSError:
            pass                                         # die Tageskopie ist ein Netz, sie hält das Speichern nicht auf
    tmp = DATEI.with_suffix(".tmp")
    tmp.write_bytes(_dpapi(json.dumps(d, ensure_ascii=False).encode("utf-8"), True))
    tmp.replace(DATEI)


# ---------- Papierkorb: verschlüsselte Kopien auf diesem Laptop, 30 Tage lang ----------
KOPIE_TAGE = 30
_KOPIE = re.compile(r"(tag|geloescht)_(20\d\d-\d\d-\d\d)_(\d{6,12})_(\d+)\.dat")


def _kopien_ordner():
    return DATEI.parent / "finanzen-kopien"


def _kopieren(art):
    """Legt den jetzigen Stand als Kopie ab, bevor sich etwas ändert."""
    if not DATEI.exists():
        return
    try:
        anzahl = len(_laden()["buchungen"])
    except ValueError:
        anzahl = 0                                       # unlesbar: trotzdem aufheben
    _kopien_ordner().mkdir(exist_ok=True)
    ziel = _kopien_ordner() / f"{art}_{datetime.datetime.now():%Y-%m-%d_%H%M%S%f}_{anzahl}.dat"
    tmp = ziel.with_suffix(".tmp")
    shutil.copyfile(DATEI, tmp)
    tmp.replace(ziel)


def kopien():
    """Alle Kopien, die neueste zuerst. Was älter als 30 Tage ist, wird dabei endgültig gelöscht."""
    grenze = (datetime.date.today() - datetime.timedelta(KOPIE_TAGE)).isoformat()
    aus = []
    for p in _kopien_ordner().glob("*.dat"):
        m = _KOPIE.fullmatch(p.name)
        if m and m[2] < grenze:
            try:
                p.unlink(missing_ok=True)
            except OSError:
                pass
        elif m:
            aus.append({"id": p.name, "art": m[1], "tag": m[2], "uhr": f"{m[3][:2]}:{m[3][2:4]}", "buchungen": int(m[4]), "_": m[2] + m[3]})
    return [{k: v for k, v in x.items() if k != "_"} for x in sorted(aus, key=lambda x: x["_"], reverse=True)]


def kopie_holen(kid):
    """Holt eine Kopie zurück. Der jetzige Stand kommt vorher selbst in den Papierkorb."""
    with _lock:
        if kid not in [k["id"] for k in kopien()]:
            raise ValueError("Diese Kopie gibt es nicht mehr.")
        try:
            d = json.loads(_dpapi((_kopien_ordner() / kid).read_bytes(), False))
        except (OSError, ValueError):
            raise ValueError("Diese Kopie lässt sich nicht lesen. Es wurde nichts verändert.") from None
        _kopieren("geloescht")
        _speichern(d)
    return {"ok": True, "anzahl": len(d.get("buchungen") or [])}


def kopien_leeren():
    """Papierkorb leeren: endgültig, auf ausdrücklichen Wunsch."""
    with _lock:
        for p in _kopien_ordner().glob("*"):
            p.unlink(missing_ok=True)
    return {"ok": True}


def loeschen(umfang="alles", konto="", von="", bis=""):
    """alles: die ganze Datei. umsaetze: nur Buchungen (wahlweise ein Konto, ein Zeitraum). Zuordnungen, Notizen, Budgets und Ziele bleiben
    und passen wieder, sobald dieselben Umsätze neu eingelesen werden."""
    if umfang == "alles":
        with _lock:
            _kopieren("geloescht")                       # geht das nicht, wird auch nichts gelöscht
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
        if weg:
            _kopieren("geloescht")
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


def _blz(iban):
    """Nur die Bank, nicht die Kontonummer."""
    m = re.fullmatch(r"DE\d{2}(\d{8})\d{10}", re.sub(r"\s", "", iban).upper())
    return m.group(1) if m else ""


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


KREDIT_VIELLEICHT = re.compile(re.escape(kontoauszug.KEIN_AUSZUG) + "|zu viele Seiten")


def _einlesen_pdf(roh):
    try:
        a = kontoauszug.lesen(roh)
    except ValueError as e:
        if gefunden := hypothek.lesen(roh) if KREDIT_VIELLEICHT.search(str(e)) else {}:       # kein Auszug, sondern Vertrag oder Jahresauszug der Hypothek
            return {"neu": 0, "doppelt": 0, "vorgemerkt": 0, "unlesbar": 0, "konto": "", "hypothek": gefunden}
        if not isinstance(e, kontoauszug.NichtAufgegangen):
            raise
        ziel = DATEI.with_name("finanzen-bauplan.json")                         # ohne Inhalte, nur auf diesem PC; die letzten 10 Dateien
        with _lock:
            try:
                alt = json.loads(ziel.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                alt = []
            alt = [x for x in (alt if isinstance(alt, list) else [alt]) if x != e.bauplan]
            ziel.write_text(json.dumps([*alt, e.bauplan][-10:], ensure_ascii=False), encoding="utf-8")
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


# PayPal: Aktivitäten als CSV. Die Spalten heißen je nach Sprache und Jahr etwas anders.
_PP = {"tag": ("datum", "date"), "wer": ("name",), "typ": ("typ", "type", "beschreibung", "description"), "status": ("status",), "waehrung": ("währung", "currency"),
       "brutto": ("brutto", "gross", "betrag", "amount"), "code": ("transaktionscode", "transaction id"), "zu": ("zugehöriger transaktionscode", "reference txn id"),
       "was": ("artikelbezeichnung", "item title", "betreff", "subject"), "ref": ("bankreferenz", "bank reference id", "bank reference"), "hinweis": ("hinweis", "note")}


def _paypal(roh):
    """-> Liste der Käufe aus einer PayPal-Datei, oder None, wenn es etwas anderes ist."""
    try:
        text = roh.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = roh.decode("cp1252", "replace")
    text = text.replace("\x00", "")
    kopf = text[:5000].split("\n", 1)[0].lower()
    if not re.search(r"transaktionscode|transaction id", kopf) or not re.search(r"brutto|gross|betrag|amount", kopf) or not re.search(r"datum|date", kopf):
        return None
    zeilen = []
    try:
        for z in csv.DictReader(io.StringIO(text), delimiter=max(",;\t", key=kopf.count)):
            z = {str(k).strip().lower(): v.strip() for k, v in z.items() if isinstance(v, str)}
            zeilen.append({fach: next((z[n] for n in namen if z.get(n)), "") for fach, namen in _PP.items()})
    except csv.Error:
        raise ValueError("Die PayPal-Datei lässt sich nicht lesen.") from None
    kaeufe, bank = {}, {}
    for z in zeilen:
        try:
            z["cent"], z["tag"] = cent(z["brutto"]), _pp_tag(z["tag"])
        except ValueError:
            continue
        if re.search(r"storn|abgelehnt|denied|cancel|fehlgeschlagen|failed", z["status"], re.I) or not z["code"]:
            continue
        if re.search(r"bankgutschrift|abbuchung|bank deposit|bankkonto|general withdrawal|card deposit|währungsumrechnung|currency conversion|autorisierung|authorization", z["typ"], re.I):
            if z["cent"] and z["waehrung"] in ("", "EUR") and not re.search(r"umrechnung|conversion|autoris|authoriz", z["typ"], re.I):
                bank[z["zu"] or z["code"]] = z
        elif z["cent"] < 0:
            kaeufe[z["code"]] = z
    out = []
    for code, z in kaeufe.items():
        b = bank.get(code) or bank.get(z["zu"]) or {}
        if not b and z["waehrung"] not in ("", "EUR"):
            continue                                     # ohne den Euro-Betrag ist kein Vergleich möglich
        out.append({"code": code, "tag": z["tag"], "cent": -abs(b.get("cent", z["cent"])), "wer": re.sub(r"\s+", " ", z["wer"])[:60],
                    "was": re.sub(r"\s+", " ", z["was"] or z["hinweis"])[:120], "ref": b.get("ref") or z["ref"]})
    return out


def _pp_tag(text):
    try:
        return _tag(text).isoformat()
    except ValueError:
        pass
    for form in ("%d/%m/%Y", "%Y-%m-%d"):
        try:
            return datetime.datetime.strptime(text, form).date().isoformat()
        except ValueError:
            pass
    raise ValueError("kein Datum")


def _einlesen_paypal(kaeufe):
    with _lock:
        d = _laden()
        d["paypal"] = list({k["code"]: k for k in d["paypal"] + kaeufe}.values())
        _speichern(d)
    return {"neu": 0, "doppelt": 0, "vorgemerkt": 0, "unlesbar": 0, "konto": "PayPal", "paypal": len(kaeufe), "zugeordnet": len(_paypal_paare(d))}


def ist_bankdatei(text):
    """Umsatzliste, Kontoauszug oder Bestell-Liste? So etwas darf nie an ein Gehirn im Internet gehen."""
    t = str(text or "")
    anfang = t[:6000]
    return bool((re.search(r"Betrag \((€|EUR)\)", anfang) and re.search(r"Buchungsdatum|Buchungstag|Belegdatum", anfang))
                or (re.search(r"transaktionscode|transaction id", anfang, re.I) and re.search(r"\bbrutto\b|\bgross\b", anfang, re.I))
                or (re.search(r"\border id\b", anfang, re.I) and re.search(r"total owed", anfang, re.I))
                or (re.search(r"kontoauszug", anfang, re.I) and re.search(r"\bIBAN\b|kontonummer", anfang, re.I) and re.search(r"kontostand|\bsaldo\b", t, re.I)))


def einlesen(name, roh):
    """Umsatz-Datei (CSV) oder Kontoauszug (PDF) übernehmen. Überschneiden sich zwei Dateien, zählt jede Buchung nur einmal."""
    if b"%PDF-" in roh[:1024]:
        return _einlesen_pdf(roh)
    bestellungen = _amazon(roh)
    if bestellungen is not None:
        return _einlesen_amazon(bestellungen)
    kaeufe = _paypal(roh)
    if kaeufe is not None:
        return _einlesen_paypal(kaeufe)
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
    s_gl, s_ma, s_iban = spalte("Gläubiger-ID"), spalte("Mandatsreferenz"), spalte("IBAN")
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
                    "zweck": hol(s_zweck)[:200], "art": hol(s_art)[:60], "gl": hol(s_gl)[:60], "ma": hol(s_ma)[:60], "blz": _blz(hol(s_iban))})
    if not neu and unlesbar:
        raise ValueError(FALSCH)
    fingerabdruck = lambda b: (b["konto"], b["tag"], b["cent"], b["wer"], b["zweck"])
    with _lock:
        d = _laden()
        kid = _schluessel("konto", nummer or konto)
        if kid not in d["konten"]:
            kid = _konto_id(d, nummer, konto, karte, neu, False)
        neu = [{"konto": kid, **b} for b in neu]
        da, blz = {}, {fingerabdruck(b): b["blz"] for b in neu if b["blz"]}
        for b in d["buchungen"]:
            da[fingerabdruck(b)] = da.get(fingerabdruck(b), 0) + 1
            if not b.get("blz") and fingerabdruck(b) in blz:
                b["blz"] = blz[fingerabdruck(b)]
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


def _einkauf(d, b, paypal=None):
    """Zum Anzeigen und Auswerten: Händler statt „PayPal“ und die Artikel einer Amazon-Bestellung. Gespeichert bleibt, was die Bank schrieb."""
    out = dict(b)
    haendler = _haendler(b)
    if haendler:
        out.update(wer=haendler, bank=b["wer"], gl="", ma="")          # alle PayPal-Käufe haben dasselbe Mandat, sind aber nicht derselbe Vertrag
    kauf = [a for n in dict.fromkeys(_BESTELLUNG.findall(b["zweck"])) for a in d["amazon"].get(n, [])]
    if kauf:
        out["kauf"] = kauf[:20]
    elif paypal:
        if paypal["wer"]:
            out.update(wer=f"{paypal['wer']} (PayPal)", bank=b["wer"], gl="", ma="")
        if paypal["was"]:
            out["kauf"] = [paypal["was"]]
    return out


_PP_NUMMER = re.compile(r"(?<!\d)\d{13}(?!\d)")


def _pp_nummer(b):
    m = _PP_NUMMER.search(b["zweck"]) if "paypal" in f"{b['wer']} {b.get('bank', '')} {b['zweck']}".lower() else None
    return m.group() if m else ""


def _paypal_paare(d):
    """Welcher PayPal-Kauf gehört zu welcher Abbuchung? Erst über die Nummer, dann über Betrag und Tage – aber nur, wenn es eindeutig ist. -> {Platz der Buchung: Kauf}"""
    if not d["paypal"]:
        return {}
    buchungen = {i: (b, _pp_nummer(b), _name((_haendler(b) or "").removesuffix(" (PayPal)"))) for i, b in enumerate(d["buchungen"]) if b["cent"] < 0 and "paypal" in f"{b['wer']} {b['zweck']}".lower()}
    nummern = {n: i for i, (_, n, _) in buchungen.items() if n}
    zu, offen = {}, []
    for k in d["paypal"]:
        if k["ref"] in nummern and nummern[k["ref"]] not in zu:
            zu[nummern[k["ref"]]] = k
        elif not (k["ref"] and _PP_NUMMER.fullmatch(k["ref"])):
            offen.append(k)
    je = {}
    for i, (b, _, _) in buchungen.items():
        je.setdefault(b["cent"], []).append(i)
    passt = lambda k, i: 0 <= (datetime.date.fromisoformat(buchungen[i][0]["tag"]) - datetime.date.fromisoformat(k["tag"])).days <= 10
    gleich = lambda k, i: bool(buchungen[i][2]) and bool(set(buchungen[i][2].split()) & {w for w in _name(k["wer"]).split() if len(w) > 2}) if k["wer"] else False
    genau = lambda k, i: bool(k["wer"]) and _name(k["wer"]) == buchungen[i][2]
    for regel in (genau, gleich, lambda k, i: not buchungen[i][2] or gleich(k, i)):
        paare = [(k, [i for i in je.get(k["cent"], []) if i not in zu and passt(k, i) and regel(k, i)]) for k in offen]
        wie_oft = {}
        for _, l in paare:
            for i in l:
                wie_oft[i] = wie_oft.get(i, 0) + 1
        for k, l in paare:
            if len(l) == 1 and wie_oft[l[0]] == 1:
                zu[l[0]] = k
        vergeben = {id(k) for k in zu.values()}
        offen = [k for k in offen if id(k) not in vergeben]
    return zu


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


_BALLAST = re.compile(r"\b(?:EREF|KREF|MREF|SVWZ|ABWA|ABWE|IBAN|BIC)\+|,?\s*Ihr\s*Einkauf\s*bei.*|VISA Debitkartenumsatz.*", re.I)


@functools.lru_cache(20000)
def _regel(text, richtung):
    return next((kat for kat, r, muster in REGELN if r in ("", richtung) and muster.search(text)), None)


def _gekauft(b):
    """Was wirklich gekauft wurde, weiß Watson aus der Notiz oder der Artikelliste. Mehrere ganz verschiedene Artikel: lieber nichts behaupten."""
    if b["cent"] > 0:
        return None
    if b.get("notiz"):
        w = finanzen_worte.ware(b["notiz"])
        if w:
            return w[0]
    arten = {w[0] if w else None for w in map(finanzen_worte.ware, b.get("kauf", []))}
    return arten.pop() if len(arten) == 1 else None


_BANK = re.compile(r"sparkasse|volksbank|raiffeisenbank|\bvr[- .]?bank|commerzbank|deutsche bank|postbank|sparda|targobank|santander|hypovereinsbank|landesbank|\bolb\b|rabobank|abn amro|geldmaat|geldautomat|euronet|cardpoint", re.I)


# ---------- Gruppen: gespeichert wird immer die Kennung, der Name steht nur auf dem Bildschirm ----------
def _gruppen(d):
    return [g for g in [*AUSGABEN[:-1], *d["gruppen_neu"], AUSGABEN[-1]] if g not in d["gruppen_weg"]]


def _gruppe(d, kat):
    """Wohin eine gelöschte Gruppe ihre Buchungen gegeben hat."""
    while kat in d["gruppen_weg"]:
        kat = d["gruppen_weg"][kat]
    return kat


def _gname(d, kat):
    return d["gruppen_name"].get(kat) or ANZEIGE.get(kat, kat)


def _liste(d, kats):
    return [k for k in kats if k not in d["liste_weg"] and k not in d["gruppen_weg"]]


def _gruppenname(d, name, fuer=""):
    name = re.sub(r"[\x00-\x1f\s]+", " ", str(name or "")).strip()
    if not name or len(name) > 30:
        raise ValueError("Der Name braucht 1 bis 30 Zeichen.")
    belegt = {_gname(d, g).lower() for g in (*_gruppen(d), *_liste(d, EINTRAEGE)) if g != fuer}
    if name.lower() in belegt:
        raise ValueError(f"„{name}“ gibt es schon.")
    return name


def gruppe_neu(name):
    with _lock:
        d = _laden()
        fest = next((g for g in d["liste_weg"] if str(name or "").strip().lower() in (g.lower(), _gname(d, g).lower())), "")
        if fest:
            _gruppenname(d, _gname(d, fest), fest)
            d["liste_weg"].remove(fest)
            _speichern(d)
            return {"ok": True, "id": fest}
        name = _gruppenname(d, name)
        gid = next((g for g in d["gruppen_weg"] if _gname(d, g).lower() == name.lower()), "")
        if gid:
            del d["gruppen_weg"][gid]                             # gab es schon einmal: mit allen Buchungen zurückholen
        else:
            if len(d["gruppen_neu"]) >= 60:
                raise ValueError("Mehr als 60 eigene Gruppen gehen nicht.")
            nr = 1 + max((int(g.split("-")[1]) for g in d["gruppen_neu"]), default=0)
            gid = f"gruppe-{nr}"
            d["gruppen_neu"].append(gid)
            d["gruppen_name"][gid] = name
        _speichern(d)
    return {"ok": True, "id": gid}


def gruppe_name(gid, name):
    with _lock:
        d = _laden()
        if gid not in _gruppen(d) + EINTRAEGE:
            raise ValueError("Diese Gruppe gibt es nicht mehr.")
        name = _gruppenname(d, name, gid)
        d["gruppen_name"][gid] = name
        _speichern(d)
    return {"ok": True}


def gruppe_weg(gid, nach="Sonstiges"):
    """Löscht eine Gruppe. Ihre Buchungen zählen ab jetzt zur Gruppe `nach`; Zurückholen macht das rückgängig.
    Gehalt, eigenes Konto und Ähnliches verschwinden nur aus der Auswahl, gerechnet wird wie vorher."""
    nach = nach or "Sonstiges"
    with _lock:
        d = _laden()
        if gid in _liste(d, EINTRAEGE):
            d["liste_weg"].append(gid)
            _speichern(d)
            return {"ok": True}
        if gid not in _gruppen(d):
            raise ValueError("Diese Gruppe gibt es nicht mehr.")
        if gid == "Sonstiges":
            raise ValueError(f"„{_gname(d, gid)}“ bleibt, dort landet alles ohne Gruppe.")
        if nach not in _gruppen(d) or nach == gid:
            raise ValueError("Bitte wählen, wohin die Buchungen sollen.")
        benutzt = {*d["eigene"].values(), *d["eigene_zweck"].values(), *d["eigene_ein"].values(), *d["geprueft"].values(), *d["gruppen_weg"].values(), *d["budgets"],
                   *(b.get("eigen") for b in d["buchungen"] + d["gemerkt"])}
        if gid in d["gruppen_neu"] and gid not in benutzt:
            d["gruppen_neu"].remove(gid)
            d["gruppen_name"].pop(gid, None)
        else:
            d["gruppen_weg"][gid] = nach
        _speichern(d)
    return {"ok": True}


def gruppe_zurueck(gid):
    with _lock:
        d = _laden()
        if gid in d["liste_weg"]:
            _gruppenname(d, _gname(d, gid), gid)
            d["liste_weg"].remove(gid)
            _speichern(d)
            return {"ok": True}
        if gid not in d["gruppen_weg"]:
            raise ValueError("Diese Gruppe gibt es schon.")
        d["gruppen_name"][gid] = _gruppenname(d, _gname(d, gid), gid)          # heißt inzwischen eine andere so, sagt Watson es
        del d["gruppen_weg"][gid]
        _speichern(d)
    return {"ok": True}


def _gruppen_stand(d, b=()):
    je = {}
    for x in b:
        je[x["kat"]] = je.get(x["kat"], 0) + 1
    return {"gruppen": [{"id": g, "name": _gname(d, g), "fest": g == "Sonstiges", "anzahl": je.get(g, 0)} for g in _gruppen(d)],
            "gruppen_weg": [{"id": g, "name": _gname(d, g), "nach": _gruppe(d, g)} for g in d["gruppen_weg"]] + [{"id": g, "name": _gname(d, g), "nach": ""} for g in d["liste_weg"]],
            "eintraege": [{"id": g, "name": _gname(d, g)} for g in _liste(d, EINTRAEGE)],
            "namen": {**ANZEIGE, **d["gruppen_name"]}, "kategorien_liste": _gruppen(d) + _liste(d, NICHT_GEZAEHLT), "budget_liste": _gruppen(d)}


def _eigene_person(d, b):
    """Überweisung zwischen eigenen Konten: Es ist ein Sparkonto, oder der Nachname und der Vorname (oder sein Anfangsbuchstabe) stehen vorne im Namen."""
    if b["gl"] or re.search("lastschrift", b["art"], re.I):
        return False
    if b.get("blz") in SPARBANKEN:
        return True
    w = _name(b["wer"]).split()
    for person in d["haushalt"]:
        vor, nach = _name(person).split()[0], _name(person).split()[-1]
        if nach in w and {vor, vor[0]} & set(w[:w.index(nach)]):
            return True
    return False


def _eingang(d, b):
    """Wohin ein Eingang gehört. Was nicht sicher Einkommen ist, heißt „Andere Eingänge“ und zählt nicht."""
    name = _name(b["wer"])
    if name in d["eigene_ein"]:
        return d["eigene_ein"][name]
    regel = _regel(f"{b['wer']} | {b['zweck']} | {b['art']}", "ein")
    if regel:
        return regel
    laden = _gekauft(b) or d["eigene"].get(name) or _regel(b["wer"], "aus") or finanzen_worte.haendler(b["wer"])
    return laden if laden in {*AUSGABEN[:-1], *d["gruppen_neu"]} else ANDERES          # Rücksendung: das Geld senkt die Ausgabe wieder


def _arbeitgeber(d, b):
    """Wer einmal Gehalt gezahlt hat, zahlt auch ohne das Wort „Gehalt“ im Verwendungszweck Gehalt."""
    anfang = lambda x: tuple(_name(x["wer"]).split()[:3])
    chefs = {anfang(x) for x in b if x["cent"] > 0 and x["kat"] == "Gehalt" and _name(x["wer"]) not in d["eigene_ein"]}
    for x in b:
        if x["cent"] > 0 and x["kat"] in (ANDERES, *AUSGABEN) and not x.get("eigen") and not {_name(x["wer"])} & {*d["eigene_ein"], *d["eigene"]} and anfang(x) in chefs:
            x["kat"] = "Gehalt"


def _kategorie(d, b, mit_karte):
    if b.get("eigen") or _zweck_schluessel(b) in d["eigene_zweck"]:
        return b.get("eigen") or d["eigene_zweck"][_zweck_schluessel(b)]
    if not b.get("notiz") and _name(b["wer"]) not in d["eigene"] and d["geprueft"].get(_fragename(b)):
        return d["geprueft"][_fragename(b)]
    if _eigene_person(d, b):
        return "Umbuchung"
    if b["cent"] > 0:
        return _eingang(d, b)
    gekauft = _gekauft(b)
    if gekauft:
        return gekauft
    eigen = d["eigene"].get(_name(b["wer"]))
    if eigen:
        return eigen
    text = f"{b['wer']} | {b['zweck']} | {b['art']}"
    if mit_karte and re.search(r"kreditkarten?-?abrechnung", text, re.I):
        return "Umbuchung"                               # die einzelnen Käufe stehen schon in der Karten-Datei
    richtung = "aus"
    karte = re.search(r"visa|debit|girocard|kartenzahlung", f"{b['zweck']} {b['art']}", re.I)
    if richtung == "aus" and karte and _BANK.search(b["wer"]):
        return "Bargeld"                                # mit der Karte bei einer Bank: das ist der Geldautomat
    regel = _regel(text, richtung)
    if regel and regel != "Einkaufen":
        return regel
    if richtung == "aus":
        ware = finanzen_worte.ware(_BALLAST.sub(" ", b["zweck"]))
        kat = ware[0] if ware else regel or finanzen_worte.haendler(b["wer"]) or finanzen_worte.haendler(re.sub(r"[._]+", " ", b["wer"]))
        if not kat and (karte or b.get("gl") or b.get("bank") or re.search("lastschrift", f"{b['zweck']} {b['art']}", re.I)):
            kat = finanzen_worte.marke(b["wer"])         # nicht bei Überweisungen: Menschen heißen manchmal wie eine Marke
        if kat:
            return kat
    if b.get("bank") and _name(b["bank"]) in d["eigene"]:
        return d["eigene"][_name(b["bank"])]
    return "Sonstiges"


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
        if (b["cent"] > 0) != ein or (b.get("ur", b["kat"]) in KEIN_VERTRAG and not b.get("vermutet")):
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
        if x["konto"] in spar and x["kat"] in ("Sonstiges", ANDERES, "Bargeld") and not x.get("eigen") and _zweck_schluessel(x) not in d["eigene_zweck"]:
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
    paare = _paypal_paare(d)
    davor = lambda t: _plus_monate(datetime.date.fromisoformat(t[:7] + "-01"), -1).isoformat()[:7]
    b = [dict(x, kat=_kategorie(d, x, bool(monate) and (x["tag"][:7] in monate or davor(x["tag"]) in monate))) for x in (_einkauf(d, y, paare.get(i)) for i, y in enumerate(d["buchungen"]))]
    _eigene_konten(d, b)
    _arbeitgeber(d, b)
    for x in b:
        x["ur"] = x["kat"]                                # was es wirklich ist; eine gelöschte Gruppe ändert keine Rechnung
        x["kat"] = _gruppe(d, x["kat"])
    je = {}
    for x in b:                                          # gleicht sich alles, entscheidet die Reihenfolge
        kern = (x["konto"], x["tag"], x["cent"], x["wer"], x["zweck"])
        je[kern] = je.get(kern, 0) + 1
        x["id"] = _schluessel("buchung", *kern, je[kern])
    for g in _vorschlaege(d, b).values():
        if g["kategorie"] not in NICHT_GEZAEHLT:          # Sparen verschwände aus den Ausgaben, das entscheidet der Nutzer
            for x in g["roh"]:
                x.update(kat=g["kategorie"], ur=g["kategorie"], vermutet=True)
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
                dazu("budget", f"Budget {_gname(d, x['kategorie'])}: {euro(x['benutzt'])} von {euro(x['grenze'])} sind ausgegeben.", x["kategorie"], monat, x["benutzt"] > x["grenze"])
    return out[:8]


def _ein(x):
    return x["cent"] if x["kat"] in EINKOMMEN else 0


def _aus(x):
    """Was eine Buchung kostet. Geld, das zurückkommt (Rücksendung, Arztkosten), senkt die Ausgaben wieder."""
    return -x["cent"] if x["kat"] not in (*NICHT_GEZAEHLT, *EINKOMMEN) and (x["cent"] < 0 or x["kat"] not in KEIN_GELD_ZURUECK) else 0


def _arzt(b):
    je = {}
    for x in b:
        if x["ur"] == "Gesundheit":
            j = je.setdefault(x["tag"][:4], {"jahr": x["tag"][:4], "bezahlt": 0, "zurueck": 0})
            j["zurueck" if x["cent"] > 0 else "bezahlt"] += abs(x["cent"])
    return [je[j] for j in sorted(je, reverse=True)]


def _eingaenge_offen(d, b):
    """Eingänge, bei denen nur der Nutzer weiß, was es war. Bis dahin zählen sie nicht als Einnahme."""
    je = {}
    for x in reversed(b):
        if x["cent"] > 0 and x["kat"] == ANDERES and not x.get("eigen") and _zweck_schluessel(x) not in d["eigene_zweck"] and _name(x["wer"]) not in d["eigene_ein"]:
            w = je.setdefault(_name(x["wer"]), {"wer": x["wer"], "anzahl": 0, "cent": 0, "buchungen": []})
            w["anzahl"] += 1
            w["cent"] += x["cent"]
            if len(w["buchungen"]) < 12:
                w["buchungen"].append(_ansehen(d, x))
    return sorted(je.values(), key=lambda w: -w["cent"])[:10]


def eingang_setzen(wer, kategorie):
    """Was Geld von diesem Absender ist. Gilt für alle seine Eingänge, nicht für Zahlungen an ihn."""
    with _lock:
        d = _laden()
        if kategorie not in {*_gruppen(d), *(k for k in EINGANG_KURZ if k not in AUSGABEN)}:
            raise ValueError("Diese Gruppe gibt es nicht.")
        d["eigene_ein"][_name(str(wer)[:120])] = kategorie
        _speichern(d)
    return {"ok": True}


def haushalt_setzen(namen):
    """Wem die eigenen Konten gehören. Überweisungen zwischen ihnen sind weder Einnahme noch Ausgabe."""
    sauber = list(dict.fromkeys(re.sub(r"\s+", " ", str(n)).strip()[:60] for n in (namen if isinstance(namen, list) else []) if str(n).strip()))[:8]
    if any(len(_name(n).split()) < 2 for n in sauber):
        raise ValueError("Bitte Vorname und Nachname eintragen.")
    with _lock:
        d = _laden()
        d["haushalt"] = sauber
        _speichern(d)
    return {"ok": True, "haushalt": sauber}


def _verlauf(b, heute, giro=""):
    """Einnahmen und Ausgaben je Monat. teil = der Monat ist nicht vollständig."""
    je = {}
    for x in b:
        m = je.setdefault(x["tag"][:7], {"monat": x["tag"][:7], "ein": 0, "aus": 0, "haus": 0})
        m["ein"] += _ein(x)
        m["aus"] += _aus(x)
        m["haus"] -= x["cent"] if x["kat"] == "Hauskauf" else 0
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
        j = je.setdefault(m["monat"][:4], {"jahr": m["monat"][:4], "ein": 0, "aus": 0, "haus": 0, "monate": 0})
        j["ein"] += m["ein"]
        j["aus"] += m["aus"]
        j["haus"] += m["haus"]
        j["monate"] += 1
    return [je[j] for j in sorted(je, reverse=True)]


def _spenden(b):
    jahre = {}
    for x in b:
        if x["ur"] == "Spenden & Gemeinde" and x["cent"] < 0:
            w = jahre.setdefault(x["tag"][:4], {}).setdefault(_name(x["wer"]), {"name": x["wer"], "cent": 0, "anzahl": 0})
            w["cent"] -= x["cent"]
            w["anzahl"] += 1
    return [{"jahr": j, "cent": sum(w["cent"] for w in l.values()), "wer": sorted(l.values(), key=lambda w: -w["cent"])} for j, l in sorted(jahre.items(), reverse=True)]


def _ansehen(d, x):
    """Alles, was zu einer Buchung bekannt ist – damit man erkennt, wofür sie war."""
    konto = d["konten"].get(x["konto"]) or {}
    return {"id": x["id"], "notiz": x.get("notiz", ""), "bestellung": _bestellungen(x), "paypal": _pp_nummer(x), "zweck_name": _zweck(x), "einzeln": bool(x.get("eigen")), "vermutet": bool(x.get("vermutet")), "tag": x["tag"], "wer": x["wer"], "zweck": x["zweck"], "cent": x["cent"], "kat": x["kat"], "kauf": x.get("kauf", []), "art": x["art"],
            "bank": x.get("bank", ""), "konto": konto.get("name", ""), "auszug": (konto.get("auszuege") or {}).get(x.get("q"), [])}


def _alte_sammler(d, b):
    """Namen, bei denen früher eine Antwort für ganz verschiedene Überweisungen galt. Dort lohnt sich ein zweiter Blick."""
    je = {}
    for x in b:
        n = _name(x["wer"])
        if x["cent"] < 0 and n in d["eigene"] and n not in d["alle_ok"] and not x.get("eigen") and _zweck_schluessel(x) not in d["eigene_zweck"]:
            je.setdefault(n, set()).add(_zweck(x).lower())
    return {n for n, z in je.items() if len(z) >= 2}


def _fragename(x):
    """So heißt ein Kauf in der geprüften Liste: der Laden, und wenn bekannt der Artikel."""
    return _name(x["wer"]) + ("|" + " ".join(x["kauf"]).lower()[:120] if x.get("kauf") else "")


def _vorschlaege(d, b):
    """Wo ein Wort wie „Auto“ oder „Urlaub“ dabeisteht, hat Watson eine Vermutung. Sie gilt sofort, der Nutzer kann sie ändern. -> {Gruppe: …}"""
    je, sorten = {}, {}
    for x in reversed(b):
        if x["cent"] >= 0 or (x.get("ur", x["kat"]) != "Sonstiges" and not x.get("vermutet")) or x.get("eigen") or _zweck_schluessel(x) in d["eigene_zweck"] or d["eigene"].get(_name(x["wer"])):
            continue
        fund = finanzen_worte.hinweis(x.get("notiz", "")) or finanzen_worte.hinweis(" ".join(x.get("kauf", []))) or finanzen_worte.hinweis(_BALLAST.sub(" ", x["zweck"])) or finanzen_worte.hinweis(x["wer"])
        fund = fund and (_gruppe(d, fund[0]), *fund[1:])
        if fund and fund[0] == "Sonstiges":
            fund = None
        sorten.setdefault(_name(x["wer"]), set()).add(fund and fund[0])
        if fund:
            s = _schluessel("vorschlag", _name(x["wer"]), _zweck_schluessel(x), *fund)
            g = je.setdefault(s, {"id": s, "wer": x["wer"], "zweck": _zweck(x), "wort": fund[1], "kategorie": fund[0], "anzahl": 0, "cent": 0, "roh": []})
            g["anzahl"] += 1
            g["cent"] -= x["cent"]
            g["roh"].append(x)
    for g in je.values():
        g["ganz"] = len(sorten[_name(g["wer"])]) == 1          # alles mit diesem Namen deutet auf dasselbe
    return je


def geprueft_setzen(zu):
    """Von Hand geprüfte Läden ({Name: Kategorie}, Name wie in _fragename). Gilt fest, nur der Nutzer selbst geht vor. -> Anzahl"""
    gut = {str(n): k for n, k in zu.items() if k in AUSGABEN[:-1] or k in NICHT_GEZAEHLT}
    with _lock:
        d = _laden()
        d["geprueft"].update(gut)
        d.pop("vermutung", None)                                 # so hießen früher die Vermutungen von Qwen; sie waren zu oft falsch
        _speichern(d)
    return len(gut)


def _vorschlag_karten(d, vorschlaege):
    je = {}
    for g in vorschlaege.values():
        v = je.setdefault(g["kategorie"], {"kategorie": g["kategorie"], "fragt": g["kategorie"] in NICHT_GEZAEHLT, "anzahl": 0, "cent": 0, "gruppen": []})
        v["anzahl"] += g["anzahl"]
        v["cent"] += g["cent"]
        v["gruppen"].append({**{k: g[k] for k in ("id", "wer", "zweck", "wort", "anzahl", "cent")}, "buchungen": [_ansehen(d, x) for x in g["roh"][:6]]})
    for v in je.values():
        v["gruppen"].sort(key=lambda g: -g["cent"])
    return sorted(je.values(), key=lambda v: -v["cent"])


def bestaetigen(ids, kategorie=""):
    """Vermutungen abnicken, oder gesammelt in eine andere Kategorie legen. Gilt auch für spätere Buchungen derselben Art."""
    with _lock:
        d, b, _, _ = _alles(datetime.date.today())
        if kategorie and kategorie not in _gruppen(d) + NICHT_GEZAEHLT:
            raise ValueError("Diese Gruppe gibt es nicht.")
        platz, n, alle = {x["id"]: i for i, x in enumerate(b)}, 0, _vorschlaege(d, b)
        for i in ids if isinstance(ids, list) else []:
            g = alle.get(str(i))
            if not g:
                continue
            n += g["anzahl"]
            kat = kategorie or g["kategorie"]
            schluessel = _zweck_schluessel(g["roh"][0])
            if schluessel:
                d["eigene_zweck"][schluessel] = kat
            elif g["ganz"] and not any(x.get("kauf") for x in g["roh"]):      # ein Laden verkauft Verschiedenes: dann gilt es nur für diese Käufe
                d["eigene"][_name(g["wer"])] = kat
                d["alle_ok"] = sorted({*d["alle_ok"], _name(g["wer"])})
            else:
                for x in g["roh"]:
                    d["buchungen"][platz[x["id"]]]["eigen"] = kat
        _speichern(d)
    return {"ok": True, "anzahl": n}


def _unsortiert(d, b, schon=()):
    je, alt = {}, _alte_sammler(d, b)
    for x in reversed(b):
        frei = not x.get("eigen") and _zweck_schluessel(x) not in d["eigene_zweck"]
        if frei and x["id"] not in schon and x["cent"] < 0 and (x["ur"] == "Sonstiges" or _name(x["wer"]) in alt):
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
    return sorted(je.values(), key=lambda w: (-w["anzahl"], -w["cent"]))[:10]      # wer oft vorkommt, erspart die meiste Arbeit


def _kaeufe(d, b):
    """Amazon-Käufe der letzten 90 Tage, bei denen noch niemand gesagt hat, was es war."""
    ab = (datetime.date.fromisoformat(b[-1]["tag"]) - datetime.timedelta(days=90)).isoformat()
    return [_ansehen(d, x) for x in reversed(b) if x["tag"] >= ab and x["cent"] < 0 and (_bestellungen(x) or _pp_nummer(x) and not _haendler(x) and not x.get("bank")) and not x.get("eigen") and not x.get("notiz")][:8]


def _haus(d, b):
    l = [x for x in reversed(b) if x["kat"] == "Hauskauf"]
    return {"cent": -sum(x["cent"] for x in l), "buchungen": [_ansehen(d, x) for x in l[:40]]}


def _prozent(text):
    m = re.fullmatch(r"(\d{1,2})(?:[.,](\d{1,3}))?\s*%?", str(text or "").strip())
    if not m or int(m[1]) > 20:
        raise ValueError("Bitte den Zinssatz eintragen, zum Beispiel 3,65.")
    return int(m[1]) * 1000 + int((m[2] or "").ljust(3, "0"))


def _datum(text, was):
    try:
        return datetime.date.fromisoformat(str(text)).isoformat()
    except ValueError:
        raise ValueError(f"Bitte ein Datum wählen: {was}.") from None


def _positiv(text, was, leer=False):
    if leer and not str(text or "").strip():
        return 0
    try:
        c = cent(text)
    except ValueError:
        c = 0
    if c <= 0:
        raise ValueError(f"Bitte {was} eintragen.")
    return c


def kredit_setzen(was):
    """Hypothek eintragen oder (mit id) ändern. Der Hauswert gilt für alle Kredite zusammen."""
    k = {"name": re.sub(r"\s+", " ", str(was.get("name") or "")).strip()[:40] or "Hypothek", "rest": _positiv(was.get("rest"), "die Restschuld"), "zins": _prozent(was.get("zins")),
         "rate": _positiv(was.get("rate"), "die Monatsrate"), "stand": _datum(was.get("stand"), "Seit wann gilt die Restschuld"),
         "bindung": _datum(was["bindung"], "Ende der Zinsbindung") if was.get("bindung") else ""}
    wert = _positiv(was.get("wert"), "den Kaufpreis", leer=True)
    with _lock:
        d = _laden()
        alt = next((x for x in d["kredite"] if x["id"] == was.get("id")), None)
        if alt:
            alt.update(k)
        else:
            d["kredite"].append({"id": _schluessel("kredit", k["name"], len(d["kredite"]), datetime.datetime.now()), **k})
        d["hauswert"] = wert
        _speichern(d)
    return {"ok": True}


def kredit_weg(kid):
    with _lock:
        d = _laden()
        d["kredite"] = [k for k in d["kredite"] if k["id"] != kid]
        if not d["kredite"]:
            d["hauswert"] = 0
        _speichern(d)
    return {"ok": True}


def _hypothek(d, heute):
    """Haus und Hypothek. Zählt erst zum Vermögen, wenn der Kredit läuft: Vorher liegt das Geld noch auf dem Konto."""
    l = [hypothek.bild(k, heute) for k in d["kredite"]]
    an, schuld, geld = any(k["gilt"] for k in l), sum(k["rest"] for k in l if k["gilt"]), _kontostand(d, True)[0]
    eigen = d["hauswert"] - schuld if an and d["hauswert"] else None
    return {"kredite": l, "wert": d["hauswert"], "schuld": schuld if an else sum(k["rest"] for k in l), "ab": "" if an or not l else min(k["stand"] for k in l),
            "eigen": eigen, "vermoegen": geld if eigen is None else (geld or 0) + eigen}


def _rueckblick(d, b, verlauf):
    """Der letzte ganze Monat in drei Sätzen: was hereinkam und wegging, was am meisten kostete, was auffällt."""
    voll = [m for m in verlauf if not m["teil"]]
    if not voll:
        return None
    m = voll[-1]
    name, davor = f"{MONATE[int(m['monat'][5:]) - 1]}", [x["monat"] for x in voll[:-1]][-6:]
    je, sonst = {}, {}
    for x in b:
        if c := _aus(x):
            if x["tag"][:7] == m["monat"]:
                je[x["kat"]] = je.get(x["kat"], 0) + c
            elif x["tag"][:7] in davor:
                sonst[x["kat"]] = sonst.get(x["kat"], 0) + c
    rest = m["ein"] - m["aus"]
    s = [f"Im {name} kamen {euro(m['ein'])} herein und {euro(m['aus'])} gingen weg. " + (f"{euro(rest)} blieben übrig." if rest >= 0 else f"Das sind {euro(-rest)} mehr als hereinkam.")]
    if m["haus"] > 0:
        s.append(f"Für den Hauskauf gingen außerdem {euro(m['haus'])} weg. Das war dafür angespart und zählt hier nicht mit.")
    if je:
        k = max(je, key=je.get)
        s.append(f"Am meisten ging für „{_gname(d, k)}“ weg: {euro(je[k])}.")
    if davor and je:
        mehr = {k: c - round(sonst.get(k, 0) / len(davor)) for k, c in je.items()}
        k = max(mehr, key=mehr.get)
        s.append(f"Auffällig: Für „{_gname(d, k)}“ waren es {euro(mehr[k])} mehr als sonst." if mehr[k] >= 5000 else "Sonst war alles wie gewohnt.")
    return {"monat": m["monat"], "saetze": s}


def _gemerkt(d):
    out = [{"id": "n" + _schluessel("name", n), "wer": n, "zweck": "", "kategorie": k} for n, k in d["eigene"].items()]
    out += [{"id": "z" + _schluessel("zweck", s), "wer": s.split("|")[0], "zweck": s.split("|")[1], "kategorie": k} for s, k in d["eigene_zweck"].items()]
    out += [{"id": "e" + _schluessel("eingang", n), "wer": "Geld von " + n, "zweck": "", "kategorie": k} for n, k in d["eigene_ein"].items()]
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
    vorschlaege = _vorschlaege(d, b)
    schon = {x["id"] for g in vorschlaege.values() for x in g["roh"]}
    if not b:
        return {"leer": True, "kopien": kopien(), **_gruppen_stand(d)}
    monate = sorted({x["tag"][:7] for x in b}, reverse=True)
    monat = monat if monat in monate else monate[0]
    im = [x for x in b if x["tag"].startswith(monat) and x["kat"] not in NICHT_GEZAEHLT]
    je = {}
    for x in im:
        if _aus(x):
            je[x["kat"]] = je.get(x["kat"], 0) + _aus(x)
    eigen = [x["cent"] for x in b if x["tag"].startswith(monat) and x["kat"] in ("Umbuchung", "Sparen")]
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
        if _aus(x) and x["tag"][:7] in davor:
            ueblich[x["kat"]] = ueblich.get(x["kat"], 0) + _aus(x)
    frei = None if geld is None else geld - offen
    tage = calendar.monthrange(heute.year, heute.month)[1] - heute.day + 1
    frisch = bool(vom) and (heute - datetime.date.fromisoformat(vom)).days <= 7
    budgets = [{"kategorie": k, "grenze": g, "benutzt": je.get(k, 0)} for k, g in d["budgets"].items() if k not in d["gruppen_weg"]]
    return {"leer": False, "kopien": kopien(), "monat": monat, "hinweise": _hinweise(d, b, vertraege, vorschau, budgets, monat, heute), "verlauf": verlauf, "verlauf_alle": verlauf_alle,
            "jahre": _jahre(verlauf_alle), "luecken": _luecken(d),
            "sparquote": round(100 * (ein_voll - sum(m["aus"] for m in voll)) / ein_voll) if ein_voll else None,
            "pro_tag": frei // tage if frisch and frei and frei > 0 else None, "kommend": _kommend(vertraege, eingaenge, heute),
            "ziele": _ziele(d, heute), "spenden": _spenden(b), "unsortiert": _unsortiert(d, b, schon), "vorschlaege": _vorschlag_karten(d, vorschlaege), "kaeufe": _kaeufe(d, b), "haus": _haus(d, b), "haus_monat": -sum(x["cent"] for x in b if x["tag"].startswith(monat) and x["kat"] == "Hauskauf"), "hypothek": _hypothek(d, heute), "rueckblick": _rueckblick(d, b, verlauf_alle), "gemerkt": _gemerkt(d),
            "konten": _konten(d), "zusammen": _kontostand(d, True)[0], "monate": monate, "von": b[0]["tag"], "bis": b[-1]["tag"], "alt_tage": (heute - datetime.date.fromisoformat(b[-1]["tag"])).days,
            "einnahmen": sum(map(_ein, im)), "haushalt": d["haushalt"], "arzt": _arzt(b), "eingang_liste": _liste(d, EINGANG_KURZ), "eingaenge_offen": _eingaenge_offen(d, b),
            "einkommen": sorted(({"name": k, "cent": c} for k in EINKOMMEN if (c := sum(x["cent"] for x in im if x["kat"] == k))), key=lambda x: -x["cent"]),
            "andere_eingaenge": sum(x["cent"] for x in im if x["cent"] > 0 and x["kat"] in KEIN_GELD_ZURUECK),
            "eigene_bewegung": {"weg": -sum(c for c in eigen if c < 0), "zurueck": sum(c for c in eigen if c > 0)},
            "ausgaben": sum(je.values()),
            "kategorien": [{"name": k, "cent": c, "schnitt": round(ueblich.get(k, 0) / len(davor)) if davor else None} for k, c in sorted(je.items(), key=lambda x: -x[1])],
            "kontostand": geld, "kontostand_vom": vom, "offen": offen, "frei": frei,
            "vertraege": [{k: v[k] for k in ("id", "name", "kategorie", "cent", "rhythmus", "pro_monat", "naechste", "aktiv", "frist", "vorher")} for v in vertraege],
            "fix_pro_monat": sum(v["pro_monat"] for v in vertraege if v["aktiv"]),
            "budgets": budgets,
            "vorschau": vorschau, **_gruppen_stand(d, b),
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
    if umfang not in ("nur", "zweck", "alle"):
        raise ValueError("Bitte wählen, wofür das gelten soll.")
    with _lock:
        if kategorie and kategorie not in {*_gruppen(_laden()), *NICHT_GEZAEHLT, *(k for k in EINGANG_KURZ if k not in AUSGABEN)}:
            raise ValueError("Diese Gruppe gibt es nicht.")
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
        d["eigene_ein"] = {n: k for n, k in d["eigene_ein"].items() if "e" + _schluessel("eingang", n) != zid}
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
    try:
        grenze = abs(cent(betrag)) if str(betrag or "").strip() else 0
    except ValueError:
        raise ValueError("Bitte einen Betrag eintragen, zum Beispiel 300.") from None
    with _lock:
        d = _laden()
        if kategorie not in _gruppen(d):
            raise ValueError("Diese Gruppe gibt es nicht.")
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
    d, b, _, _ = _alles(heute or datetime.date.today())
    sicher = lambda s: "'" + s if s[:1] in "=+-@\t" else s              # sonst könnte Excel fremden Text als Formel ausführen
    aus = io.StringIO()
    w = csv.writer(aus, delimiter=";", lineterminator="\r\n")
    w.writerow(["Datum", "Empfänger oder Absender", "Verwendungszweck", "Kategorie", "Betrag in Euro"])
    for x in b:
        if x["tag"].startswith(jahr) and (art == "umsaetze" or (x["ur"] == "Spenden & Gemeinde" and x["cent"] < 0)):
            w.writerow([f"{datetime.date.fromisoformat(x['tag']):%d.%m.%Y}", sicher(x["wer"]), sicher(x["zweck"]), sicher(_gname(d, x["kat"])), f"{x['cent'] / 100:.2f}".replace(".", ",")])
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
    schuld = re.search(r"\brestschuld\b|\bwie ?viel schulden? (haben )?(ich|wir)\b.*\b(haus|hypothek|noch)\b", t)
    if not (aus or ein or geld or vertrag or spende or sparen or kommt or doppelt or schuld):
        return None
    try:
        d, b, vertraege, eingaenge = _alles(heute)
    except ValueError as e:
        return str(e)
    if not b:
        return "Ich habe noch keine Umsätze von dir. Öffne „Finanzen“ und lies dort deine Umsatz-Datei von der DKB ein."
    if schuld:
        x = _hypothek(d, heute)
        if not x["kredite"]:
            return "Die Hypothek ist noch nicht eingetragen. Öffne „Finanzen“ und tippe auf „Euer Haus“."
        return f"Eure Restschuld beträgt nach meiner Rechnung **{euro(x['schuld'])}**." + (f" Das Haus gehört euch damit zu {round(100 * x['eigen'] / x['wert'])} %." if x["eigen"] and x["eigen"] > 0 else "")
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
        weg = [x for x in im if x["ur"] == "Spenden & Gemeinde" and x["cent"] < 0]
        return f"Spenden im {wann}: **{euro(-sum(x['cent'] for x in weg))}** ({len(weg)} Buchung{'' if len(weg) == 1 else 'en'})." + hinweis
    if ein:
        return f"Einnahmen im {wann}: **{euro(sum(map(_ein, im)))}**. Gezählt sind Gehalt, Kindergeld und Lohnersatz." + hinweis
    wofuer = re.search(r"\b(?:für|bei|an)\s+(?!diese|letzte)(.+?)\s+(?:ausgegeben|bezahlt|gezahlt)", t)
    weg = [x for x in im if _aus(x)]
    worin = ""
    if wofuer:
        s = re.sub(r"\b(im|in|diesen|diesem|letzten|letztes|dieses|monat|jahr|20\d\d|insgesamt|" + "|".join(m.lower() for m in MONATE) + r")\b", " ", wofuer.group(1))
        ohne = lambda t: re.sub(r"^((der|die|das|den|dem|unsere?[nr]?|meine?[nr]?)\s+)+", "", t)
        s = ohne(re.sub(r"\s+", " ", s).strip())
        kat = next((k for k in _gruppen(d) if s in (ohne(_gname(d, k).lower()), *_gname(d, k).lower().split(" & "))), None) or _gruppe(d, _WORTE.get(s))
        weg = [x for x in weg if (x["kat"] == kat if kat else s in x["wer"].lower())]
        worin = f" für {_gname(d, kat)}" if kat else f" bei „{s}“"
    return f"Ausgaben{worin} im {wann}: **{euro(-sum(x['cent'] for x in weg))}** ({len(weg)} Buchung{'' if len(weg) == 1 else 'en'})." + hinweis

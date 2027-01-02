"""Steuer-Tresor: Papiere für die Steuer ablegen, sagen was noch fehlt, und alles sortiert als eine Mappe herausgeben.

- Jede Datei liegt einzeln verschlüsselt auf diesem Laptop (Windows-Datenschutz, nur dieses Benutzerkonto). Auch Namen sind verschlüsselt.
- Nichts davon geht an eine KI, ins Protokoll oder in die Sicherung nach OneDrive.
- Watson sammelt und sortiert. Er reicht nichts beim Finanzamt ein und gibt keine Steuerberatung.
"""
import csv
import datetime
import hashlib
import io
import json
import logging
import re
import threading
import zipfile

import finanzen
import pfade

ORDNER = pfade.DATEN / "steuer-tresor"
GROESSTE = 25_000_000
_lock = threading.RLock()

# (Kennung, Name, was hineingehört, woher es kommt, woran man es im Text erkennt)
THEMEN = (
    ("lohn", "Lohn", "Lohnsteuerbescheinigung, von jedem Arbeitgeber eine", "Kommt vom Arbeitgeber, meist bis Ende Februar.", r"lohnsteuerbescheinigung"),
    ("spenden", "Spenden", "Spendenbescheinigungen", "Kommen von der Gemeinde oder dem Verein, meist am Jahresanfang.", r"zuwendungsbestätigung|spendenbescheinigung|spendenquittung|sammelbestätigung|bestätigung über (?:geld)?zuwendung"),
    ("arzt", "Arzt und Gesundheit", "Rechnungen von Arzt, Zahnarzt und Apotheke und die Bescheide, was erstattet wurde", "Bei Privatversicherten gehören Rechnung und Erstattung zusammen.", r"beihilfebescheid|leistungsabrechnung|zahnarzt|privatärztlich|\bgoä\b|\bgoz\b|heil- und kostenplan"),
    ("versicherung", "Versicherungen", "Beitragsbescheinigungen, zum Beispiel Kranken-, Pflege- und Haftpflichtversicherung", "Schickt die Versicherung, oft im Februar.", r"beitragsbescheinigung|beitragsrechnung|versicherungsschein|vorsorgeaufwendungen"),
    ("kinder", "Kinder", "Kita, Tagesmutter, Hort und Schulgeld: Rechnung oder Bescheid", "Kommt von der Kita, der Schule oder der Stadt.", r"kita\b|kindertages|elternbeitrag|betreuungskosten|schulgeld|tagesmutter"),
    ("bank", "Bank", "Steuerbescheinigung der Bank über Zinsen", "Liegt im Postfach des Online-Bankings.", r"steuerbescheinigung|kapitalertr[aä]g"),
    ("handwerker", "Handwerker und Hilfe im Haus", "Rechnungen von Handwerkern, Schornsteinfeger, Putz- oder Gartenhilfe", "Immer überweisen, nie bar bezahlen. Die Arbeitskosten müssen auf der Rechnung stehen.", r"handwerk|schornsteinfeger|lohnkosten|arbeitskosten|gartenpflege"),
    ("arbeit", "Arbeit", "Arbeitsmittel, Fortbildung, Bewerbung, Gewerkschaft", "Rechnungen und Quittungen, die du selbst bezahlt hast.", r"fortbildung|seminar|gewerkschaft|arbeitsmittel|berufsverband"),
    ("haus", "Haus", "Kaufvertrag, Notar, Kreditvertrag, Grundsteuer", "Gut aufheben, auch wenn es nicht jedes Jahr gebraucht wird.", r"darlehensvertrag|kaufvertrag|grundsteuer|grunderwerbsteuer|notar"),
    ("bescheid", "Letzter Steuerbescheid", "Der Steuerbescheid vom Jahr davor", "Kommt vom Finanzamt. Darin stehen Steuernummer und Vergleichswerte.", r"bescheid für \d{4} über einkommensteuer|einkommensteuerbescheid"),
    ("sonstiges", "Sonstiges", "Alles, bei dem du nicht sicher bist", "Lieber einmal zu viel ablegen.", r"$^"),
)
NAME = {t[0]: t[1] for t in THEMEN}
_REIHE = ("lohn", "bescheid", "spenden", "haus", "bank", "versicherung", "kinder", "arzt", "handwerker", "arbeit")     # so wird geprüft, das Eindeutige zuerst
ARTEN = ((b"%PDF-", ".pdf", "application/pdf"), (b"\xff\xd8\xff", ".jpg", "image/jpeg"), (b"\x89PNG", ".png", "image/png"))


def _art(roh):
    for anfang, endung, typ in ARTEN:
        if anfang in roh[:1024] if anfang == b"%PDF-" else roh.startswith(anfang):
            return endung, typ
    if roh[4:8] == b"ftyp" and roh[8:12] in (b"heic", b"heix", b"mif1", b"msf1"):
        return ".heic", "image/heic"
    raise ValueError("Hier passen nur PDF-Dateien und Fotos hinein (JPG, PNG, HEIC).")


def _laden():
    try:
        return json.loads(finanzen._dpapi((ORDNER / "verzeichnis.dat").read_bytes(), False))
    except FileNotFoundError:
        return {"papiere": [], "egal": {}}
    except (OSError, ValueError):
        raise ValueError("Der Steuer-Tresor lässt sich nicht öffnen. Es wurde nichts verändert.") from None


def _schreiben(name, daten):
    ORDNER.mkdir(parents=True, exist_ok=True)
    tmp = ORDNER / (name + ".tmp")
    tmp.write_bytes(finanzen._dpapi(daten, True))
    tmp.replace(ORDNER / (name + ".dat"))


def _speichern(d):
    _schreiben("verzeichnis", json.dumps(d, ensure_ascii=False).encode("utf-8"))


def _jahr(jahr):
    if not re.fullmatch(r"20\d\d", str(jahr or "")):
        raise ValueError("Bitte ein Jahr wählen.")
    return str(jahr)


def _text(roh):
    logging.getLogger("pdfminer").setLevel(logging.ERROR)
    import pdfplumber
    try:
        with pdfplumber.open(io.BytesIO(roh)) as p:
            return "\n".join(s.extract_text() or "" for s in p.pages[:3])
    except Exception:
        return ""                                        # Scan, beschädigt oder mit Passwort: ablegen geht trotzdem


def ablegen(name, roh, jahr, thema="", heute=None):
    """Legt ein Papier in den Tresor. Ohne Thema erkennt Watson Fach und Jahr am Text."""
    jahr, heute = _jahr(jahr), heute or datetime.date.today()
    if not roh:
        raise ValueError("Die Datei ist leer. Bitte wähle eine PDF-Datei oder ein Foto.")
    if len(roh) > GROESSTE:
        raise ValueError("Die Datei ist größer als 25 MB.")
    endung, _ = _art(roh)
    if thema and thema not in NAME:
        raise ValueError("Dieses Fach gibt es nicht.")
    erkannt = False
    if not thema:
        t = _text(roh) if endung == ".pdf" else ""
        muster = {x[0]: x[4] for x in THEMEN}
        thema = next((k for k in _REIHE if re.search(muster[k], t, re.I)), "sonstiges")
        erkannt = thema != "sonstiges"
        m = re.search(r"(?:\bfür|kalenderjahr|veranlagungszeitraum|\bim jahr)\s+(?:das\s+(?:kalender)?jahr\s+)?(20\d\d)\b", t, re.I)
        if erkannt and m and 2015 <= int(m[1]) <= heute.year:
            jahr = str(int(m[1]) + 1) if thema == "bescheid" else m[1]        # der Bescheid für 2025 hilft bei der Erklärung für 2026
    pid = hashlib.sha256(roh).hexdigest()[:24]
    with _lock:
        d = _laden()
        da = next((p for p in d["papiere"] if p["id"] == pid), None)
        if da:
            return {"id": pid, "name": da["name"], "jahr": da["jahr"], "thema": da["thema"], "erkannt": erkannt, "schon_da": True}
        sauber = re.sub(r'[\x00-\x1f<>:"/\\|?*]+', " ", str(name or "")).strip(" .")
        sauber = (re.sub(r"\.[A-Za-z0-9]{2,5}$", "", sauber)[:80].strip(" .") or "Papier") + endung
        _schreiben(pid, roh)                             # erst die Datei, dann das Verzeichnis: nie ein Eintrag ohne Datei
        d["papiere"].append({"id": pid, "name": sauber, "jahr": jahr, "thema": thema, "tag": heute.isoformat(), "groesse": len(roh)})
        _speichern(d)
    return {"id": pid, "name": sauber, "jahr": jahr, "thema": thema, "erkannt": erkannt}


def _papier(d, pid):
    p = next((p for p in d["papiere"] if p["id"] == pid), None)
    if not p:
        raise ValueError("Dieses Papier finde ich nicht mehr.")
    return p


def holen(pid):
    with _lock:
        p = _papier(_laden(), str(pid))
        try:
            roh = finanzen._dpapi((ORDNER / f"{p['id']}.dat").read_bytes(), False)
        except OSError:
            raise ValueError(f"„{p['name']}“ lässt sich nicht öffnen.") from None
    return {"name": p["name"], "typ": _art(roh)[1], "inhalt": roh}


def verschieben(pid, jahr, thema):
    with _lock:
        d = _laden()
        if thema not in NAME:
            raise ValueError("Dieses Fach gibt es nicht.")
        _papier(d, str(pid)).update(jahr=_jahr(jahr), thema=thema)
        _speichern(d)
    return {"ok": True}


def loeschen(pid):
    with _lock:
        d = _laden()
        p = _papier(d, str(pid))
        d["papiere"].remove(p)
        _speichern(d)
        (ORDNER / f"{p['id']}.dat").unlink(missing_ok=True)
    return {"ok": True}


def egal(jahr, thema, an):
    """„Brauche ich nicht“: Das Fach wird für dieses Jahr nicht mehr angemahnt."""
    with _lock:
        d = _laden()
        if thema not in NAME:
            raise ValueError("Dieses Fach gibt es nicht.")
        liste = set(d["egal"].get(_jahr(jahr), []))
        d["egal"][str(jahr)] = sorted(liste | {thema} if an else liste - {thema})
        _speichern(d)
    return {"ok": True}


def _aus_umsaetzen(jahr, heute):
    """Was die eigenen Umsätze über das Jahr verraten: {Fach: (Satz, Betrag oder None)}"""
    _, b, vertraege, _ = finanzen._alles(heute)
    im = [x for x in b if x["tag"].startswith(jahr)]
    euro, aus = finanzen.euro, {}
    liste = lambda namen: ", ".join(namen[:4]) + (f" und {len(namen) - 4} weitere" if len(namen) > 4 else "")
    wer = lambda f: list({finanzen._name(x["wer"]): x["wer"] for x in im if f(x)}.values())
    if lohn := wer(lambda x: x["ur"] == "Gehalt" and x["cent"] > 0):
        aus["lohn"] = (f"Gehalt kam von: {liste(lohn)}.", None)
    if s := next((s for s in finanzen._spenden(b) if s["jahr"] == jahr), None):
        aus["spenden"] = (f"Gespendet: {euro(s['cent'])} an {liste([w['name'] for w in s['wer']])}.", s["cent"])
    if a := next((a for a in finanzen._arzt(b) if a["jahr"] == jahr and a["bezahlt"]), None):
        aus["arzt"] = (f"Bezahlt: {euro(a['bezahlt'])}. Zurückbekommen: {euro(a['zurueck'])}. Selbst getragen: {euro(a['bezahlt'] - a['zurueck'])}.", a["bezahlt"] - a["zurueck"])
    for fach, gruppe in (("versicherung", "Versicherung"), ("kinder", "Kinder & Schule")):
        if c := -sum(x["cent"] for x in im if x["ur"] == gruppe):
            if c > 0:
                aus[fach] = (f"Bezahlt: {euro(c)} an {liste(wer(lambda x: x['ur'] == gruppe and x['cent'] < 0))}.", c)
    return aus


def jahre(heute=None):
    heute = heute or datetime.date.today()
    with _lock:
        d = _laden()
    return sorted({str(heute.year), str(heute.year - 1), *(p["jahr"] for p in d["papiere"])}, reverse=True)


def stand(jahr="", heute=None):
    heute = heute or datetime.date.today()
    jahr = _jahr(jahr or (heute.year - 1 if heute.month <= 10 else heute.year))       # im Frühjahr geht es um das vergangene Jahr
    with _lock:
        d = _laden()
    spuren, weg, themen = _aus_umsaetzen(jahr, heute), d["egal"].get(jahr, []), []
    for tid, name, was, woher, _ in THEMEN:
        papiere = [{k: p[k] for k in ("id", "name", "tag", "groesse")} for p in d["papiere"] if p["jahr"] == jahr and p["thema"] == tid]
        sicher = tid in spuren or tid == "lohn"
        themen.append({"id": tid, "name": name, "was": was, "woher": woher, "hinweis": spuren[tid][0] if tid in spuren else "", "papiere": papiere,
                       "status": "da" if papiere else "egal" if tid in weg else "fehlt" if sicher else "vielleicht"})
    return {"jahr": jahr, "jahre": sorted({*jahre(heute), jahr}, reverse=True), "themen": themen, "fehlt": sum(t["status"] == "fehlt" for t in themen),
            "anzahl": sum(len(t["papiere"]) for t in themen), "frist": str(int(jahr) + 1)}


def mappe(jahr, heute=None):
    """Alles für ein Jahr als ZIP: je Fach ein Ordner, dazu ein Inhaltsverzeichnis und die Umsätze und Spenden als Tabelle."""
    x = stand(jahr, heute)
    zeilen = [f"Steuer-Mappe {x['jahr']}", f"Zusammengestellt von Watson am {heute or datetime.date.today():%d.%m.%Y}", "", "Die Beträge kommen aus deinen Umsätzen und ersetzen keinen Beleg.", ""]
    aus = io.BytesIO()
    with zipfile.ZipFile(aus, "w", zipfile.ZIP_DEFLATED) as z:
        nr = 0
        for t in x["themen"]:
            if not t["papiere"] and not t["hinweis"]:
                continue
            nr += 1
            zeilen += [f"{nr:02} {t['name']}"] + ([f"   {t['hinweis']}"] if t["hinweis"] else [])
            benutzt = set()
            for p in t["papiere"]:
                name, n = p["name"], 1
                while name.lower() in benutzt:
                    n += 1
                    stamm, _, endung = p["name"].rpartition(".")
                    name = f"{stamm} ({n}).{endung}"
                benutzt.add(name.lower())
                z.writestr(f"{nr:02} {t['name']}/{name}", holen(p["id"])["inhalt"])
                zeilen.append(f"   - {name}")
            zeilen.append("")
        fehlt = [t for t in x["themen"] if t["status"] == "fehlt"]
        zeilen += ["Fehlt noch:"] + [f"   - {t['name']}: {t['was']}" for t in fehlt] if fehlt else ["Es fehlt nichts, was Watson erkennen kann."]
        z.writestr("Inhalt.txt", ("\ufeff" + "\r\n".join(zeilen)).encode("utf-8"))
        for art in ("umsaetze", "spenden"):
            e = finanzen.export(art, x["jahr"], heute)
            if e["text"].count("\n") > 1:
                z.writestr(e["name"], e["text"].encode("utf-8"))
    return {"name": f"Steuer-{x['jahr']}.zip", "typ": "application/zip", "inhalt": aus.getvalue()}

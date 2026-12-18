"""
Datenschutz-Wächter, Stufe 1: feste Regeln (ohne KI, ohne Internet).

Findet persönliche Daten, die man an ihrer Form erkennt: E-Mail, Telefon, IBAN, Kreditkarte (mit Prüfziffer),
Anschrift, Geburtsdatum, Ausweis-/Steuer-/Versicherungsnummern, KFZ-Kennzeichen, IP-Adressen.
Städte, Firmen oder normale Termine allein sind KEINE persönlichen Daten und bleiben stehen.

`finde_heikel` sucht zusätzlich nach Wörtern aus den „besonderen Kategorien“ der DSGVO (Gesundheit, Religion …).
Daraus wird kein Platzhalter, nur ein Hinweis an den Nutzer.
"""
import re
from collections import namedtuple

Fund = namedtuple("Fund", "start ende art wert")

_B = r"A-Za-zÄÖÜäöüß"          # Buchstaben inkl. Umlaute

EMAIL = re.compile(r"(?<![\w.+-])[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
# verschleiert: „karl [at] firma [dot] de“, „lisa(at)web(dot)de“ (nach Mascoro)
EMAIL_VERSTECKT = re.compile(r"(?<![\w.+-])[\w.+-]+\s?[\[(]\s?(?:at|AT|ät)\s?[\])]\s?[\w-]+"
                             r"(?:(?:\s?[\[(]\s?(?:dot|DOT|punkt|Punkt)\s?[\])]\s?|\.)[\w-]+)+")
IBAN = re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){2,7}(?: ?[A-Z0-9]{1,3})?\b")
KARTE = re.compile(r"(?<![\d])(?:\d[ -]?){12,18}\d(?![\d])")
TELEFON = re.compile(r"(?<![\w+])(?:\+\d{1,3}|0)(?:(?: ?[/-] ?| )?\(?\d+\)?){1,8}(?![\d])")
STRASSE_ENDUNG = r"(?:straße|strasse|str\.|weg|platz|allee|gasse|ring|damm|ufer|chaussee|steig|pfad|markt|hof)"
ADRESSE = re.compile(
    rf"(?:\b(?:Am|An der|An den|Im|In der|In den|Auf der|Auf dem|Zum|Zur|Unter den)\s)?"
    rf"(?:\b[A-ZÄÖÜ][{_B}-]*{STRASSE_ENDUNG}"                                            # Hauptstraße, Lindenweg
    rf"|\b[A-ZÄÖÜ][{_B}-]*\s(?:Straße|Strasse|Str\.|Weg|Platz|Allee|Ring|Damm|Gasse|Ufer))"  # Berliner Straße
    rf"\s+\d{{1,4}}\s?[a-zA-Z]?\b"
    rf"(?:,?\s+\d{{5}}\s+[A-ZÄÖÜ][{_B}-]+)?"
)
_MONAT = r"(?:Januar|Jänner|Februar|März|April|Mai|Juni|Juli|August|September|Oktober|November|Dezember|Jan|Feb|Mär|Apr|Jun|Jul|Aug|Sep|Sept|Okt|Nov|Dez)\.?"
_GEB_WORT = r"(?:\bgeb\.|\bgeboren(?:\s+(?:am|den))?|\bGeburtsdatum:?|\bGeburtstag:?|\bGeb\.-?Datum:?)"
DATUM = re.compile(rf"(?:{_GEB_WORT}|(?<!\*)\*(?!\*))\s*"
                   rf"(\d{{1,2}}\.\s?\d{{1,2}}\.\s?\d{{2,4}}|\d{{1,2}}\.\s?{_MONAT}\s\d{{4}})", re.I)
# ISO-Datum und bloßes Jahr nur direkt nach einem Geburts-Stichwort („geb. 1979“, „Geburtsdatum: 1980-07-14“)
DATUM_WORT = re.compile(rf"{_GEB_WORT}\s*((?:19|20)\d{{2}}-\d{{2}}-\d{{2}}|(?:19|20)\d{{2}}(?![\d.-]))", re.I)
# Alter und Jahrgang machen zusammen mit Ort oder Beruf wiedererkennbar (nach Mascoro)
ALTER = re.compile(r"\(\s?(\d{1,3})\s?(?:Jahre|J\.)\s?\)|(?<!\d)(\d{1,3})\s?Jahre\salt\b|\bim\sAlter\svon\s(\d{1,3})(?!\d)"
                   r"|(?<!\d)(\d{1,3})-?jährige[rnms]?\b|\b(?:Jahrgang|Jg\.)\s?((?:19|20)\d{2})(?!\d)")
# Stichwort + Nummer. Längere Stichwörter zuerst, damit „Steuer-Identifikationsnummer“ nicht als „Steuer-Id“ endet.
_ID_WORT = (r"Steuer-?Identifikationsnummer|Steueridentifikationsnummer|Identifikationsnummer|Steuer-?ID|IdNr\.?|"
            r"Umsatzsteuer-?Identifikationsnummer|USt-?ID-?Nr\.?|USt-?Id(?:Nr)?\.?|Steuernummer|Steuer-?Nr\.?|St\.?-?Nr\.?|StNr\.?|"
            r"Sozialversicherungs-?nummer|Rentenversicherungs-?nummer|Renten-?nummer|Versicherungs-?nummer|Versicherten-?nummer|"
            r"SV-?Nummer|SV-?Nr\.?|RV-?Nr\.?|"
            r"Personalausweis(?:-?nummer)?|Ausweis(?:-?nummer|-Nr\.?)?|Reisepass(?:-?nummer)?|Pass(?:-?nummer|-Nr\.?)|"
            r"Personal-?nummer|Personal-?Nr\.?|Patienten-?nummer|"
            r"Kundenkonto(?:-?Nr\.?|-?nummer)?|Kunden-?nummer|Kunden-?Nr\.?|Kundennr\.?|Kd\.?-?Nr\.?|"
            r"Vertragskonto(?:nummer)?|Vertrags-?nummer|Vertrags-?Nr\.?|Rechnungs-?nummer|Rechnungs-?Nr\.?|"
            r"Debitor(?:ennummer)?|Kreditor(?:ennummer)?|Mandatsreferenz|Mitglieds-?nummer|Mitglieds-?Nr\.?|"
            r"Auftrags-?nummer|Auftrags-?Nr\.?|Aktenzeichen|Az\.|Ihr\sZeichen|Unser\sZeichen|"
            r"Marktlokations?-?ID|Marktlokation|MaLo(?:-?ID)?|Messlokations?-?ID|Messlokation|MeLo(?:-?ID)?|"
            r"Zählpunkt(?:bezeichnung|nummer)?|Versicherungsschein(?:-?nummer)?|Policen-?nummer|Schadens?-?nummer")
ID = re.compile(rf"(?<![{_B}])(?:{_ID_WORT})(?![{_B}])(?:\s*(?:ist|lautet|Nr\.?))?\s*[:#]?\s*"
                r"([A-Z0-9](?:(?:[ /.-]|\s?/\s?)?[A-Z0-9]){3,33})(?![A-Za-z0-9])", re.I)
STEUER_ID = re.compile(r"(?<![\d])\d{2} ?\d{3} ?\d{3} ?\d{3}(?![\d])")
UST_ID = re.compile(r"(?<![A-Za-z0-9])DE\d{9}(?![A-Za-z0-9])")
RV_NR = re.compile(r"(?<![A-Za-z0-9])\d{2} ?\d{6} ?[A-Z] ?\d{3}(?![A-Za-z0-9])")
# Passwörter und Zugangsdaten (nach Mascoro)
GEHEIM = re.compile(r"(?<![A-Za-zÄÖÜäöüß-])(?:Passwort|Kennwort|Password|Passwd|Pwd|PIN|PUK|Zugangscode|"
                    r"WLAN-Schlüssel|WLAN-Passwort|WLAN-Kennwort|WPA-Schlüssel|API-?Key|API-?Schlüssel|Geheimwort|"
                    r"Login-Passwort|Passcode|Benutzername|Benutzer|Username|User|Login)"
                    r"(?:\s+(?:is|was|lautet|ist))?(\s*[:=]\s*|\s+)([^\s,;]+?)(?=[.,;)]?(?:\s|$))", re.I)
_GEHEIM_ZEICHEN = re.compile(r"[\d!#$%&*_.@+=?/\\-]")
_KEIN_GEHEIM = {"solltest", "sollte", "muss", "musst", "bitte", "ändern", "vergessen", "eingeben", "für", "und", "oder",
                "der", "die", "das", "den", "dem", "des", "ein", "eine", "einen", "neu", "neues", "nicht", "ist", "war",
                "regelmäßig", "sicher", "geheim", "zurücksetzen", "vergessen?", "mit", "von", "zu", "im", "in", "am"}
IPV6 = re.compile(r"(?<![\w:])(?:[0-9A-Fa-f]{0,4}:){2,7}[0-9A-Fa-f]{0,4}(?![\w:])")
POSTFACH = re.compile(r"(?<![A-Za-zÄÖÜäöüß])Postfach\s\d[\d ]{1,10}\d(?!\d)")
_WORT = r"[A-ZÄÖÜ][a-zäöüß]+"
PLZ_ORT = re.compile(rf"(?<![\w-])(?:(?:D|DE|A|AT|CH)-)?\d{{5}}\s({_WORT}(?:-{_WORT})*(?:\s{_WORT})?"
                     rf"(?:\s(?:am|an der|im|in|bei|ob der|vor der|a\.)\s{_WORT})?)(?![{_B}])")
_KEIN_ORT = {"Euro", "Dollar", "Franken", "Pfund", "Menschen", "Personen", "Einwohner", "Mitarbeiter", "Kunden",
             "Nutzer", "Besucher", "Follower", "Stück", "Meter", "Kilometer", "Jahre", "Jahren", "Tage", "Stunden",
             "Minuten", "Sekunden", "Liter", "Kilo", "Gramm", "Punkte", "Seiten", "Wörter", "Zeichen", "Schritte",
             "Downloads", "Mal", "Haushalte", "Exemplare", "Teilnehmer", "Fans", "Aufrufe", "Klicks", "Bytes"}
KENNZEICHEN = re.compile(r"\b[A-ZÄÖÜ]{1,3}[- ][A-Z]{1,2} ?\d{1,4}[EH]?\b")
IP = re.compile(r"\b(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)\b")
# „Am Lindenhof 7b“, „An der Mühle 12“ (ohne Straßen-Endung) und „Konrad-Adenauer-Allee 3“
ADRESSE_PRAEP = re.compile(rf"\b(?:Am|An der|An den|An dem|Auf der|Auf dem|Auf den|Im|In der|In den|Zum|Zur|Unter den|"
                           rf"Unter der|Hinter der|Hinter dem|Vor dem|Vor der|Bei der|Alte|Alter|Neue|Neuer)\s{_WORT}"
                           rf"(?:\s{_WORT})?\s\d{{1,3}}(?:\s?[a-zA-Z])?(?![\d{_B}])")
ADRESSE_BINDE = re.compile(rf"\b(?:{_WORT}-)+(?:Straße|Strasse|Str\.|Weg|Allee|Platz|Gasse|Ring|Damm|Ufer|Markt|Kai|"
                           rf"Promenade|Park|Steig|Pfad|Hof|Chaussee)\s\d{{1,3}}(?:\s?[a-zA-Z])?(?![\d{_B}])")


# Sonderformen aus Mascoros Messung (18.12.2026): E-Mail-Kopf, Tabelle, „Nachname, Vorname“, „Haus Nr. 14 in der …“
_NW = r"[A-ZÄÖÜ][a-zäöüß'-]+"
MAIL_KOPF = re.compile(rf"(?m)^(?:Von|An|Cc|Kopie|From|To)[ \t]*:[ \t]*({_NW}(?:[ \t]+{_NW}){{1,2}})[ \t]*(?:<|$)")
NACHNAME_VORNAME = re.compile(rf"\b(?:Eigentümer(?:in)?|Inhaber(?:in)?|Mieter(?:in)?|Vermieter(?:in)?|Kunde|Kundin|"
                              rf"Patient(?:in)?|Ansprechpartner(?:in)?|Antragsteller(?:in)?|Name)[ \t]*:[ \t]*"
                              rf"({_NW}),[ \t]*({_NW})")
HAUS_NR = re.compile(r"\bHaus(?:nummer|[ \t]?Nr\.?)[ \t]*(\d{1,4}[ \t]?[a-z]?)[ \t]+(?:in[ \t]+der|im|am)[ \t]+"
                     r"([A-ZÄÖÜ][\wäöüß-]*(?:straße|strasse|str\.|weg|gasse|allee|platz|ring|damm))")
_NAMENS_SPALTEN = {"name", "nachname", "vorname", "familienname"}
_ZELLE_NAME = re.compile(rf"{_NW}(?:[ -]{_NW})?")


def _tabellen_namen(text):
    """Tabellen mit Kopfzeile „Name;Vorname;…“: die Zellen dieser Spalten sind Namen."""
    zeilen, pos = [], 0
    for z in text.splitlines(keepends=True):
        zeilen.append((pos, z.rstrip("\r\n")))
        pos += len(z)
    for i, (_, kopf) in enumerate(zeilen):
        trenner = next((t for t in (";", "\t", ",") if t in kopf), None)
        if not trenner:
            continue
        spalten = [k.strip().lower() for k in kopf.split(trenner)]
        if not ({"vorname", "nachname", "familienname"} & set(spalten)):
            continue
        nummern = [n for n, k in enumerate(spalten) if k in _NAMENS_SPALTEN]
        for start, zeile in zeilen[i + 1:]:
            zellen = zeile.split(trenner)
            if len(zellen) != len(spalten):
                break
            ab = 0
            for n, zelle in enumerate(zellen):
                wert = zelle.strip()
                if n in nummern and _ZELLE_NAME.fullmatch(wert):
                    a = start + ab + zelle.find(wert)
                    yield Fund(a, a + len(wert), "PERSON", wert)
                ab += len(zelle) + len(trenner)


def _luhn(ziffern):
    s, doppelt = 0, False
    for c in reversed(ziffern):
        d = int(c)
        if doppelt:
            d = d * 2 - 9 if d > 4 else d * 2
        s, doppelt = s + d, not doppelt
    return s % 10 == 0


def _steuer_id_ok(wert):
    z = re.sub(r"\D", "", wert)
    if len(z) != 11 or z[0] == "0":
        return False
    wiederholt = [n for n in (z[:10].count(c) for c in set(z[:10])) if n > 1]
    if wiederholt not in ([2], [3]):
        return False
    p = 10
    for c in z[:10]:
        s = (int(c) + p) % 10 or 10
        p = s * 2 % 11
    pruef = 11 - p
    return (0 if pruef == 10 else pruef) == int(z[10])


def _rv_nr_ok(wert):
    n = re.sub(r"\s", "", wert).upper()
    if len(n) != 12 or not (n[:8].isdigit() and n[8].isalpha() and n[9:].isdigit()):
        return False
    tag, monat = int(n[2:4]), int(n[4:6])
    if not (1 <= tag <= 81 and 1 <= monat <= 12):
        return False
    z = n[:8] + f"{ord(n[8]) - 64:02d}" + n[9:11]
    g = [2, 1, 2, 5, 7, 1, 2, 1, 2, 1, 2, 1]
    summe = sum((int(z[i]) * g[i]) // 10 + (int(z[i]) * g[i]) % 10 for i in range(12))
    return summe % 10 == int(n[11])


def _ipv6_ok(wert):
    if wert.count("::") > 1 or wert.count(":") < 2:
        return False
    teile = [t for t in wert.split(":") if t]
    if not teile or not any(re.search(r"[0-9]", t) for t in teile):
        return False
    return ("::" in wert and len(teile) <= 7) or len(teile) == 8


def _iban_ok(wert):
    w = wert.replace(" ", "")
    if not 15 <= len(w) <= 34:
        return False
    w = w[4:] + w[:4]
    return int("".join(str(int(c, 36)) for c in w)) % 97 == 1


def _alle(text):
    for m in EMAIL.finditer(text):
        yield Fund(m.start(), m.end(), "EMAIL", m.group())
    for m in EMAIL_VERSTECKT.finditer(text):
        yield Fund(m.start(), m.end(), "EMAIL", m.group())
    for m in IBAN.finditer(text):
        if _iban_ok(m.group()):
            yield Fund(m.start(), m.end(), "IBAN", m.group())
    for m in KARTE.finditer(text):
        z = re.sub(r"\D", "", m.group())
        if 13 <= len(z) <= 19 and _luhn(z):
            yield Fund(m.start(), m.end(), "KARTE", m.group())
    for m in TELEFON.finditer(text):
        z = re.sub(r"\D", "", m.group())
        if 7 <= len(z) <= 15:
            yield Fund(m.start(), m.end(), "TELEFON", m.group().rstrip(" /-"))
    for m in ADRESSE.finditer(text):
        yield Fund(m.start(), m.end(), "ADRESSE", m.group())
    for rx in (DATUM, DATUM_WORT):
        for m in rx.finditer(text):
            yield Fund(m.start(1), m.end(1), "DATUM", m.group(1))
    for m in ALTER.finditer(text):
        g = next(i for i in range(1, 6) if m.group(i))
        yield Fund(m.start(g), m.end(g), "ALTER", m.group(g))
    for rx, art in ((ADRESSE_PRAEP, "ADRESSE"), (ADRESSE_BINDE, "ADRESSE"), (POSTFACH, "ADRESSE")):
        for m in rx.finditer(text):
            yield Fund(m.start(), m.end(), art, m.group())
    for m in PLZ_ORT.finditer(text):
        if m.group(1).split("-")[0].split()[0] not in _KEIN_ORT:
            yield Fund(m.start(), m.end(), "ADRESSE", m.group())
    for m in STEUER_ID.finditer(text):
        if _steuer_id_ok(m.group()):
            yield Fund(m.start(), m.end(), "ID", m.group())
    for m in UST_ID.finditer(text):
        yield Fund(m.start(), m.end(), "ID", m.group())
    for m in RV_NR.finditer(text):
        if _rv_nr_ok(m.group()):
            yield Fund(m.start(), m.end(), "ID", m.group())
    for m in GEHEIM.finditer(text):
        w = m.group(2)
        kern = w.strip("*„“”\"'«»")
        if not kern or kern[0] in "([{" or len(kern) < 3 or kern.lower().rstrip("!?.") in _KEIN_GEHEIM:
            continue
        mit_trenner = bool(re.search(r"[:=]", m.group(1)))
        if not mit_trenner and not _GEHEIM_ZEICHEN.search(kern.rstrip(".!?")):
            continue                                   # „Login nach Hause“, „User interface“
        a = m.start(2) + w.find(kern)
        yield Fund(a, a + len(kern), "GEHEIM", kern)
    for m in IPV6.finditer(text):
        if _ipv6_ok(m.group()):
            yield Fund(m.start(), m.end(), "IP", m.group())
    for m in ID.finditer(text):
        if re.search(r"\d", m.group(1)):
            yield Fund(m.start(1), m.end(1), "ID", m.group(1).strip())
    for m in KENNZEICHEN.finditer(text):
        if re.match(r"(?:DIN|ISO|EN|IEC|VDE|VDI|DVGW|ATV|DWA)\b", m.group()):
            continue
        yield Fund(m.start(), m.end(), "KENNZEICHEN", m.group())
    for m in IP.finditer(text):
        yield Fund(m.start(), m.end(), "IP", m.group())
    for m in MAIL_KOPF.finditer(text):
        yield Fund(m.start(1), m.end(1), "PERSON", m.group(1))
    for m in NACHNAME_VORNAME.finditer(text):
        for g in (1, 2):
            yield Fund(m.start(g), m.end(g), "PERSON", m.group(g))
    for m in HAUS_NR.finditer(text):
        for g in (1, 2):
            yield Fund(m.start(g), m.end(g), "ADRESSE", m.group(g))
    yield from _tabellen_namen(text)


def ohne_ueberlappung(funde):
    """Überlappen sich Treffer, gewinnt der längste. Ergebnis nach Position sortiert."""
    gewaehlt = []
    for f in sorted(funde, key=lambda f: (-(f.ende - f.start), f.start)):
        if all(f.ende <= g.start or f.start >= g.ende for g in gewaehlt):
            gewaehlt.append(f)
    return sorted(gewaehlt, key=lambda f: f.start)


def finde_regeln(text):
    """Alle Regel-Treffer im Text (Fund-Liste, sortiert, ohne Überlappung)."""
    if not text:
        return []
    funde = []
    for f in _alle(text):
        # Wert ohne Leerzeichen am Rand, Position passend dazu
        roh = text[f.start:f.ende]
        links = len(roh) - len(roh.lstrip())
        wert = roh.strip().rstrip(" /-")
        funde.append(Fund(f.start + links, f.start + links + len(wert), f.art, wert))
    return ohne_ueberlappung(funde)


HEIKEL = {
    "Gesundheit": ("diabetes", "krebs", "tumor", "depression", "diagnose", "krank", "therapie", "psych",
                   "medikament", "behinderung", "schwanger", "hiv", "aids", "burnout", "demenz", "epilepsie",
                   "sucht", "alkoholiker", "arztbrief", "befund", "hörgerät", "rollstuhl", "reha", "klinik"),
    "Religion": ("religion", "muslim", "jüdisch", "konfession", "kirchenaustritt", "atheist", "katholisch",
                 "evangelisch", "glaubensgemeinschaft"),
    "Gewerkschaft": ("gewerkschaft", "verdi", "ig metall"),
    "Sexualität": ("homosexuell", "schwul", "lesbisch", "bisexuell", "transgender", "sexuelle orientierung"),
    "Strafsachen": ("vorstraf", "straftat", "verurteilt", "haftstrafe", "bewährungsstrafe", "ermittlungsverfahren",
                    "führungszeugnis"),
    "Herkunft": ("ethnisch", "hautfarbe", "migrationshintergrund"),
    "Politik": ("parteimitglied", "parteizugehörigkeit", "politische einstellung", "politische meinung"),
    "Biometrie/Genetik": ("fingerabdruck", "genetisch", "erbkrankheit", "biometrisch"),
}


def finde_heikel(text):
    """Kategorien besonders geschützter Daten, auf die der Text hindeutet (nur Hinweis, keine Garantie)."""
    klein = (text or "").lower()
    return [kat for kat, woerter in HEIKEL.items()
            if any(re.search(r"(?<![a-zäöüß])" + re.escape(w), klein) for w in woerter)]

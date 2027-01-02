"""Hypothek rechnen und die Zahlen aus dem Vertrag oder Jahresauszug der Bank lesen. Alles auf diesem Laptop, ohne KI und ohne Internet.

Beträge in Cent, Zinssatz in Tausendstel Prozent (3,65 % = 3650). Gerechnet wird mit monatlichen Zinsen, wie bei deutschen Annuitätendarlehen üblich.
"""
import calendar
import datetime
import io
import logging
import re

MEHR = (5_000, 10_000, 20_000, 30_000, 50_000)          # „Was wäre, wenn wir jeden Monat mehr zahlen?“


def _monat(tag, n):
    m = tag.year * 12 + tag.month - 1 + n
    return datetime.date(m // 12, m % 12 + 1, min(tag.day, calendar.monthrange(m // 12, m % 12 + 1)[1]))


def plan(rest, zins, rate):
    """[(Zinsen, Tilgung, Rest danach)] je Monat bis alles bezahlt ist. None: Die Rate deckt nicht mehr als die Zinsen."""
    out = []
    while rest > 0:
        z = round(rest * zins / 1_200_000)
        if rate <= z or len(out) >= 1200:
            return None
        t = min(rate - z, rest)
        rest -= t
        out.append((z, t, rest))
    return out


def bild(k, heute):
    """Alles, was die Seite über einen Kredit zeigt. Die Restschuld wird ab dem eingetragenen Tag Monat für Monat weitergerechnet."""
    stand, p = datetime.date.fromisoformat(k["stand"]), plan(k["rest"], k["zins"], k["rate"])
    n = 0
    while _monat(stand, n + 1) <= heute and n < 1200:
        n += 1
    b = {**k, "gilt": stand <= heute, "ende": "", "rest_bindung": None, "naechste": None, "zinsen": None, "jahre": [], "mehr": [], "start": k["rest"]}
    if p is None:
        return b
    b["rest"] = (p[n - 1][2] if n <= len(p) else 0) if n else k["rest"]
    weiter = p[n:]
    if not weiter:
        return b
    b["naechste"] = {"zins": weiter[0][0], "tilgung": weiter[0][1]}
    b["zinsen"] = sum(x[0] for x in weiter)
    b["ende"] = _monat(stand, len(p)).isoformat()[:7]
    je = {}
    for i, (z, t, rest) in enumerate(p, 1):
        if i > n:
            j = je.setdefault(_monat(stand, i).year, {"jahr": _monat(stand, i).year, "zins": 0, "tilgung": 0, "rest": 0})
            j["zins"] += z
            j["tilgung"] += t
            j["rest"] = rest
    b["jahre"] = list(je.values())
    if k["bindung"]:
        bis = datetime.date.fromisoformat(k["bindung"])
        m = sum(_monat(stand, i) <= bis for i in range(1, len(p) + 1))
        b["rest_bindung"] = p[m - 1][2] if m else k["rest"]
    for plus in MEHR:
        q = plan(b["rest"], k["zins"], k["rate"] + plus)
        b["mehr"].append({"plus": plus, "monate": len(weiter) - len(q), "gespart": b["zinsen"] - sum(x[0] for x in q), "ende": _monat(stand, n + len(q)).isoformat()[:7]})
    return b


# ---------- Zahlen aus dem PDF der Bank ----------
_BETRAG = r"(\d{1,3}(?:\.\d{3})+(?:,\d{2})?|\d+,\d{2}|\d{4,7})(?![\d.,]*\d)"
_DATUM = r"(\d{1,2}\.\s?\d{1,2}\.\s?\d{4}|\d{1,2}\.\s?(?:Januar|Februar|März|April|Mai|Juni|Juli|August|September|Oktober|November|Dezember)\s\d{4})"
_DAZWISCHEN = r"(?:[^\d\n]|\d{1,2}\.\d{1,2}\.\d{4}){0,80}?\n?[^\d\n]{0,40}?"
_MONATE = ["januar", "februar", "märz", "april", "mai", "juni", "juli", "august", "september", "oktober", "november", "dezember"]
_SUCHE = (
    ("rest", _BETRAG, (r"restschuld|restkapital|darlehensstand|restdarlehen", r"netto-?darlehensbetrag|darlehensbetrag|darlehenssumme|darlehensnennbetrag|kreditbetrag|kreditsumme"), r"ende|ablauf|nach\b|voraussichtlich"),
    ("zins", r"(\d{1,2}[.,]\d{1,3})\s*%", (r"sollzins(?:satz)?|nominalzins(?:satz)?", r"zinssatz"), r"effektiv|verzug"),
    ("rate", _BETRAG, (r"monatliche\w*\s+(?:rate|leistung|zahlung|annuität|teilzahlung|gesamtrate)|monatsrate|leistungsrate|ratenhöhe|höhe der (?:monatlichen )?rate", r"annuität\b"), r"letzte|schluss|anzahl"),
    ("bindung", _DATUM, (r"zinsbindung|zinsfestschreibung|zinsbindungsfrist|festgeschrieben",), r"$^"),
    ("wert", _BETRAG, (r"kaufpreis",), r"$^"),
)


def _iso(text):
    m = re.fullmatch(r"(\d{1,2})\.\s?(\d{1,2}|\w+)\.?\s?(\d{4})", text.strip())
    try:
        return datetime.date(int(m[3]), int(m[2]) if m[2].isdigit() else _MONATE.index(m[2].lower()) + 1, int(m[1])).isoformat()
    except (TypeError, ValueError):
        return ""


def lesen(roh):
    """-> {"rest": {"wert", "stelle"}, "zins", "rate", "bindung", "wert", "stand"} – nur was gefunden wurde. Leer, wenn es nicht nach einem Kredit aussieht."""
    logging.getLogger("pdfminer").setLevel(logging.ERROR)
    import pdfplumber
    try:
        with pdfplumber.open(io.BytesIO(roh)) as p:
            text = "\n".join(s.extract_text() or "" for s in p.pages[:60])
    except Exception:
        return {}
    if not re.search(r"darlehen|kredit|hypothek", text, re.I):
        return {}
    out = {}
    for feld, wert, namen, nicht in _SUCHE:
        for name in namen:
            luecke = r"[^\n]{0,80}?\n?[^\d\n]{0,40}?" if feld == "bindung" else _DAZWISCHEN
            for m in re.finditer(rf"(?:{name}){luecke}{wert}", text, re.I):
                davor = text[text.rfind("\n", 0, m.start()) + 1:m.start()]
                if re.search(nicht, davor[-40:] + m.group(0)[:-len(m.group(1))], re.I):
                    continue
                w = _iso(m.group(1)) if feld == "bindung" else m.group(1).replace(".", ",") if feld == "zins" else m.group(1)
                if not w:
                    continue
                out[feld] = {"wert": w, "stelle": re.sub(r"\s+", " ", davor + m.group(0)).strip()[-120:]}
                tag = re.search(r"\d{1,2}\.\d{1,2}\.\d{4}", m.group(0)) if feld == "rest" else None
                if tag and _iso(tag.group(0)):
                    out["stand"] = {"wert": _iso(tag.group(0)), "stelle": out[feld]["stelle"]}
                break
            if feld in out:
                break
    return out if "rest" in out and len(out) >= 2 else {}

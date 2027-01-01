"""Bibel offline (20.12.2026): die Lutherbibel 1912 (gemeinfrei) liegt bei Walter auf dem Laptop.
Seit 21.12.2026 auch die Menge-Bibel 1939 (gemeinfrei, genauer und leichter zu lesen) – sie ist jetzt der Standard,
Luther 1912 gibt es auf Wunsch oder zum Vergleich („beide“).

Wozu: Das eigene, kleine Gehirn weiß wenig und rät sonst (gemessen: „Nazareth“ statt Bethlehem). Bei Glaubensfragen
bekommt es die passenden Verse mitgeliefert und antwortet aus der Schrift. Auch die großen Gehirne können über das
Werkzeug „bibel_nachschlagen“ Bibelstellen lesen oder suchen – ohne Internet.
"""
import gzip
import json
import math
import os
import re
import threading
from pathlib import Path

ORDNER = Path(__file__).resolve().parent / "bibel"
DATEI = {"menge": "menge1939.txt.gz", "luther": "luther1912.txt.gz"}
TITEL = {"menge": "Menge-Bibel 1939", "luther": "Lutherbibel 1912", "walter": "Omega-Bibel (nach Luther 1912)"}   # Name seit 22.12.2026 auf Bens Wunsch: Omega
# Walter-Fassung (bibel_modern.py): wächst Buch für Buch, liegt in den Daten (je Buch eine .txt), nicht im Programm
WALTER_ORDNER = Path(os.environ.get("LOCALAPPDATA", ".")) / "Watson" / "bibel_modern"
STANDARD = "menge"
PFAD = ORDNER / DATEI[STANDARD]
_CACHE = {}

BUECHER = [
    ("GEN", "1. Mose"), ("EXO", "2. Mose"), ("LEV", "3. Mose"), ("NUM", "4. Mose"), ("DEU", "5. Mose"),
    ("JOS", "Josua"), ("JDG", "Richter"), ("RUT", "Rut"), ("1SA", "1. Samuel"), ("2SA", "2. Samuel"),
    ("1KI", "1. Könige"), ("2KI", "2. Könige"), ("1CH", "1. Chronik"), ("2CH", "2. Chronik"), ("EZR", "Esra"),
    ("NEH", "Nehemia"), ("EST", "Ester"), ("JOB", "Hiob"), ("PSA", "Psalm"), ("PRO", "Sprüche"),
    ("ECC", "Prediger"), ("SOL", "Hoheslied"), ("ISA", "Jesaja"), ("JER", "Jeremia"), ("LAM", "Klagelieder"),
    ("EZE", "Hesekiel"), ("DAN", "Daniel"), ("HOS", "Hosea"), ("JOE", "Joel"), ("AMO", "Amos"), ("OBA", "Obadja"),
    ("JON", "Jona"), ("MIC", "Micha"), ("NAH", "Nahum"), ("HAB", "Habakuk"), ("ZEP", "Zefanja"), ("HAG", "Haggai"),
    ("ZEC", "Sacharja"), ("MAL", "Maleachi"), ("MAT", "Matthäus"), ("MAR", "Markus"), ("LUK", "Lukas"),
    ("JOH", "Johannes"), ("ACT", "Apostelgeschichte"), ("ROM", "Römer"), ("1CO", "1. Korinther"),
    ("2CO", "2. Korinther"), ("GAL", "Galater"), ("EPH", "Epheser"), ("PHI", "Philipper"), ("COL", "Kolosser"),
    ("1TH", "1. Thessalonicher"), ("2TH", "2. Thessalonicher"), ("1TI", "1. Timotheus"), ("2TI", "2. Timotheus"),
    ("TIT", "Titus"), ("PHM", "Philemon"), ("HEB", "Hebräer"), ("JAM", "Jakobus"), ("1PE", "1. Petrus"),
    ("2PE", "2. Petrus"), ("1JO", "1. Johannes"), ("2JO", "2. Johannes"), ("3JO", "3. Johannes"), ("JUD", "Judas"),
    ("REV", "Offenbarung"),
]
BUCHNAME = dict(BUECHER)
ZEILE = re.compile(r"^([1-3A-Z]{3}) (\d+):(\d+) (.+)$")
STOP = set("und die der das den dem des ein eine einer eines ist war wird ward sind ich du er sie es wir ihr mit von "
           "zu zum zur auf aus bei für fur nach über unter wie was wer wo wann warum welche welcher welches in im an "
           "am als auch noch nicht so da daß dass denn aber oder wenn sein seine seinen ihn ihm ihre mir mich dir dich "
           "uns euch hat haben hatte sagt sagte sprach spricht bibel steht stehen gibt geht bitte kannst sag erkläre "
           "antworte antwort wort einem einen stadt".split())
GLAUBE = re.compile(r"\b(jesus|jesu|christus|gott|gottes|herr[n]?|heilig|bibel|bibelstelle|vers|evangelium|apostel|"
                    r"prophet|psalm|gebet|beten|glaube|glauben|sünde|vergebung|vergeben|gnade|engel|himmel|hölle|"
                    r"kreuz|auferstehung|ostern|weihnacht|taufe|abendmahl|mose|abraham|david|paulus|petrus|maria|"
                    r"josef|johannes|matthäus|markus|lukas|israel|jerusalem|bethlehem|nazareth|segen|amen|"
                    r"gebot|gebote|schöpfung|sabbat|pharisäer|jünger|messias|erlöser|heiland)\b", re.I)


# Kernstellen zu häufigen Themen (Wortanfang in der Frage -> Bibelstellen), damit nicht zufällige Verse kommen
THEMEN = [
    (("vergeb", "vergib", "verzeih"), ["Matthäus 6,14-15", "Epheser 4,32", "Kolosser 3,13", "1. Johannes 1,9"]),
    (("gebot",), ["Matthäus 22,37-40", "2. Mose 20,1-17"]),
    (("bete", "gebet", "vaterunser"), ["Matthäus 6,9-13", "Philipper 4,6-7"]),
    (("liebe", "lieben"), ["1. Korinther 13,4-7", "Johannes 13,34-35", "1. Johannes 4,7-8"]),
    (("sorge", "angst", "fürcht", "furcht"), ["Matthäus 6,33-34", "Philipper 4,6-7", "Jesaja 41,10"]),
    (("glaub",), ["Hebräer 11,1", "Johannes 3,16", "Römer 10,9-10"]),
    (("gnade", "erlös", "gerett", "rettung"), ["Epheser 2,8-9", "Römer 3,23-24", "Johannes 3,16"]),
    (("jünger", "apostel"), ["Matthäus 10,1-4", "Lukas 6,13"]),
    (("frieden", "friede"), ["Johannes 14,27", "Philipper 4,7"]),
    (("hoffnung", "hoffen"), ["Römer 15,13", "Jeremia 29,11"]),
    (("geboren", "geburt"), ["Matthäus 2,1", "Lukas 2,4-7"]),
    (("auferst", "ostern"), ["Matthäus 28,5-7", "1. Korinther 15,3-4"]),
    (("trost", "trauer", "traurig"), ["Psalm 23,1-4", "Matthäus 5,4", "2. Korinther 1,3-4"]),
]


def _woerter(text):
    return [w[:6] for w in re.findall(r"[a-zäöüß]{3,}", (text or "").lower()) if w not in STOP]


def _pfad(pfad=None, uebersetzung=None):
    if pfad:
        return Path(pfad)
    if uebersetzung in DATEI:
        return ORDNER / DATEI[uebersetzung]
    if uebersetzung == "walter":
        return WALTER_ORDNER
    return Path(PFAD)


def _rohtext(pfad):
    if pfad == WALTER_ORDNER and not pfad.exists():      # Omega-Fassung noch nicht angelegt -> leer statt Absturz
        return ""
    if pfad.is_dir():
        return "\n".join(f.read_text(encoding="utf-8") for f in sorted(pfad.glob("*.txt")))
    return gzip.decompress(pfad.read_bytes()).decode("utf-8")


def _stand(pfad):
    """Ordner (Walter-Fassung) ändert sich, wenn ein Buch fertig wird -> dann neu laden."""
    if pfad.is_dir():
        return tuple((f.name, f.stat().st_mtime) for f in sorted(pfad.glob("*.txt")))
    return None


def laden(pfad=None, uebersetzung=None):
    """-> Liste aller Verse [{"stelle": "Matthäus 2,1", "buch", "kapitel", "vers", "text"}] (einmal geladen)."""
    pfad = _pfad(pfad, uebersetzung)
    stand = _stand(pfad)
    if pfad in _CACHE and _CACHE[pfad].get("stand") == stand:
        return _CACHE[pfad]["verse"]
    verse = []
    for z in _rohtext(pfad).splitlines():
        m = ZEILE.match(z.strip())
        if m and m.group(1) in BUCHNAME:
            b, k, v, t = m.group(1), int(m.group(2)), int(m.group(3)), m.group(4)
            t = re.sub(r"\s*\[\d+:\d+\]\s*", " ", t).strip()      # Luther-Datei: Marken der anderen Zählung
            verse.append({"stelle": f"{BUCHNAME[b]} {k},{v}", "buch": b, "kapitel": k, "vers": v, "text": t})
    index = {}
    for i, v in enumerate(verse):
        for w in set(_woerter(v["text"])):
            index.setdefault(w, []).append(i)
    _CACHE[pfad] = {"verse": verse, "index": index, "stand": stand}
    return verse


def _themen(frage, pfad):
    roh = set(re.findall(r"[a-zäöüß]{3,}", (frage or "").lower()))
    out = []
    for anfaenge, stellen in THEMEN:
        if any(w.startswith(a) for w in roh for a in anfaenge):
            for st in stellen:
                out += stelle(st, pfad)
    return out


def suchen(frage, anzahl=3, pfad=None, uebersetzung=None):
    """Die Verse, die am besten zur Frage passen: zuerst Kernstellen zum Thema, dann Wortsuche (seltene gemeinsame
    Wörter zählen mehr; beim besten Treffer kommen die Nachbarverse mit). -> Liste wie laden()"""
    pfad = _pfad(pfad, uebersetzung)
    verse = laden(pfad)
    kern = _themen(frage, pfad)
    if kern:
        return kern[:max(anzahl, 4)]
    index = _CACHE[pfad]["index"]
    q = set(_woerter(frage))
    punkte = {}
    for w in q:
        treffer = index.get(w, [])
        if not treffer:
            continue
        gewicht = math.log(len(verse) / len(treffer))
        for i in treffer:
            punkte[i] = punkte.get(i, 0) + gewicht
    noetig = 2 if len(q) >= 2 else 1
    treffer_von = {w: set(index.get(w, [])) for w in q}
    gut = [(p, i) for i, p in punkte.items() if sum(1 for w in q if i in treffer_von[w]) >= noetig]
    if not gut and punkte:              # kein Vers mit allen wichtigen Wörtern -> das seltenste Wort allein zählt
        # Namen/Hauptwörter (groß geschrieben, nicht am Satzanfang) zuerst – „besiegt“ passte sonst zu „besiegelt“
        gross = set(_woerter(" ".join(re.findall(r"(?<=\s)[A-ZÄÖÜ][a-zäöüß]{2,}", frage or ""))))
        kandidaten = [w for w in q if treffer_von[w] and w in gross] or [w for w in q if treffer_von[w]]
        selten = min(kandidaten, key=lambda w: len(treffer_von[w]))
        if len(treffer_von[selten]) <= 60:
            gut = [(punkte[i], i) for i in treffer_von[selten]]
    gut.sort(key=lambda x: (-x[0], x[1]))
    if not gut:
        return []
    beste = gut[0][1]
    out = [i for i in (beste - 1, beste, beste + 1)
           if 0 <= i < len(verse) and verse[i]["buch"] == verse[beste]["buch"]]
    out += [i for _, i in gut[1:] if i not in out]
    return [verse[i] for i in out[:max(anzahl, len(out[:3]))]]


KURZ = {"ps": "Psalm", "mt": "Matthäus", "mk": "Markus", "lk": "Lukas", "jh": "Johannes", "apg": "Apostelgeschichte",
        "spr": "Sprüche", "pred": "Prediger", "hld": "Hoheslied", "jes": "Jesaja", "jer": "Jeremia", "hes": "Hesekiel",
        "dan": "Daniel", "hebr": "Hebräer", "jak": "Jakobus", "offb": "Offenbarung", "1kor": "1. Korinther",
        "2kor": "2. Korinther", "1thess": "1. Thessalonicher", "2thess": "2. Thessalonicher", "1tim": "1. Timotheus",
        "2tim": "2. Timotheus", "1petr": "1. Petrus", "2petr": "2. Petrus", "1joh": "1. Johannes", "2joh": "2. Johannes",
        "3joh": "3. Johannes", "eph": "Epheser", "phil": "Philipper", "kol": "Kolosser", "gal": "Galater", "röm": "Römer",
        "1mo": "1. Mose", "2mo": "2. Mose", "3mo": "3. Mose", "4mo": "4. Mose", "5mo": "5. Mose", "ri": "Richter"}


def _buch(name):
    n = name.lower().replace(" ", "").replace(".", "")
    n = KURZ.get(n, n).lower().replace(" ", "").replace(".", "")
    for code, voll in BUECHER:
        v = voll.lower().replace(" ", "").replace(".", "")
        if v == n or (len(n) >= 3 and v.startswith(n)):
            return code
    return None


def stelle(text, pfad=None, uebersetzung=None):
    """Bibelstelle lesen, z. B. „Johannes 3,16“, „Joh 3,16-18“, „Psalm 23:1“, „1. Mose 1,1“. -> Liste"""
    m = re.match(r"^\s*((?:[1-3]\.?\s*)?[A-Za-zÄÖÜäöü]+)\s+(\d+)[,:](\d+)(?:\s*-\s*(\d+))?\s*$", text or "")
    if not m:
        return []
    code = _buch(m.group(1))
    if not code:
        return []
    k, von = int(m.group(2)), int(m.group(3))
    bis = int(m.group(4) or von)
    return [v for v in laden(pfad, uebersetzung) if v["buch"] == code and v["kapitel"] == k and von <= v["vers"] <= min(bis, von + 30)]


# ---- Bibel-Leser am Handy (Wunsch des Nutzers, 22.12.2026): Wählregister Buch -> Kapitel -> Vers, dann hinspringen ----
def inhalt(uebersetzung=None):
    """-> [{"code", "name", "verse": [Versanzahl je Kapitel]}] in Bibel-Reihenfolge, nur vorhandene Bücher."""
    zaehler = {}
    for v in laden(uebersetzung=uebersetzung):
        k = zaehler.setdefault(v["buch"], {})
        k[v["kapitel"]] = max(k.get(v["kapitel"], 0), v["vers"])
    out = []
    for code, name in BUECHER:
        if code in zaehler:
            k = zaehler[code]
            out.append({"code": code, "name": name, "verse": [k.get(i, 0) for i in range(1, max(k) + 1)]})
    return out


_JESUS = {}


def jesusworte(code, kap, ue):
    """Worte Jesu („Red-Letter“) -> {vers: [[von_wort, bis_wort], …]}; nur wo der Vers-Text noch genau stimmt."""
    import hashlib
    p = WALTER_ORDNER / "jesus.json" if ue == "walter" else ORDNER / f"jesus_{ue}.json.gz"
    try:
        t = p.stat().st_mtime
    except OSError:
        return {}
    if _JESUS.get(ue, (None,))[0] != t:
        try:
            roh = gzip.decompress(p.read_bytes()) if p.suffix == ".gz" else p.read_bytes()
            _JESUS[ue] = (t, json.loads(roh))
        except (OSError, ValueError):
            return {}
    d = _JESUS[ue][1]
    out = {}
    for v in kapitel(code, kap, ue):
        e = d.get(f"{code} {int(kap)}:{v['vers']}")
        if e and e.get("t") == hashlib.md5(v["text"].encode("utf-8")).hexdigest()[:8]:
            out[v["vers"]] = e["w"]
    return out


def kapitel(code, kap, uebersetzung=None):
    """-> [{"vers", "text"}] eines Kapitels."""
    return [{"vers": v["vers"], "text": v["text"]} for v in laden(uebersetzung=uebersetzung)
            if v["buch"] == code and v["kapitel"] == int(kap)]


def springen(text):
    """Eingabe wie „Hos 1,8“, „Hosea 1“, „joh 3:16“, „Psalm“ -> {"code", "kapitel", "vers"} oder None."""
    m = re.match(r"^\s*((?:[1-3]\.?\s*)?[A-Za-zÄÖÜäöüß]+)\s*(\d+)?(?:\s*[,:.]\s*(\d+))?", text or "")
    if not m:
        return None
    code = _buch(m.group(1))
    if not code:
        return None
    return {"code": code, "kapitel": int(m.group(2) or 1), "vers": int(m.group(3) or 1)}


# ---- Verszählung (22.12.2026): Menge zählt an ~140 Stellen anders als Luther 1912/Walter-Fassung ----
# Gemeinsame Zählung für Querverweise, Markierungen ganzer Verse, Notizen und die Ansicht nebeneinander ist die von
# Luther 1912 (= englische Zählung). menge_zuordnung.txt.gz (tools/bibel_daten.py) sagt, wo Menge abweicht.
_ZUORDNUNG = {}


def _zuordnung():
    if not _ZUORDNUNG:
        hin, her = {}, {}
        try:
            text = gzip.decompress((ORDNER / "menge_zuordnung.txt.gz").read_bytes()).decode("utf-8")
        except OSError:
            text = ""
        for z in text.splitlines():
            if "\t" not in z:
                continue
            a, b = z.split("\t")
            ca, ra = a.split(" ")
            cb, rb = b.split(" ")
            ka, va = map(int, ra.split(":"))
            kb, vb = map(int, rb.split(":"))
            hin[(ca, ka, va)] = (cb, kb, vb)
            her.setdefault((cb, kb, vb), []).append((ca, ka, va))
        menge = {(v["buch"], v["kapitel"], v["vers"]) for v in laden(uebersetzung="menge")} if her else set()
        for s, liste in her.items():      # gleiche Nummer ohne Eintrag = Menge-Vers zeigt auf sich selbst
            if s not in hin and s in menge:
                liste.append(s)
            liste.sort()
        _ZUORDNUNG["hin"], _ZUORDNUNG["her"] = hin, her
        _ZUORDNUNG["belegt"] = set(hin)
    return _ZUORDNUNG


def nach_luther(ue, code, kap, vers):
    """Stelle in der Zählung von ue -> (code, kap, vers) in Luther-Zählung."""
    if ue != "menge":
        return code, int(kap), int(vers)
    return _zuordnung()["hin"].get((code, int(kap), int(vers)), (code, int(kap), int(vers)))


def von_luther(ue, code, kap, vers):
    """Stelle in Luther-Zählung -> Liste von (code, kap, vers) in der Zählung von ue (meist genau eine)."""
    s = (code, int(kap), int(vers))
    if ue != "menge":
        return [s]
    z = _zuordnung()
    if s in z["her"]:
        return z["her"][s]
    if s in z["belegt"]:          # diese Menge-Nummer ist anderswo hin verschoben -> Luther-Vers liegt woanders
        return []
    return [s]


# ---- Markierungen (Wunsch des Nutzers, 22.12.2026): ganzen Vers oder einzelne Wörter farbig markieren ----
# Ganze Verse werden in Luther-Zählung gespeichert (gelten so für jede Übersetzung), Wörter in der eigenen Zählung.
MARK_DATEI = Path(os.environ.get("LOCALAPPDATA", ".")) / "Watson" / "bibel_markierungen.json"
NOTIZ_DATEI = Path(os.environ.get("LOCALAPPDATA", ".")) / "Watson" / "bibel_notizen.json"
FARBEN = ("gelb", "gruen", "blau", "rosa", "orange", "lila")
_SPERRE = __import__("threading").Lock()


def _json_laden(datei):
    import json
    try:
        return json.loads(Path(datei).read_text(encoding="utf-8"))
    except Exception:
        return []


def _json_speichern(datei, daten):
    import json
    datei = Path(datei)
    datei.parent.mkdir(parents=True, exist_ok=True)
    tmp = datei.with_suffix(".tmp")
    tmp.write_text(json.dumps(daten, ensure_ascii=False, indent=0), encoding="utf-8")
    os.replace(tmp, datei)


def _mark_laden(datei=None):
    return _json_laden(datei or MARK_DATEI)


def _im_kapitel(eintraege, code, kap, ue):
    """Einträge (ganze Verse in Luther-Zählung) eines Kapitels in der Zählung von ue, mit "vers" in ue-Zählung."""
    out = []
    for m in eintraege:
        if m.get("code") != code:
            continue
        if m.get("w"):
            if m.get("kap") == int(kap):
                out.append(m)
            continue
        for c, k, v in von_luther(ue, m["code"], m["kap"], m["vers"]):
            if k == int(kap):
                out.append({**m, "vers": v})
    return out


def markierungen(code, kap, datei=None, ue=None):
    """-> Markierungen eines Kapitels: [{"vers", "farbe", "ue", "w": None | [von, bis]}] (Verse in ue-Zählung)."""
    return _im_kapitel(_mark_laden(datei), code, kap, ue)


def markieren(code, kap, vers, farbe, w=None, ue=None, datei=None):
    """Ganzen Vers (w=None, gilt für jede Übersetzung) oder Wörter w=[von, bis] (Wortnummern, nur diese Übersetzung)
    markieren. farbe=None entfernt. Neue Markierung ersetzt eine alte an derselben Stelle. -> Kapitel-Markierungen"""
    if code not in BUCHNAME or (farbe is not None and farbe not in FARBEN):
        raise ValueError("Unbekanntes Buch oder unbekannte Farbe.")
    kap0, vers0 = int(kap), int(vers)
    if w is not None:
        w = sorted([int(w[0]), int(w[1])])
        k, v = kap0, vers0
    else:
        _, k, v = nach_luther(ue, code, kap0, vers0)
    datei = Path(datei or MARK_DATEI)
    with _SPERRE:
        alle = _mark_laden(datei)

        def gleich(m):
            if (m.get("code"), m.get("kap"), m.get("vers")) != (code, k, v):
                return False
            if w is None:
                return m.get("w") is None
            return m.get("w") is not None and m.get("ue") == ue and not (m["w"][1] < w[0] or m["w"][0] > w[1])
        alle = [m for m in alle if not gleich(m)]
        if farbe:
            alle.append({"code": code, "kap": k, "vers": v, "farbe": farbe, "w": w, "ue": ue if w else None,
                         "zeit": __import__("time").time()})
        _json_speichern(datei, alle)
    return markierungen(code, kap0, datei, ue)


# ---- Notizen zu Versen (Stufe 1, 22.12.2026) – in Luther-Zählung, mit Zeit ----
def notizen(code, kap, datei=None, ue=None):
    return _im_kapitel(_json_laden(datei or NOTIZ_DATEI), code, kap, ue)


def notiz_setzen(code, kap, vers, text, ue=None, datei=None):
    """Notiz zu einem Vers schreiben (leer = löschen). -> Kapitel-Notizen"""
    if code not in BUCHNAME:
        raise ValueError("Unbekanntes Buch.")
    text = (text or "").strip()[:20000]
    _, k, v = nach_luther(ue, code, int(kap), int(vers))
    datei = Path(datei or NOTIZ_DATEI)
    with _SPERRE:
        alle = [n for n in _json_laden(datei) if (n.get("code"), n.get("kap"), n.get("vers")) != (code, k, v)]
        if text:
            alle.append({"code": code, "kap": k, "vers": v, "text": text, "zeit": __import__("time").time()})
        _json_speichern(datei, alle)
    return notizen(code, int(kap), datei, ue)


def _versmap(ue):
    return {(v["buch"], v["kapitel"], v["vers"]): v["text"] for v in laden(uebersetzung=ue)}


def register(uebersetzung=None, datei=None, notiz_datei=None):
    """Alle Markierungen und Notizen, neueste zuerst, mit Stelle und Text (Wunsch des Nutzers, 22.12.2026: sehen, was ich
    wann markiert habe). Ganze Verse/Notizen in der Zählung und im Text der gewählten Übersetzung."""
    ue0 = uebersetzung or STANDARD
    texte = {}

    def text(ue, c, k, v):
        if ue not in texte:
            try:
                texte[ue] = _versmap(ue)
            except Exception:
                texte[ue] = {}
        return texte[ue].get((c, k, v), "")
    out = []
    eintraege = [{**m, "art": "markierung"} for m in _mark_laden(datei)] + \
                [{**n, "art": "notiz", "notiz": n.get("text")} for n in _json_laden(notiz_datei or NOTIZ_DATEI)]
    for m in sorted(eintraege, key=lambda m: -(m.get("zeit") or 0)):
        if m.get("w"):
            ue, stellen = m.get("ue") or ue0, [(m["code"], m["kap"], m["vers"])]
        else:
            ue, stellen = ue0, von_luther(ue0, m["code"], m["kap"], m["vers"]) or [(m["code"], m["kap"], m["vers"])]
        c, k, v = stellen[0]
        t = " ".join(text(ue, *s) for s in stellen)
        if m.get("w"):
            t = " ".join(t.split()[m["w"][0] - 1:m["w"][1]])
        out.append({**m, "kap": k, "vers": v, "stelle": f"{BUCHNAME[c]} {k},{v}", "text": t, "zeit": m.get("zeit")})
    return out


# ---- Querverweise (Stufe 1): OpenBible.info, CC BY, größtenteils Treasury of Scripture Knowledge ----
_QV = {}


def _qv_laden():
    if not _QV:
        try:
            text = gzip.decompress((ORDNER / "querverweise.txt.gz").read_bytes()).decode("utf-8")
        except OSError:
            text = ""
        for z in text.splitlines():
            teile = z.split("\t")
            if len(teile) == 3:
                _QV.setdefault(teile[0], []).append((teile[1], int(teile[2])))
        for liste in _QV.values():
            liste.sort(key=lambda x: -x[1])
    return _QV


def querverweise(code, kap, vers, ue=None, anzahl=40):
    """Verwandte Stellen zu einem Vers, beste zuerst. -> [{"stelle", "code", "kap", "vers", "bis", "text", "stimmen"}]
    Stellen und Text in der Zählung/Übersetzung ue."""
    ue = ue or STANDARD
    c, k, v = nach_luther(ue, code, kap, vers)
    texte = _versmap(ue)
    out = []
    for ziel, stimmen in _qv_laden().get(f"{c} {k}:{v}", [])[:anzahl]:
        zc, rest = ziel.split(" ")
        von, _, bis = rest.partition("-")
        k1, v1 = map(int, von.split(":"))
        k2, v2 = map(int, bis.split(":")) if bis else (k1, v1)
        verse_l = [(zc, k1, x) for x in range(v1, (v2 if k2 == k1 else v1 + 30) + 1)][:4]
        stellen = [s for vl in verse_l for s in von_luther(ue, *vl)]
        stellen = [s for s in stellen if s in texte] or [(zc, k1, v1)]
        a, b = stellen[0], stellen[-1]
        name = f"{BUCHNAME[zc]} {a[1]},{a[2]}" + (f"-{b[2]}" if b != a and b[1] == a[1] else "")
        if bis and k2 != k1:
            name = f"{BUCHNAME[zc]} {a[1]},{a[2]}-{k2},{v2}"
        out.append({"stelle": name, "code": zc, "kap": a[1], "vers": a[2], "text": " ".join(texte.get(s, "") for s in stellen),
                    "stimmen": stimmen})
    return out


# ---- Themen (25.12.2026): OpenBible.info Topical Bible, CC BY 4.0 – nur Thema→Stelle, deutsche Namen eigene Arbeit ----
_TH = {}
_TH_SPERRE = threading.Lock()


def _th_norm(t):
    """Vergleichsform: klein, Umlaute/ß gefaltet (ü = ue = u), nur Buchstaben/Ziffern/Leerzeichen."""
    t = (t or "").lower().replace("ß", "ss").replace("ae", "a").replace("oe", "o").replace("ue", "u")
    t = t.replace("ä", "a").replace("ö", "o").replace("ü", "u")
    return " ".join(re.findall(r"[a-z0-9]+", t))


def _th_laden():
    with _TH_SPERRE:                               # Server beantwortet Anfragen parallel: erst ganz bauen, dann setzen
        if not _TH:
            try:
                liste = json.loads(gzip.decompress((ORDNER / "themen.json.gz").read_bytes()).decode("utf-8"))
            except (OSError, ValueError, EOFError):
                liste = []
            vers = {}
            for x in liste:
                for st in x["stellen"]:
                    vers.setdefault(tuple(st[:3]), set()).add(x["id"])
            _TH.update({"liste": liste, "id": {x["id"]: x for x in liste},
                        # deutsche Namen (fehlt die Übersetzung, steht dort der englische Name – der zählt nur als englisch)
                        "namen": [(x, [_th_norm(n) for n in x["de"] if n != x["id"]] + [_th_norm(x["id"])]) for x in liste],
                        "vers": vers})
        return _TH


def themen_suche(text, anzahl=12):
    """Themen zu einer Eingabe (deutsch oder englisch, Umlaute egal), beste zuerst.
    -> [{"id", "name", "en", "n"}]  (n = Anzahl Stellen)"""
    q = _th_norm(text)
    if not q:
        return []
    treffer = []
    for x, namen in _th_laden()["namen"]:
        letzt = len(namen) - 1                     # der letzte Name ist der englische: nicht mitten im Wort suchen
        rang = min((0 if n == q and i == 0 else 0.5 if n == q else 1 if n.startswith(q) else 2 if (" " + q) in (" " + n)
                    else 3 if q in n and i < letzt and len(q) >= 3 else 9) for i, n in enumerate(namen))
        if rang < 9:
            treffer.append((rang, -x["stimmen"], x))
    treffer.sort(key=lambda t: (t[0], t[1]))
    return [{"id": x["id"], "name": x["de"][0], "en": x["id"], "n": len(x["stellen"])} for _, _, x in treffer[:anzahl]]


def thema(tid, ue=None, anzahl=20):
    """Ein Thema mit seinen Versen (beste zuerst, Text in ue) und verwandten Themen.
    -> {"id", "name", "en", "verse": [{"stelle", "code", "kap", "vers", "text", "stimmen"}], "verwandt": [{"id", "name"}]}"""
    th = _th_laden()
    x = th["id"].get(tid)
    if not x:
        return {"error": "Dieses Thema kenne ich nicht."}
    ue = ue or STANDARD
    texte = _versmap(ue)
    verse = []
    gesehen = set()
    for zc, k1, v1, k2, v2, stimmen in x["stellen"][:anzahl]:
        if (zc, k1, v1) in gesehen:
            continue                                  # gleicher Anfangsvers schon gezeigt (z. B. Ps 23,1-4 und 23,1)
        gesehen.add((zc, k1, v1))
        if k2 - k1 > 1:
            k2, v2 = k1, v1                           # Riesenbereich (Daten-Unsinn wie Mk 7,32-16,20) -> nur Anfangsvers
        verse_l = [(zc, k1, n) for n in range(v1, (v2 if k2 == k1 else v1 + 30) + 1)][:4]
        stellen = [s for vl in verse_l for s in von_luther(ue, *vl)]
        stellen = [s for s in stellen if texte.get(s, "").strip()]
        if not stellen:
            continue                                  # Teil-Bibel ohne diesen Vers
        a, b = stellen[0], stellen[-1]
        name = f"{BUCHNAME[zc]} {a[1]},{a[2]}" + (f"-{b[2]}" if b != a and b[1] == a[1] else "")
        if k2 != k1:
            ende = (von_luther(ue, zc, k2, v2) or [(zc, k2, v2)])[-1]
            name = f"{BUCHNAME[zc]} {a[1]},{a[2]}-{ende[1]},{ende[2]}"
        verse.append({"stelle": name, "code": zc, "kap": a[1], "vers": a[2],
                      "text": " ".join(texte[s] for s in stellen), "stimmen": stimmen})
    gemeinsam = {}
    for st in x["stellen"]:
        for andere in th["vers"].get(tuple(st[:3]), ()):
            if andere != tid:
                gemeinsam[andere] = gemeinsam.get(andere, 0) + 1
    beste = sorted(gemeinsam, key=lambda a: (-gemeinsam[a], -th["id"][a]["stimmen"]))[:8]
    return {"id": tid, "name": x["de"][0], "en": tid, "verse": verse,
            "verwandt": [{"id": a, "name": th["id"][a]["de"][0]} for a in beste]}


def parallel(code, kap, basis=None, andere=("walter", "menge", "luther")):
    """Ansicht nebeneinander: je Vers des Kapitels (Zählung von basis) die Texte aller Übersetzungen.
    -> {"fassungen": [...], "zeilen": [{"vers", "texte": {ue: text}}]}"""
    basis = basis or STANDARD
    fassungen = [basis] + [u for u in andere if u != basis]
    karten = {}
    for u in fassungen:
        try:
            karten[u] = _versmap(u)
        except Exception:
            karten[u] = {}
    fassungen = [u for u in fassungen if karten[u]]
    zeilen = []
    for v in kapitel(code, kap, basis):
        lv = nach_luther(basis, code, kap, v["vers"])
        texte = {}
        for u in fassungen:
            if u == basis:
                texte[u] = v["text"]
            else:
                ziel = von_luther(u, *lv)
                # mehrere Basis-Verse können auf denselben Luther-Vers zeigen (Psalm-Überschrift): nur einmal zeigen
                texte[u] = " ".join(karten[u].get(s, "") for s in ziel)
        zeilen.append({"vers": v["vers"], "texte": texte})
    for u in fassungen[1:]:          # Doppelte bei zusammengelegten Versen entfernen
        vorher = None
        for z in zeilen:
            if z["texte"][u] == vorher:
                z["texte"][u] = ""
            else:
                vorher = z["texte"][u]
    return {"fassungen": fassungen, "zeilen": zeilen}


# ---- Stufe 2: Grundtext (STEPBible-Data, Tyndale House Cambridge, CC BY 4.0) ----
# grundtext.txt.gz: je Vers (Luther-Zählung) die hebräischen/griechischen Wörter „Wort~Umschrift~Englisch~Strong~Grammatik“.
# lexikon.json.gz: Strong -> [Grundform, Umschrift, Wortart, engl. Kurzbedeutung, Erklärung (engl.)]
# lexikon_de.json.gz: Strong -> deutsche Kurzbedeutung (tools/lexikon_deutsch.py)
_GT = {}


def _gt_laden():
    if not _GT:
        import json
        verse, index = {}, {}
        try:
            text = gzip.decompress((ORDNER / "grundtext.txt.gz").read_bytes()).decode("utf-8")
        except OSError:
            text = ""
        for z in text.splitlines():
            stelle, _, woerter = z.partition("\t")
            c, r = stelle.split(" ")
            k, v = map(int, r.split(":"))
            liste = [w.split("~") for w in woerter.split("|") if w]
            verse[(c, k, v)] = liste
            for w in liste:
                if len(w) > 3 and w[3]:
                    index.setdefault(w[3], []).append((c, k, v))
        _GT["verse"], _GT["index"] = verse, index
        for name, schluessel in (("lexikon.json.gz", "lex"), ("lexikon_de.json.gz", "de")):
            try:
                _GT[schluessel] = json.loads(gzip.decompress((ORDNER / name).read_bytes()))
            except OSError:
                _GT[schluessel] = {}
    return _GT


def _grundform(strong):
    """Strong-Nummer im Lexikon finden (Text hat z. B. G3588, Lexikon evtl. G3588 oder G3588G)."""
    lex = _gt_laden()["lex"]
    if strong in lex:
        return strong
    roh = re.sub(r"[A-Z]$", "", strong)
    if roh in lex:
        return roh
    for endung in "GABCDEFH":
        if roh + endung in lex:
            return roh + endung
    return strong


def grammatik(code):
    """Grammatik-Kürzel (griechisch Robinson, hebräisch OSHB) -> deutscher Klartext (so gut es geht)."""
    if not code:
        return ""
    if code.startswith("H"):
        return _grammatik_hebr(code[1:])
    return _grammatik_griech(code)


_GR_ART = {"N": "Nomen", "V": "Verb", "A": "Adjektiv", "T": "Artikel", "P": "Personalpronomen", "R": "Relativpronomen",
           "C": "Reziprokpronomen", "D": "Demonstrativpronomen", "K": "Korrelativpronomen", "I": "Fragepronomen",
           "X": "Indefinitpronomen", "Q": "Korrelativ", "F": "Reflexivpronomen", "S": "Possessivpronomen",
           "ADV": "Adverb", "CONJ": "Konjunktion", "PREP": "Präposition", "PRT": "Partikel", "INJ": "Interjektion",
           "COND": "Bedingungspartikel", "ARAM": "aramäisches Wort", "HEB": "hebräisches Wort"}
_KASUS = {"N": "Nominativ", "G": "Genitiv", "D": "Dativ", "A": "Akkusativ", "V": "Vokativ"}
_ZAHL = {"S": "Singular", "P": "Plural"}
_GESCHL = {"M": "maskulin", "F": "feminin", "N": "neutrum"}
_ZEIT = {"P": "Präsens", "I": "Imperfekt", "F": "Futur", "A": "Aorist", "R": "Perfekt", "L": "Plusquamperfekt",
         "2A": "Aorist", "2R": "Perfekt", "2F": "Futur", "2L": "Plusquamperfekt"}
_GENUS_V = {"A": "Aktiv", "M": "Medium", "P": "Passiv", "E": "Medium/Passiv", "D": "Deponens", "O": "Passiv-Deponens",
            "N": "Medium-Deponens"}
_MODUS = {"I": "Indikativ", "S": "Konjunktiv", "O": "Optativ", "M": "Imperativ", "N": "Infinitiv", "P": "Partizip"}


def _grammatik_griech(code):
    teile = code.split("-")
    art = _GR_ART.get(teile[0], teile[0])
    out = [art]
    if teile[0] == "V" and len(teile) > 1:
        m = re.match(r"^(2?[PIFARL])([AMPEDON])([ISOMNP])", teile[1])
        if m:
            out += [_ZEIT[m.group(1)], _GENUS_V[m.group(2)], _MODUS[m.group(3)]]
        rest = teile[2] if len(teile) > 2 else ""
        if re.match(r"^[123][SP]$", rest):
            out.append(f"{rest[0]}. Person {_ZAHL[rest[1]]}")
        elif re.match(r"^[NGDAV][SP][MFN]$", rest):
            out += [_KASUS[rest[0]], _ZAHL[rest[1]], _GESCHL[rest[2]]]
    elif len(teile) > 1:
        rest = teile[1]
        m = re.match(r"^([123])?([NGDAV])([SP])([MFN])?$", rest)
        if m:
            if m.group(1):
                out.append(f"{m.group(1)}. Person")
            out += [_KASUS[m.group(2)], _ZAHL[m.group(3)]] + ([_GESCHL[m.group(4)]] if m.group(4) else [])
    return ", ".join(out)


_HE_ART = {"N": "Nomen", "V": "Verb", "A": "Adjektiv", "R": "Präposition", "C": "Konjunktion", "D": "Adverb",
           "T": "Partikel", "P": "Pronomen", "S": "Suffix"}
_HE_STAMM = {"q": "Qal", "N": "Nifal", "p": "Piel", "P": "Pual", "h": "Hifil", "H": "Hofal", "t": "Hitpael",
             "o": "Polel", "O": "Polal", "r": "Hitpolel", "m": "Poel", "M": "Poal", "k": "Palel", "K": "Pulal",
             "Q": "Qal Passiv", "l": "Pilpel", "L": "Polpal", "f": "Hitpalpel", "D": "Nitpael", "j": "Pealal",
             "i": "Pilel", "u": "Hotpaal", "c": "Tifil", "v": "Hishtafel", "w": "Nitpael", "y": "Hitpoel", "z": "Hotpael"}
_HE_FORM = {"p": "Perfekt", "q": "Perfekt mit Waw", "i": "Imperfekt", "w": "Imperfekt mit Waw", "h": "Kohortativ",
            "j": "Jussiv", "v": "Imperativ", "r": "Partizip aktiv", "s": "Partizip passiv", "a": "Infinitiv absolutus",
            "c": "Infinitiv constructus"}
_HE_NART = {"c": "", "p": "Eigenname", "g": "Volksname", "t": "Titel"}


def _grammatik_hebr(code):
    out = []
    for teil in code.split("/"):
        if not teil:
            continue
        a = teil[0]
        if a == "V" and len(teil) >= 3:
            s = f"Verb {_HE_STAMM.get(teil[1], '')} {_HE_FORM.get(teil[2], '')}".split()
            rest = teil[3:]
            m = re.match(r"^([123])?([mfbc])?([spd])?", rest)
            if m and m.group(1):
                s.append(f"{m.group(1)}. Person")
            if m and m.group(2) in ("m", "f"):
                s.append({"m": "maskulin", "f": "feminin"}[m.group(2)])
            if m and m.group(3):
                s.append({"s": "Singular", "p": "Plural", "d": "Dual"}[m.group(3)])
            out.append(" ".join(s))
        elif a == "N":
            out.append("Nomen" + (f" ({_HE_NART.get(teil[1:2])})" if _HE_NART.get(teil[1:2]) else ""))
        elif a == "S":
            out.append("Suffix")
        elif a == "T" and teil[1:2] == "d":
            out.append("Artikel")
        else:
            out.append(_HE_ART.get(a, teil))
    return " + ".join(x for x in out if x)


def grundtext(code, kap, vers, ue=None):
    """Hebräische/griechische Wörter eines Verses (Stelle in der Zählung von ue).
    -> {"sprache": "hebr"|"griech", "woerter": [{"wort", "umschrift", "bedeutung", "englisch", "strong", "grammatik"}]}"""
    g = _gt_laden()
    c, k, v = nach_luther(ue or STANDARD, code, kap, vers)
    liste = g["verse"].get((c, k, v), [])
    out = []
    for w in liste:
        w = (w + ["", "", "", "", ""])[:5]
        s = _grundform(w[3]) if w[3] else ""
        lex = g["lex"].get(s, [])
        out.append({"wort": w[0], "umschrift": w[1], "englisch": w[2], "strong": s,
                    "bedeutung": g["de"].get(s) or (lex[3] if len(lex) > 3 else ""), "grammatik": grammatik(w[4])})
    return {"sprache": "griech" if [c for c, _ in BUECHER].index(code) >= 39 else "hebr", "woerter": out}


_LEX_DE = {"t": 0, "d": {}}


def _lex_de():
    """Deutsche Lexikon-Erklärungen (nachts von Walter übersetzt, tools/nacht_uebersetzen.py)."""
    p = Path(os.environ.get("LOCALAPPDATA", ".")) / "Watson" / "bibel_lexikon_de.json"
    try:
        t = p.stat().st_mtime
    except OSError:
        return {}
    if t != _LEX_DE["t"]:
        try:
            _LEX_DE.update(t=t, d=json.loads(p.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            pass
    return _LEX_DE["d"]


def lexikon(strong, ue=None, anzahl=60):
    """Ein Grundwort: Lexikon-Eintrag + Konkordanz (alle Stellen mit diesem Wort, Text in ue).
    -> {"strong", "grundform", "umschrift", "bedeutung", "englisch", "erklaerung", "anzahl", "stellen": [...]}"""
    g = _gt_laden()
    s = _grundform(strong)
    lex = (g["lex"].get(s) or ["", "", "", "", ""])
    alle = []
    for st in g["index"].get(strong, []) + ([] if s == strong else g["index"].get(s, [])):
        if st not in alle:
            alle.append(st)
    ue = ue or STANDARD
    texte = _versmap(ue)
    stellen = []
    for c, k, v in alle[:anzahl]:
        ziel = von_luther(ue, c, k, v) or [(c, k, v)]
        a = ziel[0]
        stellen.append({"stelle": f"{BUCHNAME[c]} {a[1]},{a[2]}", "code": c, "kap": a[1], "vers": a[2],
                        "text": " ".join(texte.get(z, "") for z in ziel)})
    import unicodedata
    return {"strong": s, "grundform": unicodedata.normalize("NFC", lex[0]), "umschrift": lex[1], "wortart": grammatik(lex[2].split(":")[-1]
            if not lex[2].startswith("H") else lex[2].replace(":", "")) if lex[2] else "",
            "bedeutung": g["de"].get(s, ""), "englisch": lex[3], "erklaerung": _lex_de().get(s) or lex[4],
            "erklaerung_deutsch": bool(_lex_de().get(s)), "anzahl": len(alle),
            "stellen": stellen}


# ---- Volltextsuche (Wunsch des Nutzers, 22.12.2026): Wörter in der ganzen Bibel finden ----
_VT = {}


def _norm(t):
    t = t.lower().replace("ß", "ss").replace("ä", "ae").replace("ö", "oe").replace("ü", "ue")
    return re.sub(r"[^a-z0-9 ]+", " ", t)


def volltext(frage, ue=None, bereich="", anzahl=300):
    """Alle Verse, die alle Suchwörter enthalten (Wortanfang, Groß/klein und Umlaute egal).
    "in Anführungszeichen" = genau diese Wortfolge. bereich: "" | "AT" | "NT" | Buchcode.
    -> {"treffer": [{stelle, code, kap, vers, text}], "anzahl": gesamt, "buecher": [{code, name, n}], "woerter": [...]}"""
    ue = ue or STANDARD
    if ue not in _VT:
        reihe = {c: i for i, (c, _) in enumerate(BUECHER)}
        _VT[ue] = sorted(((v, " " + _norm(v["text"]) + " ") for v in laden(uebersetzung=ue)),
                         key=lambda x: (reihe.get(x[0]["buch"], 99), x[0]["kapitel"], x[0]["vers"]))
    phrasen = [_norm(p).strip() for p in re.findall(r'"([^"]+)"', frage or "")]
    rest = re.sub(r'"[^"]*"', " ", frage or "")
    woerter = [w for w in _norm(rest).split() if len(w) >= 2]
    if not woerter and not phrasen:
        return {"treffer": [], "anzahl": 0, "buecher": [], "woerter": []}
    nt = {c for c, _ in BUECHER[39:]}
    treffer, proBuch = [], {}
    for v, t in _VT[ue]:
        if bereich == "AT" and v["buch"] in nt or bereich == "NT" and v["buch"] not in nt:
            continue
        if bereich not in ("", "AT", "NT") and v["buch"] != bereich:
            continue
        if all(" " + w in t for w in woerter) and all(" " + p + " " in t for p in phrasen):
            proBuch[v["buch"]] = proBuch.get(v["buch"], 0) + 1
            if len(treffer) < anzahl:
                treffer.append({"stelle": v["stelle"], "code": v["buch"], "kap": v["kapitel"], "vers": v["vers"], "text": v["text"]})
    buecher = [{"code": c, "name": BUCHNAME.get(c, c), "n": proBuch[c]} for c, _ in BUECHER if c in proBuch]
    return {"treffer": treffer, "anzahl": sum(proBuch.values()), "buecher": buecher,
            "woerter": woerter + [w for p in phrasen for w in p.split()]}


def glaubensfrage(text):
    return bool(GLAUBE.search(text or ""))


def als_text(verse):
    return "\n".join(f"{v['stelle']}: {v['text']}" for v in verse)


def als_lesetext(verse, titel=None):
    """Zum Lesen (Wunsch des Nutzers, 21.12.2026): oben die Bibelstelle als Überschrift, darunter Fließtext ohne
    Versnummern. Zusammenhängende Verse bilden einen Abschnitt; die Nummern bleiben intern gespeichert."""
    gruppen = []
    for v in verse:
        g = gruppen[-1] if gruppen else None
        if g and g[-1]["buch"] == v["buch"] and g[-1]["kapitel"] == v["kapitel"] and g[-1]["vers"] + 1 == v["vers"]:
            g.append(v)
        else:
            gruppen.append([v])
    bloecke = []
    for i, g in enumerate(gruppen):
        kopf = g[0]["stelle"] + (f"–{g[-1]['vers']}" if len(g) > 1 else "")
        zusatz = f" ({titel})" if titel and i == 0 else ""
        bloecke.append(f"**{kopf}**{zusatz}\n\n" + " ".join(v["text"] for v in g))
    return "\n\n".join(bloecke)


TOOL = {"type": "function", "function": {
    "name": "watson__bibel_nachschlagen",
    "description": "Liest Bibelstellen (offline) oder sucht passende Verse zu einem Thema. Standard ist die "
                   "Menge-Bibel 1939 (genau, gut lesbar); Luther 1912 auf Wunsch oder „beide“ zum Vergleich. "
                   "Nutze es bei Glaubensfragen, statt aus dem Gedächtnis zu zitieren. Gib Bibeltext so weiter, wie er "
                   "kommt: die Stelle als Überschrift, darunter Fließtext ohne Versnummern.",
    "parameters": {"type": "object", "properties": {
        "stelle": {"type": "string", "description": "Bibelstelle, z. B. „Johannes 3,16“ oder „Psalm 23,1-6“"},
        "suche": {"type": "string", "description": "Stichworte, z. B. „Vergebung Feinde lieben“"},
        "uebersetzung": {"type": "string", "enum": ["menge", "luther", "omega", "beide"],
                         "description": "Welche Bibel: menge (Standard), luther, omega (Omega-Bibel: Bens eigene "
                                        "Übertragung von Luther 1912 in heutiges Deutsch) oder beide (Menge + Luther)"}}}}}


NAME = TOOL["function"]["name"]


def werkzeug(args):
    wahl = (args.get("uebersetzung") or STANDARD).lower()
    if wahl == "omega":                      # Omega-Bibel = intern weiter "walter" (Ordner bibel_modern)
        wahl = "walter"
    if wahl == "beide":
        return "\n\n".join(werkzeug({**args, "uebersetzung": u}) for u in ("menge", "luther"))
    u = wahl if wahl in DATEI or wahl == "walter" else None     # None -> PFAD (Standard)
    titel = TITEL[u or STANDARD]
    if args.get("stelle"):
        v = stelle(args["stelle"], uebersetzung=u)
        if not v and u == "walter":
            return f"„{args['stelle']}“ ist in der Omega-Bibel nicht zu finden. Nimm solange menge oder luther."
        return als_lesetext(v, titel) if v else f"Die Stelle „{args['stelle']}“ habe ich nicht gefunden."
    if args.get("suche"):
        v = suchen(args["suche"], 5, uebersetzung=u)
        return als_lesetext(v, titel) if v else "Dazu habe ich keine passenden Verse gefunden."
    return "Bitte eine Stelle oder Stichworte angeben."

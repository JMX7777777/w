"""Bibel offline (20.12.2026): die Lutherbibel 1912 (gemeinfrei) liegt bei Walter auf dem Laptop.
Seit 21.12.2026 auch die Menge-Bibel 1939 (gemeinfrei, genauer und leichter zu lesen) – sie ist jetzt der Standard,
Luther 1912 gibt es auf Wunsch oder zum Vergleich („beide“).

Wozu: Das eigene, kleine Gehirn weiß wenig und rät sonst (gemessen: „Nazareth“ statt Bethlehem). Bei Glaubensfragen
bekommt es die passenden Verse mitgeliefert und antwortet aus der Schrift. Auch die großen Gehirne können über das
Werkzeug „bibel_nachschlagen“ Bibelstellen lesen oder suchen – ohne Internet.
"""
import gzip
import math
import os
import re
from pathlib import Path

ORDNER = Path(__file__).resolve().parent / "bibel"
DATEI = {"menge": "menge1939.txt.gz", "luther": "luther1912.txt.gz"}
TITEL = {"menge": "Menge-Bibel 1939", "luther": "Lutherbibel 1912", "walter": "Walter-Fassung nach Luther 1912"}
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


def _buch(name):
    n = name.lower().replace(" ", "").replace(".", "")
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


# ---- Bibel-Leser am Handy (Wunsch Jim, 22.12.2026): Wählregister Buch -> Kapitel -> Vers, dann hinspringen ----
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


# ---- Markierungen (Wunsch Jim, 22.12.2026): ganzen Vers oder einzelne Wörter farbig markieren ----
MARK_DATEI = Path(os.environ.get("LOCALAPPDATA", ".")) / "Watson" / "bibel_markierungen.json"
FARBEN = ("gelb", "gruen", "blau", "rosa", "orange", "lila")
_MARK_SPERRE = __import__("threading").Lock()


def _mark_laden(datei=None):
    import json
    try:
        return json.loads(Path(datei or MARK_DATEI).read_text(encoding="utf-8"))
    except Exception:
        return []


def markierungen(code, kap, datei=None):
    """-> Markierungen eines Kapitels: [{"vers", "farbe", "ue", "w": None | [von, bis]}]."""
    return [m for m in _mark_laden(datei) if m.get("code") == code and m.get("kap") == int(kap)]


def markieren(code, kap, vers, farbe, w=None, ue=None, datei=None):
    """Ganzen Vers (w=None, gilt für jede Übersetzung) oder Wörter w=[von, bis] (Wortnummern, nur diese Übersetzung)
    markieren. farbe=None entfernt. Neue Markierung ersetzt eine alte an derselben Stelle. -> Kapitel-Markierungen"""
    import json
    if code not in BUCHNAME or (farbe is not None and farbe not in FARBEN):
        raise ValueError("Unbekanntes Buch oder unbekannte Farbe.")
    kap, vers = int(kap), int(vers)
    if w is not None:
        w = sorted([int(w[0]), int(w[1])])
    datei = Path(datei or MARK_DATEI)
    with _MARK_SPERRE:
        alle = _mark_laden(datei)

        def gleich(m):
            if (m.get("code"), m.get("kap"), m.get("vers")) != (code, kap, vers):
                return False
            if w is None:
                return m.get("w") is None
            return m.get("w") is not None and m.get("ue") == ue and not (m["w"][1] < w[0] or m["w"][0] > w[1])
        alle = [m for m in alle if not gleich(m)]
        if farbe:
            alle.append({"code": code, "kap": kap, "vers": vers, "farbe": farbe, "w": w, "ue": ue if w else None,
                         "zeit": __import__("time").time()})
        datei.parent.mkdir(parents=True, exist_ok=True)
        tmp = datei.with_suffix(".tmp")
        tmp.write_text(json.dumps(alle, ensure_ascii=False, indent=0), encoding="utf-8")
        os.replace(tmp, datei)
    return markierungen(code, kap, datei)


def register(uebersetzung=None, datei=None):
    """Alle Markierungen, neueste zuerst, mit Stelle und markiertem Text (Wunsch Jim, 22.12.2026: sehen, was ich wann
    markiert habe). Ganze Verse zeigen den Text der gewählten Übersetzung, Wörter den Text ihrer eigenen Übersetzung."""
    texte = {}

    def vers_text(ue, code, kap, vers):
        if ue not in texte:
            try:
                texte[ue] = {(v["buch"], v["kapitel"], v["vers"]): v["text"] for v in laden(uebersetzung=ue)}
            except Exception:
                texte[ue] = {}
        return texte[ue].get((code, kap, vers), "")
    out = []
    for m in sorted(_mark_laden(datei), key=lambda m: -(m.get("zeit") or 0)):
        ue = m.get("ue") or uebersetzung or STANDARD
        t = vers_text(ue, m["code"], m["kap"], m["vers"])
        if m.get("w"):
            t = " ".join(t.split()[m["w"][0] - 1:m["w"][1]])
        out.append({**m, "stelle": f"{BUCHNAME[m['code']]} {m['kap']},{m['vers']}", "text": t, "zeit": m.get("zeit")})
    return out



def glaubensfrage(text):
    return bool(GLAUBE.search(text or ""))


def als_text(verse):
    return "\n".join(f"{v['stelle']}: {v['text']}" for v in verse)


def als_lesetext(verse, titel=None):
    """Zum Lesen (Wunsch Jim, 21.12.2026): oben die Bibelstelle als Überschrift, darunter Fließtext ohne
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
        "uebersetzung": {"type": "string", "enum": ["menge", "luther", "walter", "beide"],
                         "description": "Welche Bibel: menge (Standard), luther, walter (Walter-Fassung in heutigem "
                                        "Deutsch nach Luther 1912, noch im Entstehen) oder beide (Menge + Luther)"}}}}}


NAME = TOOL["function"]["name"]


def werkzeug(args):
    wahl = (args.get("uebersetzung") or STANDARD).lower()
    if wahl == "beide":
        return "\n\n".join(werkzeug({**args, "uebersetzung": u}) for u in ("menge", "luther"))
    u = wahl if wahl in DATEI or wahl == "walter" else None     # None -> PFAD (Standard)
    titel = TITEL[u or STANDARD]
    if args.get("stelle"):
        v = stelle(args["stelle"], uebersetzung=u)
        if not v and u == "walter":
            return f"„{args['stelle']}“ ist in der Walter-Fassung noch nicht fertig. Nimm solange menge oder luther."
        return als_lesetext(v, titel) if v else f"Die Stelle „{args['stelle']}“ habe ich nicht gefunden."
    if args.get("suche"):
        v = suchen(args["suche"], 5, uebersetzung=u)
        return als_lesetext(v, titel) if v else "Dazu habe ich keine passenden Verse gefunden."
    return "Bitte eine Stelle oder Stichworte angeben."

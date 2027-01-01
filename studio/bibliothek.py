"""Bibliothek für das Bibelstudium: Fakten statt Meinungen (umgebaut 26.12.2026, Wunsch des Nutzers).

Hintergrund zu einem Vers: wo, wann, wer, was der Name bedeutet und was außerhalb der Bibel belegt ist.
- bibel/personen_orte.json.gz (Theographic, CC BY-SA 4.0): Personen, Verwandtschaft, Orte, Koordinaten, Ereignisse.
  NICHT gezeigt werden die Texte des Easton-Lexikons (Meinung eines Schreibers) und die Jahreszahlen (Rechnung nach Ussher).
- bibel/namen_fakten.json.gz: Bedeutung der Namen und Sachangaben aus dem Grundtext-Lexikon (STEPBible, CC BY 4.0).
- bibel/geschichte.json: Zeit der Bücher und geschichtliche Belege mit Quelle, von Hand geschrieben und geprüft.
Prediger-Kommentare gibt es seitdem nicht mehr.
"""
import gzip
import json
import re

import bibel

_C = {}


def _json(name):
    if name not in _C:
        pfad = bibel.ORDNER / name
        try:
            _C[name] = json.loads(gzip.decompress(pfad.read_bytes()))
        except OSError:
            _C[name] = {}
    return _C[name]


# ---- Personen und Orte ----
def _name(art, id_, englisch):
    return _json("namen_de.json.gz").get(f"{art}:{id_}") or englisch


def _vers_index():
    if "vindex" not in _C:
        po = _json("personen_orte.json.gz")
        idx = {}
        for art, schl in (("p", "personen"), ("o", "orte")):
            for i, e in po.get(schl, {}).items():
                for r in e.get("verse", []):
                    idx.setdefault(r, []).append((art, i))
        _C["vindex"] = idx
    return _C["vindex"]


def im_vers(code, kap, vers, ue=None):
    """Personen und Orte, die in diesem Vers vorkommen. -> [{"art": "p"|"o", "id", "name"}]"""
    c, k, v = bibel.nach_luther(ue or bibel.STANDARD, code, kap, vers)
    po = _json("personen_orte.json.gz")
    out = []
    for art, i in _vers_index().get(f"{c} {k}:{v}", []):
        e = po["personen" if art == "p" else "orte"][i]
        out.append({"art": art, "id": i, "name": _name(art, i, e["name"])})
    return out


def _stellen(refs, ue, anzahl=40, mit_text=True):
    texte = bibel._versmap(ue) if mit_text else {}
    out = []
    for r in refs[:anzahl]:
        c, kv = r.split(" ")
        k, v = map(int, kv.split(":"))
        ziel = bibel.von_luther(ue, c, k, v) or [(c, k, v)]
        a = ziel[0]
        out.append({"stelle": f"{bibel.BUCHNAME[c]} {a[1]},{a[2]}", "code": c, "kap": a[1], "vers": a[2],
                    "text": " ".join(texte.get(z, "") for z in ziel)})
    return out


def _heute(hinweis):
    """Aus den englischen Notizen nur den heutigen Namen eines Ortes herausholen."""
    m = re.search(r"\bnow ([A-Z][^;,.(]*)", re.sub(r"https?://\S+", "", hinweis or ""), re.I)
    return m.group(1).strip().replace(" River", " (Fluss)") if m else ""


def _fakt(art, id_):
    """-> {"wort", "umschrift", "bedeutung", "fakt"} (leer, wenn nichts Sicheres bekannt ist)"""
    f = _json("namen_fakten.json.gz").get(f"{art}:{id_}") or ["", "", "", "", ""]
    return {"wort": f[1], "umschrift": f[2], "bedeutung": f[3], "fakt": f[4]}


def eintrag(art, id_, ue=None):
    """Sachangaben zu einer Person (p) oder einem Ort (o)."""
    ue = ue or bibel.STANDARD
    po = _json("personen_orte.json.gz")
    e = po.get("personen" if art == "p" else "orte", {}).get(id_)
    if not e:
        return {"error": "Eintrag nicht gefunden."}
    out = {"art": art, "id": id_, "name": _name(art, id_, e["name"]), **_fakt(art, id_),
           "anzahl": len(e.get("verse", [])), "stellen": _stellen(e.get("verse", []), ue)}
    if art == "p":
        verwandt = []
        for rolle, ids in (("Vater", [e.get("vater")]), ("Mutter", [e.get("mutter")]), ("Ehepartner", e.get("partner")),
                           ("Kind", e.get("kinder"))):
            for i in ids or []:
                if i and i in po["personen"]:
                    verwandt.append({"rolle": rolle, "id": i, "name": _name("p", i, po["personen"][i]["name"])})
        out["verwandt"] = verwandt
        if verwandt:                  # Verwandte stehen schon als Knöpfe da
            out["fakt"] = "\n".join(z for z in out["fakt"].split("\n")
                                    if not re.match(r"(Sohn|Tochter|Vater|Mutter|verheiratet)\b", z))
    else:
        out.update({"lat": e.get("lat"), "lon": e.get("lon"), "ortsart": e.get("art", ""), "heute": _heute(e.get("hinweis"))})
    return out


def suche(text, anzahl=40):
    """Personen und Orte nach Namen suchen (deutsch oder englisch)."""
    q = (text or "").strip().lower()
    if len(q) < 2:
        return []
    po = _json("personen_orte.json.gz")
    treffer = []
    for art, schl in (("p", "personen"), ("o", "orte")):
        for i, e in po.get(schl, {}).items():
            de = _name(art, i, e["name"])
            namen = [de.lower(), (e["name"] or "").lower(), (e.get("auch") or "").lower()]
            if any(q in n for n in namen):
                treffer.append((0 if any(n == q for n in namen) else 1 if any(n.startswith(q) for n in namen) else 2,
                                -len(e.get("verse", [])), {"art": art, "id": i, "name": de, "anzahl": len(e.get("verse", [])),
                                                           "bedeutung": _fakt(art, i)["bedeutung"]}))
    treffer.sort(key=lambda t: (t[0], t[1]))
    return [t[2] for t in treffer[:anzahl]]


# ---- Belege aus der Geschichte ----
def _geschichte():
    if "geschichte" not in _C:
        d = json.loads((bibel.ORDNER / "geschichte.json").read_text(encoding="utf-8"))
        for f in d["fakten"]:
            f["_bereiche"] = [_bereich(s) for s in f["stellen"]]
        _C["geschichte"] = d
    return _C["geschichte"]


def _bereich(s):
    """'GEN 11:28-31' | 'JDG 13-16' | 'DAN 5' -> (Buch, (Kapitel, Vers), (Kapitel, Vers))"""
    m = re.fullmatch(r"(\w{3}) (\d+)(?::(\d+))?(?:-(\d+))?", s)
    buch, k, v, bis = m.group(1), int(m.group(2)), m.group(3), m.group(4)
    if v:
        return buch, (k, int(v)), (k, int(bis or v))
    return buch, (k, 1), (int(bis or k), 999)


def _fakt_aus(f, ue):
    c, (k, v), (k2, v2) = f["_bereiche"][0]
    a = (bibel.von_luther(ue, c, k, v) or [(c, k, v)])[0]
    return {**{x: f.get(x, "") for x in ("jahr", "titel", "text", "quelle", "link")}, "offen": bool(f.get("offen")),
            "stelle": {"stelle": f"{bibel.BUCHNAME[c]} {a[1]},{a[2]}", "code": c, "kap": a[1], "vers": a[2]}}


def belege(code, kap, vers=None, ue=None):
    """Geschichtliche Belege zu einem Vers. -> (genau zu diesem Vers, sonst in diesem Kapitel)"""
    ue = ue or bibel.STANDARD
    c, k, v = bibel.nach_luther(ue, code, kap, vers or 1)
    genau, kapitel = [], []
    for f in _geschichte()["fakten"]:
        da = [b for b in f["_bereiche"] if b[0] == c and b[1][0] <= k <= b[2][0]]
        if da:
            (genau if vers and any(b[1] <= (k, v) <= b[2] for b in da) else kapitel).append(_fakt_aus(f, ue))
    return genau, kapitel


def _ereignis_index():
    if "eindex" not in _C:
        idx = {}
        for i, e in _json("personen_orte.json.gz").get("ereignisse", {}).items():
            for r in e.get("verse", []):
                idx.setdefault(r, []).append(i)
        _C["eindex"] = idx
    return _C["eindex"]


def hintergrund(code, kap, vers, ue=None):
    """Alles Sachliche zu einem Vers: wo, wann, wer, Namen, Belege. Keine Auslegung."""
    ue = ue or bibel.STANDARD
    c, k, v = bibel.nach_luther(ue, code, kap, vers)
    po = _json("personen_orte.json.gz")
    dabei = im_vers(code, kap, vers, ue)
    im_kapitel = False
    orte = [x for x in dabei if x["art"] == "o"]
    if not orte:                              # im Vers steht kein Ort -> die Orte des Kapitels helfen weiter
        im_kapitel = True
        zahl = {}
        for r, liste in _vers_index().items():
            if r.startswith(f"{c} {k}:"):
                for art, i in liste:
                    if art == "o":
                        zahl[i] = zahl.get(i, 0) + 1
        orte = [{"art": "o", "id": i, "name": _name("o", i, po["orte"][i]["name"])}
                for i in sorted(zahl, key=lambda i: -zahl[i])[:6]]
    for x in dabei + orte:
        x["bedeutung"] = _fakt(x["art"], x["id"])["bedeutung"]
        if x["art"] == "o":
            e = po["orte"][x["id"]]
            x.update(karte=e.get("lat") is not None, heute=_heute(e.get("hinweis")))
    ereignisse = []
    for i in _ereignis_index().get(f"{c} {k}:{v}", []):
        e = po["ereignisse"][i]
        ereignisse.append({"titel": _name("e", i, e["titel"]), "epoche": _epoche(e)})
    zeit, grund = _geschichte()["wann"].get(c, ["", ""])
    genau, kapitel = belege(code, kap, vers, ue)
    return {"orte": orte, "orte_im_kapitel": im_kapitel, "personen": [x for x in dabei if x["art"] == "p"],
            "zeit": zeit, "zeit_grund": grund, "buch": bibel.BUCHNAME.get(c, c), "ereignisse": ereignisse[:3],
            "belege": genau, "belege_kapitel": kapitel}


# ---- Zeitleiste und Karte (Stufe 3b) ----
EPOCHEN = [(-2000, "Urgeschichte"), (-1570.5, "Erzväter"), (-1450.5, "Mose, Auszug und Wüste"),
           (-1050.5, "Landnahme und Richter"), (-605.5, "Königszeit und Propheten"), (-400, "Exil und Rückkehr"),
           (-4.5, "Zwischen den Testamenten"), (30.3, "Leben Jesu"), (9999, "Urgemeinde und Apostel")]


# Beginn und Ende der Abschnitte: nur, was sich belegen oder von belegten Daten zurückrechnen lässt
ZEITRAUM = {"Urgeschichte": "Reihenfolge nach der Bibel, keine Jahreszahl aus anderen Quellen", "Erzväter": "Reihenfolge nach der Bibel, keine Jahreszahl aus anderen Quellen",
            "Mose, Auszug und Wüste": "nach 1. Könige 6,1 ab etwa 1446 v. Chr.",
            "Landnahme und Richter": "nach 1. Könige 6,1 ab etwa 1406 bis etwa 1050 v. Chr.",
            "Königszeit und Propheten": "etwa 1050 bis 587/586 v. Chr.", "Exil und Rückkehr": "etwa 597 bis 430 v. Chr.",
            "Zwischen den Testamenten": "etwa 430 bis 5 v. Chr.", "Leben Jesu": "vor 4 v. Chr. bis 30 oder 33 n. Chr.",
            "Urgemeinde und Apostel": "ab 30 oder 33 n. Chr."}


def _epoche(e):
    s = float(e.get("sort") or 0)
    return next(n for grenze, n in EPOCHEN if s < grenze)


# Belegte Daten -> Abschnitt (Grenzen nach den Belegen, nicht nach Ussher)
_BELEG_BIS = [(-2000, "Erzväter"), (-1290, "Mose, Auszug und Wüste"), (-1100, "Landnahme und Richter"),
              (-586, "Königszeit und Propheten"), (-430, "Exil und Rückkehr"),
              (-20, "Zwischen den Testamenten"), (31, "Leben Jesu"), (99999, "Urgemeinde und Apostel")]


def zeitleiste(ue=None):
    """Je Abschnitt zuerst die belegten Daten (mit Jahr und Quelle), dann die Ereignisse in biblischer Reihenfolge –
    ohne Jahr, weil deren Jahreszahlen nur berechnet sind."""
    ue = ue or bibel.STANDARD
    if ("zeit", ue) in _C:
        return _C[("zeit", ue)]
    po = _json("personen_orte.json.gz")
    nach = {n: [] for _, n in EPOCHEN}
    for f in _geschichte()["fakten"]:
        nach[next(n for bis, n in _BELEG_BIS if f["sort"] < bis)].append({**_fakt_aus(f, ue), "beleg": True, "personen": []})
    for i, e in sorted(po.get("ereignisse", {}).items(), key=lambda kv: float(kv[1].get("sort") or 0)):
        stelle = _stellen(e.get("verse", [])[:1], ue, mit_text=False)[0] if e.get("verse") else None
        personen = [{"id": p, "name": _name("p", p, po["personen"][p]["name"])}
                    for p in e.get("personen", []) if p in po["personen"]][:6]
        nach[_epoche(e)].append({"id": i, "titel": _name("e", i, e["titel"]), "jahr": "", "beleg": False,
                                 "stelle": stelle and {k: stelle[k] for k in ("stelle", "code", "kap", "vers")},
                                 "personen": personen})
    out = [{**x, "epoche": n, "zeitraum": ZEITRAUM[n]} for _, n in EPOCHEN for x in nach[n]]
    _C[("zeit", ue)] = out
    return out


# Reisen des Paulus nach der Apostelgeschichte (Stationen aus dem Bibeltext, Koordinaten der antiken Orte, ungefähr)
_O = {"Antiochia": (36.20, 36.16), "Seleuzia": (36.12, 35.92), "Salamis": (35.18, 33.90), "Paphos": (34.76, 32.41),
      "Perge": (36.96, 30.85), "Antiochia (Pisidien)": (38.31, 31.19), "Ikonion": (37.87, 32.49), "Lystra": (37.58, 32.45),
      "Derbe": (37.35, 33.36), "Attalia": (36.89, 30.70), "Troas": (39.75, 26.16), "Samothrake": (40.48, 25.53),
      "Neapolis": (40.94, 24.41), "Philippi": (41.01, 24.29), "Amphipolis": (40.82, 23.85), "Apollonia": (40.63, 23.49),
      "Thessalonich": (40.64, 22.94), "Beröa": (40.52, 22.20), "Athen": (37.97, 23.73), "Korinth": (37.91, 22.88),
      "Kenchreä": (37.88, 22.99), "Ephesus": (37.94, 27.34), "Cäsarea": (32.50, 34.89), "Jerusalem": (31.78, 35.23),
      "Assos": (39.49, 26.34), "Mitylene": (39.11, 26.55), "Chios": (38.37, 26.14), "Samos": (37.75, 26.98),
      "Milet": (37.53, 27.28), "Kos": (36.89, 27.29), "Rhodos": (36.43, 28.22), "Patara": (36.26, 29.31),
      "Tyrus": (33.27, 35.20), "Ptolemais": (32.92, 35.07), "Sidon": (33.56, 35.37), "Myra": (36.26, 29.98),
      "Knidos": (36.69, 27.37), "Gute Häfen (Kreta)": (34.93, 24.81), "Malta": (35.95, 14.40), "Syrakus": (37.07, 15.29),
      "Rhegion": (38.11, 15.65), "Puteoli": (40.82, 14.12), "Forum Appii": (41.45, 13.08), "Tres Tabernae": (41.60, 12.90),
      "Rom": (41.89, 12.49)}
REISEN = [
    ("1. Missionsreise", "Apostelgeschichte 13,1-14,28", "#e4572e",
     ["Antiochia", "Seleuzia", "Salamis", "Paphos", "Perge", "Antiochia (Pisidien)", "Ikonion", "Lystra", "Derbe", "Lystra",
      "Ikonion", "Antiochia (Pisidien)", "Perge", "Attalia", "Antiochia"]),
    ("2. Missionsreise", "Apostelgeschichte 15,36-18,22", "#2e86ab",
     ["Antiochia", "Derbe", "Lystra", "Ikonion", "Antiochia (Pisidien)", "Troas", "Samothrake", "Neapolis", "Philippi",
      "Amphipolis", "Apollonia", "Thessalonich", "Beröa", "Athen", "Korinth", "Kenchreä", "Ephesus", "Cäsarea", "Jerusalem",
      "Antiochia"]),
    ("3. Missionsreise", "Apostelgeschichte 18,23-21,17", "#3c9d4e",
     ["Antiochia", "Derbe", "Lystra", "Ikonion", "Antiochia (Pisidien)", "Ephesus", "Troas", "Philippi", "Thessalonich",
      "Beröa", "Korinth", "Beröa", "Thessalonich", "Philippi", "Neapolis", "Troas", "Assos", "Mitylene", "Chios", "Samos",
      "Milet", "Kos", "Rhodos", "Patara", "Tyrus", "Ptolemais", "Cäsarea", "Jerusalem"]),
    ("Reise nach Rom", "Apostelgeschichte 27,1-28,16", "#8e44ad",
     ["Cäsarea", "Sidon", "Myra", "Knidos", "Gute Häfen (Kreta)", "Malta", "Syrakus", "Rhegion", "Puteoli", "Forum Appii",
      "Tres Tabernae", "Rom"]),
]


# Wüstenwanderung nach 4. Mose 33 (traditionelle Südroute; Koordinaten aus den Theographic-Orten, CC BY-SA 4.0 –
# die Lage vieler Stationen ist in der Forschung unsicher)
_O.update({"Ramses": (30.799, 31.834), "Sukkot": (30.553, 32.099), "Etam": (30.468, 32.283), "Pi-Hahirot": (29.947, 32.425),
           "Mara": (29.350, 32.933), "Elim": (29.255, 32.916), "Wüste Sin": (28.839, 33.421), "Dofka": (29.037, 33.459),
           "Alusch": (28.770, 33.767), "Refidim": (28.623, 33.880), "Berg Sinai": (28.540, 33.973),
           "Kibrot-Hattaawa": (28.789, 34.275), "Hazerot": (28.897, 34.422), "Ezjon-Geber": (29.463, 34.860),
           "Kadesch": (30.688, 34.495), "Berg Hor": (30.832, 35.057), "Zalmona": (30.812, 35.373), "Punon": (30.616, 35.490),
           "Obot": (30.617, 35.190), "Ije-Abarim": (30.956, 35.779), "Dibon-Gad": (31.497, 35.783),
           "Almon-Diblatajim": (31.639, 35.827), "Berg Nebo": (31.748, 35.743), "Schittim": (31.840, 35.674),
           "Jericho": (31.871, 35.444)})
REISEN.append(("Wüstenwanderung", "4. Mose 33,1-49", "#c0392b",
               ["Ramses", "Sukkot", "Etam", "Pi-Hahirot", "Mara", "Elim", "Wüste Sin", "Dofka", "Alusch", "Refidim",
                "Berg Sinai", "Kibrot-Hattaawa", "Hazerot", "Ezjon-Geber", "Kadesch", "Berg Hor", "Zalmona", "Punon",
                "Obot", "Ije-Abarim", "Dibon-Gad", "Almon-Diblatajim", "Berg Nebo", "Schittim", "Jericho"]))
# Stammesgebiete nach Josua 13-19: nur ungefähre Mitte als Beschriftung (keine Grenzlinien – die sind unsicher)
STAEMME = [("Ruben", 31.62, 35.85), ("Gad", 32.15, 35.72), ("Manasse (Ost)", 32.65, 35.95), ("Simeon", 31.20, 34.78),
           ("Juda", 31.50, 35.05), ("Dan", 31.88, 34.88), ("Dan (Norden)", 33.25, 35.65), ("Benjamin", 31.85, 35.30),
           ("Ephraim", 32.10, 35.22), ("Manasse (West)", 32.40, 35.12), ("Issachar", 32.60, 35.45),
           ("Sebulon", 32.76, 35.25), ("Asser", 33.00, 35.13), ("Naftali", 33.02, 35.50)]


def reisen():
    r = [{"name": n, "stelle": st, "farbe": f, "linie": True,
          "stationen": [{"name": o, "lat": _O[o][0], "lon": _O[o][1]} for o in orte]} for n, st, f, orte in REISEN]
    r.append({"name": "Stämme Israels", "stelle": "Josua 13,1-19,51", "farbe": "#7a5c1e", "linie": False,
              "stationen": [{"name": n, "lat": la, "lon": lo} for n, la, lo in STAEMME]})
    return r


def karte():
    """Umrisse (Natural Earth, gemeinfrei) und alle Orte mit Koordinaten für die Karte ohne Internet."""
    if "karte" not in _C:
        umriss = _json("karte.json.gz")
        po = _json("personen_orte.json.gz")
        orte = [{"id": i, "name": _name("o", i, e["name"]), "lat": e["lat"], "lon": e["lon"], "n": len(e.get("verse", [])),
                 "art": e.get("art", "")}
                for i, e in po.get("orte", {}).items() if e.get("lat") is not None]
        orte.sort(key=lambda o: -o["n"])
        _C["karte"] = dict(umriss, orte=orte, reisen=reisen())
    return _C["karte"]

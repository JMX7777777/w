"""Baut die Zusatzdaten für Walters Bibel (22.12.2026, Stufe 1 von Jims „eigenem Logos“).

1. menge_zuordnung.txt.gz – die Menge-Bibel zählt die Verse an ~140 Stellen anders als Luther 1912/Walter-Fassung
   (die folgen der englischen Zählung). Zuordnung automatisch: je Buch werden die Verse beider Bibeln über gemeinsame
   Wörter abgeglichen (Ausrichtung wie beim Textvergleich). Gespeichert wird nur, wo Menge abweicht:
   „MENGE-Stelle<TAB>Luther-Stelle“, z. B. „MAL 3:19\tMAL 4:1“.
2. querverweise.txt.gz – aus OpenBible.info „cross_references.txt“ (CC BY, größtenteils aus dem gemeinfreien
   Treasury of Scripture Knowledge). Format je Zeile: „VON<TAB>ZIEL<TAB>Stimmen“, Stellen in Luther-Zählung,
   ZIEL auch als Bereich „PRO 8:22-8:30“. Nur Verweise mit Stimmen >= 0.

3. grundtext.txt.gz + lexikon.json.gz – STEPBible-Data (Tyndale House Cambridge, CC BY 4.0): hebräisches AT (TAHOT)
   und griechisches NT (TAGNT) Wort für Wort mit Umschrift, englischer Kurzbedeutung, Strong-Nummer und Grammatik;
   Kurz-Lexika TBESH/TBESG. NT nach dem Textus Receptus (wie Luther 1912), wo vorhanden, sonst Nestle-Aland.

Aufruf: python tools/bibel_daten.py zuordnung
        python tools/bibel_daten.py querverweise <Pfad zu cross_references.txt>
"""
import gzip
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "studio"))
import bibel  # noqa: E402

ZIEL = Path(bibel.ORDNER)


def _woerter(t):
    return {w[:5] for w in re.findall(r"[a-zäöüß]{3,}", t.lower())}


def _ausrichten(a, b, band=150):
    """a, b: Listen von Wortmengen. -> Paare (i, j) der 1:1-Zuordnung (Needleman-Wunsch im Band)."""
    n, m = len(a), len(b)
    LUECKE = -0.15
    INF = float("-inf")
    best = {(0, 0): (0.0, None)}

    def sim(i, j):
        x, y = a[i], b[j]
        if not x or not y:
            return 0.0
        return len(x & y) / len(x | y)
    for i in range(n + 1):
        lo, hi = max(0, i - band), min(m, i + band)
        for j in range(lo, hi + 1):
            if i == 0 and j == 0:
                continue
            kand = []
            if i > 0 and j > 0 and (i - 1, j - 1) in best:
                kand.append((best[(i - 1, j - 1)][0] + sim(i - 1, j - 1), (i - 1, j - 1)))
            if i > 0 and (i - 1, j) in best:
                kand.append((best[(i - 1, j)][0] + LUECKE, (i - 1, j)))
            if j > 0 and (i, j - 1) in best:
                kand.append((best[(i, j - 1)][0] + LUECKE, (i, j - 1)))
            if kand:
                best[(i, j)] = max(kand, key=lambda k: k[0])
    paare, p = [], (n, m)
    while p and p != (0, 0):
        s, q = best[p]
        if q and q[0] == p[0] - 1 and q[1] == p[1] - 1:
            paare.append(q)
        p = q
    return paare[::-1]


def zuordnung():
    L = bibel.laden(uebersetzung="luther")
    M = bibel.laden(uebersetzung="menge")
    zeilen = []
    for code, _ in bibel.BUECHER:
        lv = [v for v in L if v["buch"] == code]
        mv = [v for v in M if v["buch"] == code]
        paare = _ausrichten([_woerter(v["text"]) for v in mv], [_woerter(v["text"]) for v in lv])
        zu = {i: j for i, j in paare}
        # Menge-Verse ohne Partner (z. B. Psalm-Überschrift): an den nächsten folgenden Partner hängen
        naechster = None
        for i in range(len(mv) - 1, -1, -1):
            if i in zu:
                naechster = zu[i]
            elif naechster is not None:
                zu[i] = naechster
            else:
                zu[i] = len(lv) - 1
        for i, v in enumerate(mv):
            z = lv[zu[i]]
            if (v["kapitel"], v["vers"]) != (z["kapitel"], z["vers"]):
                zeilen.append(f"{code} {v['kapitel']}:{v['vers']}\t{code} {z['kapitel']}:{z['vers']}")
    (ZIEL / "menge_zuordnung.txt.gz").write_bytes(gzip.compress(("\n".join(zeilen) + "\n").encode("utf-8")))
    print(len(zeilen), "abweichende Menge-Verse")


OSIS = ["Gen", "Exod", "Lev", "Num", "Deut", "Josh", "Judg", "Ruth", "1Sam", "2Sam", "1Kgs", "2Kgs", "1Chr", "2Chr",
        "Ezra", "Neh", "Esth", "Job", "Ps", "Prov", "Eccl", "Song", "Isa", "Jer", "Lam", "Ezek", "Dan", "Hos", "Joel",
        "Amos", "Obad", "Jonah", "Mic", "Nah", "Hab", "Zeph", "Hag", "Zech", "Mal", "Matt", "Mark", "Luke", "John",
        "Acts", "Rom", "1Cor", "2Cor", "Gal", "Eph", "Phil", "Col", "1Thess", "2Thess", "1Tim", "2Tim", "Titus",
        "Phlm", "Heb", "Jas", "1Pet", "2Pet", "1John", "2John", "3John", "Jude", "Rev"]
CODE = {o: c for o, (c, _) in zip(OSIS, bibel.BUECHER)}


def _stelle(osis):
    b, k, v = osis.split(".")
    return CODE[b], int(k), int(v)


def querverweise(quelle):
    zeilen, fehler = [], 0
    for z in Path(quelle).read_text(encoding="utf-8").splitlines()[1:]:
        teile = z.split("\t")
        if len(teile) < 3:
            continue
        try:
            stimmen = int(teile[2])
            if stimmen < 0:
                continue
            c1, k1, v1 = _stelle(teile[0])
            ziel = teile[1].split("-")
            c2, k2, v2 = _stelle(ziel[0])
            bereich = f"{c2} {k2}:{v2}"
            if len(ziel) == 2:
                c3, k3, v3 = _stelle(ziel[1])
                if c3 == c2:
                    bereich += f"-{k3}:{v3}"
        except (KeyError, ValueError):
            fehler += 1
            continue
        zeilen.append(f"{c1} {k1}:{v1}\t{bereich}\t{stimmen}")
    (ZIEL / "querverweise.txt.gz").write_bytes(gzip.compress(("\n".join(zeilen) + "\n").encode("utf-8")))
    print(len(zeilen), "Querverweise,", fehler, "nicht lesbar")


# ---- Stufe 2: Grundtext (STEPBible-Data, Tyndale House Cambridge, CC BY 4.0) ----
STEP = {"Gen": "GEN", "Exo": "EXO", "Lev": "LEV", "Num": "NUM", "Deu": "DEU", "Jos": "JOS", "Jdg": "JDG", "Rut": "RUT",
        "1Sa": "1SA", "2Sa": "2SA", "1Ki": "1KI", "2Ki": "2KI", "1Ch": "1CH", "2Ch": "2CH", "Ezr": "EZR", "Neh": "NEH",
        "Est": "EST", "Job": "JOB", "Psa": "PSA", "Pro": "PRO", "Ecc": "ECC", "Sng": "SOL", "Isa": "ISA", "Jer": "JER",
        "Lam": "LAM", "Ezk": "EZE", "Dan": "DAN", "Hos": "HOS", "Jol": "JOE", "Amo": "AMO", "Oba": "OBA", "Jon": "JON",
        "Mic": "MIC", "Nam": "NAH", "Hab": "HAB", "Zep": "ZEP", "Hag": "HAG", "Zec": "ZEC", "Mal": "MAL", "Mat": "MAT",
        "Mrk": "MAR", "Luk": "LUK", "Jhn": "JOH", "Act": "ACT", "Rom": "ROM", "1Co": "1CO", "2Co": "2CO", "Gal": "GAL",
        "Eph": "EPH", "Php": "PHI", "Col": "COL", "1Th": "1TH", "2Th": "2TH", "1Ti": "1TI", "2Ti": "2TI", "Tit": "TIT",
        "Phm": "PHM", "Heb": "HEB", "Jas": "JAM", "1Pe": "1PE", "2Pe": "2PE", "1Jn": "1JO", "2Jn": "2JO", "3Jn": "3JO",
        "Jud": "JUD", "Rev": "REV"}
REF = re.compile(r"^([1-3][A-Z][a-z]|[A-Z][a-z]{2})\.(\d+)\.(\d+)(?:\((\d+)\.(\d+)\)|\[(\d+)\.(\d+)\])?#(\d+)=(\S+)")


def _ref(m, nt):
    """-> (code, kap, vers) in englischer Zählung (= Luther 1912). AT: erste Angabe; NT: Angabe in [..] falls da."""
    code = STEP[m.group(1)]
    if nt and m.group(6):
        return code, int(m.group(6)), int(m.group(7))
    return code, int(m.group(2)), int(m.group(3))


def grundtext(ordner):
    ordner = Path(ordner)
    verse = {}
    gruppen = {}                       # NT: je Vers Wörter nach Text-Art getrennt (TR = K/k bevorzugt, sonst NA = N)
    for datei in sorted(ordner.glob("TAHOT_*.txt")) + sorted(ordner.glob("TAGNT_*.txt")):
        nt = datei.name.startswith("TAGNT")
        for z in datei.read_text(encoding="utf-8").splitlines():
            m = REF.match(z)
            if not m:
                continue
            t = z.split("\t")
            art = m.group(9)
            stelle = _ref(m, nt)
            if nt:
                gr, _, tr = t[1].partition(" (")
                strong, _, morph = t[3].partition("=")
                lemma_gl = t[4].split("=", 1)
                wort = [gr.strip(), tr.rstrip(")").strip(), t[2].strip(), strong.strip(), morph.strip()]
                g = gruppen.setdefault(stelle, {"tr": [], "na": []})
                if "K" in art or "k" in art:
                    g["tr"].append(wort)
                elif "N" in art:
                    g["na"].append(wort)
            else:
                if art[0] not in "LQ":
                    continue
                strongs = re.findall(r"\{?(H\d+[A-Z]?)\}?", t[4])
                haupt = re.search(r"\{(H\d+[A-Z]?)\}", t[4])
                haupt = haupt.group(1) if haupt else (strongs[-1] if strongs else "")
                wort = [t[1].replace("/", "").replace("\\", ""), t[2].replace("/", "").replace("\\", ""),
                        t[3].replace("/ ", " ").replace("/", " ").strip(), haupt, t[5].strip()]
                verse.setdefault(stelle, []).append(wort)
    for stelle, g in gruppen.items():
        verse[stelle] = g["tr"] or g["na"]
    for (c, k, v) in [s for s in verse if s[2] == 0]:     # Psalm-Überschrift (Vers 0) gehört bei Luther zu Vers 1
        verse[(c, k, 1)] = verse.pop((c, k, 0)) + verse.get((c, k, 1), [])
    reihen = [c for c, _ in bibel.BUECHER]
    zeilen = []
    for (c, k, v) in sorted(verse, key=lambda s: (reihen.index(s[0]), s[1], s[2])):
        zeilen.append(f"{c} {k}:{v}\t" + "|".join("~".join(x.replace("|", "/").replace("~", "-") for x in w)
                                                for w in verse[(c, k, v)]))
    (ZIEL / "grundtext.txt.gz").write_bytes(gzip.compress(("\n".join(zeilen) + "\n").encode("utf-8")))
    print(len(zeilen), "Verse im Grundtext,", sum(len(w) for w in verse.values()), "Wörter")


def _html_zu_text(h):
    h = re.sub(r"<br\s*/?>", "\n", h, flags=re.I)
    h = re.sub(r"<[^>]+>", "", h)
    h = h.replace("&nbsp;", " ").replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&")
    return re.sub(r"\n\s*\n+", "\n", h).strip()


def lexikon(ordner):
    import json
    lex = {}
    for name in ("TBESG_-.txt", "TBESH_-.txt"):
        for z in (Path(ordner) / name).read_text(encoding="utf-8").splitlines():
            t = z.split("\t")
            if len(t) < 8 or not re.match(r"^[GH]\d{4}", t[0]):
                continue
            d = t[1].split()[0]
            if d in lex:
                continue
            lex[d] = [t[3].strip(), t[4].strip(), t[5].strip(), t[6].strip(), _html_zu_text(t[7])]
    (ZIEL / "lexikon.json.gz").write_bytes(gzip.compress(json.dumps(lex, ensure_ascii=False).encode("utf-8")))
    print(len(lex), "Lexikon-Einträge")


# ---- Stufe 3: Bibliothek ----
# Kommentare von bible.helloao.org (Free Use Bible API): Rieger (dt., gemeinfrei), MAK (dt., laut CrossWire gemeinfrei),
# Matthew Henry, Jamieson-Fausset-Brown, Keil-Delitzsch (engl., gemeinfrei), Tyndale Open Study Notes (CC BY-SA 4.0).
# Personen, Orte, Ereignisse, Easton-Lexikon: Theographic Bible Metadata (CC BY-SA 4.0; Easton 1897 gemeinfrei).
KOMMENTARE = {
    "rieger": ("Carl Heinrich Rieger: Betrachtungen", "de", "gemeinfrei"),
    "mak": ("Matthias Ansorgs Kommentar", "de", "gemeinfrei (laut CrossWire)"),
    "tyndale": ("Tyndale Open Study Notes", "en", "CC BY-SA 4.0, Tyndale House Publishers"),
    "matthew-henry": ("Matthew Henry", "en", "gemeinfrei"),
    "jamieson-fausset-brown": ("Jamieson-Fausset-Brown", "en", "gemeinfrei"),
    "keil-delitzsch": ("Keil & Delitzsch (AT)", "en", "gemeinfrei"),
}
USFM = ["GEN", "EXO", "LEV", "NUM", "DEU", "JOS", "JDG", "RUT", "1SA", "2SA", "1KI", "2KI", "1CH", "2CH", "EZR", "NEH",
        "EST", "JOB", "PSA", "PRO", "ECC", "SNG", "ISA", "JER", "LAM", "EZK", "DAN", "HOS", "JOL", "AMO", "OBA", "JON",
        "MIC", "NAM", "HAB", "ZEP", "HAG", "ZEC", "MAL", "MAT", "MRK", "LUK", "JHN", "ACT", "ROM", "1CO", "2CO", "GAL",
        "EPH", "PHP", "COL", "1TH", "2TH", "1TI", "2TI", "TIT", "PHM", "HEB", "JAS", "1PE", "2PE", "1JN", "2JN", "3JN",
        "JUD", "REV"]
VON_USFM = {u: c for u, (c, _) in zip(USFM, bibel.BUECHER)}


def _klartext(x):
    import html
    if isinstance(x, list):
        return "\n".join(_klartext(y) for y in x)
    if isinstance(x, dict):
        return _klartext(x.get("text") or x.get("content") or "")
    t = html.unescape(str(x))
    t = re.sub(r"<br\s*/?>", "\n", t, flags=re.I)
    t = re.sub(r"<[^>]+>", "", t)
    t = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", t)        # Markdown-Links -> Text
    return re.sub(r"[ \t]+", " ", re.sub(r"\n\s*\n+", "\n", t)).strip()


def bibliothek(ordner):
    import json
    ordner = Path(ordner)
    ziel = ZIEL / "kommentare"
    ziel.mkdir(exist_ok=True)
    meta = []
    for kid, (name, sprache, lizenz) in KOMMENTARE.items():
        d = json.loads((ordner / f"{kid}.json").read_text(encoding="utf-8"))
        aus, n = {}, 0
        for b in d["books"]:
            code = VON_USFM.get(b["id"])
            if not code:
                continue
            for ch in b["chapters"]:
                kap = ch["chapter"]["number"]
                eintraege = []
                for e in ch["chapter"].get("content", []):
                    text = _klartext(e.get("content"))
                    if text and not any(text == x[1] for x in eintraege):      # Matthew Henry hat Doppelte
                        eintraege.append([e.get("number") or 0, text])
                if eintraege:
                    aus[f"{code} {kap}"] = eintraege
                    n += len(eintraege)
        artikel = {}
        for pr in d.get("profiles") or []:
            t = _klartext(pr.get("content"))
            if t:
                artikel[pr.get("subject") or pr.get("id")] = t
        (ziel / f"{kid}.json.gz").write_bytes(gzip.compress(json.dumps({"kapitel": aus, "artikel": artikel},
                                                                       ensure_ascii=False).encode("utf-8")))
        meta.append({"id": kid, "name": name, "sprache": sprache, "lizenz": lizenz, "kapitel": len(aus)})
        print(kid, len(aus), "Kapitel,", n, "Abschnitte,", len(artikel), "Artikel")
    (ziel / "verzeichnis.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")

    # Theographic
    lade = lambda n: json.loads((ordner / f"theo_{n}.json").read_text(encoding="utf-8"))
    vers_ref = {}
    for v in lade("verses"):
        b, k, n = v["fields"]["osisRef"].split(".")
        vers_ref[v["id"]] = f"{CODE[b]} {k}:{n}"
    def refs(ids):
        return [vers_ref[i] for i in ids or [] if i in vers_ref]
    personen, orte, ereignisse, lexikon = {}, {}, {}, {}
    for p in lade("people"):
        f = p["fields"]
        personen[p["id"]] = {"name": f.get("displayTitle") or f.get("name"), "auch": f.get("alsoCalled") or "",
                             "geschlecht": f.get("gender") or "", "geboren": f.get("birthYear") or "",
                             "gestorben": f.get("deathYear") or "", "text": _klartext(f.get("dictText") or f.get("dictionaryText") or ""),
                             "verse": refs(f.get("verses")), "vater": (f.get("father") or [None])[0],
                             "mutter": (f.get("mother") or [None])[0], "kinder": f.get("children") or [],
                             "partner": f.get("partners") or []}
    for o in lade("places"):
        f = o["fields"]
        lat = f.get("openBibleLat") or f.get("latitude")
        lon = f.get("openBibleLong") or f.get("longitude")
        orte[o["id"]] = {"name": f.get("displayTitle") or f.get("kjvName"), "art": f.get("featureType") or "",
                         "lat": float(lat) if lat else None, "lon": float(lon) if lon else None,
                         "hinweis": f.get("comment") or "", "text": _klartext(f.get("dictText") or ""),
                         "verse": refs(f.get("verses"))}
    for e in lade("events"):
        f = e["fields"]
        ereignisse[e["id"]] = {"titel": f.get("title"), "jahr": f.get("startDate") or "", "dauer": f.get("duration") or "",
                               "sort": f.get("sortKey"), "verse": refs(f.get("verses")),
                               "personen": f.get("participants") or [], "orte": f.get("locations") or []}
    for t in lade("easton"):
        f = t["fields"]
        if f.get("termLabel") and f.get("dictText"):
            lexikon.setdefault(f["termLabel"], _klartext(f["dictText"]))
    daten = {"personen": personen, "orte": orte, "ereignisse": ereignisse, "lexikon": lexikon}
    (ZIEL / "personen_orte.json.gz").write_bytes(gzip.compress(json.dumps(daten, ensure_ascii=False).encode("utf-8")))
    print(len(personen), "Personen,", len(orte), "Orte,", len(ereignisse), "Ereignisse,", len(lexikon), "Lexikon-Begriffe")



# ---- Karte ohne Internet: Natural Earth 1:10m (gemeinfrei), zugeschnitten auf die Bibel-Länder ----
KARTE_BOX = (8.0, 12.0, 62.0, 46.0)     # Länge von, Breite von, Länge bis, Breite bis


def _clip(ring, box):
    """Sutherland-Hodgman: Polygon-Ring auf Rechteck zuschneiden."""
    x0, y0, x1, y1 = box
    kanten = [(lambda p: p[0] >= x0, lambda a, b: (x0, a[1] + (b[1] - a[1]) * (x0 - a[0]) / (b[0] - a[0]))),
              (lambda p: p[0] <= x1, lambda a, b: (x1, a[1] + (b[1] - a[1]) * (x1 - a[0]) / (b[0] - a[0]))),
              (lambda p: p[1] >= y0, lambda a, b: (a[0] + (b[0] - a[0]) * (y0 - a[1]) / (b[1] - a[1]), y0)),
              (lambda p: p[1] <= y1, lambda a, b: (a[0] + (b[0] - a[0]) * (y1 - a[1]) / (b[1] - a[1]), y1))]
    for innen, schnitt in kanten:
        if not ring:
            break
        neu, vorher = [], ring[-1]
        for p in ring:
            if innen(p):
                if not innen(vorher):
                    neu.append(schnitt(vorher, p))
                neu.append(p)
            elif innen(vorher):
                neu.append(schnitt(vorher, p))
            vorher = p
        ring = neu
    return ring


def _vereinfachen(pts, tol):
    if len(pts) < 3:
        return pts
    behalten = [False] * len(pts)
    behalten[0] = behalten[-1] = True
    stapel = [(0, len(pts) - 1)]
    while stapel:
        a, b = stapel.pop()
        (ax, ay), (bx, by) = pts[a], pts[b]
        dx, dy = bx - ax, by - ay
        n = (dx * dx + dy * dy) ** 0.5
        best, idx = 0, None
        for i in range(a + 1, b):
            if n < 1e-12:            # geschlossener Ring: Abstand zum Punkt
                d = ((pts[i][0] - ax) ** 2 + (pts[i][1] - ay) ** 2) ** 0.5
            else:
                d = abs(dy * pts[i][0] - dx * pts[i][1] + bx * ay - by * ax) / n
            if d > best:
                best, idx = d, i
        if idx is not None and best > tol:
            behalten[idx] = True
            stapel += [(a, idx), (idx, b)]
    return [p for p, k in zip(pts, behalten) if k]


def karte(ordner):
    import json
    ordner = Path(ordner)
    x0, y0, x1, y1 = KARTE_BOX
    def flach(pts):
        return [v for p in pts for v in (round(p[0], 3), round(p[1], 3))]
    def flaechen(datei, tol, min_groesse=0.0):
        out = []
        for f in json.loads((ordner / datei).read_text(encoding="utf-8"))["features"]:
            g = f["geometry"]
            polys = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]
            for poly in polys:
                for ring in poly[:1]:
                    r = _clip([tuple(p[:2]) for p in ring], KARTE_BOX)
                    if len(r) < 3:
                        continue
                    xs, ys = [p[0] for p in r], [p[1] for p in r]
                    if (max(xs) - min(xs)) * (max(ys) - min(ys)) < min_groesse:
                        continue
                    r = _vereinfachen(r, tol)
                    if len(r) >= 3:
                        out.append(flach(r))
        return out
    land = flaechen("ne_10m_land.geojson", 0.004, 0.0004)
    seen = flaechen("ne_10m_lakes.geojson", 0.003, 0.0)
    fluesse = []
    for f in json.loads((ordner / "ne_10m_rivers_lake_centerlines.geojson").read_text(encoding="utf-8"))["features"]:
        g = f["geometry"]
        linien = [g["coordinates"]] if g["type"] == "LineString" else g["coordinates"]
        for l in linien:
            l = [tuple(p[:2]) for p in l if x0 <= p[0] <= x1 and y0 <= p[1] <= y1]
            if len(l) >= 2:
                fluesse.append({"name": f["properties"].get("name") or "", "p": flach(_vereinfachen(l, 0.003))})
    daten = {"box": KARTE_BOX, "land": land, "seen": seen, "fluesse": fluesse}
    (ZIEL / "karte.json.gz").write_bytes(gzip.compress(json.dumps(daten, separators=(",", ":")).encode("utf-8")))
    print(len(land), "Landflächen,", len(seen), "Seen,", len(fluesse), "Flüsse,",
          sum(len(r) for r in land) // 2, "Punkte Land")


if __name__ == "__main__":
    if sys.argv[1] == "zuordnung":
        zuordnung()
    elif sys.argv[1] == "querverweise":
        querverweise(sys.argv[2])
    elif sys.argv[1] == "grundtext":       # Ordner mit TAHOT_*.txt, TAGNT_*.txt, TBESG_-.txt, TBESH_-.txt
        grundtext(sys.argv[2])
        lexikon(sys.argv[2])
    elif sys.argv[1] == "bibliothek":      # Ordner mit <kommentar>.json (helloao) und theo_*.json (Theographic)
        bibliothek(sys.argv[2])
    elif sys.argv[1] == "karte":           # Ordner mit ne_10m_land/lakes/rivers_lake_centerlines.geojson (Natural Earth)
        karte(sys.argv[2])

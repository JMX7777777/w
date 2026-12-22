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


if __name__ == "__main__":
    if sys.argv[1] == "zuordnung":
        zuordnung()
    elif sys.argv[1] == "querverweise":
        querverweise(sys.argv[2])
    elif sys.argv[1] == "grundtext":       # Ordner mit TAHOT_*.txt, TAGNT_*.txt, TBESG_-.txt, TBESH_-.txt
        grundtext(sys.argv[2])
        lexikon(sys.argv[2])

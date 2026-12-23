"""Bibliothek für Walters Bibelstudium (Stufe 3, 22.12.2026 – Jims „eigenes Logos“ für seine Bibelschule).

Kommentare (bibel/kommentare/*.json.gz, aus bible.helloao.org): deutsch Rieger und Ansorg, englisch Tyndale Open Study
Notes (CC BY-SA 4.0), Matthew Henry, Jamieson-Fausset-Brown, Keil-Delitzsch (gemeinfrei). Englisches übersetzt Walter
auf Wunsch abschnittsweise ins Deutsche (Claude Code, Sonnet) und merkt es sich in %LOCALAPPDATA%\\Watson\\bibliothek_de.json.
Personen, Orte, Ereignisse und Easton-Bibellexikon (bibel/personen_orte.json.gz, Theographic, CC BY-SA 4.0).
Deutsche Namen: bibel/namen_de.json.gz.
"""
import gzip
import json
import os
import re
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import bibel

KOMM_ORDNER = bibel.ORDNER / "kommentare"
DE_DATEI = Path(os.environ.get("LOCALAPPDATA", ".")) / "Watson" / "bibliothek_de.json"
HERKUNFT_DATEI = DE_DATEI.with_name("bibliothek_de_herkunft.json")   # {schluessel: "selbst"} = mit eigener KI übersetzt
_C = {}
_SPERRE = threading.Lock()
JOBS = {}          # Schlüssel -> "laeuft" | "fehler: …"

ANWEISUNG = """Du übersetzt einen Abschnitt aus einem frei verfügbaren christlichen Bibelkommentar oder Bibellexikon
(18./19. Jahrhundert oder modern, frei lizenziert) vom Englischen ins Deutsche, für einen Bibelschullehrer.

Regeln:
- Treu und vollständig übersetzen, nichts weglassen, nichts hinzufügen, keine eigene Meinung.
- Verständliches, würdiges heutiges Deutsch. Gliederung (I., 1., (1) usw.) und Absätze beibehalten.
- Bibelstellen in deutscher Schreibweise: „Joh 3,16“, „1Mo 12,1“, „Ps 23,1-4“.
- Bibelzitate nicht aus geschützten deutschen Übersetzungen nehmen; sinngemäß übertragen oder nach Luther 1912.
- Griechische und hebräische Wörter unverändert lassen.
- Gib NUR die Übersetzung aus."""


def _json(name):
    if name not in _C:
        pfad = bibel.ORDNER / name
        try:
            _C[name] = json.loads(gzip.decompress(pfad.read_bytes()))
        except OSError:
            _C[name] = {}
    return _C[name]


def verzeichnis():
    try:
        return json.loads((KOMM_ORDNER / "verzeichnis.json").read_text(encoding="utf-8"))
    except OSError:
        return []


def _komm(kid):
    return _json(f"kommentare/{kid}.json.gz")


def _de_laden():
    try:
        return json.loads(DE_DATEI.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _de_speichern(schluessel, text):
    with _SPERRE:
        d = _de_laden()
        d[schluessel] = text
        DE_DATEI.parent.mkdir(parents=True, exist_ok=True)
        tmp = DE_DATEI.with_suffix(".tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, DE_DATEI)


def _herkunft():
    try:
        return json.loads(HERKUNFT_DATEI.read_text(encoding="utf-8"))
    except Exception:
        return {}


KOPIER_ANWEISUNG = """Übersetze den folgenden Abschnitt aus einem frei verfügbaren christlichen Bibelkommentar bzw. Bibellexikon
treu und vollständig vom Englischen ins Deutsche.
- Nichts weglassen, nichts hinzufügen, keine eigene Meinung.
- Verständliches, würdiges heutiges Deutsch; Gliederung (I., 1., (1) usw.) und Absätze beibehalten.
- Bibelstellen in deutscher Schreibweise: „Joh 3,16“, „1Mo 12,1“, „Ps 23,1-4“.
- Griechische und hebräische Wörter unverändert lassen.
- Gib NUR die Übersetzung aus.

Text:
"""


def kopiervorlage(schluessel):
    """Text + Anweisung zum Kopieren in eine beliebige KI (23.12.2026, Wunsch Jim: Nutzer entscheidet selbst)."""
    text = _originaltext(schluessel)
    if not text:
        return {"error": "Diesen Abschnitt finde ich nicht."}
    return {"text": KOPIER_ANWEISUNG + text}


def eigene_uebersetzung(schluessel, text):
    """Übersetzung aus der eigenen KI einfügen -> für immer gespeichert (auch offline, auch für EN|DE)."""
    text = (text or "").strip()
    original = _originaltext(schluessel)
    if not original:
        return {"error": "Diesen Abschnitt finde ich nicht."}
    if not text:
        return {"error": "Bitte zuerst die Übersetzung einfügen."}
    if len(text) > 4 * len(original) + 5000:
        return {"error": "Der eingefügte Text ist viel länger als das Original – bitte nur die Übersetzung einfügen."}
    _de_speichern(schluessel, text)
    with _SPERRE:
        h = _herkunft()
        h[schluessel] = "selbst"
        tmp = HERKUNFT_DATEI.with_suffix(".tmp")
        tmp.write_text(json.dumps(h, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, HERKUNFT_DATEI)
    return {"ok": True}


def kommentare(code, kap, vers, ue=None):
    """Was die Kommentare zu diesem Vers sagen: je Kommentar der Abschnitt, der den Vers umfasst.
    -> [{"id", "name", "sprache", "lizenz", "ab", "schluessel", "text", "deutsch": bool, "laeuft": bool}]"""
    c, k, v = bibel.nach_luther(ue or bibel.STANDARD, code, kap, vers)
    de, herkunft = _de_laden(), _herkunft()
    out = []
    for m in verzeichnis():
        eintraege = _komm(m["id"]).get("kapitel", {}).get(f"{c} {k}", [])
        passend = [e for e in eintraege if (e[0] or 0) <= v]
        if not passend and eintraege and eintraege[0][0] == v + 1:     # JFB beginnt oft bei Vers 2 mit Vers 1
            passend = eintraege[:1]
        if not passend:
            continue
        ab, text = passend[-1]
        schluessel = f"k:{m['id']}:{c} {k}:{ab}"
        uebersetzt = de.get(schluessel)
        out.append({"id": m["id"], "name": m["name"], "sprache": m["sprache"], "lizenz": m["lizenz"], "ab": ab,
                    "schluessel": schluessel, "text": uebersetzt or text,
                    "deutsch": m["sprache"] == "de" or bool(uebersetzt), "selbst": herkunft.get(schluessel) == "selbst",
                    "laeuft": JOBS.get(schluessel) == "laeuft",
                    "fehler": (JOBS.get(schluessel) or "")[7:] if (JOBS.get(schluessel) or "").startswith("fehler") else ""})
    return out


def _teile(text, groesse=4500):
    teile, jetzt = [], ""
    for absatz in text.split("\n"):
        if jetzt and len(jetzt) + len(absatz) > groesse:
            teile.append(jetzt)
            jetzt = ""
        jetzt += (("\n" if jetzt else "") + absatz)
    if jetzt:
        teile.append(jetzt)
    return teile


def _uebersetze(text):
    import bibel_modern
    teile = _teile(text)
    with ThreadPoolExecutor(min(6, len(teile))) as pool:
        ergebnisse = list(pool.map(lambda t: bibel_modern._aufruf(t, "sonnet", timeout=900, anweisung=ANWEISUNG), teile))
    if any(not t for t, _ in ergebnisse):
        raise RuntimeError("Claude Code hat nicht geantwortet – bitte später noch einmal.")
    return "\n".join(t.strip() for t, _ in ergebnisse)


def _originaltext(schluessel):
    art, _, rest = schluessel.partition(":")
    if art == "k":
        kid, _, stelle = rest.partition(":")
        c_k, _, ab = stelle.rpartition(":")
        for e in _komm(kid).get("kapitel", {}).get(c_k, []):
            if str(e[0]) == ab:
                return e[1]
    po = _json("personen_orte.json.gz")
    if art == "p":
        return (po.get("personen", {}).get(rest) or {}).get("text", "")
    if art == "o":
        return (po.get("orte", {}).get(rest) or {}).get("text", "")
    if art == "l":
        return po.get("lexikon", {}).get(rest, "")
    return ""


def uebersetzen_starten(schluessel):
    """Übersetzung im Hintergrund starten (falls nicht schon da/läuft). -> {"laeuft"| "fertig"| "error"}"""
    if _de_laden().get(schluessel):
        return {"fertig": True}
    if JOBS.get(schluessel) == "laeuft":
        return {"laeuft": True}
    text = _originaltext(schluessel)
    if not text:
        return {"error": "Diesen Abschnitt finde ich nicht."}
    JOBS[schluessel] = "laeuft"

    def arbeit():
        try:
            _de_speichern(schluessel, _uebersetze(text))
            JOBS.pop(schluessel, None)
        except Exception as e:                       # noqa: BLE001 – Fehler dem Handy zeigen
            JOBS[schluessel] = f"fehler: {e}"
    threading.Thread(target=arbeit, daemon=True).start()
    return {"laeuft": True}


def uebersetzung_stand(schluessel):
    de = _de_laden().get(schluessel)
    if de:
        return {"fertig": True, "text": de}
    j = JOBS.get(schluessel) or ""
    if j.startswith("fehler"):
        return {"error": j[8:]}
    return {"laeuft": j == "laeuft"}


# ---- Personen, Orte, Lexikon ----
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


def eintrag(art, id_, ue=None):
    """Lexikon-Eintrag einer Person (p), eines Ortes (o) oder eines Begriffs (l)."""
    ue = ue or bibel.STANDARD
    po = _json("personen_orte.json.gz")
    schluessel = f"{art}:{id_}"
    de = _de_laden().get(schluessel)
    if art == "l":
        text = po.get("lexikon", {}).get(id_)
        if text is None:
            return {"error": "Begriff nicht gefunden."}
        return {"art": "l", "id": id_, "name": _name("l", id_, id_), "englisch": id_, "schluessel": schluessel,
                "text": de or text, "deutsch": bool(de), "selbst": _herkunft().get(schluessel) == "selbst",
                "laeuft": JOBS.get(schluessel) == "laeuft", "stellen": []}
    e = po.get("personen" if art == "p" else "orte", {}).get(id_)
    if not e:
        return {"error": "Eintrag nicht gefunden."}
    out = {"art": art, "id": id_, "name": _name(art, id_, e["name"]), "englisch": e["name"], "schluessel": schluessel,
           "text": de or e.get("text", ""), "deutsch": bool(de), "selbst": _herkunft().get(schluessel) == "selbst",
           "laeuft": JOBS.get(schluessel) == "laeuft",
           "anzahl": len(e.get("verse", [])), "stellen": _stellen(e.get("verse", []), ue)}
    if art == "p":
        verwandt = []
        for rolle, ids in (("Vater", [e.get("vater")]), ("Mutter", [e.get("mutter")]), ("Ehepartner", e.get("partner")),
                           ("Kinder", e.get("kinder"))):
            for i in ids or []:
                if i and i in po["personen"]:
                    verwandt.append({"rolle": rolle, "id": i, "name": _name("p", i, po["personen"][i]["name"])})
        jahr = lambda j: (f"{-int(j)} v. Chr." if j.lstrip("-").isdigit() and int(j) < 0 else (f"{j} n. Chr." if j else ""))
        out.update({"auch": e.get("auch", ""), "geboren": jahr(e.get("geboren", "")), "gestorben": jahr(e.get("gestorben", "")),
                    "verwandt": verwandt})
    else:
        out.update({"lat": e.get("lat"), "lon": e.get("lon"), "ortsart": e.get("art", ""), "hinweis": e.get("hinweis", "")})
    return out


def suche(text, anzahl=40):
    """Personen, Orte und Begriffe nach Namen suchen (deutsch oder englisch)."""
    q = (text or "").strip().lower()
    if len(q) < 2:
        return []
    po = _json("personen_orte.json.gz")
    treffer = []
    for art, schl in (("p", "personen"), ("o", "orte")):
        for i, e in po.get(schl, {}).items():
            de = _name(art, i, e["name"])
            namen = [de.lower(), (e["name"] or "").lower(), (e.get("auch") or "").lower()]
            if any(n.startswith(q) for n in namen) or any(q in n for n in namen):
                treffer.append((0 if any(n == q for n in namen) else 1 if any(n.startswith(q) for n in namen) else 2,
                                -len(e.get("verse", [])), {"art": art, "id": i, "name": de, "anzahl": len(e.get("verse", [])),
                                                           "englisch": e["name"]}))
    for begriff in po.get("lexikon", {}):
        de = _name("l", begriff, begriff)
        if q in de.lower() or q in begriff.lower():
            treffer.append((0 if q in (de.lower(), begriff.lower()) else 1 if de.lower().startswith(q) else 2, 0,
                            {"art": "l", "id": begriff, "name": de, "anzahl": 0, "englisch": begriff}))
    treffer.sort(key=lambda t: (t[0], t[1]))
    return [t[2] for t in treffer[:anzahl]]


# ---- Zeitleiste und Karte (Stufe 3b) ----
EPOCHEN = [(-2000, "Urgeschichte"), (-1570.5, "Erzväter"), (-1450.5, "Mose, Auszug und Wüste"),
           (-1050.5, "Landnahme und Richter"), (-605.5, "Königszeit und Propheten"), (-400, "Exil und Rückkehr"),
           (-4.5, "Zwischen den Testamenten"), (30.3, "Leben Jesu"), (9999, "Urgemeinde und Apostel")]


def _jahr_text(j):
    m = re.match(r"^(-?)0*(\d+)", str(j or ""))
    if not m:
        return ""
    n = int(m.group(2))
    return f"um {n} v. Chr." if m.group(1) else f"um {n} n. Chr."


def zeitleiste(ue=None):
    """Alle Ereignisse in biblischer Reihenfolge, mit Epoche, Jahr (überlieferte Zeitrechnung, ungefähr),
    deutschem Titel, beteiligten Personen und der ersten Bibelstelle."""
    ue = ue or bibel.STANDARD
    if ("zeit", ue) in _C:
        return _C[("zeit", ue)]
    po = _json("personen_orte.json.gz")
    ev = sorted(po.get("ereignisse", {}).items(), key=lambda kv: float(kv[1].get("sort") or 0))
    out = []
    for i, e in ev:
        s = float(e.get("sort") or 0)
        epoche = next(n for grenze, n in EPOCHEN if s < grenze)
        stelle = _stellen(e.get("verse", [])[:1], ue, mit_text=False)[0] if e.get("verse") else None
        personen = [{"id": p, "name": _name("p", p, po["personen"][p]["name"])}
                    for p in e.get("personen", []) if p in po["personen"]][:6]
        out.append({"id": i, "titel": _name("e", i, e["titel"]), "jahr": _jahr_text(e.get("jahr")), "epoche": epoche,
                    "stelle": stelle and {k: stelle[k] for k in ("stelle", "code", "kap", "vers")},
                    "verse": len(e.get("verse", [])), "personen": personen})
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

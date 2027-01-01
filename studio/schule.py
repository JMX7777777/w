"""Bibelschule (Stufe 4, 22.12.2026 – Bens „eigenes Logos“ für seinen Unterricht).

Lektionen: Ben gibt eine Bibelstelle oder ein Thema ein. Walter sammelt offline Bibeltext (Omega-Bibel), Querverweise,
Grundtext-Wörter, Personen/Orte mit Namensbedeutung, Zeit und geschichtliche Belege (keine Kommentare) und lässt Claude Code (Sonnet, still im Hintergrund) daraus eine Lektion schreiben.
Daraus entstehen drei druckbare Seiten: Lektion (für den Lehrer), Arbeitsblatt (für die Schüler, ohne Lösungen)
und Folien (Präsentation). Gespeichert in %LOCALAPPDATA%\\Watson\\bibelschule\\.

Lesepläne: Bibel in einem Jahr, NT in 90 Tagen, Evangelien in 30 Tagen, Psalmen & Sprüche in 31 Tagen –
gleichmäßig nach Versen aufgeteilt, mit Häkchen pro Tag.
"""
import namen
import datetime as dt
import html
import json
import os
import re
import threading
import time
from pathlib import Path

import bibel

ORDNER = Path(os.environ.get("LOCALAPPDATA", ".")) / "Watson" / "bibelschule"
PLAN_DATEI = Path(os.environ.get("LOCALAPPDATA", ".")) / "Watson" / "bibel_leseplaene.json"
JOBS = {}            # id -> {"stand": "laeuft"|"fertig"|"fehler", "text": …, "start": …}
UE = "walter"        # Lektionen zitieren die Omega-Bibel


def _ue():
    return UE if bibel.laden(uebersetzung=UE) else bibel.STANDARD


def _bibelname():
    """Welche Bibel wirklich zitiert wird: Die Omega-Bibel hat nur, wer sie sich angelegt hat."""
    return "Omega-Bibel" if _ue() == UE else bibel.TITEL[bibel.STANDARD]


# ---------------------------------------------------------------- Bibelstellen lesen
_STELLE = re.compile(r"^\s*((?:[1-5]\.?\s*)?[A-Za-zÄÖÜäöüß]+)\s*(\d+)(?:\s*[,:]\s*(\d+)(?:\s*[-–]\s*(\d+))?)?"
                     r"(?:\s*[-–]\s*(\d+)(?:\s*[,:]\s*(\d+))?)?\s*$")


KURZ = {"ps": "Psalm", "mt": "Matthäus", "mk": "Markus", "lk": "Lukas", "jh": "Johannes", "apg": "Apostelgeschichte",
        "spr": "Sprüche", "pred": "Prediger", "hld": "Hoheslied", "jes": "Jesaja", "jer": "Jeremia", "hes": "Hesekiel",
        "dan": "Daniel", "hebr": "Hebräer", "jak": "Jakobus", "offb": "Offenbarung", "1kor": "1. Korinther",
        "2kor": "2. Korinther", "1thess": "1. Thessalonicher", "2thess": "2. Thessalonicher", "1tim": "1. Timotheus",
        "2tim": "2. Timotheus", "1petr": "1. Petrus", "2petr": "2. Petrus", "1joh": "1. Johannes", "2joh": "2. Johannes",
        "3joh": "3. Johannes", "eph": "Epheser", "phil": "Philipper", "kol": "Kolosser", "gal": "Galater", "röm": "Römer"}


def stellen_lesen(text, ue=None, hoechstens=80):
    """„Johannes 3,1-21; Röm 8,28“, „Psalm 23“, „1. Mose 1,1-2,3“ -> Liste von Versen (dict mit stelle, text)."""
    ue = ue or _ue()
    alle = bibel.laden(uebersetzung=ue)
    out = []
    for teil in re.split(r"[;\n]", text or ""):
        m = _STELLE.match(teil.replace("Ps.", "Psalm").replace(" f.", "").strip(" ."))
        if not m:
            continue
        code = bibel._buch(KURZ.get(m.group(1).lower().replace(".", "").replace(" ", ""), m.group(1)))
        if not code:
            continue
        k1 = int(m.group(2))
        v1 = int(m.group(3) or 1)
        if m.group(5) and m.group(6):            # 1,1-2,3
            k2, v2 = int(m.group(5)), int(m.group(6))
        elif m.group(5) and not m.group(3):       # Kapitel 3-4
            k2, v2 = int(m.group(5)), 999
        elif m.group(4):                          # 3,1-21
            k2, v2 = k1, int(m.group(4))
        elif m.group(3):                          # 3,16
            k2, v2 = k1, v1
        else:                                     # ganzes Kapitel
            k2, v2 = k1, 999
        for v in alle:
            if v["buch"] == code and (k1, v1) <= (v["kapitel"], v["vers"]) <= (k2, v2):
                out.append(v)
                if len(out) >= hoechstens:
                    return out
    return out


def _kopf(verse):
    if not verse:
        return ""
    a, b = verse[0], verse[-1]
    name = bibel.BUCHNAME.get(a["buch"], a["buch"])
    if a["buch"] != b["buch"]:
        return f"{a['stelle']} – {b['stelle']}"
    if a["kapitel"] != b["kapitel"]:
        return f"{name} {a['kapitel']},{a['vers']}–{b['kapitel']},{b['vers']}"
    return f"{name} {a['kapitel']},{a['vers']}" + (f"–{b['vers']}" if b["vers"] != a["vers"] else "")


# ---------------------------------------------------------------- Material sammeln (offline)
def material(eingabe, ue=None):
    """Alles, was Walter offline zu einer Bibelstelle oder einem Thema hat, als Text für Claude."""
    import bibliothek
    ue = ue or _ue()
    verse = stellen_lesen(eingabe, ue)
    teile = []
    if verse:
        teile.append(f"BIBELTEXT {_kopf(verse)} ({_bibelname()}):\n" + "\n".join(f"{v['vers']} {v['text']}" for v in verse))
        # Grundtext: Schlüsselwörter (Nomen/Verben) mit Strong und Bedeutung
        gt = []
        for v in verse[:30]:
            g = bibel.grundtext(v["buch"], v["kapitel"], v["vers"], ue) or {}
            woerter = [w for w in g.get("woerter", []) if w.get("strong") and len(w.get("bedeutung") or "") > 2]
            gt.append(f"{v['vers']}: " + "; ".join(f"{w['wort']} ({w['strong']}) = {w['bedeutung']}" for w in woerter[:14]))
        teile.append("GRUNDTEXT (Wort, Strong-Nummer, Bedeutung):\n" + "\n".join(gt))
        # Querverweise zu einigen Versen
        qv = []
        for v in verse[:: max(1, len(verse) // 8)][:8]:
            for q in bibel.querverweise(v["buch"], v["kapitel"], v["vers"], ue, anzahl=3):
                qv.append(f"zu V. {v['vers']}: {q['stelle']} – {q['text'][:160]}")
        teile.append("QUERVERWEISE:\n" + "\n".join(qv))
        # Personen und Orte
        namen = []
        for v in verse:
            for p in bibliothek.im_vers(v["buch"], v["kapitel"], v["vers"], ue):
                bed = bibliothek._fakt(p["art"], p["id"])["bedeutung"]
                eintrag = p["name"] + (f" (= {bed})" if bed else "")
                if eintrag not in namen:
                    namen.append(eintrag)
        if namen:
            teile.append("PERSONEN UND ORTE IM TEXT: " + ", ".join(namen[:30]))
        # Zeit und geschichtliche Belege (mit Quelle) statt Kommentaren
        a = verse[0]
        h = bibliothek.hintergrund(a["buch"], a["kapitel"], a["vers"], ue)
        teile.append(f"ZEIT ({h['buch']}): {h['zeit']}. {h['zeit_grund']}")
        bel, titel = [], set()
        for v in verse:
            for f in bibliothek.belege(v["buch"], v["kapitel"], v["vers"], ue)[0]:
                if f["titel"] not in titel:
                    titel.add(f["titel"])
                    bel.append(f"- {f['titel']} ({f['jahr']}): {f['text']} [Quelle: {f['quelle']}]")
        if bel:
            teile.append("GESCHICHTLICHE BELEGE:\n" + "\n".join(bel))
    else:
        # Thema: Volltextsuche (alle Wörter, sonst je Wort) + thematische Suche + Querverweise der besten Verse
        gesehen, liste = set(), []
        def dazu(stelle, text):
            if stelle not in gesehen and len(liste) < 40:
                gesehen.add(stelle)
                liste.append(f"{stelle}: {text}")
        vt = bibel.volltext(eingabe, ue, anzahl=25)
        treffer = vt["treffer"]
        if len(treffer) < 8:
            for w in vt["woerter"]:
                if len(w) >= 4:
                    treffer += bibel.volltext(w, ue, anzahl=12)["treffer"]
        for t in treffer[:25]:
            dazu(t["stelle"], t["text"])
        for v in bibel.suchen(eingabe, anzahl=10, uebersetzung=ue) or []:
            dazu(v["stelle"], v["text"])
        for t in treffer[:5]:
            for q in bibel.querverweise(t["code"], t["kap"], t["vers"], ue, anzahl=3):
                dazu(q["stelle"], q["text"])
        if liste:
            teile.append(f"VERSE ZUM THEMA „{eingabe}“ ({_bibelname()}; Volltextsuche, thematische Suche, Querverweise):\n"
                         + "\n".join(liste))
    return verse, "\n\n".join(teile)


ANWEISUNG = """Du bist ein erfahrener, bibeltreuer Bibelschullehrer und hilfst einem Lehrer, eine Unterrichtsstunde
vorzubereiten. Grundlage ist die Bibel; die Grundtext-Angaben, die Zeitangaben und die geschichtlichen Belege
helfen dir. Die Bibel ist der Maßstab und die Wahrheit: Was im Text steht,
gilt. Geschichtliche Belege ergänzen sie und stehen nie über ihr. Der Lehrer will Fakten und Zusammenhang, keine Meinungen von Auslegern. Schreibe auf Deutsch, klar, warm und verständlich, ohne Fachchinesisch.

Regeln:
- Antworte NUR mit einem JSON-Objekt, ohne Erklärung davor oder danach, ohne ```.
- Bibelstellen IMMER als „Buchname Kapitel,Vers“ oder „Buchname Kapitel,Vers-Vers“ mit vollem deutschem Buchnamen
  der Lutherbibel (z. B. „Johannes 3,16“, „1. Mose 12,1-3“, „Römer 8,28-30“, „Psalm 23“). Keine Bibeltexte selbst
  abschreiben: Das Programm setzt den Wortlaut der Omega-Bibel automatisch ein.
- „hintergrund“ und „erklaerung“: sagen, was im Text steht, wo und wann es war und welche Sitten oder Umstände es
  erklären. Keine Deutung als Tatsache hinstellen. Jahreszahlen, Funde und antike Schreiber nur aus dem Material
  nennen, immer mit Quelle. Ist eine Jahreszahl, ein Fund oder eine Deutung nicht sicher, das offen
  sagen – nie den Bibeltext selbst in Zweifel ziehen und nie Belege erfinden.
- Keine Zitate aus geschützten Büchern oder Bibelübersetzungen.
- Griechische/hebräische Wörter nur aus den gelieferten Grundtext-Angaben (mit Strong-Nummer).
- Jede Erklärung aus der Bibel selbst begründen und die Stelle nennen (Schrift erklärt Schrift). Keine persönlichen
  Meinungen. Weltliche Fakten nur, wenn sie belegt sind und mit der Bibel übereinstimmen; Umstrittenes weglassen.

JSON-Aufbau:
{
 "titel": "kurzer Titel der Lektion",
 "bibelstelle": "Hauptstelle, z. B. Johannes 3,1-21",
 "ziel": "Was die Teilnehmer am Ende verstanden haben sollen (2-3 Sätze)",
 "merkvers": "eine Bibelstelle zum Auswendiglernen",
 "einstieg": "Einstieg in das Thema: Frage, Geschichte oder Beobachtung (5 Minuten)",
 "hintergrund": "geschichtlicher und biblischer Zusammenhang (Absatz)",
 "abschnitte": [{"ueberschrift": "…", "stellen": "Bibelstelle des Abschnitts", "erklaerung": "Erklärung, mehrere Absätze mit \\n"}],
 "grundtext": [{"wort": "griech./hebr. Wort", "strong": "G26", "bedeutung": "…", "erklaerung": "warum das Wort hier wichtig ist"}],
 "querverweise": [{"stelle": "…", "warum": "Verbindung in einem Satz"}],
 "anwendung": ["konkrete Anwendung für heute", "…"],
 "gespraech": [{"frage": "Gesprächsfrage", "hinweis": "Antworthinweis für den Lehrer"}],
 "wiederholung": [{"frage": "Wiederholungsfrage", "antwort": "kurze Antwort"}],
 "arbeitsblatt": {"lueckentext": "Zusammenfassung mit Lücken als ____ (5-8 Lücken)", "loesungen": ["Wort1", "…"],
                  "aufgaben": ["Aufgabe zum Text (z. B. Lies V. 3-5: …)", "…"]},
 "folien": [{"titel": "…", "punkte": ["kurzer Stichpunkt", "…"], "stelle": "optionale Bibelstelle für die Folie"}],
 "zeitplan": [{"minuten": 5, "teil": "Einstieg"}]
}
Mache 3-6 Abschnitte, 3-6 Grundtext-Wörter, 5-8 Querverweise, 4-6 Gesprächsfragen, 6-10 Wiederholungsfragen,
8-14 Folien. Der Zeitplan passt zur angegebenen Dauer."""


def _json_aus(text):
    a = text.find("{")
    if a < 0:
        raise ValueError("Keine Lektion in der Antwort gefunden.")
    return json.JSONDecoder(strict=False).raw_decode(text[a:])[0]


def _id(titel):
    s = re.sub(r"[^a-z0-9äöüß]+", "-", (titel or "lektion").lower()).strip("-")[:40]
    return dt.datetime.now().strftime("%Y%m%d-%H%M%S-") + (s or "lektion")


def lektion_erstellen(eingabe, zielgruppe="Erwachsene in der Bibelschule", dauer=60, aufruf=None):
    """Lektion synchron erstellen und speichern -> id. aufruf(prompt) -> text (für Tests ersetzbar)."""
    verse, mat = material(eingabe)
    prompt = (f"Bereite eine Lektion vor.\nEingabe des Lehrers: {eingabe}\nZielgruppe: {zielgruppe}\n"
              f"Dauer: {dauer} Minuten\n\nMATERIAL (offline gesammelt):\n{mat or '(kein Material gefunden – nutze dein Bibelwissen)'}")
    if aufruf is None:
        import bibel_modern

        def aufruf(p):
            text, info = bibel_modern._aufruf(p, "sonnet", timeout=900, anweisung=ANWEISUNG)
            return text
    antwort = aufruf(prompt)
    if not antwort:
        raise RuntimeError("Claude Code hat nicht geantwortet – bitte später noch einmal versuchen.")
    lek = _json_aus(antwort)
    lek.update({"eingabe": eingabe, "zielgruppe": zielgruppe, "dauer": int(dauer),
                "erstellt": dt.datetime.now().isoformat(timespec="minutes")})
    lek_id = _id(lek.get("titel"))
    ORDNER.mkdir(parents=True, exist_ok=True)
    (ORDNER / f"{lek_id}.json").write_text(json.dumps(lek, ensure_ascii=False, indent=1), encoding="utf-8")
    return lek_id


def lektion_starten(eingabe, zielgruppe, dauer):
    eingabe = (eingabe or "").strip()
    if len(eingabe) < 3:
        return {"error": "Bitte eine Bibelstelle oder ein Thema eingeben."}
    if any(j["stand"] == "laeuft" for j in JOBS.values()):
        return {"error": "Watson bereitet gerade schon eine Lektion vor. Bitte kurz warten."}
    job = f"j{int(time.time())}"
    JOBS[job] = {"stand": "laeuft", "eingabe": eingabe, "start": time.time()}

    def arbeit():
        try:
            JOBS[job].update(stand="fertig", id=lektion_erstellen(eingabe, zielgruppe, dauer))
        except Exception as e:                      # noqa: BLE001 – Fehler dem Handy zeigen
            JOBS[job].update(stand="fehler", text=str(e))
    threading.Thread(target=arbeit, daemon=True).start()
    return {"job": job}


def lektionen():
    out = []
    for p in sorted(ORDNER.glob("*.json"), reverse=True):
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        out.append({"id": p.stem, "titel": d.get("titel", p.stem), "bibelstelle": d.get("bibelstelle", ""),
                    "erstellt": d.get("erstellt", ""), "zielgruppe": d.get("zielgruppe", ""), "dauer": d.get("dauer")})
    laufend = [{"job": k, "eingabe": j["eingabe"], "sekunden": int(time.time() - j["start"]), "stand": j["stand"],
                "text": j.get("text", "")} for k, j in JOBS.items() if j["stand"] != "fertig" or time.time() - j["start"] < 30]
    return {"lektionen": out, "laufend": laufend}


def _pfad(lek_id):
    return ORDNER / f"{Path(str(lek_id)).name}.json"


def lektion_laden(lek_id):
    p = _pfad(lek_id)
    if not p.exists():
        return {"error": "Diese Lektion gibt es nicht mehr."}
    return {"lektion": json.loads(p.read_text(encoding="utf-8"))}


def _alte_fassung(p):
    alt = ORDNER / "fruehere-fassungen"
    alt.mkdir(parents=True, exist_ok=True)
    (alt / f"{p.stem}-{dt.datetime.now():%Y%m%d-%H%M%S}.json").write_bytes(p.read_bytes())


FELDER = ("titel", "bibelstelle", "ziel", "merkvers", "einstieg", "hintergrund", "abschnitte", "grundtext", "querverweise",
          "anwendung", "gespraech", "wiederholung", "arbeitsblatt", "folien", "zeitplan", "meine_notizen")


def lektion_speichern(lek_id, neu):
    """Von Ben bearbeitete Lektion speichern (die vorige Fassung bleibt in „fruehere-fassungen“)."""
    p = _pfad(lek_id)
    if not p.exists():
        return {"error": "Diese Lektion gibt es nicht mehr."}
    if not isinstance(neu, dict):
        return {"error": "Ungültige Lektion."}
    alt = json.loads(p.read_text(encoding="utf-8"))
    _alte_fassung(p)
    for k in FELDER:
        if k in neu:
            alt[k] = neu[k]
    alt["bearbeitet"] = dt.datetime.now().isoformat(timespec="minutes")
    p.write_text(json.dumps(alt, ensure_ascii=False, indent=1), encoding="utf-8")
    return {"ok": True}


AENDERN = """Du bekommst eine fertige Bibelschul-Lektion als JSON und einen Änderungswunsch des Lehrers.
Setze den Wunsch um und gib die GANZE Lektion als JSON im selben Aufbau zurück (alle Felder, auch die unveränderten).
Regeln wie vorher: Bibelstellen als „Buchname Kapitel,Vers“ mit vollem deutschem Buchnamen, keine Bibeltexte
abschreiben, nichts aus geschützten Büchern zitieren. Das Feld „meine_notizen“ (eigene Notizen des Lehrers) NIE ändern.
Antworte NUR mit dem JSON."""


def aendern_starten(lek_id, wunsch, aufruf=None):
    """Walter (Claude Code) ändert die Lektion nach Bens Wunsch, im Hintergrund."""
    p = _pfad(lek_id)
    if not p.exists():
        return {"error": "Diese Lektion gibt es nicht mehr."}
    if len((wunsch or "").strip()) < 3:
        return {"error": "Was soll Watson ändern?"}
    if any(j["stand"] == "laeuft" for j in JOBS.values()):
        return {"error": "Watson arbeitet gerade schon an einer Lektion. Bitte kurz warten."}
    job = f"a{int(time.time())}"
    lek = json.loads(p.read_text(encoding="utf-8"))
    JOBS[job] = {"stand": "laeuft", "eingabe": f"Änderung: {wunsch[:60]}", "start": time.time(), "id": lek_id}

    def arbeit():
        try:
            nonlocal aufruf
            if aufruf is None:
                import bibel_modern

                def aufruf(pr):
                    return bibel_modern._aufruf(pr, "sonnet", timeout=900, anweisung=AENDERN)[0]
            prompt = f"ÄNDERUNGSWUNSCH: {wunsch}\n\nLEKTION:\n" + json.dumps(
                {k: lek.get(k) for k in FELDER if k != "meine_notizen" and k in lek}, ensure_ascii=False)
            neu = _json_aus(aufruf(prompt) or "")
            neu.pop("meine_notizen", None)
            lektion_speichern(lek_id, neu)
            JOBS[job].update(stand="fertig")
        except Exception as e:                      # noqa: BLE001
            JOBS[job].update(stand="fehler", text=str(e))
    threading.Thread(target=arbeit, daemon=True).start()
    return {"job": job}


def lektion_loeschen(lek_id):
    p = ORDNER / f"{Path(lek_id).name}.json"
    if p.exists():
        papierkorb = ORDNER / "papierkorb"
        papierkorb.mkdir(exist_ok=True)
        os.replace(p, papierkorb / p.name)
    return {"ok": True}


# ---------------------------------------------------------------- Seiten bauen
E = html.escape
STIL = """<style>
body{font-family:Georgia,'Times New Roman',serif;max-width:820px;margin:0 auto;padding:28px 22px 60px;color:#1d1d1f;line-height:1.55;background:#fff}
h1{font-size:28px;margin:0 0 4px;padding-right:150px}h2{font-size:19px;margin:28px 0 8px;border-bottom:2px solid #c9b98f;padding-bottom:3px;color:#5b4a1e}
h3{font-size:16px;margin:18px 0 4px}.unter{color:#6b6b6b;font-size:14px;margin-bottom:18px}
.bibel{background:#f7f3e8;border-left:4px solid #c9b98f;padding:10px 14px;margin:8px 0;border-radius:4px}
.bibel b{display:block;font-size:13px;color:#7a6a3a;margin-bottom:3px;font-family:system-ui,sans-serif}
.gt{font-size:18px}.klein{font-size:13px;color:#666}ul,ol{padding-left:22px}li{margin:4px 0}
.hinweis{color:#555;font-style:italic}.linie{border-bottom:1px solid #aaa;height:28px}
.knopf{position:fixed;right:14px;top:14px;font:600 14px system-ui;padding:9px 14px;border-radius:10px;border:1px solid #bbb;background:#fff;cursor:pointer}
.quelle{margin-top:40px;font-size:11.5px;color:#888;border-top:1px solid #ddd;padding-top:8px}
@media print{.knopf{display:none}body{padding:0}h1{padding-right:0}h2{break-after:avoid}.bibel{break-inside:avoid}}
</style>"""


def _bibel_block(stellen, ue):
    verse = stellen_lesen(stellen, ue) if stellen else []
    if not verse:
        return f'<div class="bibel"><b>{E(stellen or "")}</b><i>(Stelle nicht gefunden)</i></div>' if stellen else ""
    return f'<div class="bibel"><b>{E(_kopf(verse))}</b>{E(" ".join(v["text"] for v in verse))}</div>'


def _absaetze(text):
    return "".join(f"<p>{E(t)}</p>" for t in str(text or "").split("\n") if t.strip())


def _seite(titel, inhalt, dateiname):
    return (f'<!DOCTYPE html><html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            f'<title>{E(titel)}</title>{STIL}</head><body><button class="knopf" onclick="print()">🖨 Drucken / PDF</button>'
            f'{inhalt}<div class="quelle">Erstellt mit {E(namen.name())} · Bibeltext: {_bibelname()} ({"nach der Lutherbibel 1912, " if _bibelname() == "Omega-Bibel" else ""}gemeinfrei) · '
            f'Grundtext: STEPBible.org (CC BY 4.0) · Querverweise: OpenBible.info (CC BY) · Kommentare: gemeinfrei · {E(dateiname)}</div></body></html>')


def lektion_html(lek, ue=None):
    ue = ue or _ue()
    t = [f"<h1>{E(lek.get('titel', ''))}</h1><div class='unter'>{E(lek.get('bibelstelle', ''))} · {E(lek.get('zielgruppe', ''))}"
         f" · {E(str(lek.get('dauer', '')))} Minuten</div>"]
    if lek.get("meine_notizen"):
        t.append(f"<h2>Meine Notizen</h2>{_absaetze(lek['meine_notizen'])}")
    t.append(f"<h2>Ziel</h2>{_absaetze(lek.get('ziel'))}")
    if lek.get("merkvers"):
        t.append(f"<h2>Merkvers</h2>{_bibel_block(lek['merkvers'], ue)}")
    if lek.get("zeitplan"):
        t.append("<h2>Ablauf</h2><ul>" + "".join(f"<li><b>{E(str(z.get('minuten', '')))} Min.</b> – {E(z.get('teil', ''))}</li>"
                                                for z in lek["zeitplan"]) + "</ul>")
    t.append(f"<h2>Einstieg</h2>{_absaetze(lek.get('einstieg'))}")
    if lek.get("hintergrund"):
        t.append(f"<h2>Hintergrund</h2>{_absaetze(lek['hintergrund'])}")
    t.append("<h2>Der Text</h2>")
    for a in lek.get("abschnitte", []):
        t.append(f"<h3>{E(a.get('ueberschrift', ''))}</h3>{_bibel_block(a.get('stellen'), ue)}{_absaetze(a.get('erklaerung'))}")
    if lek.get("grundtext"):
        t.append("<h2>Schlüsselwörter im Grundtext</h2><ul>" + "".join(
            f"<li><span class='gt'>{E(g.get('wort', ''))}</span> <span class='klein'>({E(g.get('strong', ''))})</span> – "
            f"<b>{E(g.get('bedeutung', ''))}</b>: {E(g.get('erklaerung', ''))}</li>" for g in lek["grundtext"]) + "</ul>")
    if lek.get("querverweise"):
        t.append("<h2>Querverweise</h2>" + "".join(
            f"{_bibel_block(q.get('stelle'), ue)}<p class='hinweis'>{E(q.get('warum', ''))}</p>" for q in lek["querverweise"]))
    if lek.get("anwendung"):
        t.append("<h2>Anwendung für heute</h2><ul>" + "".join(f"<li>{E(a)}</li>" for a in lek["anwendung"]) + "</ul>")
    if lek.get("gespraech"):
        t.append("<h2>Gesprächsfragen</h2><ol>" + "".join(
            f"<li>{E(g.get('frage', ''))}<br><span class='hinweis'>{E(g.get('hinweis', ''))}</span></li>" for g in lek["gespraech"]) + "</ol>")
    if lek.get("wiederholung"):
        t.append("<h2>Wiederholungsfragen mit Lösungen</h2><ol>" + "".join(
            f"<li>{E(w.get('frage', ''))}<br><span class='hinweis'>{E(w.get('antwort', ''))}</span></li>" for w in lek["wiederholung"]) + "</ol>")
    ab = lek.get("arbeitsblatt") or {}
    if ab.get("loesungen"):
        t.append("<h2>Lösungen zum Arbeitsblatt</h2><p>" + E(", ".join(ab["loesungen"])) + "</p>")
    return _seite(lek.get("titel", "Lektion"), "".join(t), "Lektion für den Lehrer")


def arbeitsblatt_html(lek, ue=None):
    ue = ue or _ue()
    ab = lek.get("arbeitsblatt") or {}
    t = [f"<h1>{E(lek.get('titel', ''))}</h1><div class='unter'>Arbeitsblatt · {E(lek.get('bibelstelle', ''))}</div>",
         "<p>Name: ______________________ &nbsp; Datum: ____________</p>"]
    if lek.get("bibelstelle"):
        t.append(f"<h2>Bibeltext</h2>{_bibel_block(lek['bibelstelle'], ue)}")
    if ab.get("lueckentext"):
        t.append(f"<h2>Lückentext</h2><p style='line-height:2.1'>{E(ab['lueckentext']).replace('____', '_______________')}</p>")
    if ab.get("aufgaben"):
        t.append("<h2>Aufgaben</h2><ol>" + "".join(f"<li>{E(a)}<div class='linie'></div><div class='linie'></div></li>"
                                                for a in ab["aufgaben"]) + "</ol>")
    if lek.get("wiederholung"):
        t.append("<h2>Fragen zum Wiederholen</h2><ol>" + "".join(
            f"<li>{E(w.get('frage', ''))}<div class='linie'></div></li>" for w in lek["wiederholung"]) + "</ol>")
    if lek.get("merkvers"):
        t.append(f"<h2>Merkvers zum Auswendiglernen</h2>{_bibel_block(lek['merkvers'], ue)}")
    t.append("<h2>Meine Notizen</h2>" + "<div class='linie'></div>" * 6)
    return _seite(lek.get("titel", "Arbeitsblatt"), "".join(t), "Arbeitsblatt")


def folien_html(lek, ue=None):
    ue = ue or _ue()
    folien = [{"titel": lek.get("titel", ""), "unter": lek.get("bibelstelle", "")}] + list(lek.get("folien", []))
    if lek.get("merkvers"):
        folien.append({"titel": "Merkvers", "stelle": lek["merkvers"]})
    teile = []
    for i, f in enumerate(folien):
        verse = stellen_lesen(f.get("stelle") or "", ue, hoechstens=6) if f.get("stelle") else []
        bibel_txt = (f'<blockquote>{E(" ".join(v["text"] for v in verse))}<cite>{E(_kopf(verse))}</cite></blockquote>'
                     if verse else "")
        punkte = "".join(f"<li>{E(p)}</li>" for p in f.get("punkte", []))
        teile.append(f'<section class="folie{" titel" if i == 0 else ""}"><h1>{E(f.get("titel", ""))}</h1>'
                     + (f'<p class="unter">{E(f["unter"])}</p>' if f.get("unter") else "")
                     + (f"<ul>{punkte}</ul>" if punkte else "") + bibel_txt + f'<span class="nr">{i + 1}/{len(folien)}</span></section>')
    return f"""<!DOCTYPE html><html lang="de"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{E(lek.get('titel', 'Folien'))}</title><style>
html,body{{margin:0;height:100%;background:#111;font-family:system-ui,sans-serif;overflow:hidden}}
.folie{{position:absolute;inset:0;margin:auto;width:min(100vw,177.8vh);height:min(56.25vw,100vh);background:linear-gradient(160deg,#1b2a4a,#0f1626);color:#fff;
 box-sizing:border-box;padding:5% 7%;display:none;flex-direction:column;justify-content:center;font-size:min(2.3vw,4.1vh)}}
.folie.an{{display:flex}}.folie h1{{font-size:2.1em;margin:0 0 .6em;color:#f3d48b}}.folie.titel h1{{font-size:2.8em}}
.folie .unter{{font-size:1.2em;opacity:.8}}.folie ul{{margin:0;padding-left:1.1em}}.folie li{{margin:.35em 0;line-height:1.3}}
blockquote{{font-family:Georgia,serif;font-size:1.05em;margin:.8em 0 0;padding:.6em .9em;border-left:.25em solid #f3d48b;background:rgba(255,255,255,.06);line-height:1.4}}
cite{{display:block;font-size:.7em;opacity:.75;margin-top:.4em;font-style:normal}}
.nr{{position:absolute;right:3%;bottom:3%;font-size:.6em;opacity:.5}}
.st{{position:fixed;bottom:10px;left:50%;transform:translateX(-50%);display:flex;gap:8px;opacity:.35}}.st:hover{{opacity:1}}
.st button{{font:600 15px system-ui;padding:8px 14px;border-radius:10px;border:0;background:#fff;cursor:pointer}}
@media print{{html,body{{overflow:visible;height:auto;background:#fff}}.folie{{display:flex;position:relative;break-after:page;margin:0 auto 10px}}.st{{display:none}}}}
</style></head><body>{''.join(teile)}
<div class="st"><button onclick="geh(-1)">‹</button><button onclick="vollbild()">⛶ Vollbild</button><button onclick="print()">🖨</button><button onclick="geh(1)">›</button></div>
<script>
const F=[...document.querySelectorAll('.folie')];let i=0;const zeig=()=>F.forEach((f,j)=>f.classList.toggle('an',j===i));
function geh(d){{i=Math.max(0,Math.min(F.length-1,i+d));zeig();}}
function vollbild(){{document.fullscreenElement?document.exitFullscreen():document.documentElement.requestFullscreen().catch(()=>{{}});}}
addEventListener('keydown',e=>{{if(['ArrowRight','PageDown',' ','Enter'].includes(e.key))geh(1);if(['ArrowLeft','PageUp','Backspace'].includes(e.key))geh(-1);}});
let x0=null;addEventListener('touchstart',e=>x0=e.touches[0].clientX);addEventListener('touchend',e=>{{if(x0===null)return;const d=e.changedTouches[0].clientX-x0;if(Math.abs(d)>40)geh(d<0?1:-1);else if(!e.target.closest('.st'))geh(1);x0=null;}});
addEventListener('click',e=>{{if(!e.target.closest('.st')&&!('ontouchstart' in window))geh(e.clientX>innerWidth/3?1:-1);}});
zeig();
</script></body></html>"""


def datei(lek_id, art):
    p = ORDNER / f"{Path(lek_id).name}.json"
    if not p.exists():
        return {"error": "Diese Lektion gibt es nicht mehr."}
    lek = json.loads(p.read_text(encoding="utf-8"))
    baue = {"lektion": lektion_html, "arbeitsblatt": arbeitsblatt_html, "folien": folien_html}.get(art)
    if not baue:
        return {"error": "Unbekannte Art."}
    name = re.sub(r"[^A-Za-z0-9ÄÖÜäöüß]+", "-", lek.get("titel", "Lektion")).strip("-")[:50]
    return {"html": baue(lek), "dateiname": f"{name}-{art}.html"}


# ---------------------------------------------------------------- Lesepläne
PLAENE = {
    "jahr": ("Die Bibel in einem Jahr", 365, None),
    "nt90": ("Das Neue Testament in 90 Tagen", 90, "MAT"),
    "evangelien30": ("Die vier Evangelien in 30 Tagen", 30, ("MAT", "MAR", "LUK", "JOH")),
    "psalmen31": ("Psalmen und Sprüche in 31 Tagen", 31, "PS"),
}


def _kapitel_liste(auswahl, ue):
    out = []
    for b in bibel.inhalt(ue):
        out += [(b["code"], k + 1, n) for k, n in enumerate(b["verse"])]
    if auswahl == "MAT":
        i = next(j for j, x in enumerate(out) if x[0] == "MAT")
        return out[i:]
    if isinstance(auswahl, tuple):
        return [x for x in out if x[0] in auswahl]
    return out


def plan_tage(plan, ue=None):
    """-> Liste von Tagen; jeder Tag = Liste von (code, kapitel). Gleichmäßig nach Versen aufgeteilt.
    Aufteilung immer nach der vollständigen Luther-Zählung (die Omega-Bibel folgt ihr): eine halbfertige Omega
    würde sonst Pläne abstürzen lassen oder laufende Pläne verschieben (Fund 23.12.2026)."""
    ue = ue or "luther"
    name, tage, auswahl = PLAENE[plan]
    if auswahl == "PS":
        return [[("PRO", d)] + [("PSA", d + 30 * j) for j in range(5) if d <= 30] for d in range(1, 32)]
    kap = _kapitel_liste(auswahl, ue)
    gesamt = sum(n for _, _, n in kap)
    out, akt, summe = [], [], 0
    for code, k, n in kap:
        akt.append((code, k))
        summe += n
        if summe >= gesamt * (len(out) + 1) / tage and len(out) < tage - 1:
            out.append(akt)
            akt = []
    if akt:
        out.append(akt)
    return out


def _tag_text(tag):
    teile, i = [], 0
    while i < len(tag):
        code, k = tag[i]
        j = i
        while j + 1 < len(tag) and tag[j + 1][0] == code and tag[j + 1][1] == tag[j][1] + 1:
            j += 1
        name = bibel.BUCHNAME.get(code, code)
        teile.append(f"{name} {k}" + (f"–{tag[j][1]}" if j > i else ""))
        i = j + 1
    return "; ".join(teile)


def _plan_laden():
    try:
        return json.loads(PLAN_DATEI.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _plan_speichern(d):
    PLAN_DATEI.parent.mkdir(parents=True, exist_ok=True)
    tmp = PLAN_DATEI.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, PLAN_DATEI)


def plaene(heute=None):
    heute = heute or dt.date.today()
    stand = _plan_laden()
    out = []
    for pid, (name, tage, _) in PLAENE.items():
        s = stand.get(pid)
        e = {"id": pid, "name": name, "tage": tage, "aktiv": bool(s)}
        if s:
            t = plan_tage(pid)
            tag_nr = max(1, min(len(t), (heute - dt.date.fromisoformat(s["start"])).days + 1))
            erledigt = set(s.get("erledigt", []))
            offen = [n for n in range(1, tag_nr + 1) if n not in erledigt]
            e.update({"start": s["start"], "heute": tag_nr, "erledigt": len(erledigt), "rueckstand": max(0, len(offen) - 1),
                      "tage_liste": [{"tag": n, "lesen": _tag_text(t[n - 1]), "kapitel": [list(x) for x in t[n - 1]],
                                      "fertig": n in erledigt} for n in range(1, len(t) + 1)]})
        out.append(e)
    return out


def plan_starten(pid, start=None):
    if pid not in PLAENE:
        return {"error": "Unbekannter Leseplan."}
    d = _plan_laden()
    d[pid] = {"start": (start or dt.date.today()).isoformat(), "erledigt": []}
    _plan_speichern(d)
    return {"ok": True}


def plan_beenden(pid):
    d = _plan_laden()
    d.pop(pid, None)
    _plan_speichern(d)
    return {"ok": True}


def plan_haken(pid, tag, fertig):
    d = _plan_laden()
    if pid not in d:
        return {"error": "Dieser Leseplan läuft nicht."}
    e = set(d[pid].get("erledigt", []))
    (e.add if fertig else e.discard)(int(tag))
    d[pid]["erledigt"] = sorted(e)
    _plan_speichern(d)
    return {"ok": True}


def plan_html(pid):
    """Druckbare Liste zum Austeilen an die Schüler (mit Kästchen zum Abhaken)."""
    if pid not in PLAENE:
        return {"error": "Unbekannter Leseplan."}
    name = PLAENE[pid][0]
    zeilen = "".join(f"<tr><td>☐</td><td>Tag {n}</td><td>{E(_tag_text(t))}</td></tr>" for n, t in enumerate(plan_tage(pid), 1))
    inhalt = (f"<h1>{E(name)}</h1><div class='unter'>Leseplan zum Abhaken</div>"
              f"<table style='border-collapse:collapse;width:100%;font-size:14px'>{zeilen}</table>"
              "<style>td{border-bottom:1px solid #ddd;padding:4px 6px}td:first-child{width:22px}td:nth-child(2){width:70px;color:#777}</style>")
    return {"html": _seite(name, inhalt, "Leseplan"), "dateiname": f"Leseplan-{pid}.html"}

"""PowerPoint (27.12.2026, Wunsch des Nutzers): aus einer Predigt oder einem Thema eine echte, bearbeitbare .pptx machen –
wahlweise genau im Stil einer vorhandenen PowerPoint.

So geht das „1 zu 1“: Es wird nichts nachgemalt. Die Folien der Vorlage werden wirklich verdoppelt (Hintergrund, Schrift, Bilder,
Animationen) und nur die Texte ausgetauscht. Watsons eigene Designs (Ordner folien-design) laufen durch denselben Weg.
Die Vorlage selbst wird nur gelesen, nie verändert. Den Wortlaut der Bibel setzt das Programm ein, nicht die KI ({{Johannes 3,16}}).
"""
import copy
import datetime as dt
import hashlib
import io
import json
import math
import os
import re
import threading
import time
import zipfile
from pathlib import Path

import pfade

ORDNER = pfade.ABLAGE / "powerpoint"
DESIGNS = pfade.PROGRAMM / "folien-design"
DESIGN_NAMEN = {"nacht-und-gold": "Nacht & Gold", "olivenhain": "Olivenhain", "morgenrot": "Morgenrot"}
NAME = "watson__powerpoint"
MAX_BYTES = 80_000_000
BILDPLATZ = "Bildplatz"
JOBS = {}
H = {}                                  # fertig(titel, text) -> Meldung ans Handy
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
EMU = 914400

TOOL = {"type": "function", "function": {
    "name": NAME,
    "description": "Erstellt eine echte PowerPoint-Datei (.pptx) für eine Predigt, Schulung oder ein Thema, auf Wunsch genau im Stil einer "
                   "PowerPoint des Nutzers. Läuft im Hintergrund, dauert ein paar Minuten.",
    "parameters": {"type": "object", "properties": {
        "inhalt": {"type": "string", "description": "Alles, was hinein soll: das Thema oder der VOLLSTÄNDIGE Predigttext / die Stichpunkte aus dem Gespräch, nicht gekürzt"},
        "vorlage": {"type": "string", "description": "Name der PowerPoint, die als Vorlage dient (z. B. „Lektion 17“). Leer = Watsons eigenes Design"},
        "neu_gestalten": {"type": "string", "description": "Name einer vorhandenen PowerPoint, deren Inhalt schöner und lebendiger werden soll (inhalt darf dann leer sein)"},
        "wunsch": {"type": "string", "description": "Besondere Wünsche, z. B. „nur 10 Folien“ oder „für Kinder“"}},
        "required": ["inhalt"]}}}
HINWEIS = ("\n\nPOWERPOINT: Will der Nutzer eine PowerPoint, Präsentation oder Folien, nimm watson__powerpoint und gib den ganzen Inhalt mit. "
           "Die PowerPoints auf dem Laptop findet das Werkzeug selbst: Nennt der Nutzer eine als Vorbild, gib nur ihren Namen als vorlage an und frag nicht nach ihrem Aussehen. "
           "Auch die Bibeltexte setzt es selbst ein. Leg gleich los, ohne Rückfragen. Behaupte nie, eine Datei sei fertig, bevor das Werkzeug es meldet.")


_GEMEINT = re.compile(r"power ?point|pptx|präsentation|\bfolien\b", re.I)


def gemeint(text):
    """Geht es in dieser Nachricht um eine PowerPoint?"""
    return bool(_GEMEINT.search(str(text or "")[:3000]))


def init(**helfer):
    H.update(helfer)


# ---------------------------------------------------------------- Vorlagen finden
def _dokumente_ordner():
    heim = Path.home()
    orte = [pfade.ABLAGE / "vom-handy", heim / "Downloads", heim / "Desktop", heim / "Documents"]
    for basis in {os.environ.get("OneDrive") or "", str(heim / "OneDrive")}:
        if basis:
            orte += [Path(basis) / n for n in ("Dokumente", "Documents", "Desktop")]
    aus, gesehen = [], set()
    for o in orte + [ORDNER]:
        try:
            k = str(o.resolve()).lower()
        except OSError:
            continue
        if k not in gesehen and o.is_dir():
            gesehen.add(k)
            aus.append(o)
    return aus


def _id(pfad):
    return hashlib.sha1(str(pfad).lower().encode("utf-8")).hexdigest()[:12]


_liste = {"zeit": 0, "daten": []}


def vorlagen(frisch=False):
    """Eigene PowerPoints auf dem Laptop, neueste zuerst: [{id, name, pfad, datum}]."""
    if frisch or time.time() - _liste["zeit"] > 60:
        gefunden = {}
        for o in _dokumente_ordner():
            for wurzel, dirs, dateien in os.walk(o):
                dirs[:] = [d for d in dirs if not d.startswith(".") and d not in ("node_modules", "AppData")]
                if len(Path(wurzel).relative_to(o).parts) >= 5:
                    dirs[:] = []
                for n in dateien:
                    if n.lower().endswith((".pptx", ".potx")) and not n.startswith("~$"):
                        p = Path(wurzel) / n
                        try:
                            s = p.stat()
                        except OSError:
                            continue
                        if 0 < s.st_size <= MAX_BYTES:
                            gefunden[str(p).lower()] = (s.st_mtime, p)
        _liste["daten"] = [{"id": _id(p), "name": p.stem, "pfad": str(p), "datum": dt.datetime.fromtimestamp(t).strftime("%d.%m.%Y")}
                           for t, p in sorted(gefunden.values(), key=lambda x: -x[0])[:300]]
        _liste["zeit"] = time.time()
    return _liste["daten"]


def aufnehmen(pfad):
    """Am Laptop gewählte Datei: liegt sie außerhalb der durchsuchten Ordner, kommt eine Kopie in die Ablage. Das Original bleibt unberührt."""
    p = Path(str(pfad))
    try:
        gross = p.stat().st_size
    except OSError:
        return {"error": "Diese Datei finde ich nicht."}
    if p.suffix.lower() not in (".pptx", ".potx") or not 0 < gross <= MAX_BYTES:
        return {"error": "Bitte eine PowerPoint-Datei (.pptx oder .potx) bis 80 MB wählen."}
    if not any(v["id"] == _id(p) for v in vorlagen(True)):
        ziel = pfade.ABLAGE / "vom-handy"
        ziel.mkdir(parents=True, exist_ok=True)
        inhalt, i, neu = p.read_bytes(), 2, ziel / p.name
        while neu.exists() and neu.read_bytes() != inhalt:
            neu, i = ziel / f"{p.stem} ({i}){p.suffix}", i + 1
        neu.write_bytes(inhalt)
        p = neu
        vorlagen(True)
    v = next((v for v in vorlagen() if v["id"] == _id(p)), None)
    return {"id": v["id"], "name": v["name"]} if v else {"error": "Diese PowerPoint konnte ich nicht übernehmen."}


def designs():
    return [{"id": k, "name": n} for k, n in DESIGN_NAMEN.items() if (DESIGNS / f"{k}.pptx").exists()]


def _vorlage_pfad(kennung):
    """Nur Dateien aus der eigenen Liste oder eigene Designs – nie ein beliebiger Pfad von außen."""
    kennung = str(kennung or "").strip()
    if not kennung:
        kennung = next(iter(DESIGN_NAMEN))
    if kennung in DESIGN_NAMEN:
        return DESIGNS / f"{kennung}.pptx"
    for frisch in (False, True):
        for v in vorlagen(frisch):
            if v["id"] == kennung:
                return Path(v["pfad"])
    return None


def vorlage_suchen(name):
    """Name aus dem Gespräch („Lektion 17“) -> Kennung oder None."""
    worte = lambda t: [w.lstrip("0") or "0" for w in re.findall(r"[a-zäöüß]+|\d+", str(t).lower()) if w not in ("pptx", "die", "der", "das", "meine", "powerpoint", "vorlage")]
    ziel = worte(name)
    if not ziel:
        return None
    for k, n in DESIGN_NAMEN.items():
        if worte(n) == ziel:
            return k
    beste, punkte = None, 0
    for v in vorlagen(True):
        w = worte(v["name"])
        if any(z.isdigit() and z not in w for z in ziel):          # „Lektion 17“ darf nie „Lektion 16“ treffen
            continue
        q = sum(z in w for z in ziel) / len(ziel)
        if q > punkte:
            beste, punkte = v["id"], q
    return beste if punkte >= 0.6 else None


# ---------------------------------------------------------------- Vorlage lesen
def _oeffnen(pfad):
    import pptx
    pfad = Path(pfad)
    if pfad.stat().st_size > MAX_BYTES:
        raise ValueError("Diese PowerPoint ist zu groß.")
    daten = pfad.read_bytes()
    if not zipfile.is_zipfile(io.BytesIO(daten)):
        raise ValueError("Diese Datei kann ich nicht lesen – vielleicht hat sie ein Passwort oder ist das alte .ppt-Format. In PowerPoint als .pptx speichern hilft.")
    if pfad.suffix.lower() == ".potx":                 # Vorlagen-Datei: innen fast gleich, nur anders gekennzeichnet
        aus = io.BytesIO()
        with zipfile.ZipFile(io.BytesIO(daten)) as a, zipfile.ZipFile(aus, "w", zipfile.ZIP_DEFLATED) as b:
            for i in a.infolist():
                d = a.read(i)
                if i.filename == "[Content_Types].xml":
                    d = d.replace(b"presentationml.template.main+xml", b"presentationml.presentation.main+xml")
                b.writestr(i, d)
        daten = aus.getvalue()
    return pptx.Presentation(io.BytesIO(daten))


def _absaetze(txb):
    return txb.findall(A + "p")


def _ptext(p):
    return "".join((e.text or "") if e.tag == A + "t" else "\n" if e.tag == A + "br" else "" for e in p.iter(A + "t", A + "br"))


def _text(txb):
    return "\n".join(_ptext(p) for p in _absaetze(txb)).strip()


def _felder(folie_el):
    """Alle Textfelder einer Folie (auch in Gruppen und Tabellen), ohne automatische Seitenzahlen und leere Felder."""
    aus = []
    for e in folie_el.iter(P + "txBody", A + "txBody"):
        if _text(e) and not any((f.get("type") or "").startswith("slidenum") for f in e.iter(A + "fld")):
            aus.append(e)
    return aus


def _formen(ebene):
    """Alle Formen, auch in Gruppen – aber nur in Gruppen, deren Maße denen der Folie entsprechen (sonst wären die Zahlen falsch)."""
    for s in ebene:
        if s._element.tag == P + "grpSp":
            x = s._element.find(f"{P}grpSpPr/{A}xfrm")
            if x is not None and all(x.find(A + a) is not None and dict(x.find(A + a).attrib) == dict(x.find(A + b).attrib) for a, b in (("off", "chOff"), ("ext", "chExt"))):
                yield from _formen(s.shapes)
        else:
            yield s


def _form(folie, txb):
    """Die Form (python-pptx) zu einem Textfeld, sonst None (Tabelle, verzerrte Gruppe)."""
    sp = txb.getparent()
    return next((s for s in _formen(folie.shapes) if s._element is sp), None)


def _groesse(folie, form, txb):
    """Schriftgröße in Punkt: vom Text selbst, sonst geerbt von Layout und Master."""
    gr = {}
    for r in txb.iter(A + "r"):
        rp = r.find(A + "rPr")
        if rp is not None and rp.get("sz"):
            t = r.find(A + "t")
            gr[int(rp.get("sz"))] = gr.get(int(rp.get("sz")), 0) + len(t.text or "" if t is not None else "")
    if gr:
        return max(gr, key=gr.get) / 100

    def aus_liste(e):
        if e is not None:
            for d in e.iter(A + "defRPr"):
                if d.get("sz"):
                    return int(d.get("sz")) / 100
        return None
    g = aus_liste(txb.find(A + "lstStyle"))
    if g:
        return g
    if form is not None and form.is_placeholder:
        art = str(form.placeholder_format.type).split(" ")[0]
        layout = folie.slide_layout
        for quelle, passt in ((layout.placeholders, lambda x: x.placeholder_format.idx == form.placeholder_format.idx),
                              (layout.slide_master.placeholders, lambda x: str(x.placeholder_format.type).split(" ")[0].replace("CENTER_", "") == art.replace("CENTER_", "").replace("SUBTITLE", "BODY"))):
            for x in quelle:
                if passt(x) and x.has_text_frame:
                    g = aus_liste(x._element.find(P + "txBody").find(A + "lstStyle"))
                    if g:
                        return g
        stile = layout.slide_master._element.find(P + "txStyles")
        g = aus_liste(stile.find(P + ("titleStyle" if "TITLE" in art and "SUB" not in art else "bodyStyle"))) if stile is not None else None
        if g:
            return g
    return 18.0


_BREITE = {"merriweather": .57, "georgia": .53, "arial": .52, "calibri": .48, "cambria": .5, "verdana": .6, "times": .47, "garamond": .45, "aptos": .52}


def _zeichenbreite(folie, txb):
    namen = [e.get("typeface") or "" for e in txb.iter(A + "latin")] or ["+mn-lt"]
    n = namen[0]
    if n.startswith("+"):
        try:
            from lxml import etree
            teil = next(r.target_part for r in folie.slide_layout.slide_master.part.rels.values() if r.reltype.endswith("/theme"))
            art = "majorFont" if n.startswith("+mj") else "minorFont"
            n = etree.fromstring(teil.blob).find(f".//{A}{art}/{A}latin").get("typeface") or ""
        except Exception:
            n = ""
    return next((b for k, b in _BREITE.items() if k in n.lower()), .54)


def _hoehe(zeilen, groesse, breite, cw):
    """Geschätzte Texthöhe in Zoll."""
    je = max(4, breite * 72 / (groesse * cw))
    return sum(max(1, math.ceil(len(re.sub(r"\*\*|__", "", z)) / je)) for z in zeilen) * groesse * 1.24 / 72 + max(0, len(zeilen) - 1) * groesse * .3 / 72


def _platz(folie, form, hoehe_folie):
    """Wie weit darf das Feld wachsen, ohne ein anderes Textfeld zu berühren? -> (oben, unten) in EMU"""
    l, r, t, b = form.left, form.left + form.width, form.top, form.top + form.height
    oben, unten, m, luft = int(.15 * EMU), hoehe_folie - int(.15 * EMU), t + form.height / 2, int(.18 * EMU)
    for s in _formen(folie.shapes):
        if s._element is form._element or s.left is None or s.width is None:
            continue
        if not (s.has_text_frame and s.text_frame.text.strip()) or min(r, s.left + s.width) - max(l, s.left) < .1 * EMU:
            continue
        if s.top <= t and s.top + s.height >= b:                    # Karte, in der das Feld liegt
            oben, unten = max(oben, min(s.top + luft, t)), min(unten, max(s.top + s.height - luft, b))
        elif s.top + s.height / 2 < m:
            oben = max(oben, min(s.top + s.height, t))
        else:
            unten = min(unten, max(s.top - luft // 2, b))
    for s in _formen(folie.shapes):                                 # Karten ohne eigenen Text sind ebenfalls eine Grenze
        if s._element is not form._element and s.width and not s.name.startswith("!!") and s.left <= l + 9999 and s.left + s.width >= r - 9999 and s.top <= t + 9999 \
                and s.top + s.height >= b - 9999 and not (s.has_text_frame and s.text_frame.text.strip()):
            oben, unten = max(oben, min(s.top + luft, t)), min(unten, max(s.top + s.height - luft, b))
        elif s.name == BILDPLATZ and s.left < r and s.left + s.width > l and s.top + s.height <= t + 9999:   # Text unter dem Bild nie dahinter
            oben = max(oben, min(s.top + s.height + luft // 3, t))
        elif s.name == "Karte" and s.top >= b and s.left < r and s.left + s.width > l:      # Überschrift nie an die Karte darunter kleben
            unten = min(unten, max(s.top - luft, b))
    return oben, unten


def _bemessung(folie, txb, hoehe_folie):
    """-> (form, größe, zeichenbreite, nutzbare Breite, nutzbare Höhe in Zoll) oder None"""
    form = _form(folie, txb)
    if form is None or not form.width or not form.height:
        return None
    bp = txb.find(A + "bodyPr")
    rand = lambda k, sonst: int(bp.get(k) or sonst) if bp is not None else sonst
    oben, unten = _platz(folie, form, hoehe_folie)
    fett = any(r.get("b") == "1" for r in txb.iter(A + "rPr"))
    return (form, _groesse(folie, form, txb), _zeichenbreite(folie, txb) * (1.06 if fett else 1),
            max(.3, (form.width - rand("lIns", 91440) - rand("rIns", 91440)) / EMU), max(.2, (unten - oben - rand("tIns", 45720) - rand("bIns", 45720)) / EMU))


def beschreiben(prs):
    """Vorlage als Text für die KI: jede Folie mit nummerierten Textfeldern, Größe, Platz und Beispieltext."""
    aus = []
    for i, f in enumerate(prs.slides, 1):
        el = f._element
        extras = []
        bilder = [s for s in f.shapes if s._element.tag == P + "pic"]
        if any(s.name == BILDPLATZ for s in f.shapes):
            extras.append('Bildplatz: nur nehmen, wenn du ein passendes Bild aus der BILDER-Liste mit "bild" angibst')
        if bilder:
            anteil = max(s.width * s.height for s in bilder) / (prs.slide_width * prs.slide_height)
            extras.append(f"{len(bilder)} Bild(er), größtes füllt {round(anteil * 100)} %")
        if el.find(".//" + P + "graphicFrame") is not None:
            extras.append("Tabelle/Diagramm/Schaubild")
        if el.find(P + "timing") is not None:
            extras.append("Animation")
        aus.append(f"FOLIE {i}" + (f" ({', '.join(extras)})" if extras else ""))
        for n, txb in enumerate(_felder(el), 1):
            m = _bemessung(f, txb, prs.slide_height)
            info = ""
            if m:
                form, g, cw, b, h = m
                info = (f" [{g:g} pt, {'oben' if form.top < prs.slide_height * .25 else 'unten' if form.top > prs.slide_height * .8 else 'Mitte'}, "
                        f"Platz etwa {int(max(1, h // (g * 1.24 / 72)) * b * 72 / (g * cw))} Zeichen]")
            t = _text(txb)
            aus.append(f"  Feld {n}{info}: " + (t[:260] + " …" if len(t) > 260 else t).replace("\n", " ⏎ "))
        if f.has_notes_slide and f.notes_slide.notes_text_frame is not None and f.notes_slide.notes_text_frame.text.strip():
            aus.append("  Notiz für den Sprecher: " + f.notes_slide.notes_text_frame.text.strip()[:200].replace("\n", " ⏎ "))
    return "\n".join(aus)


# ---------------------------------------------------------------- Folien verdoppeln und Texte tauschen
_NICHT_MIT = ("/slideLayout", "/notesSlide", "/comments", "/slide")


def _verdoppeln(prs, quelle):
    from pptx.slide import Slide
    teil = prs.slides.add_slide(quelle.slide_layout).part
    el = teil._element
    for c in list(el):
        el.remove(c)
    for k, v in quelle._element.attrib.items():
        el.set(k, v)
    for c in quelle._element:
        el.append(copy.deepcopy(c))
    neu = {}
    for rid, rel in quelle.part.rels.items():
        if rel.reltype.endswith(_NICHT_MIT):
            continue
        neu[rid] = teil.rels.get_or_add_ext_rel(rel.reltype, rel.target_ref) if rel.is_external else teil.rels.get_or_add(rel.reltype, rel.target_part)
    for e in list(el.iter()):
        if not isinstance(e.tag, str):
            continue
        for k, v in list(e.attrib.items()):
            if k.startswith(R) and v:
                if v in neu:
                    e.set(k, neu[v])
                elif e.tag in (A + "hlinkClick", A + "hlinkHover") and e.getparent() is not None:      # Sprung auf eine alte Folie
                    e.getparent().remove(e)
                    break
    return Slide(el, teil)


_AUSZEICHNUNG = re.compile(r"(\*\*.+?\*\*|__.+?__)")
_ZEICHEN = re.compile(r"^([▪•●■◆►➤✓✔–-]\s*)(?=\S)")


def _text_setzen(txb, text):
    """Neuen Text einsetzen; Schrift, Farbe, Größe und Absatz-Einstellungen kommen vom alten Text."""
    muster = [p for p in _absaetze(txb) if _ptext(p).strip()] or _absaetze(txb)
    formen = []
    for p in muster:
        laeufe = [r for r in p.iter(A + "r") if (r.findtext(A + "t") or "").strip()]
        bester = max(laeufe, key=lambda r: len(r.findtext(A + "t")), default=None)
        z = _ZEICHEN.match(_ptext(p).strip())
        formen.append((p.find(A + "pPr"), bester.find(A + "rPr") if bester is not None else None, z.group(1) if z else ""))
    for p in _absaetze(txb):
        txb.remove(p)
    zeilen = [z.strip() for z in str(text).split("\n") if z.strip()] or [""]
    from lxml import etree
    for i, zeile in enumerate(zeilen):
        ppr, rpr, zeichen = formen[min(i, len(formen) - 1)]
        p = etree.SubElement(txb, A + "p")
        if ppr is not None:
            p.append(copy.deepcopy(ppr))
        zeile = re.sub(r"^[-•▪]\s+", "", zeile) if zeichen or (ppr is not None and ppr.find(A + "buChar") is not None) else zeile
        if zeichen:
            zeile = zeichen + zeile
        for stueck in _AUSZEICHNUNG.split(zeile):
            if not stueck:
                continue
            r = etree.SubElement(p, A + "r")
            neu = copy.deepcopy(rpr) if rpr is not None else etree.Element(A + "rPr")
            for weg in ("err", "dirty"):
                neu.attrib.pop(weg, None)
            for weg in list(neu.findall(A + "hlinkClick")) + list(neu.findall(A + "hlinkHover")):
                neu.remove(weg)
            neu.set("lang", "de-DE")
            if stueck.startswith("**") and stueck.endswith("**") and len(stueck) > 4:
                neu.set("b", "1")
                stueck = stueck[2:-2]
            elif stueck.startswith("__") and stueck.endswith("__") and len(stueck) > 4:
                neu.set("u", "sng")
                stueck = stueck[2:-2]
            r.append(neu)
            etree.SubElement(r, A + "t").text = stueck
    return zeilen


def _einpassen(folie, txb, zeilen, hoehe_folie):
    """Passt der neue Text nicht ins Feld: erst das Feld in den freien Platz wachsen lassen, dann die Schrift verkleinern."""
    for n in txb.iter(A + "normAutofit"):
        n.attrib.clear()                                            # alte Verkleinerung galt dem alten Text
    m = _bemessung(folie, txb, hoehe_folie)
    if not m:
        return
    form, g, cw, breite, platz = m
    neu = g
    while neu > max(9, g * .55) and _hoehe(zeilen, neu, breite, cw) > platz:
        neu -= .5
    if neu < g:
        for r in txb.iter(A + "rPr"):
            r.set("sz", str(int(int(r.get("sz") or g * 100) * neu / g)))
    noetig = int((_hoehe(zeilen, neu, breite, cw) + .1) * EMU)
    if noetig <= form.height:
        return
    oben, unten = _platz(folie, form, hoehe_folie)
    noetig = min(noetig, unten - oben)
    if noetig <= form.height:
        return
    bp = txb.find(A + "bodyPr")
    anker = (bp.get("anchor") if bp is not None else None) or "t"
    l, b, t, h = form.left, form.width, form.top, form.height
    start = t if anker == "t" else t + h - noetig if anker == "b" else t + (h - noetig) // 2
    start = max(oben, min(start, unten - noetig))
    form.left, form.width, form.top, form.height = l, b, int(start), int(noetig)


def _animation_pruefen(el):
    """Animationen bleiben – außer sie zeigen auf Felder oder Absätze, die es nicht mehr gibt (PowerPoint würde sonst „reparieren“)."""
    zeit = el.find(P + "timing")
    if zeit is None:
        return
    absaetze = {}
    for c in el.iter(P + "cNvPr"):
        form = c.getparent().getparent()
        txb = form.find(P + "txBody")
        absaetze[c.get("id")] = len(_absaetze(txb)) if txb is not None else 0
    for z in zeit.iter(P + "spTgt"):
        bereich = z.find(".//" + P + "pRg")
        if z.get("spid") not in absaetze or (bereich is not None and int(bereich.get("end")) >= absaetze[z.get("spid")]) or z.find(".//" + P + "charRg") is not None:
            el.remove(zeit)
            return
    if any(b.get("spid") not in absaetze for b in zeit.iter(P + "bldP")):
        el.remove(zeit)


# ---------------------------------------------------------------- Bewegung: Übergänge und Schritt für Schritt
_MORPH = ('<mc:AlternateContent xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
          'xmlns:p14="http://schemas.microsoft.com/office/powerpoint/2010/main"><mc:Choice xmlns:p159="http://schemas.microsoft.com/office/powerpoint/2015/09/main" Requires="p159">'
          '<p:transition spd="slow" p14:dur="1600"><p159:morph option="byObject"/></p:transition></mc:Choice>'
          '<mc:Fallback><p:transition spd="slow"><p:fade/></p:transition></mc:Fallback></mc:AlternateContent>')


def _zeitplan(ziele):
    """Einblenden auf Klick. ziele: [(Form-Nummer, Absatz oder None)] -> XML-Text"""
    n = [2]

    def nr():
        n[0] += 1
        return n[0]
    klicks, bauliste = "", ""
    for spid, absatz in ziele:
        ziel = f'<p:spTgt spid="{spid}"/>' if absatz is None else f'<p:spTgt spid="{spid}"><p:txEl><p:pRg st="{absatz}" end="{absatz}"/></p:txEl></p:spTgt>'
        klicks += (f'<p:par><p:cTn id="{nr()}" fill="hold"><p:stCondLst><p:cond delay="indefinite"/></p:stCondLst><p:childTnLst><p:par><p:cTn id="{nr()}" fill="hold">'
                   f'<p:stCondLst><p:cond delay="0"/></p:stCondLst><p:childTnLst><p:par><p:cTn id="{nr()}" presetID="10" presetClass="entr" presetSubtype="0" fill="hold" '
                   f'{"" if absatz is None else "grpId=" + chr(34) + "0" + chr(34) + " "}nodeType="clickEffect"><p:stCondLst><p:cond delay="0"/></p:stCondLst><p:childTnLst>'
                   f'<p:set><p:cBhvr><p:cTn id="{nr()}" dur="1" fill="hold"><p:stCondLst><p:cond delay="0"/></p:stCondLst></p:cTn><p:tgtEl>{ziel}</p:tgtEl>'
                   f'<p:attrNameLst><p:attrName>style.visibility</p:attrName></p:attrNameLst></p:cBhvr><p:to><p:strVal val="visible"/></p:to></p:set>'
                   f'<p:animEffect transition="in" filter="fade"><p:cBhvr><p:cTn id="{nr()}" dur="700"/><p:tgtEl>{ziel}</p:tgtEl></p:cBhvr></p:animEffect>'
                   '</p:childTnLst></p:cTn></p:par></p:childTnLst></p:cTn></p:par></p:childTnLst></p:cTn></p:par>')
        if absatz == 0:
            bauliste += f'<p:bldP spid="{spid}" grpId="0" build="p"/>'
    return ('<p:timing xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main"><p:tnLst><p:par><p:cTn id="1" dur="indefinite" restart="never" nodeType="tmRoot"><p:childTnLst>'
            '<p:seq concurrent="1" nextAc="seek"><p:cTn id="2" dur="indefinite" nodeType="mainSeq"><p:childTnLst>' + klicks + '</p:childTnLst></p:cTn>'
            '<p:prevCondLst><p:cond evt="onPrev" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:prevCondLst>'
            '<p:nextCondLst><p:cond evt="onNext" delay="0"><p:tgtEl><p:sldTgt/></p:tgtEl></p:cond></p:nextCondLst></p:seq></p:childTnLst></p:cTn></p:par></p:tnLst>'
            + (f"<p:bldLst>{bauliste}</p:bldLst>" if bauliste else "") + "</p:timing>")


def beleben(folie):
    """Weicher Übergang (Morph: gleiche Dinge wandern) und Punkte Schritt für Schritt. Vorhandenes bleibt, wie es ist."""
    from lxml import etree
    el = folie._element
    if el.find(P + "transition") is None and not any("transition" in etree.tostring(c).decode() for c in el if "AlternateContent" in str(c.tag)):
        stelle = el.find(P + "clrMapOvr")
        stelle = stelle if stelle is not None else el.find(P + "cSld")
        stelle.addnext(etree.fromstring(_MORPH))
    if el.find(P + "timing") is not None:
        return
    formen = list(folie.shapes)
    ziele = [(s.shape_id, None) for s in sorted((s for s in formen if re.fullmatch(r"Schritt \d+", s.name)), key=lambda s: s.name)]
    punkte = [s for s in formen if s.name == "Punkte" and s.has_text_frame]
    if not ziele and not punkte:                                    # Vorlage des Nutzers: ein Feld mit mehreren kurzen Zeilen
        punkte = [s for s in formen if s.has_text_frame and 3 <= len(s.text_frame.paragraphs) <= 8
                  and all(0 < len(p.text) < 170 for p in s.text_frame.paragraphs)][:1]
    for s in punkte:
        n = len(s.text_frame.paragraphs)
        if n > 1:
            ziele += [(s.shape_id, i) for i in range(n)]
    if ziele:
        neu = etree.fromstring(_zeitplan(ziele))
        ext = el.find(P + "extLst")
        ext.addprevious(neu) if ext is not None else el.append(neu)


# ---------------------------------------------------------------- Bilder aus einer vorhandenen PowerPoint
def bilder_sammeln(prs):
    """-> [(Bytes, Beschreibung, ganz zeigen?)] der inhaltlichen Bilder (keine Logos, keine Wiederholungen)."""
    from PIL import Image
    aus, gesehen = [], set()
    for i, f in enumerate(prs.slides, 1):
        titel = " · ".join(t for t in (_text(x).replace("\n", " ")[:80] for x in _felder(f._element)) if t)[:180]
        for s in _formen(f.shapes):
            if s._element.tag != P + "pic" or not s.width or s.width * s.height < .06 * prs.slide_width * prs.slide_height:
                continue
            try:
                b = s.image.blob
                k = hashlib.sha1(b).digest()
                if k in gesehen:
                    continue
                with Image.open(io.BytesIO(b)) as im:
                    w, h = im.size
                    if im.format not in ("PNG", "JPEG", "GIF", "BMP", "TIFF") or min(w, h) < 250:
                        continue
            except Exception:                                       # Vektorbild oder verlinkt: geht hier nicht
                continue
            gesehen.add(k)
            aus.append((b, f"von Folie {i}, {'quer' if w > h * 1.15 else 'hoch' if h > w * 1.15 else 'quadratisch'}; Texte dort: {titel or 'keine'}",
                        s.left > 9999 and s.top > 9999))        # frei stehend = eher ein Schaubild: ganz zeigen; randvoll = Foto
    return aus[:30]


def _bild_einsetzen(folie, bild, ganz=False):
    """Bild formatfüllend auf den Bildplatz legen (überstehende Ränder abschneiden, nichts verzerren)."""
    platz = next((s for s in folie.shapes if s.name == BILDPLATZ), None)
    if platz is None or bild is None:
        return
    b = folie.shapes.add_picture(io.BytesIO(bild), platz.left, platz.top)
    v_bild, v_platz = b.width / b.height, platz.width / platz.height
    if (ganz and min(v_bild, v_platz) / max(v_bild, v_platz) < .97) or min(v_bild, v_platz) / max(v_bild, v_platz) < .4:            # zu viel ginge verloren (Schaubilder!): ganz zeigen, Fläche bleibt dahinter
        f = min(platz.width / b.width, platz.height / b.height) * .94
        w, h = int(b.width * f), int(b.height * f)
        b.left, b.top, b.width, b.height = platz.left + (platz.width - w) // 2, platz.top + (platz.height - h) // 2, w, h
        b.name = "Bild"
        platz.name = "Bildfläche"
        platz._element.addnext(b._element)
        return
    if v_bild > v_platz:
        b.crop_left = b.crop_right = (1 - v_platz / v_bild) / 2
    else:
        b.crop_top = b.crop_bottom = (1 - v_bild / v_platz) / 2
    b.left, b.top, b.width, b.height = platz.left, platz.top, platz.width, platz.height
    b.name = "Bild"
    platz._element.addprevious(b._element)
    platz._element.getparent().remove(platz._element)


_VERS = re.compile(r"\{\{\s*(.+?)\s*\}\}")


def _verse(stelle):
    import schule
    try:
        return schule.stellen_lesen(stelle, hoechstens=40)
    except Exception:
        return []


def _verse_einsetzen(text, fehlt=None):
    def ersetze(m):
        v = _verse(m.group(1))
        if not v:
            if fehlt is not None:
                fehlt.append(m.group(1))
            return m.group(1)
        return "„" + " ".join(x["text"].strip() for x in v) + "“"
    return _VERS.sub(ersetze, text)


def _aufteilen(prs, eintraege):
    """Zu lange Bibeltexte auf mehrere Folien verteilen („(1/2)“, „(2/2)“) statt die Schrift winzig zu machen."""
    folien, aus = list(prs.slides), []
    for e in eintraege:
        f, texte = folien[e["von"] - 1], e["texte"]
        felder = _felder(f._element)
        lang = None
        for n, t in texte.items():
            m = _VERS.fullmatch(t.strip())
            v = _verse(m.group(1)) if m and n <= len(felder) else []
            mass = _bemessung(f, felder[n - 1], prs.slide_height) if len(v) > 1 else None
            if mass:
                _, g, cw, breite, platz = mass
                klein = max(12, g * .72)
                teile = 1
                while teile < min(4, len(v)) and _hoehe([" ".join(x["text"] for x in v[:math.ceil(len(v) / teile)])], klein, breite, cw) > platz:
                    teile += 1
                if teile > 1:
                    lang = (n, v, teile)
                    break
        if not lang:
            aus.append(e)
            continue
        n, v, teile = lang
        titel = max((k for k in texte if k != n and k <= len(felder)), key=lambda k: _groesse(f, _form(f, felder[k - 1]), felder[k - 1]), default=None)
        je = math.ceil(len(v) / teile)
        stuecke = [v[i:i + je] for i in range(0, len(v), je)]
        for i, s in enumerate(stuecke):
            t = dict(texte)
            t[n] = "„" + " ".join(x["text"].strip() for x in s) + "“"
            if titel and t[titel] != "=":
                t[titel] = f"{t[titel]} ({i + 1}/{len(stuecke)})"
            aus.append({**e, "texte": t, "notiz": e["notiz"] if i == 0 else ""})
    return aus


def plan_pruefen(plan, anzahl):
    """Antwort der KI in saubere Einträge bringen: [{von, texte: {nr: text}, notiz}]."""
    aus = []
    for f in (plan or {}).get("folien") or []:
        try:
            von = int(f.get("von"))
        except (TypeError, ValueError, AttributeError):
            continue
        if not 1 <= von <= anzahl:
            continue
        texte = {}
        for k, t in (f.get("texte") or {}).items():
            z = re.search(r"\d+", str(k))
            if z and t is not None:
                texte[int(z.group())] = "\n".join(map(str, t)) if isinstance(t, list) else str(t)
        bild = re.search(r"\d+", str(f.get("bild") or ""))
        aus.append({"von": von, "texte": texte, "notiz": str(f.get("notiz") or ""), "bild": int(bild.group()) if bild else 0})
    if not aus:
        raise ValueError("Die KI hat keinen brauchbaren Folienplan geliefert – bitte noch einmal versuchen.")
    return aus[:80]


def bauen(vorlage, plan, ziel, lebendig=True, bilder=()):
    """Aus Vorlage und Plan die neue Datei schreiben. -> {folien, fehlt}"""
    prs = _oeffnen(vorlage)
    alte = list(prs.slides)
    fehlt = []
    for e in _aufteilen(prs, plan_pruefen(plan, len(alte))):
        quelle = alte[e["von"] - 1]
        f = _verdoppeln(prs, quelle)
        f._element.attrib.pop("show", None)                         # ausgeblendete Vorlagenfolien wieder zeigen
        getauscht = []
        for n, txb in enumerate(_felder(f._element), 1):
            t = e["texte"].get(n)
            if t is not None and t.strip() == "=" or (not e["texte"]):
                continue                                            # „=“ oder Folie ganz ohne Texte: unverändert übernehmen
            if t is None or not t.strip():                          # nichts angegeben: nie alten, fremden Text stehen lassen
                sp = txb.getparent()
                if sp.tag == P + "sp" and sp.find(f"{P}nvSpPr/{P}nvPr/{P}ph") is None and sp.find(f"{P}spPr/{A}solidFill") is None:
                    sp.getparent().remove(sp)
                elif sp.tag == P + "sp" and sp.find(f"{P}nvSpPr/{P}nvPr/{P}ph") is not None:
                    sp.getparent().remove(sp)
                else:
                    _text_setzen(txb, "")
                continue
            getauscht.append((txb, _text_setzen(txb, _verse_einsetzen(t, fehlt))))
        for txb, zeilen in getauscht:
            _einpassen(f, txb, zeilen, prs.slide_height)
        for g in list(f._element.iter(P + "grpSp")):                # Karte ohne Inhalt (nur noch eine Nummer): ganz weg
            namen = {c.get("name") for c in g.iter(P + "cNvPr")}
            if re.fullmatch(r"Schritt \d+", g.find(f"{P}nvGrpSpPr/{P}cNvPr").get("name") or "") and not namen & {"Kartentitel", "Kartentext"}:
                g.getparent().remove(g)
        b = bilder[e["bild"] - 1] if 0 < e.get("bild", 0) <= len(bilder) else (None, "", False)
        _bild_einsetzen(f, b[0], b[2])
        _animation_pruefen(f._element)
        if lebendig:
            beleben(f)
        if e["notiz"].strip():
            rahmen = f.notes_slide.notes_text_frame
            if rahmen is not None:
                rahmen.text = _verse_einsetzen(re.sub(r"\*\*|__", "", e["notiz"]), fehlt).strip()
    # alte Folien, Abschnitte und das alte Vorschaubild entfernen
    pel = prs.part._element
    liste = pel.find(P + "sldIdLst")
    for sid in list(liste)[:len(alte)]:
        prs.part.drop_rel(sid.get(R + "id"))
        liste.remove(sid)
    for x in list(pel.iter("{http://schemas.microsoft.com/office/powerpoint/2010/main}sectionLst")):
        ext = x.getparent()
        eltern = ext.getparent()
        eltern.remove(ext)
        if len(eltern) == 0:
            eltern.getparent().remove(eltern)
    for x in pel.findall(P + "custShowLst"):
        pel.remove(x)
    paket = prs.part.package
    for rid, rel in list(paket._rels.items()):
        if rel.reltype.endswith("/thumbnail"):
            paket._rels.pop(rid)
    prs.core_properties.title = str(plan.get("titel") or "")[:200]
    n = len(prs.slides)
    ziel = Path(ziel)
    ziel.parent.mkdir(parents=True, exist_ok=True)
    tmp = ziel.with_suffix(".tmp")
    prs.save(str(tmp))
    tmp.replace(ziel)
    return {"folien": n, "fehlt": fehlt}


# ---------------------------------------------------------------- Die KI plant die Folien
ANWEISUNG = """Du machst für einen Prediger und Bibelschullehrer aus seinem Inhalt eine richtig gute PowerPoint. Du bekommst eine VORLAGE
(ihre Folien mit nummerierten Textfeldern) und den INHALT. Du baust neue Folien, indem du Folien der Vorlage auswählst und ihre
Texte ersetzt. Aussehen, Bilder und Animationen kommen automatisch von der Vorlage.

Antworte NUR mit einem JSON-Objekt, ohne ``` und ohne Erklärung:
{"titel": "…", "folien": [{"von": 6, "texte": {"1": "…", "2": "…"}, "notiz": "…"}]}
- "von": Nummer der Vorlagenfolie. Dieselbe darf oft vorkommen, die Reihenfolge bestimmst du.
- "texte": für JEDES Textfeld der Folie den neuen Text. "=" heißt: alter Text bleibt genau so stehen – nur für wiederkehrende, allgemeine
  Texte (z. B. „Herzlich willkommen“). Ein Feld, das du nicht brauchst: "". Lass nie Text zum alten Thema stehen (auch nicht in Fußzeilen).
- Neue Zeile = neuer Absatz oder Stichpunkt (im JSON als \\n). **fett** und __unterstrichen__ sind erlaubt: sparsam, für Schlüsselwörter.
- Halte dich an den angegebenen Platz. Lieber eine Folie mehr als eine volle Folie.
- Behalte die Rolle jedes Feldes: Was Überschrift war, bleibt Überschrift; wo eine Bibelstelle stand, steht wieder eine.
- "bild": Nummer aus der BILDER-Liste, nur auf Folien mit Bildplatz. Querbilder und Schaubilder auf die Folie mit dem ganz großen Bild.
- "notiz": was der Sprecher dazu sagt oder fragt (2-5 Sätze), nur für ihn sichtbar.

BIBELTEXT: Schreib ihn nie selbst ab. Setze {{Johannes 3,16-18}} dorthin, wo der Wortlaut stehen soll, mit vollem deutschem Buchnamen; das Programm
setzt ihn mit Anführungszeichen ein. Stand im Beispieltext desselben Feldes auch die Stellenangabe, schreib sie in eine neue Zeile darunter: {{Johannes 3,16}}\n(Johannes 3,16). Steht im INHALT schon ein ausgeschriebener Vers, übernimm genau dessen Wortlaut.

BILDER kannst du nicht ändern. Nimm eine Folie mit Bild nur, wenn sie allgemein passt (z. B. „Das Ziel“ mit einem Foto), nicht ein
Schaubild, das nur zum alten Thema gehört.

INHALT: Die Bibel ist der Maßstab und die Wahrheit. Ist der INHALT eine fertige Predigt oder ein Entwurf, dann bleib bei seinen Gedanken, seiner
Reihenfolge und seinen Beispielen und füge keine eigene Lehre hinzu. Ist es nur ein Thema, entwickle es aus der Bibel selbst und begründe
jede Aussage mit einer Stelle. Keine Meinungen von Auslegern, nichts erfinden.

GUTE FOLIEN ziehen den Blick an und gehen tief:
- Spannungsbogen: eine Frage oder Not, die jeden trifft; dann das Wort Gottes, das hineinspricht; der Wendepunkt als ein Kernsatz; dann
  was das heute im Leben verändert; am Ende Stille und ein Satz, mit dem alle gehen.
- Ein Gedanke pro Folie, wenige starke Worte. Das Ausführliche gehört in die Notiz. Überschriften sagen etwas aus („Gnade macht den ersten
  Schritt“) statt nur zu benennen („Gnade“).
- Der Bibeltext bekommt eigene Folien mit viel Raum. Zeig danach, was genau dasteht: Wer handelt? Welches Wort wiederholt sich? Welche Stelle erklärt diese?
- Wechsle zwischen den Folienarten, nie dreimal dieselbe hintereinander. Bietet die Vorlage viele Arten, nutze mindestens acht verschiedene:
  dunkler und heller Bibelvers im Wechsel, Kernsatz, Gegenüberstellung, Weg, Karten, große Zahl, Bild – je nachdem, was zum Gedanken passt.
- Griechische oder hebräische Wörter nur, wenn sie im INHALT oder in den gelieferten Bibelstellen vorkommen. Schreib in gutem, einfachem Deutsch (oder in der Sprache des Inhalts)."""

EIGENE = """Das ist eine PowerPoint des Nutzers. Er will die neue genau in diesem Stil. Übernimm deshalb auch ihren Aufbau: welche Folien am Anfang und am
Ende stehen, wie die Abschnitte gezählt werden, wie lang sie ungefähr ist, welche festen Teile immer wiederkommen (Begrüßung, Leitvers, Ziel,
Training, Fragerunde, nächste Schritte – falls vorhanden). Die Inhalte dieser Teile schreibst du neu, passend zum neuen Thema."""
DESIGN = """Das ist eine Design-Vorlage. Die Beispieltexte sagen, wofür jede Folie gedacht ist; kein Beispieltext darf stehen bleiben. Nimm 12 bis 20 Folien, wenn
nichts anderes gewünscht ist, und beginne mit der Titelfolie. Gruppen aus Kartentitel und Kartentext: Brauchst du eine Karte nicht, setze ihre Felder auf ""."""
SCHOENER = """Der INHALT ist eine vorhandene PowerPoint des Nutzers. Er will dieselbe Botschaft, aber viel schöner, lebendiger und mit Tiefgang. Behalte alle
wichtigen Gedanken, alle Bibelstellen und die Reihenfolge der Abschnitte; teile volle Folien auf. Bibelverse, die dort ausgeschrieben sind, übernimm
wortgleich, von langen Abschnitten nur die Kernverse (der Rest als Stellenangabe in die Notiz). Mach etwa so viele Folien wie im Original,
höchstens 36. Nutze passende Bilder aus der BILDER-Liste. Seine Notizen gehören wieder in die Notizen."""


def _json(text):
    a, b = text.find("{"), text.rfind("}")
    if a < 0 or b < 0:
        raise ValueError("Die KI hat keinen Folienplan geliefert – bitte noch einmal versuchen.")
    return json.loads(text[a:b + 1], strict=False)


def _claude(prompt):
    import bibel_modern
    text, info = bibel_modern._aufruf(prompt, "sonnet", timeout=900, anweisung=ANWEISUNG)
    if not text or info.get("fehler") is True:
        raise RuntimeError("Dein Claude hat gerade nicht geantwortet (vielleicht ist das Kontingent leer). Bitte später noch einmal versuchen.")
    return text


def _lektion_text(lek_id):
    import schule
    r = schule.lektion_laden(lek_id)
    if r.get("error"):
        raise ValueError(r["error"])
    return json.dumps({k: v for k, v in r["lektion"].items() if k in ("titel", "bibelstelle", "ziel", "merkvers", "einstieg", "hintergrund",
                       "abschnitte", "anwendung", "gespraech", "folien")}, ensure_ascii=False)


def _freier_name(titel):
    n = re.sub(r"\s+", " ", re.sub(r'[\\/:*?"<>|\x00-\x1f]', " ", titel or "")).strip(" .")[:80] or "Präsentation"
    p, i = ORDNER / f"{n}.pptx", 2
    while p.exists():
        p, i = ORDNER / f"{n} ({i}).pptx", i + 1
    return p


def _inhalt_aus(prs):
    """Alles, was in einer PowerPoint steht: Texte und Notizen, Folie für Folie."""
    aus = []
    for i, f in enumerate(prs.slides, 1):
        n = f.notes_slide.notes_text_frame.text.strip() if f.has_notes_slide and f.notes_slide.notes_text_frame is not None else ""
        aus.append(f"--- Folie {i}\n" + "\n".join(_text(t) for t in _felder(f._element)) + (f"\n(Notiz: {n})" if n else ""))
    return "\n".join(aus)


def erstellen(inhalt, vorlage="", wunsch="", lektion="", aufruf=None, quelle="", lebendig=True):
    """Synchron: planen, bauen, speichern. quelle = vorhandene PowerPoint, deren Inhalt neu gestaltet wird. -> {datei, titel, folien, fehlt}"""
    pfad = _vorlage_pfad(vorlage)
    if not pfad or not pfad.exists():
        raise ValueError("Diese Vorlage finde ich nicht mehr.")
    prs = _oeffnen(pfad)
    if not len(prs.slides):
        raise ValueError("In dieser PowerPoint sind keine Folien, von denen ich den Stil übernehmen kann.")
    inhalt = _lektion_text(lektion) if lektion else (inhalt or "").strip()
    bilder = []
    if quelle:
        q = _vorlage_pfad(quelle)
        if not q or not q.exists():
            raise ValueError("Diese PowerPoint finde ich nicht mehr.")
        alt = _oeffnen(q)
        bilder = bilder_sammeln(alt)
        wunsch = "\n".join(x for x in (inhalt, wunsch) if x)
        inhalt = _inhalt_aus(alt)
    teile = [EIGENE if vorlage not in DESIGN_NAMEN and vorlage else DESIGN, "VORLAGE:\n" + beschreiben(prs)[:60000]]
    if quelle:
        teile.append(SCHOENER + ("\n\nBILDER:\n" + "\n".join(f"{i}: {b[1]}" for i, b in enumerate(bilder, 1)) if bilder else ""))
    if len(inhalt) < 200 and not lektion and not quelle:                            # nur ein Thema: Bibelstellen dazu aus der eigenen Bibel
        import schule
        try:
            teile.append("BIBELSTELLEN ZUM THEMA (Hilfe):\n" + schule.material(inhalt)[1][:15000])
        except Exception:
            pass
    teile.append("INHALT:\n" + inhalt[:80000])
    if wunsch:
        teile.append("BESONDERER WUNSCH: " + str(wunsch)[:1000])
    frage = aufruf or _claude
    antwort = frage("\n\n".join(teile))
    try:
        plan = _json(antwort)
        plan_pruefen(plan, len(prs.slides))
    except ValueError:                                              # einmal nachfassen, dann ehrlich aufgeben
        plan = _json(frage("\n\n".join(teile) + "\n\nWICHTIG: Antworte nur mit gültigem JSON."))
    ziel = _freier_name(plan.get("titel"))
    r = bauen(pfad, plan, ziel, lebendig, bilder)
    return {"datei": ziel.name, "titel": str(plan.get("titel") or ziel.stem), **r}


_START = threading.Lock()


def starten(inhalt, vorlage="", wunsch="", lektion="", aufruf=None, quelle="", lebendig=True):
    if not lektion and not quelle and len((inhalt or "").strip()) < 3:
        return {"error": "Bitte ein Thema oder deinen Predigttext eingeben."}
    if not _vorlage_pfad(vorlage) or (quelle and not _vorlage_pfad(quelle)):
        return {"error": "Diese Vorlage finde ich nicht mehr."}
    job = f"p{time.time_ns()}"
    eintrag = {"stand": "laeuft", "start": time.time(), "eingabe": " ".join((inhalt or next((v["name"] for v in vorlagen() if v["id"] == quelle), "") or "deine Lektion").split())[:60]}
    with _START:                                         # prüfen und eintragen in einem Schritt (Doppeltipp)
        if any(j["stand"] == "laeuft" for j in JOBS.values()):
            return {"error": "Watson macht gerade schon eine PowerPoint. Bitte kurz warten."}
        JOBS[job] = eintrag

    def arbeit():
        try:
            r = erstellen(inhalt, vorlage, wunsch, lektion, aufruf, quelle, lebendig)
            JOBS[job].update(stand="fertig", **r)
            if "gebaut" in H:
                H["gebaut"](r)
            if "fertig" in H:
                H["fertig"]("PowerPoint fertig", f"„{r['titel']}“ mit {r['folien']} Folien. Du findest sie im Menü unter PowerPoint.")
        except Exception as e:                      # noqa: BLE001 – Fehler dem Nutzer zeigen
            JOBS[job].update(stand="fehler", text=str(e)[:300])
            if "fertig" in H:
                H["fertig"]("PowerPoint hat nicht geklappt", str(e)[:200])
    threading.Thread(target=arbeit, daemon=True).start()
    return {"job": job}


def werkzeug(args):
    """Aufruf aus dem Gespräch."""
    name, kennung = str(args.get("vorlage") or "").strip(), ""
    if name:
        kennung = vorlage_suchen(name)
        if not kennung:
            return (f"FEHLER: Keine PowerPoint namens „{name}“ gefunden. Neueste auf dem Laptop: "
                    + "; ".join(v["name"] for v in vorlagen()[:12]) + ". Frag den Nutzer, welche er meint.")
    alt, quelle = str(args.get("neu_gestalten") or "").strip(), ""
    if alt:
        quelle = vorlage_suchen(alt)
        if not quelle:
            return f"FEHLER: Keine PowerPoint namens „{alt}“ gefunden. Neueste auf dem Laptop: " + "; ".join(v["name"] for v in vorlagen()[:12])
    r = starten(str(args.get("inhalt") or ""), kennung, str(args.get("wunsch") or ""), quelle=quelle)
    if r.get("error"):
        return "FEHLER: " + r["error"]
    stil = next((v["name"] for v in vorlagen() if v["id"] == kennung), DESIGN_NAMEN.get(kennung, "Watsons eigenes Design"))
    return (f"Die PowerPoint wird jetzt im Hintergrund gebaut (Stil: {stil}), das dauert ein paar Minuten. Sag dem Nutzer: Er bekommt eine Meldung und findet sie "
            f"am Handy im Menü unter „PowerPoint“, am Laptop im Ordner {ORDNER}. Sie ist noch NICHT fertig.")


def uebersicht(frisch=False):
    fertig = []
    if ORDNER.is_dir():
        for p in sorted(ORDNER.glob("*.pptx"), key=lambda x: -x.stat().st_mtime):
            if not p.name.startswith("~$"):
                fertig.append({"datei": p.name, "name": p.stem, "datum": dt.datetime.fromtimestamp(p.stat().st_mtime).strftime("%d.%m.%Y %H:%M"),
                               "mb": round(p.stat().st_size / 1e6, 1)})
    jobs = [{"stand": j["stand"], "eingabe": j["eingabe"], "sekunden": int(time.time() - j["start"]), "text": j.get("text", ""), "fehlt": j.get("fehlt") or []}
            for j in JOBS.values() if j["stand"] == "laeuft" or time.time() - j["start"] < 1800]
    return {"fertig": fertig[:100], "jobs": jobs, "designs": designs(),
            "vorlagen": [{k: v[k] for k in ("id", "name", "datum")} for v in vorlagen(frisch)]}


def datei_pfad(name):
    p = ORDNER / Path(str(name or "")).name
    return p if p.suffix.lower() == ".pptx" and p.is_file() else None


def loeschen(name):
    p = datei_pfad(name)
    if not p:
        return {"error": "Diese PowerPoint gibt es nicht mehr."}
    p.unlink()
    return {"ok": True}

"""Baut Watsons eigene PowerPoint-Designs (studio/folien-design/*.pptx). Nur nötig, wenn man das Aussehen ändern will:
    python tools/folien_design_bauen.py
Jede Folie ist eine Folienart. Der Beispieltext sagt der KI, wofür sie gedacht ist (praesentation.py ersetzt ihn).
Die Form „!!Licht“ liegt auf jeder Folie woanders: Der Morph-Übergang lässt sie wandern. „Schritt n“ und „Punkte“ erscheinen auf Klick."""
import copy
import re
import sys
from pathlib import Path

from lxml import etree
from pptx import Presentation
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.enum.dml import MSO_THEME_COLOR as T
from pptx.util import Emu, Inches, Pt

ZIEL = Path(__file__).resolve().parent.parent / "studio" / "folien-design"
A = "http://schemas.openxmlformats.org/drawingml/2006/main"
# dk1 Text · lt1 Papier · dk2 Nacht · lt2 Kartenton · a1 Licht · a2 Glut · a3 Akzenttext auf hell · a4 Akzenttext auf dunkel
DESIGNS = {
    "nacht-und-gold": dict(dk1="1B2033", lt1="FFFFFF", dk2="0E1430", lt2="EEF1F8", a1="F2C14E", a2="D98324", a3="9A5B0B", a4="F6D88A", tief="1F2A5C"),
    "olivenhain": dict(dk1="22291F", lt1="FFFFFF", dk2="1E2C20", lt2="EDF2E8", a1="E3C567", a2="8FA84F", a3="4F6B22", a4="EBD78F", tief="3A5238"),
    "morgenrot": dict(dk1="2A1B1E", lt1="FFFFFF", dk2="2B1230", lt2="FBEFEA", a1="FFB35C", a2="F2643D", a3="B3391A", a4="FFCF9A", tief="6B2145"),
}


def bauen(name, f):
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    master = prs.slide_master
    # ---- Farben und Schriften ins Design (Theme): in PowerPoint mit einem Klick änderbar
    teil = next(r.target_part for r in master.part.rels.values() if r.reltype.endswith("/theme"))
    th = etree.fromstring(teil.blob)
    th.set("name", name)
    for k, w in dict(dk1=f["dk1"], lt1=f["lt1"], dk2=f["dk2"], lt2=f["lt2"], accent1=f["a1"], accent2=f["a2"], accent3=f["a3"], accent4=f["a4"],
                     accent5=f["tief"], accent6=f["a2"], hlink=f["a3"], folHlink=f["a3"]).items():
        e = th.find(f".//{{{A}}}clrScheme/{{{A}}}{k}")
        for c in list(e):
            e.remove(c)
        etree.SubElement(e, f"{{{A}}}srgbClr").set("val", w)
    for art, schrift in (("majorFont", "Georgia"), ("minorFont", "Calibri")):
        th.find(f".//{{{A}}}{art}/{{{A}}}latin").set("typeface", schrift)
    teil._blob = etree.tostring(th, xml_declaration=True, encoding="UTF-8", standalone=True)
    # ---- drei Layouts: Dunkel, Hell, Farbe (aus „Title Only“), der Rest fällt weg
    layouts = list(prs.slide_layouts)
    behalten = {5: "Dunkel", 6: "Hell", 10: "Farbe"}
    vorbild = layouts[5]._element
    for i, l in enumerate(layouts):
        if i not in behalten:
            prs.slide_layouts.remove(l)
            continue
        if i != 5:
            baum = l._element.cSld.spTree
            for sp in [x for x in baum if x.tag.endswith("}sp")]:
                baum.remove(sp)
            for sp in vorbild.cSld.spTree:
                if sp.tag.endswith("}sp") and 'type="title"' in etree.tostring(sp).decode():
                    baum.append(copy.deepcopy(sp))
        l._element.cSld.set("name", behalten[i])
        l._element.attrib.pop("type", None)
        for sp in list(l.placeholders):                        # Datum/Fußzeile/Nummer: nicht gebraucht
            if "TITLE" not in str(sp.placeholder_format.type):
                sp._element.getparent().remove(sp._element)
        grund(l._element.cSld, {"Dunkel": [("tx2", 0), ("tx2", 55), ("accent5", 100)], "Hell": [("bg1", 0), ("bg1", 60), ("bg2", 100)],
                                "Farbe": [("accent5", 0), ("tx2", 100)]}[behalten[i]])
    D, W, F = list(prs.slide_layouts)

    def folie(layout, licht):
        s = prs.slides.add_slide(layout)
        x, y, r, deck = licht
        o = s.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x - r), Inches(y - r), Inches(2 * r), Inches(2 * r))
        o.name = "!!Licht"
        o.line.fill.background()
        o.shadow.inherit = False
        sp = o._element.spPr
        for c in sp.findall(f"{{{A}}}solidFill"):
            sp.remove(c)
        g = etree.fromstring(f'<a:gradFill xmlns:a="{A}" rotWithShape="1"><a:gsLst>'
                             + "".join(f'<a:gs pos="{p}"><a:schemeClr val="{c}"><a:alpha val="{int(al * deck * 1000)}"/></a:schemeClr></a:gs>'
                                       for p, c, al in ((0, "accent1", 100), (22000, "accent1", 90), (46000, "accent2", 42), (60000, "accent2", 14), (70000, "accent2", 0), (100000, "accent2", 0)))
                             + '</a:gsLst><a:path path="circle"><a:fillToRect l="50000" t="50000" r="50000" b="50000"/></a:path></a:gradFill>')
        sp.insert(list(sp).index(sp.find(f"{{{A}}}prstGeom")) + 1, g)
        s.shapes._spTree.remove(o._element)
        s.shapes._spTree.insert(2, o._element)
        return s

    def stil(rahmen, texte, g, farbe, fett=False, kursiv=False, schrift="+mn-lt", mitte=False, anker=MSO_ANCHOR.TOP, abstand=0, zeichen=False):
        rahmen.word_wrap = True
        rahmen.vertical_anchor = anker
        rahmen.margin_left = rahmen.margin_right = rahmen.margin_top = rahmen.margin_bottom = 0
        for i, t in enumerate(texte):
            p = rahmen.paragraphs[0] if i == 0 else rahmen.add_paragraph()
            p.alignment = PP_ALIGN.CENTER if mitte else PP_ALIGN.LEFT
            p.space_after = Pt(abstand)
            r = p.add_run()
            r.text = t
            r.font.size, r.font.bold, r.font.italic, r.font.name = Pt(g), fett, kursiv, schrift
            r.font.color.theme_color = farbe
            if zeichen:
                ppr = p._p.get_or_add_pPr()
                ppr.set("marL", "342900")
                ppr.set("indent", "-342900")
                ppr.append(etree.fromstring(f'<a:buClr xmlns:a="{A}"><a:schemeClr val="accent2"/></a:buClr>'))
                ppr.append(etree.fromstring(f'<a:buFont xmlns:a="{A}" typeface="Arial"/>'))
                ppr.append(etree.fromstring(f'<a:buChar xmlns:a="{A}" char="•"/>'))

    def titel(s, t, x, y, b, h, g, farbe, **k):
        p = s.shapes.title
        p.left, p.top, p.width, p.height = map(Inches, (x, y, b, h))
        k.setdefault("schrift", "+mj-lt")
        stil(p.text_frame, [t], g, farbe, fett=k.pop("fett", True), **k)
        return p

    def text(s, t, x, y, b, h, g, farbe, name="Text", **k):
        p = s.shapes.add_textbox(*map(Inches, (x, y, b, h)))
        p.name = name
        stil(p.text_frame, t if isinstance(t, list) else [t], g, farbe, **k)
        return p

    def form(s, art, x, y, b, h, farbe, name):
        p = s.shapes.add_shape(art, *map(Inches, (x, y, b, h)))
        p.name = name
        p.fill.solid()
        p.fill.fore_color.theme_color = farbe
        p.line.fill.background()
        p.shadow.inherit = False
        if art == MSO_SHAPE.ROUNDED_RECTANGLE:
            p.adjustments[0] = .06
        return p

    def gruppe(s, teile, name):
        g = s.shapes.add_group_shape(teile)
        g.name = name
        return g
    M = MSO_ANCHOR.MIDDLE
    # 1 Titel: die Sonne steht noch tief
    s = folie(D, (6.67, 8.1, 5.2, 1))
    titel(s, "Titel der Predigt oder Lektion", 1.2, 1.5, 10.93, 2.1, 60, T.BACKGROUND_1, mitte=True, anker=MSO_ANCHOR.BOTTOM)
    text(s, "Untertitel oder Bibelstelle", 1.2, 3.85, 10.93, .6, 26, T.ACCENT_4, mitte=True)
    # 2 Einstiegsfrage
    s = folie(D, (11.9, 6.6, 3.4, .9))
    titel(s, "Eine Frage, die jeden trifft?", 1.1, 1.6, 9.2, 3.2, 54, T.BACKGROUND_1, anker=M)
    text(s, "Ein kurzer Satz, der die Frage schärfer macht (optional)", 1.1, 5.1, 8.4, 1.2, 24, T.ACCENT_4, name="Schritt 1")
    # 3 Ziel
    s = folie(W, (12.9, 5.9, 3.2, .8))
    titel(s, "Worum es heute geht", .9, .75, 9.6, .9, 38, T.TEXT_1)
    text(s, "Das Ziel in ein bis zwei Sätzen: Was sollen die Zuhörer mitnehmen?", .9, 2.3, 8.6, 3.6, 32, T.TEXT_1, anker=M)
    # 4 Abschnitt
    s = folie(F, (10.6, 3.75, 4.6, .95))
    text(s, "1", 8.6, 1.75, 4, 4, 230, T.TEXT_2, name="Nummer", fett=True, schrift="+mj-lt", mitte=True, anker=M)
    titel(s, "Überschrift des neuen Abschnitts", 1.0, 2.0, 6.7, 3.5, 48, T.BACKGROUND_1, anker=M)
    # 5 Bibelvers groß
    s = folie(W, (12.6, .9, 3.6, .75))
    titel(s, "Der Gedanke dieses Verses in wenigen Worten", .9, .7, 9.9, .75, 28, T.ACCENT_3)
    text(s, "„Hier steht nur der Bibeltext, groß und allein.“", .9, 1.75, 10.4, 4.3, 36, T.TEXT_1, name="Vers", schrift="+mj-lt", anker=M)
    text(s, "Bibelstelle", .9, 6.35, 8, .5, 22, T.ACCENT_3, name="Stelle", fett=True)
    # Bibelvers auf dunklem Grund: für die wichtigsten Worte
    s = folie(D, (6.67, 7.9, 4.4, .85))
    titel(s, "Der Gedanke dieses wichtigen Verses", 1.4, .7, 10.53, .75, 28, T.ACCENT_4, mitte=True)
    text(s, "„Hier steht nur ein kurzer, starker Bibeltext.“", 1.6, 1.75, 10.13, 3.7, 40, T.BACKGROUND_1, name="Vers", schrift="+mj-lt", mitte=True, anker=M)
    text(s, "Bibelstelle", 1.6, 5.7, 10.13, .5, 24, T.ACCENT_4, name="Stelle", fett=True, mitte=True)
    # 6 Vers und Gedanken
    s = folie(W, (.4, 7.2, 3.2, .7))
    titel(s, "Vers und Auslegung aus der Schrift", .9, .75, 11.5, .9, 36, T.TEXT_1)
    form(s, MSO_SHAPE.ROUNDED_RECTANGLE, .9, 2.0, 5.6, 4.6, T.TEXT_2, "Karte")
    text(s, "„Kürzerer Bibeltext, etwa ein bis zwei Verse.“", 1.3, 2.3, 4.8, 3.1, 24, T.BACKGROUND_1, name="Vers", schrift="+mj-lt", anker=M)
    text(s, "Bibelstelle", 1.3, 5.75, 4.8, .5, 20, T.ACCENT_4, name="Stelle", fett=True)
    text(s, ["Erste Beobachtung am Text", "Zweite Beobachtung", "Dritte Beobachtung"], 7.1, 2.1, 5.3, 4.4, 26, T.TEXT_1, name="Punkte", abstand=16, zeichen=True, anker=M)
    # 7 Kernsatz
    s = folie(D, (6.67, 3.75, 5.6, .55))
    titel(s, "Ein Satz, der hängen bleibt.", 1.4, 1.5, 10.53, 4.5, 60, T.BACKGROUND_1, mitte=True, anker=M)
    # 8 Punkte
    s = folie(W, (12.7, 6.9, 3.4, .8))
    titel(s, "Überschrift für drei bis fünf Punkte", .9, .75, 11, .9, 38, T.TEXT_1)
    text(s, ["Erster Punkt", "Zweiter Punkt", "Dritter Punkt", "Vierter Punkt"], .9, 2.1, 9.4, 4.5, 30, T.TEXT_1, name="Punkte", abstand=16, zeichen=True, anker=M)
    # 9 Drei Karten
    s = folie(W, (6.67, -.6, 3.6, .7))
    titel(s, "Drei Gedanken nebeneinander", .9, .75, 11.5, .9, 38, T.TEXT_1)
    for i, (t, u) in enumerate((("Gedanke 1", "Ein bis zwei kurze Sätze dazu."), ("Gedanke 2", "Ein bis zwei kurze Sätze dazu."), ("Gedanke 3", "Ein bis zwei kurze Sätze dazu."))):
        x = .9 + i * 3.94
        gruppe(s, [form(s, MSO_SHAPE.ROUNDED_RECTANGLE, x, 2.2, 3.64, 4.3, T.TEXT_2, "Karte"),
                   text(s, t, x + .35, 2.6, 2.94, 1.0, 28, T.ACCENT_4, name="Kartentitel", fett=True, schrift="+mj-lt", anker=M),
                   text(s, u, x + .35, 3.8, 2.94, 2.4, 22, T.BACKGROUND_1, name="Kartentext")], f"Schritt {i + 1}")
    # 10 Gegenüberstellung
    s = folie(W, (10.0, 4.4, 4.2, .75))
    titel(s, "Gegenüberstellung: vorher und nachher", .9, .75, 11.5, .9, 38, T.TEXT_1)
    for i, (x, fl, c1, c2, t, u) in enumerate(((.9, T.BACKGROUND_2, T.ACCENT_3, T.TEXT_1, "Ohne / Früher", ["Kurzer Punkt", "Kurzer Punkt", "Kurzer Punkt"]),
                                               (6.87, T.TEXT_2, T.ACCENT_4, T.BACKGROUND_1, "Mit / Jetzt", ["Kurzer Punkt", "Kurzer Punkt", "Kurzer Punkt"]))):
        gruppe(s, [form(s, MSO_SHAPE.ROUNDED_RECTANGLE, x, 2.1, 5.57, 4.5, fl, "Karte"),
                   text(s, t, x + .45, 2.45, 4.67, .7, 30, c1, name="Kartentitel", fett=True, schrift="+mj-lt"),
                   text(s, u, x + .45, 3.4, 4.67, 2.9, 24, c2, name="Kartentext", abstand=10)], f"Schritt {i + 1}")
    # 11 Weg in vier Schritten
    s = folie(D, (12.4, 1.2, 3.0, .95))
    titel(s, "Ein Weg in vier Schritten", .9, .75, 9.6, .9, 38, T.BACKGROUND_1)
    form(s, MSO_SHAPE.RECTANGLE, 1.6, 3.28, 9.75, .04, T.ACCENT_4, "Linie")
    for i in range(4):
        x = .9 + i * 2.95
        kreis = form(s, MSO_SHAPE.OVAL, x, 2.85, .9, .9, T.ACCENT_1, "Kreis")
        gruppe(s, [kreis, text(s, str(i + 1), x, 2.85, .9, .9, 28, T.TEXT_2, name="Nummer", fett=True, schrift="+mj-lt", mitte=True, anker=M),
                   text(s, f"Schritt {i + 1}", x, 4.0, 2.6, .9, 24, T.ACCENT_4, name="Kartentitel", fett=True),
                   text(s, "Ein kurzer Satz dazu.", x, 4.95, 2.6, 1.8, 20, T.BACKGROUND_1, name="Kartentext")], f"Schritt {i + 1}")
    # 12 Ein Wort aus dem Grundtext
    s = folie(F, (3.4, 3.75, 4.0, .6))
    titel(s, "agápe", .9, 2.0, 5.8, 2.0, 72, T.BACKGROUND_1, anker=MSO_ANCHOR.BOTTOM)
    text(s, "Griechisch oder Hebräisch · Bedeutung", .9, 4.2, 5.8, .9, 24, T.ACCENT_4)
    text(s, "Was dieses Wort in der Bibel zeigt, in zwei bis drei Sätzen.", 7.3, 1.6, 5.1, 4.3, 28, T.BACKGROUND_1, name="Schritt 1", anker=M)
    # 13 Große Zahl
    s = folie(W, (3.6, 3.75, 3.9, .95))
    titel(s, "40", .9, 1.9, 5.4, 3.7, 150, T.TEXT_2, mitte=True, anker=M)
    text(s, "Was diese Zahl aus der Bibel bedeutet, in ein bis zwei Sätzen.", 7.2, 1.7, 5.2, 4.1, 32, T.TEXT_1, name="Schritt 1", anker=M)
    # 14 Bild und Text
    s = folie(W, (13.0, 7.2, 2.8, .7))
    form(s, MSO_SHAPE.RECTANGLE, 0, 0, 5.9, 7.5, T.ACCENT_5, "Bildplatz")
    titel(s, "Überschrift neben einem Bild", 6.6, .9, 6.0, 1.5, 36, T.TEXT_1)
    text(s, ["Ein bis drei kurze Aussagen zum Bild", "Zweite Aussage"], 6.6, 2.7, 5.8, 3.8, 26, T.TEXT_1, name="Punkte", abstand=14)
    # 15 Bild ganz groß
    s = folie(D, (12.2, 1.0, 2.6, .5))
    form(s, MSO_SHAPE.RECTANGLE, 0, 0, 13.333, 6.1, T.ACCENT_5, "Bildplatz")
    titel(s, "Kurzer Satz unter einem großen Bild", .9, 6.25, 11.5, 1.0, 32, T.BACKGROUND_1, anker=M)
    # 16 Fragen
    s = folie(W, (.2, .3, 3.0, .7))
    titel(s, "Sprecht darüber", 3.1, .75, 9.3, .9, 38, T.TEXT_1)
    text(s, ["Erste Frage zum Gespräch?", "Zweite Frage?", "Dritte, persönliche Frage?"], 3.1, 2.0, 9.3, 4.7, 30, T.TEXT_1, name="Punkte", abstand=22, anker=M)
    # 17 Nächste Schritte
    s = folie(W, (12.4, 3.9, 3.4, .85))
    titel(s, "Was ich diese Woche tue", .9, .75, 11, .9, 38, T.TEXT_1)
    for i in range(3):
        y = 2.1 + i * 1.55
        k = form(s, MSO_SHAPE.OVAL, .9, y + .1, .95, .95, T.TEXT_2, "Kreis")
        gruppe(s, [k, text(s, str(i + 1), .9, y + .1, .95, .95, 28, T.ACCENT_4, name="Nummer", fett=True, schrift="+mj-lt", mitte=True, anker=M),
                   text(s, f"Konkreter Schritt {i + 1}, in einem Satz.", 2.2, y, 7.9, 1.2, 26, T.TEXT_1, name="Kartentext", anker=M)], f"Schritt {i + 1}")
    # 18 Stille und Gebet
    s = folie(D, (6.67, 1.5, 1.7, 1))
    titel(s, "Stille und Gebet", 1.4, 3.1, 10.53, .9, 44, T.BACKGROUND_1, mitte=True)
    text(s, "Ein kurzes Gebet oder ein Satz zum Nachdenken.", 2.2, 4.3, 8.93, 2.2, 28, T.ACCENT_4, kursiv=True, mitte=True, schrift="+mj-lt")
    # 19 Schluss: die Sonne ist ganz aufgegangen
    s = folie(F, (6.67, 3.3, 7.4, .95))
    titel(s, "Der letzte Satz, mit dem alle gehen", 1.6, 1.9, 10.13, 2.8, 54, T.TEXT_2, mitte=True, anker=M)
    text(s, "Nur die Stellenangabe zum Mitnehmen, ohne Bibeltext", 1.6, 5.0, 10.13, .6, 26, T.TEXT_2, mitte=True, fett=True)
    ZIEL.mkdir(exist_ok=True)
    prs.core_properties.author = "W"
    prs.core_properties.title = name
    prs.save(ZIEL / f"{name}.pptx")


def grund(csld, stufen):
    ns = "http://schemas.openxmlformats.org/presentationml/2006/main"
    alt = csld.find(f"{{{ns}}}bg")
    if alt is not None:
        csld.remove(alt)
    csld.insert(0, etree.fromstring(f'<p:bg xmlns:p="{ns}" xmlns:a="{A}"><p:bgPr><a:gradFill rotWithShape="1"><a:gsLst>'
                                    + "".join(f'<a:gs pos="{p * 1000}"><a:schemeClr val="{c}"/></a:gs>' for c, p in stufen)
                                    + '</a:gsLst><a:lin ang="5400000" scaled="0"/></a:gradFill><a:effectLst/></p:bgPr></p:bg>'))


if __name__ == "__main__":
    for n, f in DESIGNS.items():
        bauen(n, f)
    print("fertig:", *[p.name for p in ZIEL.glob("*.pptx")])

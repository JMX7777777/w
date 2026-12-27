"""PowerPoint: Vorlage 1 zu 1 übernehmen, Texte tauschen, nichts Altes stehen lassen, Datei bleibt heil."""
import io
import json
import zipfile

import pptx
import pytest
from pptx.util import Inches, Pt

import praesentation as p


@pytest.fixture
def ort(tmp_path, monkeypatch):
    monkeypatch.setattr(p, "ORDNER", tmp_path / "aus")
    monkeypatch.setattr(p, "_dokumente_ordner", lambda: [tmp_path / "docs"])
    monkeypatch.setitem(p._liste, "zeit", 0)
    p.JOBS.clear()
    (tmp_path / "docs").mkdir()
    return tmp_path


def _bild(b=400, h=400):
    from PIL import Image
    f = io.BytesIO()
    Image.new("RGB", (b, h), "red").save(f, "PNG")
    f.seek(0)
    return f


def _vorlage(pfad):
    prs = pptx.Presentation()
    s = prs.slides.add_slide(prs.slide_layouts[0])
    s.shapes.title.text = "Altes Thema"
    s.placeholders[1].text = "Alter Untertitel"
    s = prs.slides.add_slide(prs.slide_layouts[6])
    t = s.shapes.add_textbox(Inches(1), Inches(1), Inches(8), Inches(1))
    r = t.text_frame.paragraphs[0].add_run()
    r.text, r.font.size, r.font.bold = "Alte Überschrift", Pt(30), True
    v = s.shapes.add_textbox(Inches(1), Inches(3), Inches(8), Inches(2))
    v.text_frame.word_wrap = True
    v.text_frame.paragraphs[0].add_run().text = "Alter Vers"
    v.text_frame.paragraphs[0].runs[0].font.size = Pt(20)
    s.shapes.add_textbox(Inches(1), Inches(6.5), Inches(8), Inches(.4)).text_frame.text = "Alte Fußzeile"
    s.shapes.add_picture(_bild(), Inches(0), Inches(0), Inches(5), Inches(4))
    s.notes_slide.notes_text_frame.text = "Alte Notiz"
    prs.save(pfad)
    return pfad


def _alles(prs):
    return "\n".join(p._inhalt_aus(prs).split("\n"))


def test_vorlage_wird_uebernommen_und_nur_text_getauscht(ort):
    v = _vorlage(ort / "docs" / "Lektion 03 - Alt.pptx")
    vorher = v.read_bytes()
    plan = {"titel": "Neu", "folien": [
        {"von": 1, "texte": {"1": "Neues Thema", "2": "="}},
        {"von": 2, "texte": {"1": "Erste **fette** Zeile", "2": "Neuer Text"}, "notiz": "Neue Notiz"},
        {"von": 2, "texte": {"Feld 1": "Noch eine", "2": "Mehr", "3": "Neue Fußzeile"}}]}
    r = p.bauen(v, plan, ort / "neu.pptx")
    assert r == {"folien": 3, "fehlt": []} and v.read_bytes() == vorher
    prs = pptx.Presentation(ort / "neu.pptx")
    t = _alles(prs)
    assert "Neues Thema" in t and "Alter Untertitel" in t and "Neue Notiz" in t
    for alt in ("Altes Thema", "Alte Überschrift", "Alter Vers", "Alte Fußzeile", "Alte Notiz"):
        assert alt not in t
    lauf = prs.slides[1].shapes[0].text_frame.paragraphs[0].runs
    assert [x.text for x in lauf] == ["Erste ", "fette", " Zeile"] and lauf[0].font.size == Pt(30)
    assert sum(s.shape_type == 13 for f in prs.slides for s in f.shapes) == 2          # Bild ist auf beiden Folien da
    namen = zipfile.ZipFile(ort / "neu.pptx").namelist()
    assert len(namen) == len(set(namen)) and sum(n.startswith("ppt/slides/slide") for n in namen) == 3


def test_bibelwortlaut_kommt_vom_programm_und_langes_wird_geteilt(ort, monkeypatch):
    v = _vorlage(ort / "docs" / "a.pptx")
    monkeypatch.setattr(p, "_verse", lambda s: [{"text": f"Vers {i} " + "Wort " * 45} for i in range(8)] if "Johannes" in s else [])
    r = p.bauen(v, {"folien": [{"von": 2, "texte": {"1": "Titel", "2": "{{Johannes 3,1-8}}"}}, {"von": 2, "texte": {"1": "X", "2": "{{Quatsch 9,9}}"}}]}, ort / "n.pptx")
    t = _alles(pptx.Presentation(ort / "n.pptx"))
    assert "Titel (1/" in t and all(f"Vers {i} " in t for i in range(8)) and "{{" not in t
    assert r["fehlt"] == ["Quatsch 9,9"]


def test_langer_text_wird_kleiner_statt_ueberzulaufen(ort):
    v = _vorlage(ort / "docs" / "a.pptx")
    p.bauen(v, {"folien": [{"von": 2, "texte": {"1": "T", "2": "Sehr langer Satz mit vielen Worten. " * 40, "3": "Fuß"}}]}, ort / "n.pptx")
    f = pptx.Presentation(ort / "n.pptx").slides[0]
    feld = next(s for s in f.shapes if s.has_text_frame and s.text_frame.text.startswith("Sehr"))
    assert feld.text_frame.paragraphs[0].runs[0].font.size < Pt(20)
    assert feld.top >= 0 and feld.top + feld.height <= Inches(6.5) + 10


def test_eigene_designs_lebendig_und_leere_karten_weg(ort):
    assert {d["id"] for d in p.designs()} == set(p.DESIGN_NAMEN)
    pfad = p._vorlage_pfad("morgenrot")
    prs = p._oeffnen(pfad)
    karten = next(i for i, f in enumerate(prs.slides, 1) if f.shapes.title is not None and f.shapes.title.text_frame.text.startswith("Drei"))
    felder = [p._text(x) for x in p._felder(prs.slides[karten - 1]._element)]
    texte = {str(i): "" if "3" in t or i == len(felder) else f"Neu {i}" for i, t in enumerate(felder, 1)}
    p.bauen(pfad, {"folien": [{"von": karten, "texte": texte}]}, ort / "n.pptx")
    f = pptx.Presentation(ort / "n.pptx").slides[0]
    assert sorted(s.name for s in f.shapes if s.name.startswith("Schritt")) == ["Schritt 1", "Schritt 2"]
    from lxml import etree
    xml = etree.tostring(f._element).decode()
    assert "morph" in xml and xml.count('nodeType="clickEffect"') == 2
    p.bauen(pfad, {"folien": [{"von": karten, "texte": texte}]}, ort / "ruhig.pptx", lebendig=False)
    assert "morph" not in etree.tostring(pptx.Presentation(ort / "ruhig.pptx").slides[0]._element).decode()


def test_bilder_kommen_aus_der_alten_powerpoint_mit(ort):
    alt = p._oeffnen(_vorlage(ort / "docs" / "a.pptx"))
    bilder = p.bilder_sammeln(alt)
    assert len(bilder) == 1 and "von Folie 2" in bilder[0][1]
    d = p._vorlage_pfad("olivenhain")
    n = next(i for i, f in enumerate(p._oeffnen(d).slides, 1) if any(s.name == p.BILDPLATZ for s in f.shapes))
    p.bauen(d, {"folien": [{"von": n, "texte": {"1": "Bild"}, "bild": 1}]}, ort / "n.pptx", bilder=bilder)
    assert any(s.shape_type == 13 for s in pptx.Presentation(ort / "n.pptx").slides[0].shapes)


def test_text_bleibt_unter_dem_bild(ort):
    d = p._vorlage_pfad("morgenrot")
    n = next(i for i, f in enumerate(p._oeffnen(d).slides, 1) if any(s.name == p.BILDPLATZ and s.width > Inches(13) for s in f.shapes))
    p.bauen(d, {"folien": [{"von": n, "texte": {"1": "Ein viel zu langer Satz unter einem großen Bild. " * 6}}]}, ort / "n.pptx")
    f = pptx.Presentation(ort / "n.pptx").slides[0]
    bild = next(s for s in f.shapes if s.name == p.BILDPLATZ)
    assert f.shapes.title.top >= bild.top + bild.height


def test_gemeint():
    assert p.gemeint("Mach mir eine Power Point") and p.gemeint("bitte 10 Folien dazu") and not p.gemeint("Wie spät ist es?")


def test_vorlage_nach_namen_und_nie_fremder_pfad(ort):
    _vorlage(ort / "docs" / "Lektion 03 - Alt.pptx")
    _vorlage(ort / "docs" / "Lektion 13 - Neu.pptx")
    v = {x["name"]: x["id"] for x in p.vorlagen(True)}
    assert p.vorlage_suchen("Lektion 3") == v["Lektion 03 - Alt"] and p.vorlage_suchen("Lektion 13") == v["Lektion 13 - Neu"]
    assert p.vorlage_suchen("Lektion 99") is None and p.vorlage_suchen("Nacht & Gold") == "nacht-und-gold"
    assert p._vorlage_pfad("C:/Windows/win.ini") is None and p.datei_pfad("../docs/Lektion 03 - Alt.pptx") is None


def test_erstellen_fasst_bei_kaputter_antwort_einmal_nach(ort):
    antworten = iter(["kein json", json.dumps({"titel": "Gnade: neu?", "folien": [{"von": 1, "texte": {"1": "Gnade", "2": "Epheser 2,8"}}]})])
    r = p.erstellen("x" * 300, aufruf=lambda f: next(antworten))
    assert r["datei"] == "Gnade neu.pptx" and p.datei_pfad(r["datei"]) and p.uebersicht()["fertig"][0]["name"] == "Gnade neu"
    assert p.loeschen(r["datei"]) == {"ok": True}


def test_werkzeug_meldet_ehrlich(ort, monkeypatch):
    assert p.werkzeug({"inhalt": "Gnade", "vorlage": "Gibt es nicht"}).startswith("FEHLER")
    monkeypatch.setattr(p, "starten", lambda *a, **k: {"job": "1"})
    assert "noch NICHT fertig" in p.werkzeug({"inhalt": "Gnade"})
    kaputt = ort / "docs" / "kaputt.pptx"
    kaputt.write_bytes(b"nix")
    with pytest.raises(ValueError):
        p._oeffnen(kaputt)

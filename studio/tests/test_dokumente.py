"""Dokumente lesen (dokumente.py) und saubere Umgebung für die Selbst-Verbesserung (25.12.2026)."""
import json
import subprocess
import types

import dokumente, gesundheit, programmierer
import pytest


def test_word_mit_tabelle(tmp_path):
    import docx
    d = docx.Document(); d.add_paragraph("Vorher"); t = d.add_table(rows=1, cols=2)
    t.cell(0, 0).text, t.cell(0, 1).text = "Sabine", "Technik"
    d.save(tmp_path / "plan.docx")
    r = dokumente.lesen(tmp_path / "plan.docx")
    assert r["name"] == "plan.docx" and "Vorher" in r["text"] and "| Sabine | Technik |" in r["text"]


def test_excel_und_powerpoint(tmp_path):
    import openpyxl, pptx
    w = openpyxl.Workbook(); w.active.append(["Monat", "Betrag"]); w.active.append(["Januar", 12]); w.save(tmp_path / "a.xlsx")
    p = pptx.Presentation(); p.slides.add_slide(p.slide_layouts[0]).shapes.title.text = "Großer Gott"; p.save(tmp_path / "b.pptx")
    assert "| Januar | 12 |" in dokumente.lesen(tmp_path / "a.xlsx")["text"]
    assert "Großer Gott" in dokumente.lesen(tmp_path / "b.pptx")["text"]


def test_scan_und_kaputte_datei_geben_eine_klare_meldung(tmp_path):
    from PIL import Image
    Image.new("RGB", (50, 50)).save(tmp_path / "scan.pdf")
    (tmp_path / "kaputt.pdf").write_bytes(b"%PDF-1.4 kaputt"); (tmp_path / "kaputt.docx").write_bytes(b"xx")
    assert "eingescannt" in dokumente.lesen(tmp_path / "scan.pdf")["error"]
    assert "beschädigt" in dokumente.lesen(tmp_path / "kaputt.pdf")["error"]
    assert dokumente.lesen(tmp_path / "kaputt.docx").get("error")


def test_langer_text_sagt_dass_er_gekuerzt_ist():
    t = dokumente.kuerzen("x" * 30000)
    assert "Gekürzt" in t and "30000" in t and dokumente.kuerzen("kurz") == "kurz"


def test_programmierer_arbeitet_mit_eigenem_datenordner(tmp_path, monkeypatch):
    monkeypatch.setattr(programmierer.claude_code, "finden", lambda: "claude")
    monkeypatch.setenv("WATSON_DATEN", "")
    gesehen = {}

    def starten(args, **kw):
        gesehen.update(kw["env"])
        return types.SimpleNamespace(stdout=json.dumps({"type": "result", "result": "ok"}), stderr="")
    assert programmierer.bauen(tmp_path, "x", "reparatur", starten=starten)["ok"]
    for k in ("WATSON_DATEN", "PYTEST_DEBUG_TEMPROOT"):
        assert gesehen[k] and str(tmp_path) not in gesehen[k]


def test_gesundheit_ist_vom_gemeinsamen_pytest_ordner_unabhaengig(tmp_path):
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_a.py").write_text("import os\ndef test_a(tmp_path):\n    assert os.environ['WATSON_DATEN'] in str(tmp_path)\n")
    r = gesundheit._tests(tmp_path, 60)
    assert (r["bestanden"], r["fehlgeschlagen"]) == (1, 0), r["ausgabe"]

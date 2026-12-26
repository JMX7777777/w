"""Werkbank: Kopie des Programms, Unterschiede, Übertragen und Zurück."""
import werkbank


def _programm(tmp_path):
    p = tmp_path / "programm"
    (p / "tests").mkdir(parents=True)
    (p / "a.py").write_text("x = 1\n", encoding="utf-8")
    (p / "seite.html").write_text("<p>hi</p>\n", encoding="utf-8")
    (p / "tests" / "test_a.py").write_text("def test_a():\n    pass\n", encoding="utf-8")
    (p / "__pycache__").mkdir()
    (p / "__pycache__" / "a.pyc").write_bytes(b"\0")
    return p


def test_anlegen_und_aenderungen(tmp_path):
    p = _programm(tmp_path)
    w = werkbank.anlegen(p, tmp_path / "werkbaenke")
    assert (w / "a.py").exists() and (w / "tests" / "test_a.py").exists() and not (w / "__pycache__").exists()
    (w / "a.py").write_text("x = 2\n", encoding="utf-8")
    (w / "tests" / "test_b.py").write_text("def test_b():\n    pass\n", encoding="utf-8")
    (w / "seite.html").unlink()
    a = {x["datei"]: x for x in werkbank.aenderungen(p, w)}
    assert a["a.py"]["art"] == "geaendert" and a["a.py"]["zeilen"] > 0
    assert a["tests/test_b.py"]["art"] == "neu"
    assert a["seite.html"]["art"] == "geloescht"
    assert len(a) == 3


def test_patch_enthaelt_pfade(tmp_path):
    p = _programm(tmp_path)
    w = werkbank.anlegen(p, tmp_path / "werkbaenke")
    (w / "a.py").write_text("x = 2\n", encoding="utf-8")
    patch = werkbank.patch(p, w)
    assert "a/a.py" in patch and "b/a.py" in patch and "+x = 2" in patch


def test_uebertragen_und_zurueck(tmp_path):
    p = _programm(tmp_path)
    w = werkbank.anlegen(p, tmp_path / "werkbaenke")
    (w / "a.py").write_text("x = 2\n", encoding="utf-8")
    (w / "neu.py").write_text("y = 1\n", encoding="utf-8")
    (w / "seite.html").unlink()
    dateien = [x["datei"] for x in werkbank.aenderungen(p, w)]
    sicherung = tmp_path / "sicherung"
    werkbank.uebertragen(w, p, dateien, sicherung)
    assert (p / "a.py").read_text(encoding="utf-8") == "x = 2\n"
    assert (p / "neu.py").exists() and not (p / "seite.html").exists()
    werkbank.zurueck(sicherung, p, dateien)
    assert (p / "a.py").read_text(encoding="utf-8") == "x = 1\n"
    assert not (p / "neu.py").exists() and (p / "seite.html").exists()
    werkbank.wegwerfen(w)
    assert not w.exists()

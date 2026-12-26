"""Gesundheits-Check: Tests, Pyflakes und JavaScript in einem Programm-Ordner prüfen."""
import shutil

import pytest

import gesundheit


def _ordner(tmp_path, code="def f():\n    return 1\n", test="from a import f\n\ndef test_f():\n    assert f() == 1\n"):
    (tmp_path / "a.py").write_text(code, encoding="utf-8")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "conftest.py").write_text(
        "import sys\nfrom pathlib import Path\nsys.path.insert(0, str(Path(__file__).resolve().parent.parent))\n",
        encoding="utf-8")
    (tmp_path / "tests" / "test_a.py").write_text(test, encoding="utf-8")
    return tmp_path


def test_gruene_kopie(tmp_path):
    r = gesundheit.pruefen(_ordner(tmp_path))
    assert r["ok"] is True
    assert r["tests"]["bestanden"] == 1 and r["tests"]["fehlgeschlagen"] == 0


def test_roter_test(tmp_path):
    r = gesundheit.pruefen(_ordner(tmp_path, test="from a import f\n\ndef test_f():\n    assert f() == 2\n"))
    assert r["ok"] is False
    assert r["tests"]["fehlgeschlagen"] == 1


def test_undefinierter_name(tmp_path):
    r = gesundheit.pruefen(_ordner(tmp_path, code="def f():\n    return 1\n\ndef g():\n    print(unbekannt)\n"))
    assert r["ok"] is False
    assert any("undefined name" in f for f in r["pyflakes"])


@pytest.mark.skipif(not shutil.which("node"), reason="node fehlt")
def test_kaputtes_js(tmp_path):
    o = _ordner(tmp_path)
    (o / "handy.html").write_text("<html><script>let x = ;</script></html>", encoding="utf-8")
    r = gesundheit.pruefen(o)
    assert r["ok"] is False and r["js"]


def test_neue_funde_ignoriert_zeilen():
    vorher = {"pyflakes": ["a.py:3:1: 'os' imported but unused"], "js": []}
    nachher = {"pyflakes": ["a.py:9:1: 'os' imported but unused"], "js": []}
    assert gesundheit.neue_funde(vorher, nachher) == []
    nachher["pyflakes"].append("b.py:2:5: undefined name 'x'")
    assert gesundheit.neue_funde(vorher, nachher) == ["b.py:2:5: undefined name 'x'"]

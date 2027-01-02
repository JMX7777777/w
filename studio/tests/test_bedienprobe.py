"""Watson drückt auf seiner Handy-Seite überall dorthin, wo ein Mensch drücken würde (bedienprobe.py)."""
import shutil
from pathlib import Path

import pytest

import bedienprobe
import selbsttest

HIER = Path(__file__).resolve().parent.parent
pytestmark = pytest.mark.skipif(not bedienprobe.browser(), reason="kein Browser")


def test_alles_am_handy_laesst_sich_druecken():
    r = bedienprobe.pruefen(HIER)
    assert r["funde"] == [] and r["gedrueckt"] > 150


def test_findet_einen_unsichtbaren_hinweis_ueber_dem_schreibfeld(tmp_path, monkeypatch):
    """Genau der Fehler vom 02.01.2027. Findet die Probe ihn nicht, taugt sie nichts."""
    for p in HIER.glob("*.js"):
        shutil.copy2(p, tmp_path)
    seite = (HIER / "handy.html").read_text(encoding="utf-8")
    assert "transition:opacity .3s;pointer-events:none" in seite
    (tmp_path / "handy.html").write_text(seite.replace("transition:opacity .3s;pointer-events:none", "transition:opacity .3s"), encoding="utf-8")
    monkeypatch.setattr(bedienprobe, "GROESSEN", [(360, 740)])
    funde = bedienprobe.pruefen(tmp_path)["funde"]
    assert any(f.startswith("Nachdem ein Hinweis verschwunden ist") and "#bbToast" in f for f in funde)


def test_kaputte_seite_wird_gemeldet(tmp_path, monkeypatch):
    (tmp_path / "handy.html").write_text("<html><body>leer</body></html>", encoding="utf-8")
    monkeypatch.setattr(bedienprobe, "GROESSEN", [(360, 740)])
    assert bedienprobe.pruefen(tmp_path)["funde"]


def test_selbstkontrolle_bedient_das_handy(monkeypatch):
    assert "Handy-Bedienung" in [n for n, _ in selbsttest.TESTS]
    f = dict(selbsttest.TESTS)["Handy-Bedienung"]
    monkeypatch.setattr(bedienprobe, "pruefen", lambda *a: {"funde": ["Start: „X“ lässt sich nicht drücken"], "gedrueckt": 9})
    ok, text = f()
    assert ok is False and "lässt sich nicht drücken" in text
    monkeypatch.setattr(bedienprobe, "pruefen", lambda *a: None)
    assert f()[0] is None


def test_was_nicht_geht_wird_repariert():
    import dauerarbeit
    import schutz
    assert "Handy-Bedienung" in dauerarbeit.REPARIERBAR and "bedienprobe.py" in schutz.GESCHUETZT

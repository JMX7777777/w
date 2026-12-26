"""Thema-Suche in Walters Bibel (25.12.2026, wie Omega-Bibel): OpenBible Topical Bible (CC BY 4.0)."""
from pathlib import Path

import bibel
import handy

HIER = Path(__file__).resolve().parent.parent


def _handler(monkeypatch):
    monkeypatch.setitem(handy.H, "api", object())
    return handy.Handler.__new__(handy.Handler)


def test_suche_und_thema():
    assert "weariness" in [t["id"] for t in bibel.themen_suche("MUDIGKEIT")]
    assert bibel.themen_suche("Trauer")[0]["id"] == "grief"
    assert bibel.themen_suche("") == []
    assert "gangs" not in [t["id"] for t in bibel.themen_suche("Angs")]
    t = bibel.thema("depression", "luther")
    assert t["verse"][0]["stelle"] == "Psalm 34,17-18" and t["verwandt"]
    assert "error" in bibel.thema("gibt es nicht")


def test_handy_aktionen(monkeypatch):
    h = _handler(monkeypatch)
    assert h._handy_aktion("bibel_themen", {"text": "Liebe"})["themen"][0]["id"] == "love"
    assert h._handy_aktion("bibel_thema", {"id": "love", "uebersetzung": "menge"})["verse"]


def test_seite_hat_thema_knopf():
    html = (HIER / "handy.html").read_text(encoding="utf-8")
    assert 'id="bbThema"' in html and '"bibel_themen"' in html and '"bibel_thema"' in html


def test_keine_doppelten_startverse_und_sicheres_laden():
    starts = [(v["code"], v["kap"], v["vers"]) for v in bibel.thema("fear", "luther")["verse"]]
    assert len(starts) == len(set(starts))
    assert "Buße" not in [t["name"] for t in bibel.themen_suche("ß")]


def test_seite_ohne_wettlauf_und_enter():
    html = (HIER / "handy.html").read_text(encoding="utf-8")
    assert "function bbThemaAus()" in html and "nr !== BB.thNr" in html
    assert 'if (e.key === "Enter") { if (BB.themaModus)' in html

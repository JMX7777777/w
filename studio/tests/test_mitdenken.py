"""Mitdenken: Walter merkt sich Dinge aus Jims Leben und fragt am Tag selbst bzw. danach nach (18.12.2026)."""
import json
import pytest
import mitdenken


@pytest.fixture(autouse=True)
def datei(tmp_path, monkeypatch):
    monkeypatch.setattr(mitdenken, "DATEI", tmp_path / "mitdenken.json")


def _frage(antwort):
    gesehen = []

    def f(messages, modelle):
        gesehen.append(messages)
        return json.dumps(antwort), "m"
    return f, gesehen


def _json(t):
    return json.loads(t)


def test_sammeln_merkt_sich_dinge_mit_datum():
    f, gesehen = _frage({"dinge": [{"was": "Arzttermin beim Zahnarzt", "datum": "2026-12-19"}]})
    n = mitdenken.sammeln(f, ["m"], _json, ["Morgen habe ich einen Termin beim Zahnarzt"], "2026-12-18")
    assert n == 1
    assert "Zahnarzt" in gesehen[0][-1]["content"] and "2026-12-18" in gesehen[0][0]["content"]


def test_ohne_nachrichten_kein_gehirn():
    f, gesehen = _frage({"dinge": []})
    assert mitdenken.sammeln(f, ["m"], _json, [], "2026-12-18") == 0
    assert gesehen == []


def test_doppelte_und_kaputte_eintraege_werden_ignoriert():
    f, _ = _frage({"dinge": [{"was": "Besuch bei Oma", "datum": "2026-12-20"},
                             {"was": "besuch bei oma", "datum": "2026-12-20"},
                             {"was": "ohne datum"}, {"was": "", "datum": "2026-12-20"},
                             {"was": "falsches Datum", "datum": "morgen"}]})
    assert mitdenken.sammeln(f, ["m"], _json, ["x y z"], "2026-12-18") == 1


def test_am_tag_selbst_einmal_glueck_wuenschen_danach_einmal_nachfragen():
    f, _ = _frage({"dinge": [{"was": "Arzttermin", "datum": "2026-12-19"}]})
    mitdenken.sammeln(f, ["m"], _json, ["x y z"], "2026-12-18")
    assert mitdenken.abholen("2026-12-18") is None             # noch nicht dran
    heute = mitdenken.abholen("2026-12-19")
    assert heute["art"] == "heute" and heute["was"] == "Arzttermin"
    assert mitdenken.abholen("2026-12-19") is None             # nur einmal
    danach = mitdenken.abholen("2026-12-20")
    assert danach["art"] == "danach"
    assert mitdenken.abholen("2026-12-21") is None


def test_alte_dinge_werden_vergessen():
    f, _ = _frage({"dinge": [{"was": "Prüfung", "datum": "2026-12-01"}]})
    mitdenken.sammeln(f, ["m"], _json, ["x y z"], "2026-11-30")
    assert mitdenken.abholen("2026-12-20") is None             # mehr als eine Woche her


def test_systemhinweis():
    assert mitdenken.systemhinweis(None) == ""
    h = mitdenken.systemhinweis({"was": "Arzttermin", "datum": "2026-12-19", "art": "danach"})
    assert "Arzttermin" in h and "wie es war" in h
    h = mitdenken.systemhinweis({"was": "Arzttermin", "datum": "2026-12-19", "art": "heute"})
    assert "heute" in h


def test_kaputte_datei_schadet_nicht():
    mitdenken.DATEI.write_text("{kaputt", encoding="utf-8")
    assert mitdenken.abholen("2026-12-19") is None

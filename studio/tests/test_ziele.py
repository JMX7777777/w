"""Eigene Ziele: Walter verfolgt über Tage bis zu 2 eigene Ziele und arbeitet nachts daran (18.12.2026)."""
import json
import pytest
import ziele


@pytest.fixture(autouse=True)
def datei(tmp_path, monkeypatch):
    monkeypatch.setattr(ziele, "DATEI", tmp_path / "ziele.json")


def _json(t):
    return json.loads(t)


def _gehirn(*antworten):
    rest, gesehen = list(antworten), []

    def f(messages, modelle):
        gesehen.append(messages)
        return json.dumps(rest.pop(0)), "m"
    return f, gesehen


def test_neues_ziel_setzen_und_gleich_daran_arbeiten():
    f, gesehen = _gehirn({"neues_ziel": {"ziel": "Jim beim Nebenverdienst helfen", "warum": "Er fragte oft danach"},
                          "arbeit": "neu", "suchbegriffe": "nebenverdienst ki ehrlich"},
                         {"notiz": "Drei seriöse Ideen gefunden.", "erreicht": False})
    gesucht = []
    b = ziele.nachts(f, ["m"], _json, lambda s, max_quellen=3: gesucht.append(s) or [("T", "Text " * 80, "https://a.de")],
                     "Fragen: Nebenverdienst")
    assert b["neu"] == "Jim beim Nebenverdienst helfen"
    assert b["schritt"]["notiz"] == "Drei seriöse Ideen gefunden."
    assert gesucht == ["nebenverdienst ki ehrlich"]
    assert "https://a.de" in gesehen[1][-1]["content"]
    aktiv = ziele.aktive()
    assert len(aktiv) == 1 and aktiv[0]["schritte"][0]["notiz"] == "Drei seriöse Ideen gefunden."


def test_hoechstens_zwei_aktive_ziele():
    for i in range(3):
        f, _ = _gehirn({"neues_ziel": {"ziel": f"Ziel {i}", "warum": "w"}, "arbeit": None})
        ziele.nachts(f, ["m"], _json, lambda s, max_quellen=3: [], "")
    assert [z["ziel"] for z in ziele.aktive()] == ["Ziel 0", "Ziel 1"]


def test_an_bestehendem_ziel_weiterarbeiten_und_erreichen():
    f, _ = _gehirn({"neues_ziel": {"ziel": "Bibelverse sammeln", "warum": "w"}, "arbeit": None})
    ziele.nachts(f, ["m"], _json, lambda s, max_quellen=3: [], "")
    zid = ziele.aktive()[0]["id"]
    f, gesehen = _gehirn({"neues_ziel": None, "arbeit": zid, "suchbegriffe": ""},
                         {"notiz": "Sammlung ist fertig.", "erreicht": True})
    b = ziele.nachts(f, ["m"], _json, lambda s, max_quellen=3: [], "")
    assert "Bibelverse sammeln" in gesehen[0][-1]["content"]
    assert b["erreicht"] == ["Bibelverse sammeln"]
    assert ziele.aktive() == []


def test_unbrauchbare_antwort_aendert_nichts():
    def f(messages, modelle):
        return "kein json", "m"
    b = ziele.nachts(f, ["m"], lambda t: None, lambda s, max_quellen=3: [], "")
    assert b == {"neu": None, "schritt": None, "erreicht": []}


def test_systemhinweis_nennt_ziele_und_letzten_schritt():
    assert ziele.systemhinweis() == ""
    f, _ = _gehirn({"neues_ziel": {"ziel": "Jim beim Nebenverdienst helfen", "warum": "w"}, "arbeit": "neu",
                    "suchbegriffe": ""}, {"notiz": "Etsy-Regeln gelesen.", "erreicht": False})
    ziele.nachts(f, ["m"], _json, lambda s, max_quellen=3: [], "")
    h = ziele.systemhinweis()
    assert "Jim beim Nebenverdienst helfen" in h and "Etsy-Regeln gelesen." in h


def test_neuigkeit_text():
    assert ziele.neuigkeit({"neu": None, "schritt": None, "erreicht": []}) == ""
    t = ziele.neuigkeit({"neu": "X", "schritt": {"ziel": "X", "notiz": "n"}, "erreicht": []})
    assert "„X“" in t

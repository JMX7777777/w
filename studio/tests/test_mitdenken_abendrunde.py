"""Mitdenken und eigene Ziele in der Abendrunde (18.12.2026)."""
import json
import mitdenken
import nacht_neuigkeit
import wachstum
import ziele
from test_skills_abendrunde import FakeMem


def test_mitdenken_nachts_gibt_die_nachrichten_des_tages(monkeypatch, tmp_path):
    monkeypatch.setattr(mitdenken, "DATEI", tmp_path / "m.json")
    gesehen = []

    def frage(msgs, gehirne):
        gesehen.append(msgs[-1]["content"])
        return json.dumps({"dinge": [{"was": "Zahnarzt", "datum": "2030-01-02"}]}), "f"
    monkeypatch.setattr(wachstum, "H", {"frage": frage, "stark": ["g"], "mem": FakeMem([("Morgen Zahnarzt",)])})
    assert wachstum.mitdenken_nachts(0) == {"neu": 1}
    assert "Morgen Zahnarzt" in gesehen[0]


def test_ziele_nachts_erzaehlt_den_fortschritt_morgens(monkeypatch, tmp_path):
    monkeypatch.setattr(ziele, "DATEI", tmp_path / "z.json")
    monkeypatch.setattr(nacht_neuigkeit, "DATEI", tmp_path / "n.json")
    antworten = [{"neues_ziel": {"ziel": "Jim beim Nebenverdienst helfen", "warum": "w"}, "arbeit": "neu",
                  "suchbegriffe": ""}, {"notiz": "Etsy-Regeln gelesen.", "erreicht": False}]
    kontexte = []

    def frage(msgs, gehirne):
        kontexte.append(msgs[-1]["content"])
        return json.dumps(antworten.pop(0)), "f"
    monkeypatch.setattr(wachstum, "H", {"frage": frage, "stark": ["g"], "mem": FakeMem([("Wie verdiene ich nebenbei?",)])})
    monkeypatch.setattr(wachstum, "interessen", lambda: [{"thema": "Bienen"}])
    b = wachstum.ziele_nachts(0)
    assert b["neu"] == "Jim beim Nebenverdienst helfen"
    assert "Wie verdiene ich nebenbei?" in kontexte[0] and "Bienen" in kontexte[0]
    assert "Etsy-Regeln gelesen." in nacht_neuigkeit.abholen()


def test_abendrunde_hat_die_neuen_schritte():
    import inspect
    quelle = inspect.getsource(wachstum.abendrunde)
    assert '("mitdenken"' in quelle and '("ziele"' in quelle

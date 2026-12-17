"""Skill-Gehirn Teil 4: die Abendrunde sucht Themen aus den Fragen des Tages und ruft die Nacht-Schritte."""
import json

import rezepte
import wachstum


class FakeMem:
    def __init__(self, zeilen):
        self.zeilen = zeilen
    def _x(self, sql, args):
        class C:
            def __init__(s, z): s.z = z
            def fetchall(s): return s.z
        return C(self.zeilen)


def test_themen_kommen_vom_gehirn_aus_den_nutzerfragen(monkeypatch):
    gesehen = []
    def frage(msgs, gehirne):
        gesehen.append(msgs[-1]["content"])
        return json.dumps({"themen": ["Woche planen", "Bewerbung schreiben"]}), "fake"
    monkeypatch.setattr(wachstum, "H", {"frage": frage, "stark": ["g"],
                                        "mem": FakeMem([("Wie plane ich meine Woche gut?",), ("Hilf mir bei der Bewerbung",)])})
    monkeypatch.setattr(wachstum, "interessen", lambda: [{"thema": "Imkerei"}])
    assert wachstum.skill_themen(0) == ["Woche planen", "Bewerbung schreiben"]
    assert "Wie plane ich meine Woche gut?" in gesehen[0] and "Imkerei" in gesehen[0]


def test_ohne_fragen_und_interessen_kein_gehirn(monkeypatch):
    aufgerufen = []
    monkeypatch.setattr(wachstum, "H", {"frage": lambda m, g: aufgerufen.append(1), "stark": ["g"], "mem": FakeMem([])})
    monkeypatch.setattr(wachstum, "interessen", lambda: [])
    assert wachstum.skill_themen(0) == [] and aufgerufen == []


def test_skills_nachts_ruft_zusammenfuehren_und_suchen(monkeypatch):
    aufrufe = []
    monkeypatch.setattr(wachstum, "H", {"frage": None, "stark": ["g"], "mem": FakeMem([])})
    monkeypatch.setattr(rezepte, "zusammenfuehren", lambda f, g, j: aufrufe.append("zus") or {"geprueft": 1, "zusammengefuehrt": []})
    monkeypatch.setattr(rezepte, "suchen", lambda f, g, j, i, t: aufrufe.append(("such", tuple(t))) or {"neu": None, "thema": "", "grund": ""})
    monkeypatch.setattr(wachstum, "skill_themen", lambda seit: ["Woche planen"])
    r = wachstum.skills_nachts(0)
    assert aufrufe == ["zus", ("such", ("Woche planen",))]
    assert r["aufgeraeumt"]["geprueft"] == 1 and "gesucht" in r


def test_skills_nachts_merkt_neuigkeit_fuer_den_morgen(monkeypatch, tmp_path):
    import nacht_neuigkeit
    monkeypatch.setattr(nacht_neuigkeit, "DATEI", tmp_path / "n.json")
    monkeypatch.setattr(wachstum, "H", {"frage": None, "stark": ["g"], "mem": FakeMem([])})
    monkeypatch.setattr(rezepte, "zusammenfuehren", lambda f, g, j: {"geprueft": 0, "zusammengefuehrt": []})
    monkeypatch.setattr(rezepte, "suchen", lambda f, g, j, i, t: {"neu": "Woche planen", "thema": "x", "grund": "gelernt"})
    monkeypatch.setattr(wachstum, "skill_themen", lambda seit: ["Woche planen"])
    wachstum.skills_nachts(0)
    assert "„Woche planen“" in nacht_neuigkeit.abholen()

"""Aus eigenen Versuchen lernen, Themen wechseln, Wochenbericht (01.01.2027)."""
import time

import pytest

import alltag
import dirigent
import herzschlag
import leerlauf
import lernbuch
import schutz
import selbsttest
import selbstverbesserung as sv
import wachstum
from test_selbstverbesserung import NEIN, umgebung  # noqa: F401


def test_eine_aufgabe_je_schritt(umgebung):  # noqa: F811
    umgebung["gruppen"] = umgebung["gruppen"] * 2
    sv.nachtlauf(1)
    assert len(umgebung["bau_aufrufe"]) == 1


def test_lehren_aus_frueheren_versuchen_gehen_mit(umgebung):  # noqa: F811
    umgebung["urteile"] = [NEIN, NEIN, NEIN]
    sv.nachtlauf(1)
    sv.nachtlauf(1)
    auftrag = umgebung["bau_aufrufe"][1][0]
    assert "AUS DEINEN LETZTEN VERSUCHEN" in auftrag and "falsch" in auftrag and "a.py" in auftrag


def test_verlorene_alltagsaufgabe_verhindert_den_einbau(umgebung):  # noqa: F811
    sv.H["alltag"] = lambda ordner: [{"name": "Kontostand", "ok": str(ordner) == str(umgebung["programm"])}]
    sv.nachtlauf(1)
    e = sv.liste()[0]
    assert e["status"] == "abgelehnt" and "Kontostand" in e["grund"]


def test_einbau_merkt_sich_die_zeit(umgebung):  # noqa: F811
    sv.nachtlauf(1)
    assert sv.liste()[0]["fertig"] > time.time() - 60 and sv.neu_seit() == sv.liste()[0]["fertig"]


def test_eigene_kontrolle_wird_zur_reparatur(umgebung):  # noqa: F811
    import json
    umgebung["gruppen"] = []
    (umgebung["daten"] / "fehler.jsonl").write_text(json.dumps(
        {"zeit": time.strftime("%Y-%m-%d %H:%M:%S"), "ort": "Selbst-Kontrolle", "fehler": "Finanzen geht nicht"}) + "\n", encoding="utf-8")
    sv.nachtlauf(1)
    assert "Finanzen geht nicht" in umgebung["bau_aufrufe"][0][0]


def test_eigene_pruefung_ist_geschuetzt():
    assert {"alltag.py", "dauerarbeit.py", "selbsttest.py"} <= schutz.GESCHUETZT


@pytest.fixture
def wachs(monkeypatch, tmp_path):
    monkeypatch.setattr(wachstum, "DATEI", tmp_path / "w.json")
    monkeypatch.setattr(lernbuch, "WISSEN", tmp_path / "wissen.json")
    monkeypatch.setattr(wachstum, "_internet", lambda f: [])
    monkeypatch.setattr(wachstum, "_massstab", lambda: "")
    gefragt = []
    def frage(m, modelle):
        gefragt.append(m)
        return '{"fragen": [{"frage": "Neue Funde der biblischen Archäologie in Jerusalem?", "eigenes_interesse": ""}]}', "x"
    monkeypatch.setattr(wachstum, "H", {"frage": frage, "schnell": [], "stark": []})
    return gefragt


def test_thema_wechseln_nach_zweimal_nichts(wachs):
    assert wachstum.selbststudium(1)[0]["gefunden"] is False
    assert wachstum.selbststudium(1)[0]["gefunden"] is False
    assert wachstum.selbststudium(1) == []                                    # dasselbe Thema nicht noch einmal
    assert "Archäologie" in wachs[2][1]["content"] and "ohne Ergebnis" in wachs[2][1]["content"]


def test_runde_macht_pause_wenn_der_nutzer_kommt(monkeypatch, tmp_path):
    monkeypatch.setattr(wachstum, "DATEI", tmp_path / "w.json")
    monkeypatch.setattr(leerlauf, "_stand", {"gespraeche": 0, "zuletzt": 0})
    def test():
        leerlauf._stand["zuletzt"] = time.time()                              # der Nutzer hat gerade geschrieben
        return {"ok": 1}
    monkeypatch.setattr(selbsttest, "lauf", test)
    monkeypatch.setattr(wachstum, "tagesrueckblick", lambda seit: pytest.fail("hätte warten müssen"))
    assert wachstum.abendrunde(pausieren=True) == {"pause": True}
    d = wachstum._laden()
    assert d["offene_runde"]["eintrag"]["selbsttest"] == {"ok": 1} and not d["offene_runde"]["schritt"] and d["tagebuch"] == []


def test_dirigent_nimmt_das_schnellste_gute_gehirn(monkeypatch, tmp_path):
    monkeypatch.setattr(alltag, "DATEI", tmp_path / "a.json")
    monkeypatch.setattr(lernbuch, "LERN", tmp_path / "l.json")
    monkeypatch.setattr(dirigent, "SCHNELL", ["a:free", "b:free"])
    for i in range(8):
        alltag.merken([{"name": f"{i}", "ok": True, "sek": 9, "modell": "a:free"}, {"name": f"b{i}", "ok": True, "sek": 2, "modell": "b:free"}])
    assert dirigent.waehle("normal", {}, "r", "h", False, [])[0] == "b:free"


def test_wochenbericht(monkeypatch, tmp_path):
    monkeypatch.setattr(alltag, "DATEI", tmp_path / "a.json")
    assert herzschlag.pruef_wochenbericht({}) == []                           # noch nichts gemessen
    alltag.merken([{"name": "x", "ok": False, "sek": 9, "modell": "a"}, {"name": "y", "ok": True, "sek": 9, "modell": "a"}])
    d = alltag._laden()
    d["tage"] = {"2026-12-01": {"richtig": 1, "gesamt": 2, "sek": 12.0}}
    alltag._speichern(d)
    alltag.merken([{"name": "x", "ok": True, "sek": 4, "modell": "a"}, {"name": "y", "ok": True, "sek": 4, "modell": "a"}])
    b = herzschlag.pruef_wochenbericht({})[0]
    assert "2 von 2" in b["text"] and "vorher 1 von 2" in b["text"] and "4 Sekunden" in b["text"] and b["schluessel"].startswith("woche:")

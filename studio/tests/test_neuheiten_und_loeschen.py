"""GitHub-Suche statt kleiner Python-Programme, und Löschen auf der Wachstum-Seite (25.12.2026, Wunsch des Nutzers)."""
import json

import aufraeumen, erfinder, fehlerbuch, handy, meinungsbuch, neuheiten, pfade, selbst, selbstverbesserung, wartung
import pytest


@pytest.fixture
def daten(tmp_path, monkeypatch):
    monkeypatch.setattr(pfade, "DATEN", tmp_path)
    for m, f in ((erfinder, "ideenbuch.json"), (meinungsbuch, "meinungsbuch.json"), (fehlerbuch, "fehlerbuch.json"),
                 (wartung, "reparaturen.json")):
        monkeypatch.setattr(m, "DATEI", tmp_path / f)
    monkeypatch.setattr(selbstverbesserung, "_datei", lambda: tmp_path / "selbstverbessert.json")
    monkeypatch.setattr(selbst, "WUENSCHE", tmp_path / "wuensche.md")
    for i in (1, 2):
        erfinder.idee_speichern({"titel": f"Idee {i}", "idee": "etwas Nützliches", "art": "neuheit", "projekt": f"a/p{i}"})
        erfinder.bewerten(i, "werkstatt", wunsch_fn=selbst.wunsch_merken)
    selbst.wunsch_merken("Ein ganz anderer Wunsch")
    meinungsbuch._speichern({"naechste": 2, "meinungen": [{"id": 1, "thema": "x"}]})
    fehlerbuch._speichern({"naechste": 2, "fehler": [{"id": 1, "was": "x"}]})
    wartung._speichern({"naechste": 3, "vorschlaege": [{"id": 1, "status": "vorgeschlagen"}, {"id": 2, "status": "angewendet"}],
                        "pruefungen": []})
    selbstverbesserung._speichern({"naechste": 4, "versuche": {"x": 3}, "jagd": {}, "eintraege": [
        {"nr": 1, "status": "abgelehnt"}, {"nr": 2, "status": "eingebaut"}, {"nr": 3, "status": "laeuft"}]})
    return tmp_path


def test_eine_idee_loeschen_nimmt_auch_ihren_wunsch_mit(daten):
    assert aufraeumen.loeschen("ideen", 1) == {"ok": True, "anzahl": 1}
    assert [i["id"] for i in erfinder.alle()] == [2]
    text = selbst.WUENSCHE.read_text(encoding="utf-8")
    assert "Idee Nr. 1 " not in text and "Idee Nr. 2 " in text and "anderer Wunsch" in text
    assert erfinder._laden()["gesehen"] == ["a/p1"]
    assert len(json.loads((daten / "geloescht" / "ideenbuch.json").read_text(encoding="utf-8"))["ideen"]) == 2


def test_alles_loeschen_behaelt_was_gebraucht_wird(daten):
    assert aufraeumen.loeschen("alles") == {"ok": True, "anzahl": 6}
    assert erfinder.alle() == [] and meinungsbuch.alle() == [] and fehlerbuch.alle() == []
    assert [v["status"] for v in wartung._laden()["vorschlaege"]] == ["abgelehnt", "angewendet"]
    sv = selbstverbesserung._laden()
    assert [e["nr"] for e in sv["eintraege"]] == [2, 3] and sv["versuche"] == {"x": 3}
    assert "anderer Wunsch" in selbst.WUENSCHE.read_text(encoding="utf-8")
    assert aufraeumen.loeschen("alles")["anzahl"] == 0


def test_unbekanntes_buch_und_nummer(daten):
    assert aufraeumen.loeschen("config").get("error")
    assert aufraeumen.loeschen("ideen", 99)["anzahl"] == 0 and len(erfinder.alle()) == 2


def test_handy_reicht_das_loeschen_weiter(monkeypatch):
    rufe = []

    class Api:
        def wachstum_loeschen(self, buch, nr): rufe.append((buch, nr)); return {"ok": True}
    monkeypatch.setitem(handy.H, "api", Api())
    h = handy.Handler.__new__(handy.Handler)
    h._handy_aktion("wachstum_loeschen", {"buch": "ideen", "nr": 3}); h._handy_aktion("wachstum_loeschen", {"buch": "alles"})
    assert rufe == [("ideen", 3), ("alles", None)]


PROJEKT = {"name": "gut/projekt", "url": "https://github.com/gut/projekt", "sterne": 900, "text": "t", "stand": "2026-12-20",
           "lizenz": "MIT"}


def _gehirn(*antworten):
    a = iter(antworten)
    return lambda nachricht: json.dumps(next(a))


def test_nachts_kommt_hoechstens_ein_gepruefter_vorschlag_und_kein_programm(daten, monkeypatch):
    monkeypatch.setattr(neuheiten, "github_suchen", lambda s: [dict(PROJEKT)])
    monkeypatch.setattr(neuheiten, "_liesmich", lambda n: "")
    monkeypatch.setattr(neuheiten, "versionen", lambda: {"geprueft": 1, "neuer": [], "datum": "x"})
    monkeypatch.setattr(erfinder, "probe_bauen", lambda *a: pytest.fail("kein Python-Programm bauen"))
    monkeypatch.setattr(erfinder, "programmieren_lernen", lambda *a: {})
    frage = _gehirn({"name": "gut/projekt"}, {"note": 5, "titel": "Hört besser", "idee": "besser", "haken": "groß"})
    r = erfinder.nachts({"frage": lambda n, g: (frage(n), "x"), "stark": ["m"]}, None, json.loads, None)
    assert [i["titel"] for i in r["ideen"]] == ["Hört besser"]
    assert erfinder.alle()[-1]["quellen"] == ["https://github.com/gut/projekt"]
    assert erfinder._laden()["neuheit_bereich"] == 2


@pytest.mark.parametrize("antworten", [[{"name": ""}], [{"name": "erfunden/projekt"}],
                                       [{"name": "gut/projekt"}, {"note": 3, "idee": "naja"}]])
def test_lieber_kein_vorschlag(monkeypatch, antworten):
    monkeypatch.setattr(neuheiten, "github_suchen", lambda s: [dict(PROJEKT)])
    monkeypatch.setattr(neuheiten, "_liesmich", lambda n: "")
    assert neuheiten.suchen(_gehirn(*antworten), json.loads, neuheiten.BEREICHE[:1])[0] is None


def test_gesehene_projekte_und_ausfall(monkeypatch):
    monkeypatch.setattr(neuheiten, "github_suchen", lambda s: [dict(PROJEKT)])
    assert neuheiten.suchen(None, json.loads, neuheiten.BEREICHE[:1], ["Gut/Projekt"])[0] is None
    def kaputt(s): raise OSError("kein Netz")
    monkeypatch.setattr(neuheiten, "github_suchen", kaputt)
    idee, bericht = neuheiten.suchen(None, json.loads, neuheiten.BEREICHE[:1])
    assert idee is None and "kein Netz" in bericht["fehler"]


def test_suche_nimmt_nur_freie_lizenzen_und_sendet_nur_feste_woerter(monkeypatch):
    urls = []
    def holen(url, *a):
        urls.append(url)
        return json.dumps({"items": [{"full_name": "a/b", "license": {"spdx_id": "MIT"}, "stargazers_count": 5},
                                     {"full_name": "a/c", "license": None}, {"full_name": "böse name", "license": {"spdx_id": "MIT"}}]})
    monkeypatch.setattr(neuheiten, "_holen", holen)
    assert [x["name"] for x in neuheiten.github_suchen("web search")] == ["a/b"]
    assert "web+search" in urls[0]


def test_versionen_vergleichen():
    assert neuheiten._version("1.10.0") > neuheiten._version("1.9.3")
    assert neuheiten._version("2.0") == neuheiten._version("2.0.0")

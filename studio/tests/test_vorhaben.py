"""„Wie machen wir mit der Präsentation weiter?“ – Watson kennt den wirklichen Stand (02.01.2027, Wunsch des Nutzers)."""
import pytest
from pptx import Presentation

import auftraege
import praesentation
import vorhaben
import watson_studio as ws


@pytest.fixture(autouse=True)
def frisch(monkeypatch, tmp_path):
    monkeypatch.setattr(vorhaben, "DATEI", tmp_path / "vorhaben.json")
    monkeypatch.setattr(praesentation, "ORDNER", tmp_path / "pp")
    monkeypatch.setattr(praesentation, "JOBS", {})
    monkeypatch.setattr(praesentation, "vorlagen", lambda frisch=False: [{"id": "1", "name": "Alpha Abend 3", "datum": "30.12.2026", "pfad": "x"}])
    monkeypatch.setattr(auftraege, "DATEI", tmp_path / "a.json")
    monkeypatch.setattr(vorhaben.ziele, "aktive", lambda: [])


def folien(name, platz=0):
    praesentation.ORDNER.mkdir(exist_ok=True)
    p = Presentation()
    for i in range(3):
        f = p.slides.add_slide(p.slide_layouts[0])
        f.shapes.title.text = f"Titel {i}"
        if i < platz:
            f.shapes.add_textbox(0, 0, 99, 99).name = praesentation.BILDPLATZ
    p.save(praesentation.ORDNER / (name + ".pptx"))


@pytest.mark.parametrize("t", ["Wie machen wir mit der Präsentation weiter?", "Woran arbeiten wir gerade?", "Was ist noch offen?", "Wo waren wir stehen geblieben?",
                               "Lass uns an dem Flyer weiterarbeiten", "Wie ist der Stand beim Alpha-Kurs?", "Mach mit den Folien weiter"])
def test_erkennt_die_frage(t):
    assert vorhaben.gemeint(t)


@pytest.mark.parametrize("t", ["Guten Morgen", "Wie wird das Wetter?", "Was steht in Johannes 3?", "Erzähl weiter", "Ist der Laden noch offen?"])
def test_andere_fragen_bleiben_schlank(t):
    assert not vorhaben.gemeint(t) and vorhaben.systemhinweis(t) == ""


def test_kennt_die_powerpoints_und_was_daran_fehlt():
    folien("Gnade ist genug", platz=2)
    h = vorhaben.systemhinweis("Wie machen wir mit der Präsentation weiter?")
    assert "Gnade ist genug" in h and "3 Folien" in h and "2 Folien ohne Bild" in h and "Alpha Abend 3" in h


def test_notiz_wird_aktualisiert_nicht_verdoppelt():
    vorhaben.notieren("Flyer Ostern", "Text steht", ["Bild fehlt", "drucken"])
    vorhaben.notieren("flyer ostern", "Bild drin", ["drucken"])
    l = vorhaben.liste()
    assert len(l) == 1 and l[0]["offen"] == ["drucken"] and l[0]["stand"] == "Bild drin"
    assert "drucken" in vorhaben.systemhinweis("Lass uns am Flyer weiterarbeiten")


def test_passendes_steht_zuerst():
    vorhaben.notieren("Flyer Ostern", "a", []); vorhaben.notieren("Gartenhaus", "b", [])
    h = vorhaben.systemhinweis("Wie machen wir mit dem Flyer weiter?")
    assert h.index("Flyer Ostern") < h.index("Gartenhaus")


def test_fertiges_verschwindet_aus_der_frage_bleibt_aber_gespeichert():
    vorhaben.notieren("Flyer", "gedruckt", [], fertig=True)
    assert "Flyer" not in vorhaben.systemhinweis("Woran arbeiten wir gerade?") and vorhaben.liste()[0]["fertig"]


def test_gebaute_powerpoint_wird_mit_offenen_punkten_notiert():
    vorhaben.gebaut({"titel": "Gnade", "folien": 12, "fehlt": ["Hiob 99,1"]})
    v = vorhaben.liste()[0]
    assert "12 Folien" in v["stand"] and "Hiob 99,1" in v["offen"][0]


def test_unfertiges_ergebnis_wird_nicht_notiert():
    vorhaben.gebaut({"datei": "x.pptx"})
    assert not vorhaben.liste()


def test_auftraege_mit_ergebnis_stand():
    auftraege._speichern([{"id": "a", "titel": "Hotels vergleichen", "status": "fertig", "erstellt": 1, "fertig": 2}])
    assert "Hotels vergleichen" in vorhaben.systemhinweis("Woran arbeiten wir gerade?")


def test_kaputte_powerpoint_stoert_nicht():
    praesentation.ORDNER.mkdir(); (praesentation.ORDNER / "x.pptx").write_bytes(b"kaputt")
    assert "x" in vorhaben.systemhinweis("Wie machen wir mit der Präsentation weiter?")


def test_bankdaten_kommen_nicht_hinein():
    r = vorhaben.werkzeug({"name": "Konto", "stand": "IBAN DE89370400440532013000", "offen": []})
    assert r.startswith("FEHLER") and not vorhaben.liste()


def test_werkzeug_ist_angeschlossen_und_braucht_keine_frage(monkeypatch):
    monkeypatch.setattr(ws, "load_config", lambda: {})
    monkeypatch.setattr(ws.Api, "_frage", lambda *a, **k: pytest.fail("fragt"))
    assert ws.Api()._allowed(vorhaben.NAME, {"name": "x"})
    assert ws.tatpruefung._passt("speichern", vorhaben.NAME)


def test_ganzes_gespraech_bekommt_den_stand(monkeypatch):
    folien("Gnade ist genug", platz=1)
    monkeypatch.setattr(ws, "load_config", lambda: {"use_memory": False})
    assert "Gnade ist genug" in ws.Api()._context({"use_memory": False}, "Wie machen wir mit der Präsentation weiter?", None)

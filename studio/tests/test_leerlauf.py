"""Aufgaben im Leerlauf, Fragen haben Vorrang, unterbrochene Runde geht weiter (25.12.2026, Wunsch des Nutzers)."""
import json
import threading
import time

import leerlauf, wachstum
import pytest


@pytest.fixture(autouse=True)
def frisch(monkeypatch, tmp_path):
    monkeypatch.setattr(leerlauf, "_stand", {"gespraeche": 0, "zuletzt": 0})
    monkeypatch.setattr(wachstum, "DATEI", tmp_path / "w.json")


def test_frei_erst_nach_einer_ruhezeit():
    assert leerlauf.ist_frei()
    with leerlauf.gespraech():
        assert not leerlauf.ist_frei(0)
    assert not leerlauf.ist_frei() and leerlauf.ist_frei(0)


def test_fehler_in_der_antwort_gibt_die_aufgaben_wieder_frei():
    with pytest.raises(ValueError):
        with leerlauf.gespraech():
            raise ValueError
    assert leerlauf.ist_frei(0)


def test_aufgabe_wartet_auf_die_antwort_und_die_antwort_nie_auf_sich():
    ablauf = []

    def arbeit():
        with leerlauf.aufgabe():
            leerlauf.vortritt(0.01); ablauf.append("aufgabe")
    with leerlauf.gespraech():
        t = threading.Thread(target=arbeit); t.start()
        leerlauf.vortritt()                         # im Gespräch selbst: kein Warten
        time.sleep(0.1); ablauf.append("antwort")
    t.join(2)
    assert ablauf == ["antwort", "aufgabe"]


def test_haengende_antwort_blockiert_nicht_ewig(monkeypatch):
    monkeypatch.setattr(leerlauf, "HOECHSTENS_WARTEN", 0.05)
    with leerlauf.gespraech(), leerlauf.aufgabe():
        t = time.time(); leerlauf.vortritt(0.01)
    assert time.time() - t < 1


def test_runde_einmal_am_tag():
    um = lambda s: time.mktime(time.strptime(s, "%d.%m.%Y %H:%M"))
    f = lambda letzte, jetzt: wachstum.runde_faellig({"letzte_runde": um(letzte)}, um(jetzt))
    assert not f("25.12.2026 01:22", "25.12.2026 23:50")
    assert f("25.12.2026 01:22", "26.12.2026 00:05") and f("25.12.2026 01:22", "26.12.2026 14:00")
    assert not f("25.12.2026 23:30", "26.12.2026 00:05")
    assert wachstum.runde_faellig({})


def test_unterbrochene_runde_macht_weiter(monkeypatch):
    import selbsttest
    gelaufen = []
    monkeypatch.setattr(selbsttest, "lauf", lambda: gelaufen.append("selbsttest"))
    for n in ("tagesrueckblick", "skills_nachts", "mitdenken_nachts", "ziele_nachts"):
        monkeypatch.setattr(wachstum, n, lambda seit, n=n: gelaufen.append(n))
    for n in ("neugier", "selbststudium", "erfinder_zeit", "aus_fehlern_lernen", "widersprueche_pruefen", "meinungen_nachdenken",
              "werkzeug_wunsch_nachts", "neue_gehirne", "gehirn_wacht_nachts"):
        monkeypatch.setattr(wachstum, n, lambda n=n: gelaufen.append(n))
    monkeypatch.setattr(wachstum, "_pruefung_faellig", lambda: False)

    class W:
        nachtpruefung = staticmethod(lambda: gelaufen.append("wartung"))
    monkeypatch.setattr(wachstum, "H", {"wartung": W, "dirigent_modelle": None})
    d = wachstum._laden()
    d["offene_runde"] = {"beginn": time.time() - 3600, "schritt": "neugier",
                         "eintrag": {"zeit": "x", "grund": "nachts", "selbsttest": None, "rueckblick": {"gut": []}}}
    wachstum.DATEI.write_text(json.dumps(d), encoding="utf-8")
    assert wachstum.runde_faellig(wachstum._laden())
    e = wachstum.abendrunde()
    assert "selbsttest" not in gelaufen and "tagesrueckblick" not in gelaufen and "neugier" not in gelaufen
    assert gelaufen[0] == "selbststudium" and "wartung" in gelaufen
    assert e["neugier"]["fehler"] and e["rueckblick"] == {"gut": []}
    d = wachstum._laden()
    assert "offene_runde" not in d and len(d["tagebuch"]) == 1 and not wachstum.runde_faellig(d)

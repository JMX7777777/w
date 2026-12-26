"""Kundengespräch: Tonstücke, Belege, Namensschutz, Löschen – mit nachgemachter KI und Spracherkennung (25.12.2026)."""
import json
import time

import numpy as np
import pytest

import kundengespraech as kg
import waechter_modell

ZEILEN = [(0.0, 4.0, "Guten Tag Frau Schneider, schön, dass es klappt."), (5.0, 9.0, "Oft bleibt eine Anfrage liegen und der Kunde ist verärgert."),
          (10.0, 14.0, "Mehr als 400 Euro möchte ich nicht ausgeben."), (15.0, 18.0, "Das macht mein Schwager, der Thomas.")]


@pytest.fixture
def welt(tmp_path, monkeypatch):
    w = {"gesendet": [], "gemeldet": []}

    def frage(m):
        w["gesendet"].append(m[1]["content"])
        if "punkte" in m[1]["content"][:80]:
            return "Hier:\n" + json.dumps({"punkte": [
                {"art": "problem", "text": "Anfragen bleiben liegen.", "beleg": "oft bleibt eine Anfrage liegen"},
                {"art": "problem", "text": "Anfragen bleiben liegen!", "beleg": "oft bleibt eine Anfrage liegen"},
                {"art": "zahl", "text": "Höchstens 900 Euro.", "beleg": "Mehr als 900 Euro möchte ich nicht ausgeben"},
                {"art": "vereinbart", "text": "Er kauft sofort.", "beleg": "ich kaufe das heute noch bei Ihnen"},
                {"art": "schritt", "text": "[PERSON_2] fragen.", "beleg": "Das macht mein Schwager, der [PERSON_2]"}]})
        return json.dumps({"titel": "Anfragen", "kurz": "Für [PERSON_1].", "fragen": ["Wann?"], "ideen": "keine Liste", "auftrag": "Baue für [PERSON_1] eine Liste."})
    monkeypatch.setattr(kg, "ORDNER", tmp_path / "kg")
    monkeypatch.setattr(kg, "H", {"frage": frage, "melden": w["gemeldet"].append})
    monkeypatch.setattr(kg, "ton_lesen", lambda d: np.zeros(16000 * 20, np.float32))
    monkeypatch.setattr(kg, "erkennen", lambda ton, s="": ZEILEN)
    monkeypatch.setattr(waechter_modell, "laden", lambda: True)
    monkeypatch.setattr(waechter_modell, "bereit", lambda: True)
    monkeypatch.setattr(waechter_modell, "finde_personen", lambda t: [(t.index(n), t.index(n) + len(n), n) for n in ("Schneider", "Thomas") if n in t])
    return w


def warten(kid):
    for _ in range(200):
        s = kg.zeigen(kid)
        if s["status"] in ("fertig", "fehler") and kid not in kg._arbeiter:
            return s
        time.sleep(0.05)
    raise AssertionError(s["status"])


def aufnehmen():
    kid = kg.neu("", "gespraech", True)["id"]
    assert kg.stueck(kid, 0, b"abc")["ok"] and kg.fertig(kid, 1)["ok"]
    return kid


def test_ohne_einverstaendnis_keine_aufnahme(welt):
    assert "Einverständnis" in kg.neu("x", "gespraech", False)["error"] and "error" in kg.neu("x", "gespraech", "ja")
    assert not kg.liste()["gespraeche"] and kg.neu("x", "diktat", False)["ok"]


def test_stuecke_doppelt_und_luecke(welt, monkeypatch):
    monkeypatch.setattr(kg, "_los", lambda kid: None)
    kid = kg.neu("x", "diktat", False, "a" * 16)["id"]
    assert kg.stueck(kid, 0, b"eins")["erwartet"] == 1
    assert kg.stueck(kid, 0, b"eins") == {"ok": True, "erwartet": 1}
    assert kg.stueck(kid, 2, b"drei")["error"] and kg.stueck(kid, 1, b"zwei")["erwartet"] == 2
    assert (kg.ORDNER / kid / "ton.bin").read_bytes() == b"einszwei"
    assert kg.neu("x", "diktat", False, kid)["erwartet"] == 2
    assert kg.fertig(kid, 3)["error"] and kg.fertig(kid, 2)["ok"] and kg.stueck(kid, 2, b"x")["error"]
    for boese in ("../../x", "", None, "A" * 16):
        with pytest.raises(ValueError):
            kg.stueck(boese, 0, b"x")


def test_nur_belegte_punkte_und_keine_namen_nach_draussen(welt):
    s = warten(aufnehmen())
    e = s["ergebnis"]
    assert s["status"] == "fertig", s["fehler"]
    assert [p["text"] for p in e["punkte"]] == ["Anfragen bleiben liegen.", "Thomas fragen."] and e["weggelassen"] == 2
    assert e["punkte"][0]["zeit"] == 5 and e["kurz"] == "Für Schneider." and e["ideen"] == []
    assert "Schneider" not in e["auftrag"]
    assert not any(n in t for t in welt["gesendet"] for n in ("Schneider", "Thomas"))
    assert welt["gemeldet"][0]["art"] == "kunde"


def test_ohne_namensschutz_geht_nichts_raus(welt, monkeypatch):
    monkeypatch.setattr(waechter_modell, "laden", lambda: False)
    kid = aufnehmen()
    s = warten(kid)
    assert s["status"] == "fehler" and "Namensschutz" in s["fehler"] and not welt["gesendet"] and len(s["zeilen"]) == 4
    monkeypatch.setattr(waechter_modell, "laden", lambda: True)
    assert kg.nochmal(kid)["ok"] and warten(kid)["status"] == "fertig"


def test_kundenname_aus_dem_titel_wird_geschuetzt(welt, monkeypatch):
    monkeypatch.setattr(kg, "erkennen", lambda ton, s="": ZEILEN + [(20.0, 22.0, "Willkommen bei Holzbau Brinkmann.")])
    kid = kg.neu("Holzbau Brinkmann, Petra", "gespraech", True)["id"]
    kg.stueck(kid, 0, b"abc"); kg.fertig(kid, 1); warten(kid)
    assert welt["gesendet"] and not any("Brinkmann" in t for t in welt["gesendet"])


def test_ton_verschwindet_nach_einer_woche_und_loeschen(welt):
    kid = aufnehmen(); warten(kid)
    ton = kg.ORDNER / kid / "ton.bin"
    kg.alte_toene_weg(time.time() + 6 * 86400); assert ton.exists()
    kg.alte_toene_weg(time.time() + 8 * 86400); assert not ton.exists() and kg.zeigen(kid)["zeilen"]
    assert kg.loeschen(kid)["ok"] and not kg.liste()["gespraeche"]


def test_mitschreiben_schneidet_nur_in_pausen_und_laesst_keinen_ton_aus(welt, monkeypatch):
    gehoert, laenge = [], [60]
    monkeypatch.setattr(kg, "_los", lambda kid: None)
    monkeypatch.setattr(kg, "ton_lesen", lambda d: np.arange(16000 * laenge[0], dtype=np.float32))
    monkeypatch.setattr(kg, "erkennen", lambda ton, s="": gehoert.append((ton[0] / 16000, (ton[-1] + 1) / 16000)) or [(0.0, 1.0, "Satz")])
    monkeypatch.setattr(kg, "letzte_pause", lambda ton: None)
    kid = kg.neu("x", "diktat", False)["id"]; kg.stueck(kid, 0, b"x")
    assert kg._mitschreiben(kid) is False and not gehoert                 # keine Pause -> warten statt mitten im Satz schneiden
    monkeypatch.setattr(kg, "letzte_pause", lambda ton: len(ton) / 16000 - 7)
    kg._mitschreiben(kid); laenge[0] = 130; kg._mitschreiben(kid)
    kg.fertig(kid); assert kg._mitschreiben(kid) is True
    assert gehoert == [(0, 53), (53, 123), (123, 130)]


def test_kurze_stuecke_kommen_zum_nachbarn():
    assert kg.buendeln([(0, 3), (3.5, 3.9), (6, 9), (9.5, 12), (20, 20.3)]) == [(0, 3.9), (6, 9), (9.5, 12), (20, 20.3)]

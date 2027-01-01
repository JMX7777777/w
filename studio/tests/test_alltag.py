"""Alltagsprüfung (01.01.2027): Watson prüft sich an Aufgaben, wie der Nutzer sie wirklich stellt. Alle Daten sind erfunden."""
import json

import pytest

import alltag


@pytest.fixture(autouse=True)
def frisch(monkeypatch, tmp_path):
    monkeypatch.setattr(alltag, "DATEI", tmp_path / "alltag.json")
    monkeypatch.setattr(alltag, "H", {})


def test_etwa_fuenfzig_aufgaben_mit_eindeutigen_namen():
    namen = [a[0] for a in alltag.FEST] + [a["name"] for a in alltag.KI]
    assert len(namen) >= 50 and len(set(namen)) == len(namen)


def test_alle_festen_aufgaben_sind_in_eigenem_datenordner_richtig():
    r = alltag.fest_pruefen()
    assert len(r) == len(alltag.FEST) and [e["name"] for e in r if not e["ok"]] == []


def test_ki_aufgabe_prueft_werkzeug_und_angaben():
    a = {"name": "x", "frage": "f", "werkzeug": "watson__termin_eintragen", "angaben": {"titel": "zahnarzt", "start": "T15:00"}}
    ruf = lambda **k: {"tool_calls": [{"function": {"name": "watson__termin_eintragen", "arguments": json.dumps(k)}}]}
    assert alltag.ki_richtig(a, ruf(titel="Zahnarzt", start="2027-01-07T15:00"))
    assert not alltag.ki_richtig(a, ruf(titel="Zahnarzt", start="2027-01-07T16:00"))
    assert not alltag.ki_richtig(a, {"content": "Ich habe den Termin eingetragen."})       # nur behauptet


def test_ki_aufgabe_prueft_text_und_fremde_zeichen():
    a = {"name": "x", "frage": "f", "muster": "bethlehem"}
    assert alltag.ki_richtig(a, {"content": "Jesus wurde in Bethlehem geboren."})
    assert not alltag.ki_richtig(a, {"content": "In Bethlehem 出生."})
    assert not alltag.ki_richtig(a, {"content": "In Nazareth."})


def test_ki_aufgaben_kommen_in_kleinen_stuecken_der_reihe_nach():
    gefragt = []
    alltag.H["frage"] = lambda m, tools: (gefragt.append(m[-1]["content"]) or {"content": "?"}, "gratis/a")
    alltag.ki_pruefen(4)
    alltag.ki_pruefen(4)
    assert len(set(gefragt)) == 8


def test_ausfall_des_gehirns_zaehlt_nicht_als_falsch():
    def weg(m, tools):
        raise RuntimeError("Zu viele Anfragen")
    alltag.H["frage"] = weg
    r = alltag.ki_pruefen(4)
    assert r["abgebrochen"] and alltag.stand()["gesamt"] == 0


def test_stand_zaehlt_das_letzte_ergebnis_jeder_aufgabe():
    alltag.merken([{"name": "a", "ok": False, "sek": 1}, {"name": "b", "ok": True, "sek": 3}])
    alltag.merken([{"name": "a", "ok": True, "sek": 1}])
    s = alltag.stand()
    assert (s["richtig"], s["gesamt"], s["falsch"]) == (2, 2, [])


def test_rueckschritt_erst_nach_zwei_fehlern_hintereinander():
    for ok in (True, True, False):
        alltag.merken([{"name": "a", "ok": ok, "sek": 1}])
    assert alltag.rueckschritte() == []
    alltag.merken([{"name": "a", "ok": False, "sek": 1}])
    assert [x["name"] for x in alltag.rueckschritte()] == ["a"]


def test_was_nie_ging_ist_kein_rueckschritt():
    for _ in range(3):
        alltag.merken([{"name": "a", "ok": False, "sek": 1}])
    assert alltag.rueckschritte() == [] and alltag.dauerhaft_falsch() == ["a"]


def test_schnellstes_gutes_gehirn_zuerst():
    for i in range(8):
        alltag.merken([{"name": f"k{i}", "ok": True, "sek": 20, "modell": "langsam"}, {"name": f"s{i}", "ok": True, "sek": 2, "modell": "schnell"},
                       {"name": f"f{i}", "ok": i < 4, "sek": 1, "modell": "falsch"}])
    assert alltag.ordnen(["falsch", "langsam", "neu", "schnell"]) == ["schnell", "langsam", "falsch", "neu"]


def test_ohne_genug_erfahrung_bleibt_die_reihenfolge():
    alltag.merken([{"name": "a", "ok": True, "sek": 1, "modell": "z"}])
    assert alltag.ordnen(["b", "z"]) == ["b", "z"]

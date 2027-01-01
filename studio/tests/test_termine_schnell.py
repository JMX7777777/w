"""Einfache Kalender-Fragen beantwortet Watson sofort selbst (31.12.2026: „Was ist am 07 Januar?“ dauerte 55 s)."""
import datetime
import json

import pytest

import termine

JETZT = datetime.datetime(2026, 12, 31, 22, 7)          # Donnerstag
TAG = lambda j, m, t: datetime.date(j, m, t)


class Hub:
    def __init__(self, events=(), antwort=None):
        self.servers, self.a, self.events, self.antwort = {termine.SERVER: {"session": object()}}, [], list(events), antwort

    def call(self, name, args, frage=None):
        self.a.append((name, args))
        return self.antwort or json.dumps({"events": self.events})


@pytest.mark.parametrize("frage, von, bis", [
    ("Was ist am 07 Januar?", TAG(2027, 1, 7), TAG(2027, 1, 8)),
    ("Welche Termine habe ich am 7. Januar?", TAG(2027, 1, 7), TAG(2027, 1, 8)),
    ("Was steht am 07.01.2027 an?", TAG(2027, 1, 7), TAG(2027, 1, 8)),
    ("Watson, was habe ich morgen?", TAG(2027, 1, 1), TAG(2027, 1, 2)),
    ("Was steht heute in meinem Kalender?", TAG(2026, 12, 31), TAG(2027, 1, 1)),
    ("Zeig mir meine Termine für übermorgen", TAG(2027, 1, 2), TAG(2027, 1, 3)),
    ("Was habe ich am Montag für Termine?", TAG(2027, 1, 4), TAG(2027, 1, 5)),
    ("Welche Termine habe ich diese Woche?", TAG(2026, 12, 31), TAG(2027, 1, 4)),
    ("Welche Termine habe ich nächste Woche?", TAG(2027, 1, 4), TAG(2027, 1, 11)),
    ("Habe ich am 31. Dezember Termine?", TAG(2026, 12, 31), TAG(2027, 1, 1))])
def test_kalenderfragen(frage, von, bis):
    assert termine.zeitraum(frage, JETZT)[:2] == (von, bis)


@pytest.mark.parametrize("frage", [
    "Trag morgen um 15 Uhr Zahnarzt ein", "Was ist am 31. Oktober 1517 passiert?", "Was ist heute für ein Tag?", "Wie wird das Wetter morgen?",
    "Lösche meine Termine morgen", "Welche Termine habe ich?", "Was ist morgen besser, Bus oder Bahn?", "Was ist am 31. Februar?", "",
    "Verschieb den Termin am 7. Januar", "Kannst du mir ein Test Termin machen auf 01 Januar 2027 12:00 h", "Habe ich morgen Termine und wie wird das Wetter?"])
def test_alles_andere_macht_das_gehirn(frage):
    assert termine.zeitraum(frage, JETZT) is None


V = {"summary": "Techniker", "start": {"dateTime": "2027-01-07T11:00:00+01:00"}, "end": {"dateTime": "2027-01-07T14:00:00+01:00"}, "location": "Zuhause"}
F = {"summary": "Ferien", "start": {"date": "2026-12-23"}, "end": {"date": "2027-01-10"}}


def test_antwort():
    h = Hub([F, V])
    t = termine.schnellantwort("Was ist am 07 Januar?", h, JETZT)
    assert "Donnerstag, 7. Januar 2027" in t and "**11:00 bis 14:00 Uhr:** Techniker (Zuhause)" in t
    assert t.index("Techniker") < t.index("Ferien") and "9. Januar" in t          # Google zählt den letzten Tag nicht mit
    assert h.a[0][1]["startTime"] == "2027-01-07T00:00:00" and h.a[0][1]["endTime"] == "2027-01-08T00:00:00"


def test_woche_nach_tagen():
    t = termine.schnellantwort("Welche Termine habe ich nächste Woche?", Hub([V]), JETZT)
    assert "Do, 07.01." in t and "Techniker" in t


def test_nichts_eingetragen():
    assert "keine Termine" in termine.schnellantwort("Habe ich morgen Termine?", Hub(), JETZT)
    assert termine.schnellantwort("Was ist am 24. Dezember?", Hub(), JETZT) is None      # vielleicht ist der Feiertag gemeint


def test_klappt_es_nicht_uebernimmt_das_gehirn():
    assert termine.schnellantwort("Habe ich morgen Termine?", Hub(antwort="FEHLER: x"), JETZT) is None
    h = Hub()
    h.servers = {}
    assert termine.schnellantwort("Habe ich morgen Termine?", h, JETZT) is None and not h.a


def test_im_gespraech_ohne_gehirn(monkeypatch):
    import watson_studio as ws
    monkeypatch.setattr(ws.HUB, "servers", {termine.SERVER: {"session": object()}})
    monkeypatch.setattr(ws.HUB, "call", lambda *a, **k: json.dumps({"events": []}))
    monkeypatch.setattr(ws, "load_config", lambda: {"api_key": "k", "model": "x", "charakter": {}})
    monkeypatch.setattr(ws.vertrauen, "stufe", lambda c: 2)
    monkeypatch.setattr(ws, "protokoll", lambda *a: None)
    monkeypatch.setattr(ws, "brain_message", lambda *a, **k: pytest.fail("kein Gehirn nötig"))
    gespeichert = []
    monkeypatch.setattr(ws.MEM, "new_chat", lambda *a: 1)
    monkeypatch.setattr(ws.MEM, "add_message", lambda *a, **k: gespeichert.append(a) or len(gespeichert))
    r = ws.Api()._chat({"text": "Habe ich morgen Termine?", "von_handy": True})
    assert "keine Termine" in r["text"] and r["model"] == "laptop/kalender" and len(gespeichert) == 2

"""Ein ganzes Gespräch: „Setz mir den Termin in den Kalender“ – mit vorgespieltem Gehirn, sonst echter Ablauf."""
import datetime
import json
import types

import pytest

import termine
import watson_studio as ws

TAG = (datetime.date.today() + datetime.timedelta(days=7)).isoformat()
ARGS = {"titel": "Techniker", "start": TAG + "T11:00", "ende": TAG + "T14:00", "erinnerung_minuten": 60}


@pytest.fixture
def spiel(monkeypatch):
    gesehen = {"protokoll": [], "fragen": [], "werkzeuge": [], "google": []}

    def gehirn(model, msgs, key, tools, **k):
        gesehen["werkzeuge"] = [t["function"]["name"] for t in tools]
        gesehen["system"] = msgs[0]["content"]
        letzte = msgs[-1]
        if letzte["role"] == "tool":
            gesehen["ergebnis"] = letzte["content"]
            return {"content": gesehen.get("antwort", "Erledigt, schau bitte unten.")}, model
        if len(msgs) > 2:
            return {"content": "Der Termin ist nur vorbereitet."}, model
        return {"content": "", "tool_calls": [{"id": "1", "function": {"name": termine.NAME, "arguments": json.dumps(ARGS)}}]}, model
    monkeypatch.setattr(ws, "brain_message", gehirn)
    monkeypatch.setattr(ws, "protokoll", lambda n, a, r: gesehen["protokoll"].append(n))
    monkeypatch.setattr(ws.vertrauen, "stufe", lambda c: 2)
    monkeypatch.setattr(ws.vertrauen, "schritt", lambda *a: None)
    monkeypatch.setattr(ws.vertrauen, "nicht_erlaubt", lambda *a: None)
    monkeypatch.setattr(ws.tatpruefung, "merken", lambda *a: None)
    monkeypatch.setattr(ws.tatpruefung, "_protokoll_belegt", lambda *a, **k: False)
    monkeypatch.setattr(ws.fehlerbuch, "eintragen", lambda *a, **k: None)
    monkeypatch.setattr(ws, "live", lambda *a, **k: None)
    monkeypatch.setattr(ws.HUB, "servers", {})
    api = ws.Api()
    monkeypatch.setattr(api, "_frage", lambda titel, text, **k: gesehen["fragen"].append((titel, text)) or gesehen.get("ja", True))

    def los():
        return api._ask_tools("test/gehirn", [{"role": "system", "content": "Du bist Watson."},
                                              {"role": "user", "content": "Setz mir den Techniker-Termin in den Kalender"}], "k")

    def verbinde():
        ws.HUB.servers[termine.SERVER] = {"session": object(), "tools": [], "error": "", "trusted": False, "safe_tools": set(),
                                          "stack": None, "disabled": False, "katalog": None, "beschreibung": ""}
        monkeypatch.setattr(ws.HUB, "call", lambda n, a, frage=None: gesehen["google"].append((n, a)) or "{}")
    return types.SimpleNamespace(g=gesehen, los=los, verbinde=verbinde)


def test_ohne_verbindung_steht_der_link_unter_der_antwort(spiel):
    text, _, log = spiel.los()
    assert termine.NAME in spiel.g["werkzeuge"] and "„Verbinden“" in spiel.g["system"]
    assert "](https://calendar.google.com/calendar/render?action=TEMPLATE" in text and "Techniker" in text
    assert not spiel.g["fragen"] and spiel.g["protokoll"] == [termine.VORBEREITET]


def test_ohne_verbindung_wird_eine_falsche_zusage_nicht_geglaubt(spiel):
    spiel.g["antwort"] = "Ich habe den Termin eingetragen."
    text, _, log = spiel.los()
    assert any("Tat-Prüfung" in x for x in log) and "https://calendar.google.com" in text


def test_mit_verbindung_fragt_watson_kurz_und_traegt_ein(spiel):
    spiel.verbinde()
    spiel.g["antwort"] = "Ich habe den Termin eingetragen."
    text, _, log = spiel.los()
    assert text == "Ich habe den Termin eingetragen."
    assert len(spiel.g["fragen"]) == 1 and "11:00 bis 14:00 Uhr" in spiel.g["fragen"][0][1]
    n, a = spiel.g["google"][0]
    assert n == "google-kalender__create_event" and a["summary"] == "Techniker"
    assert spiel.g["protokoll"] == [termine.NAME]


def test_nein_heisst_nein(spiel):
    spiel.verbinde()
    spiel.g["ja"] = False
    spiel.los()
    assert not spiel.g["google"]

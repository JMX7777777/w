"""Termine eintragen (31.12.2026): mit Google-Verbindung direkt, sonst als fertig ausgefüllter Link."""
import datetime
import types
from urllib.parse import parse_qs, urlsplit

import termine

JETZT = datetime.datetime(2026, 12, 31, 14, 0)


class Hub:
    def __init__(self, antwort="{}"):
        self.aufrufe, self.antwort = [], antwort
        self.servers = {termine.SERVER: {"session": object(), "tools": [types.SimpleNamespace(name="create_event")]}}

    def call(self, name, args, frage=None):
        self.aufrufe.append((name, args))
        return self.antwort


def test_ohne_verbindung_gibt_es_einen_ausgefuellten_link():
    r = termine.eintragen({"titel": "Zahnarzt (Kontrolle) & Röntgen", "start": "2027-01-05T15:00", "ort": "Markt 1"}, None, JETZT)
    assert r["eingetragen"] is False
    u = urlsplit(r["link"])
    assert (u.scheme, u.netloc) == ("https", "calendar.google.com")
    q = parse_qs(u.query)
    assert q["action"] == ["TEMPLATE"] and q["text"] == ["Zahnarzt (Kontrolle) & Röntgen"]
    assert q["dates"] == ["20270105T150000/20270105T160000"] and q["location"] == ["Markt 1"]
    assert not set(r["link"]) & set("() ")          # sonst bricht der Link in der Antwort


def test_ganztags_endet_am_naechsten_tag():
    r = termine.eintragen({"titel": "Freizeit", "start": "2027-07-01", "ende": "2027-07-03"}, None, JETZT)
    assert parse_qs(urlsplit(r["link"]).query)["dates"] == ["20270701/20270704"]


def test_mit_verbindung_wird_wirklich_eingetragen():
    h = Hub()
    r = termine.eintragen({"titel": "Probe", "start": "2027-01-05T19:30:00+01:00", "ende": "2027-01-05T21:00"}, h, JETZT)
    assert r["eingetragen"] is True and "link" not in r
    name, a = h.aufrufe[0]
    assert name == termine.SERVER + "__create_event"
    assert a["summary"] == "Probe" and a["startTime"] == "2027-01-05T19:30:00" and a["endTime"] == "2027-01-05T21:00:00"
    assert "attendees" not in a and "attendeeEmails" not in a


def test_erinnerung():
    h = Hub()
    a = {"titel": "Techniker", "start": "2027-01-07T11:00", "ende": "2027-01-07T14:00", "erinnerung_minuten": 60}
    termine.eintragen(a, h, JETZT)
    assert h.aufrufe[0][1]["overrideReminders"] == [{"method": "popup", "minutes": 60}]
    assert "Erinnerung" in termine.eintragen(a, None, JETZT)["text"]
    assert termine.beschreibung(a, JETZT) == "Techniker\nDo, 07.01.2027, 11:00 bis 14:00 Uhr\n⏰ Erinnerung 60 Minuten vorher"


def test_ganztags_mit_verbindung():
    h = Hub()
    termine.eintragen({"titel": "Urlaub", "start": "2027-02-01"}, h, JETZT)
    a = h.aufrufe[0][1]
    assert a["allDay"] is True and a["startTime"][:10] == "2027-02-01" and a["endTime"][:10] == "2027-02-02"


def test_scheitert_google_gibt_es_trotzdem_den_link_und_keine_falsche_zusage():
    r = termine.eintragen({"titel": "Probe", "start": "2027-01-05T19:30"}, Hub("FEHLER: 403"), JETZT)
    assert r["eingetragen"] is False and r["link"] and "NICHT" in r["text"]


def test_falsche_angaben_werden_abgelehnt():
    for a in ({"titel": "", "start": "2027-01-05T10:00"}, {"titel": "x", "start": "morgen"},
              {"titel": "x", "start": "2026-01-05T10:00"},
              {"titel": "x", "start": "2027-01-05T10:00", "ende": "2027-01-05T09:00"}):
        r = termine.eintragen(a, None, JETZT)
        assert r["text"].startswith("FEHLER") and "link" not in r


def test_link_kommt_immer_beim_nutzer_an():
    t = [{"name": "x", "ok": True, "link": "https://calendar.google.com/a"}]
    assert "](https://calendar.google.com/a)" in termine.links_anhaengen("Bitte schön.", t)
    assert termine.links_anhaengen("Hier: https://calendar.google.com/a", t).count("https://calendar.google.com/a") == 1


def test_termine_lesen_aus_google():
    h = Hub('{"events":[{"summary":"Gebet","start":{"dateTime":"2027-01-01T18:00:00+01:00"},"location":"Saal"},'
            '{"summary":"Neujahr","start":{"date":"2027-01-01"}}]}')
    r = termine.lesen(h, 7, JETZT)
    assert r["quelle"] == "Google Kalender"
    assert r["termine"][0] == {"titel": "Gebet", "start": "2027-01-01T18:00:00+01:00", "ort": "Saal"}
    assert r["termine"][1]["start"] == "2027-01-01"
    assert termine.lesen(Hub("FEHLER: x"), 7, JETZT) is None and termine.lesen(None, 7, JETZT) is None


def test_tatpruefung_nur_vorbereitet_ist_nicht_eingetragen(monkeypatch):
    import tatpruefung
    monkeypatch.setattr(tatpruefung, "_protokoll_belegt", lambda *a, **k: False)
    satz = "Ich habe den Termin eingetragen."
    assert tatpruefung.pruefen(satz, [{"name": termine.VORBEREITET, "ok": True}])["falsch"]
    assert not tatpruefung.pruefen(satz, [{"name": termine.NAME, "ok": True}])["falsch"]

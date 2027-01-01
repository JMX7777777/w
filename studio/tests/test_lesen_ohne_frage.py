"""„orderBy“ (sortieren) enthält „order“ (bestellen): bloßes Nachsehen im Kalender galt als Kauf (31.12.2026)."""
import pytest

import watson_studio as ws


@pytest.fixture
def gefragt(monkeypatch):
    fragen = []
    monkeypatch.setattr(ws, "load_config", lambda: {})
    monkeypatch.setattr(ws.vertrauen, "stufe", lambda c: 2)
    monkeypatch.setattr(ws.HUB, "find", lambda n, a=None: ("google-kalender", n.split("__")[1], {"trusted": False, "safe_tools": ["list_events"]}))
    monkeypatch.setattr(ws.Api, "_frage", lambda self, titel, *a, **k: fragen.append(titel) or False)
    return fragen


def test_kalender_lesen_mit_sortierung_fragt_nicht(gefragt):
    assert ws.Api()._allowed("google-kalender__list_events", {"startTime": "2027-01-06T00:00:00", "orderBy": "startTime"}) is True
    assert gefragt == []


@pytest.mark.parametrize("name, args", [
    ("shop__create_order", {"artikel": "Buch"}), ("shop__los", {"aktion": "order"}), ("shop__los", {"order": "Buch"}),
    ("google-kalender__delete_event", {"eventId": "1", "orderBy": "startTime"}), ("mail__los", {"orderBy": "send"})])
def test_echte_grenzen_fragen_weiter(gefragt, name, args):
    assert ws.Api()._allowed(name, args) is False
    assert "Wichtiger Schritt" in gefragt[0]

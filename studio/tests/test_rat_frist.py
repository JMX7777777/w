"""Gehirn-Rat darf Walter nicht aufhalten (18.12.2026: 13 s bis 4 min Warten, weil Gratis-Gehirne hingen)."""
import time

import watson_studio as ws


def _api(monkeypatch, langsam=3.0):
    def frage(m, messages, key):
        if m == "langsam":
            time.sleep(langsam)
        return "Antwort von " + m, m
    monkeypatch.setattr(ws, "ask_brain", frage)
    api = ws.Api.__new__(ws.Api)
    monkeypatch.setattr(api, "_council_pool", lambda cfg, n: [("schnell", 0), ("langsam", 0)], raising=False)
    return api


def test_rat_wartet_nicht_auf_langsame_gehirne(monkeypatch):
    api = _api(monkeypatch)
    monkeypatch.setattr(ws, "RAT_FRIST", 0.5)
    t = time.time()
    antworten, gefragt = api._council({"api_key": ""}, [], 2)
    assert time.time() - t < 1.5
    assert antworten == [("schnell", "Antwort von schnell")] and gefragt == 2


def test_rat_nimmt_alle_wenn_sie_rechtzeitig_kommen(monkeypatch):
    api = _api(monkeypatch, langsam=0.1)
    monkeypatch.setattr(ws, "RAT_FRIST", 2)
    antworten, _ = api._council({"api_key": ""}, [], 2)
    assert len(antworten) == 2


def test_im_gespraech_kein_rat():
    assert ws.rat_anzahl_fuer({"rat_anzahl": 2}, {"strom_id": "handy-1"}) == 0
    assert ws.rat_anzahl_fuer({"rat_anzahl": 2}, {}) == 2
    assert ws.rat_anzahl_fuer({"rat_anzahl": 2}, {"rat_anzahl": 3}) == 3

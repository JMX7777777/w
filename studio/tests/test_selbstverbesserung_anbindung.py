"""Selbst-Verbesserung angebunden: Abendrunde, Handy, ehrliche Tat-Prüfung, Selbst-Beobachtung."""
import inspect
import time

import handy
import herzschlag
import selbstverbesserung as sv
import tatpruefung
import wachstum


def test_dauerarbeit_hat_selbstverbesserung():
    import dauerarbeit
    a = {x.name: x for x in dauerarbeit.standard(wachstum, lambda: None)}
    assert a["reparieren"].claude and a["reparieren"].netzteil
    assert '"selbstverbesserung"' not in inspect.getsource(wachstum.abendrunde)      # sonst liefe sie doppelt


class FakeApi:
    def __init__(self):
        self.aufrufe = []

    def selbst_liste(self):
        return {"eintraege": [{"nr": 1, "titel": "t", "status": "eingebaut"}]}

    def selbst_rueckgaengig(self, nr):
        self.aufrufe.append(("rueckgaengig", nr)); return {"ok": True}

    def selbst_erlauben(self, nr):
        self.aufrufe.append(("erlauben", nr)); return {"ok": True}


def _handler(monkeypatch, erhoeht):
    api = FakeApi()
    monkeypatch.setitem(handy.H, "api", api)
    h = handy.Handler.__new__(handy.Handler)
    h._erhoeht = lambda: erhoeht
    return h, api


def test_handy_liste_und_rueckgaengig(monkeypatch):
    h, api = _handler(monkeypatch, False)
    assert h._handy_aktion("selbst_liste", {})["eintraege"][0]["nr"] == 1
    assert h._handy_aktion("selbst_rueckgaengig", {"nr": 1}) == {"ok": True}
    assert api.aufrufe == [("rueckgaengig", 1)]


def test_erlauben_braucht_fingerabdruck(monkeypatch):
    h, api = _handler(monkeypatch, False)
    r = h._handy_aktion("selbst_erlauben", {"nr": 2})
    assert r.get("bestaetigen") is True and not api.aufrufe
    h, api = _handler(monkeypatch, True)
    monkeypatch.setattr(handy, "sicherheit_log", lambda text: None)
    assert h._handy_aktion("selbst_erlauben", {"nr": 2}) == {"ok": True} and api.aufrufe == [("erlauben", 2)]


def test_tatpruefung_glaubt_belegte_selbstaenderung(monkeypatch, tmp_path):
    satz = "Ich habe heute Nacht mein Programm verbessert."
    monkeypatch.setattr(sv, "H", {"daten": tmp_path})
    assert tatpruefung.pruefen(satz, [])["falsch"]                       # nichts eingebaut -> geflunkert
    sv._speichern({"naechste": 2, "versuche": {}, "jagd": {},
                   "eintraege": [{"nr": 1, "zeit": time.time() - 3600, "status": "eingebaut"}]})
    assert not tatpruefung.pruefen(satz, [])["falsch"]


def test_haengender_auftrag_wird_gemeldet(monkeypatch):
    gemeldet = []

    class A:
        @staticmethod
        def alle(nur_offene=False):
            return [{"id": "a1", "titel": "Deep Research", "status": "läuft", "gestartet": time.time() - 35 * 60}]
    monkeypatch.setattr(herzschlag, "H", {"auftraege": A, "fehler_melden": lambda ort, exc=None, text="":
                                          gemeldet.append((ort, text))})
    d = {}
    herzschlag.pruef_auftraege(d)
    herzschlag.pruef_auftraege(d)
    assert gemeldet == [("Hängender Auftrag", "Deep Research läuft seit 35 Min.")]


def test_leere_antwort_wird_gemeldet(monkeypatch):
    import watson_studio as ws
    gemeldet = []
    monkeypatch.setattr(ws, "fehler_melden", lambda ort, exc=None, text="": gemeldet.append((ort, text)))

    class Fake:
        def _chat(self, payload):
            return {"text": "  ", "chat_id": "c1"}
    ws.Api.chat(Fake(), {"text": "Wie spät ist es?"})
    assert gemeldet and gemeldet[0][0] == "Leere Antwort" and "Wie spät" in gemeldet[0][1]


def test_morgenbericht_im_herzschlag(monkeypatch, tmp_path):
    monkeypatch.setattr(sv, "H", {"daten": tmp_path})
    sv._speichern({"naechste": 3, "versuche": {}, "jagd": {}, "eintraege": [
        {"nr": 1, "zeit": time.time() - 600, "status": "eingebaut", "titel": "Fehler in stimme.py",
         "erklaerung": "Vorlesen stürzt nicht mehr ab."},
        {"nr": 2, "zeit": time.time() - 500, "status": "wartet_auf_ja", "titel": "Wächter", "erklaerung": "",
         "gruende": ["ändert deinen Schutz"]}]})
    b = herzschlag.pruef_selbstverbesserung({})
    text = " ".join(x["text"] for x in b)
    assert "Vorlesen stürzt nicht mehr ab." in text and "Wächter" in text and "Verbesserungen" in text

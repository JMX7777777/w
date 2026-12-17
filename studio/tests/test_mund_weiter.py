"""Mund.weiter: Sätze an das laufende Sprechen anhängen, in der richtigen Reihenfolge (17.12.2026)."""
import threading
import time

import stimme


class FakeSd:
    def __init__(self):
        self.gespielt = []
    def play(self, audio, rate): self.gespielt.append(audio)
    def wait(self): time.sleep(0.01)
    def stop(self): pass


def _mund(monkeypatch):
    sd = FakeSd()
    monkeypatch.setattr(stimme, "sd", sd)
    m = stimme.Mund()
    m._synth = lambda s, v: (s, 16000)
    m._stuecke = lambda t, v: [x for x in t.split("|") if x]
    return m, sd


def _warte(bedingung, sek=3):
    ende = time.time() + sek
    while time.time() < ende and not bedingung():
        time.sleep(0.01)
    return bedingung()


def test_saetze_kommen_der_reihe_nach_und_fertig_meldet_einmal(monkeypatch):
    m, sd = _mund(monkeypatch)
    fertig = threading.Event()
    m.weiter("A|B", anfang=True)
    m.weiter("C")
    m.weiter("D", ende=True, on_done=fertig.set)
    assert _warte(fertig.is_set)
    assert sd.gespielt == ["A", "B", "C", "D"]
    assert not m.speaking.is_set()


def test_zwischen_den_saetzen_bleibt_sprechen_an(monkeypatch):
    m, sd = _mund(monkeypatch)
    m.weiter("A", anfang=True)
    assert _warte(lambda: sd.gespielt == ["A"])
    time.sleep(0.05)
    assert m.speaking.is_set()                       # Mikro im Gesprächsmodus hört noch nicht wieder zu
    m.weiter("", ende=True)
    assert _warte(lambda: not m.speaking.is_set())


def test_unterbrochen_kommt_nichts_mehr(monkeypatch):
    m, sd = _mund(monkeypatch)
    m.weiter("A", anfang=True)
    _warte(lambda: sd.gespielt == ["A"])
    m.stop()                                         # Nutzer unterbricht
    fertig = threading.Event()
    m.weiter("B", ende=True, on_done=fertig.set)
    assert _warte(fertig.is_set)                     # fertig wird trotzdem gemeldet (Gespräch geht weiter)
    time.sleep(0.05)
    assert sd.gespielt == ["A"]

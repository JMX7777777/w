"""Laptop vom Handy neu starten (25.12.2026): nur mit Fingerabdruck; Windows meldet danach selbst an und sperrt (ARSO)."""
import handy
import neustart


def _handler(monkeypatch, erhoeht):
    monkeypatch.setitem(handy.H, "api", object())
    h = handy.Handler.__new__(handy.Handler)
    h._erhoeht = lambda: erhoeht
    return h


def test_neustart_nur_mit_fingerabdruck(monkeypatch):
    aufrufe = []
    monkeypatch.setattr(neustart, "_ausfuehren", lambda befehl: aufrufe.append(befehl))
    h = _handler(monkeypatch, False)
    r = h._heikel("laptop_neustart", {})
    assert r.get("bestaetigen") and aufrufe == []


def test_neustart_startet_mit_automatischer_anmeldung(monkeypatch):
    aufrufe, log = [], []
    monkeypatch.setattr(neustart, "_ausfuehren", lambda befehl: aufrufe.append(befehl))
    monkeypatch.setattr(handy, "sicherheit_log", lambda t: log.append(t))
    h = _handler(monkeypatch, True)
    assert h._heikel("laptop_neustart", {})["ok"] is True
    befehl = aufrufe[0]
    # /g = Neustart mit automatischer Anmeldung; /sg würde nur herunterfahren (shutdown /?)
    assert befehl[0].lower().endswith("shutdown.exe") and "/g" in befehl and "/sg" not in befehl and "/t" in befehl
    assert int(befehl[befehl.index("/t") + 1]) >= 10           # Antwort ans Handy muss noch rausgehen
    assert any("neu gestartet" in z for z in log)


def test_status_auto_anmeldung(monkeypatch):
    monkeypatch.setattr(neustart, "_optout", lambda: 0)
    assert neustart.status()["auto_anmeldung"] is True
    monkeypatch.setattr(neustart, "_optout", lambda: 1)
    assert neustart.status()["auto_anmeldung"] is False
    monkeypatch.setattr(neustart, "_optout", lambda: None)
    assert neustart.status()["auto_anmeldung"] is None


def test_status_ueber_handy(monkeypatch):
    monkeypatch.setattr(neustart, "_optout", lambda: 0)
    h = _handler(monkeypatch, True)
    assert h._heikel("neustart_status", {})["auto_anmeldung"] is True


def test_seite_hat_neustart_knopf():
    from pathlib import Path
    html = (Path(handy.__file__).parent / "handy.html").read_text(encoding="utf-8")
    assert 'id="sNeustart"' in html and '"laptop_neustart"' in html


def test_sid_nutzt_windows_whoami(monkeypatch):
    # Git-Bash bringt ein eigenes „whoami“ ohne /user mit (Fund 25.12.2026) -> immer das aus System32
    gesehen = []
    class R:
        returncode, stdout = 0, '"pc\\\\jim","S-1-5-21-1-2-3-1001"\n'
    monkeypatch.setattr(neustart.subprocess, "run", lambda befehl, **k: gesehen.append(befehl) or R())
    assert neustart._sid() == "S-1-5-21-1-2-3-1001"
    assert gesehen[0][0].lower().endswith(r"system32\whoami.exe")

"""Eigenes Gehirn auf dem Laptop (Ollama): Kennung, Bereitschaft, Antwort mit Werkzeugen, Notfall-Reihenfolge."""
import json

import lokales_gehirn as lg


class _Antwort:
    def __init__(self, daten):
        self._b = json.dumps(daten).encode("utf-8")

    def read(self):
        return self._b

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_kennung():
    assert lg.ist_lokal("lokal/qwen3.5:9b") and not lg.ist_lokal("claude-code/sonnet")
    assert lg.modell_id("qwen3.5:9b") == "lokal/qwen3.5:9b"


def test_bereit_nur_wenn_modell_geladen(monkeypatch):
    monkeypatch.setattr(lg, "_holen", lambda pfad, daten=None, timeout=5: {"models": [{"name": "qwen3.5:9b"}]})
    assert lg.bereit({"lokales_modell": "qwen3.5:9b"}) is True
    assert lg.bereit({"lokales_modell": "gemma4:12b"}) is False


def test_bereit_falsch_wenn_ollama_aus(monkeypatch):
    def aus(*a, **k):
        raise OSError("verbindung abgelehnt")
    monkeypatch.setattr(lg, "_holen", aus)
    assert lg.bereit({}) is False


def test_nachricht_mit_werkzeug(monkeypatch):
    gesendet = {}

    def holen(pfad, daten=None, timeout=5):
        gesendet.update(pfad=pfad, daten=daten)
        return {"choices": [{"message": {"role": "assistant", "content": "", "tool_calls": [
            {"id": "1", "type": "function", "function": {"name": "watson__uhr", "arguments": "{}"}}]}}]}
    monkeypatch.setattr(lg, "_holen", holen)
    msg, used = lg.nachricht("lokal/qwen3.5:9b", [{"role": "user", "content": "Wie spät?"}],
                             [{"type": "function", "function": {"name": "watson__uhr"}}], 60)
    assert gesendet["pfad"] == "/v1/chat/completions"
    assert gesendet["daten"]["model"] == "qwen3.5:9b" and gesendet["daten"]["tools"]
    assert gesendet["daten"]["reasoning_effort"] == "none"      # ohne Nachdenk-Phase: 13 s statt 87 s (gemessen)
    assert msg["tool_calls"][0]["function"]["name"] == "watson__uhr" and used == "lokal/qwen3.5:9b"


def test_nachricht_fehler_ist_verstaendlich(monkeypatch):
    def aus(*a, **k):
        raise OSError("abgelehnt")
    monkeypatch.setattr(lg, "_holen", aus)
    try:
        lg.nachricht("lokal/qwen3.5:9b", [{"role": "user", "content": "x"}], None, 60)
    except RuntimeError as e:
        assert str(e).startswith("Eigenes Gehirn:")
    else:
        raise AssertionError("kein Fehler")


def test_notfall_haengt_hinten_an(monkeypatch):
    monkeypatch.setattr(lg, "bereit", lambda cfg=None: True)
    assert lg.mit_notfall(["a", "b"], {"lokales_modell": "qwen3.5:9b"}) == ["a", "b", "lokal/qwen3.5:9b"]
    assert lg.mit_notfall(["lokal/qwen3.5:9b"], {}) == ["lokal/qwen3.5:9b"]
    monkeypatch.setattr(lg, "bereit", lambda cfg=None: False)
    assert lg.mit_notfall(["a"], {}) == ["a"]


def test_walter_kennt_das_eigene_gehirn():
    import watson_studio as ws
    assert ws.is_free_model("lokal/qwen3.5:9b")
    import inspect
    roh = inspect.getsource(ws._brain_message_roh)
    assert "lokales_gehirn.ist_lokal" in roh
    assert "lokales_gehirn.mit_notfall" in inspect.getsource(ws.Api._ask_tools)
    assert "lokales_gehirn.mit_notfall" in inspect.getsource(ws.gehirn_frage)
    assert "lokales_gehirn.mit_notfall" in inspect.getsource(ws.Api._ask)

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


# ---------- Stufe 2: selbst messen, Einfaches zuerst selbst ----------
def test_einfach_erkennt_kurze_fragen_ohne_werkzeug():
    assert lg.einfach("Wie geht es dir?")
    assert lg.einfach("Was ist 17 mal 23?")
    assert lg.einfach("Erklär mir kurz, was ein Regenbogen ist.")
    assert lg.einfach("Wer hat Goliath besiegt?") and lg.einfach("In welcher Stadt wurde Jesus geboren?")
    for t in ["Such im Internet nach Ferienwohnungen", "Wie wird das Wetter morgen?", "https://youtu.be/x fass zusammen",
              "Öffne meine Datei Rechnung.pdf", "Schreib eine Mail an Anna", "Was sind die neuesten Nachrichten?",
              "x" * 400, "Starte eine Deep Research über Solaranlagen", "Erinnere mich morgen an den Arzt",
              "Wie spät ist es in Tokio?", "Welcher Wochentag ist heute?", "Was kostet Gold derzeit?",
              "Was sagt die Bibel über Vergebung?", "Warum lässt Gott Leid zu?", "Was bedeutet Gnade?",
              "Soll ich meinem Bruder vergeben?", "Ist Lügen eine Sünde?"]:
        assert not lg.einfach(t), t


def _richtig(model, messages, tools=None, timeout=300):
    frage = messages[-1]["content"]
    for a in lg.AUFGABEN:
        if a["frage"] == frage:
            return a["muster"], model
    raise AssertionError(frage)


def test_eichen_alles_richtig(tmp_path, monkeypatch):
    monkeypatch.setattr(lg, "nachricht", _richtig)
    r = lg.eichen(tmp_path / "eigenes_gehirn.json", {"lokales_modell": "qwen3.5:9b"})
    assert r["kategorien"]["gespraech"]["quote"] == 1.0 and r["bestanden"] == len(lg.AUFGABEN)
    assert lg.ergebnis(tmp_path / "eigenes_gehirn.json")["modell"] == "qwen3.5:9b"


def test_eichen_falsches_werkzeug_senkt_quote(tmp_path, monkeypatch):
    def falsch(model, messages, tools=None, timeout=300):
        if tools:
            return {"role": "assistant", "content": "Keine Ahnung."}, model
        return _richtig(model, messages, tools, timeout)
    monkeypatch.setattr(lg, "nachricht", falsch)
    r = lg.eichen(tmp_path / "e.json", {})
    assert r["kategorien"]["werkzeuge"]["quote"] < 1.0 and r["kategorien"]["gespraech"]["quote"] == 1.0


def test_eichen_haelt_fehler_aus(tmp_path, monkeypatch):
    def kaputt(*a, **k):
        raise RuntimeError("Eigenes Gehirn: antwortet nicht")
    monkeypatch.setattr(lg, "nachricht", kaputt)
    r = lg.eichen(tmp_path / "e.json", {})
    assert r["bestanden"] == 0


def test_zuerst_erlaubt(monkeypatch):
    gut = {"kategorien": {"gespraech": {"quote": 0.9, "sekunden": 9}}}
    monkeypatch.setattr(lg, "geladen", lambda cfg=None: True)
    assert lg.zuerst_erlaubt({}, gut) is True
    assert lg.zuerst_erlaubt({"lokal_zuerst": False}, gut) is False
    assert lg.zuerst_erlaubt({}, {"kategorien": {"gespraech": {"quote": 0.6, "sekunden": 9}}}) is False
    assert lg.zuerst_erlaubt({}, {"kategorien": {"gespraech": {"quote": 0.9, "sekunden": 60}}}) is False
    assert lg.zuerst_erlaubt({}, None) is False
    monkeypatch.setattr(lg, "geladen", lambda cfg=None: False)
    assert lg.zuerst_erlaubt({}, gut) is False


def test_walter_fragt_einfaches_zuerst_selbst():
    import inspect
    import watson_studio as ws
    quelle = inspect.getsource(ws.Api._ask_tools)
    assert "lokales_gehirn.zuerst_erlaubt" in quelle and "lokales_gehirn.einfach" in quelle
    import wachstum
    assert "eigenes_gehirn" in inspect.getsource(wachstum.abendrunde)


def test_handy_zeigt_eigenes_gehirn():
    import inspect
    import handy
    assert "lokal_status" in inspect.getsource(handy) and "lokal_zuerst" in inspect.getsource(handy)
    from pathlib import Path
    html = (Path(handy.__file__).parent / "handy.html").read_text(encoding="utf-8")
    assert "Eigenes Gehirn" in html and "lokal_zuerst" in html


def test_kurzer_auftrag_fuers_eigene_gehirn():
    voll = "Du bist Walter, der Assistent. Sei ehrlich wie ein Nachfolger von Jesus.\n\nDEIN MASSSTAB …\n- viel mehr"
    k = lg.kurz_system(voll)
    assert k.startswith("Du bist Walter") and "MASSSTAB" not in k
    assert "WEITERGEBEN" in k and "Begrüßung" in k


def test_nachricht_begrenzt_laenge(monkeypatch):
    gesendet = {}
    monkeypatch.setattr(lg, "_holen", lambda pfad, daten=None, timeout=5: gesendet.update(daten) or
                        {"choices": [{"message": {"content": "144"}}]})
    lg.nachricht("lokal/qwen3.5:9b", [{"role": "user", "content": "12*12"}], None, 45, max_tokens=250)
    assert gesendet["max_tokens"] == 250


def test_eichen_mit_eigenem_auftrag(tmp_path, monkeypatch):
    gesehen = []

    def merken(model, messages, tools=None, timeout=300, max_tokens=None):
        gesehen.append(messages[0]["content"])
        return _richtig(model, messages, tools, timeout)
    monkeypatch.setattr(lg, "nachricht", merken)
    lg.eichen(tmp_path / "e.json", {}, system="KURZ")
    assert set(gesehen) == {"KURZ"}


# ---------- Nachschlagen: Bibel + Walters Wissen für das eigene Gehirn ----------
def test_eichen_mit_nachschlagen(tmp_path, monkeypatch):
    gesehen = []

    def merken(model, messages, tools=None, timeout=300, max_tokens=None):
        gesehen.append(messages[0]["content"])
        return _richtig(model, messages, tools, timeout)
    monkeypatch.setattr(lg, "nachricht", merken)
    lg.eichen(tmp_path / "e.json", {}, system="KURZ", nachschlagen=lambda f: "BETHLEHEM" if "Jesus" in f else "")
    assert any(s.startswith("KURZ") and "BETHLEHEM" in s for s in gesehen)
    assert "KURZ" in gesehen          # ohne Fund bleibt der Auftrag unverändert


def test_walter_schlaegt_nach():
    import inspect
    import watson_studio as ws
    text = ws._nachschlagen("In welcher Stadt wurde Jesus geboren?")
    assert "Bethlehem" in text and "Matthäus 2,1" in text
    assert ws._nachschlagen("Was ist 12 mal 12?") == "" or "Bibel" not in ws._nachschlagen("Was ist 12 mal 12?")
    assert "_nachschlagen" in inspect.getsource(ws.Api._lokal_zuerst)
    assert "bibel.TOOL" in inspect.getsource(ws.Api._ask_tools)


def test_ohne_ollama_keine_wartezeit(monkeypatch):
    """Lief Ollama nicht, wartete Windows 2 s auf die Absage – vor jeder einzelnen Antwort (31.12.2026)."""
    import socket
    import time
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        frei = s.getsockname()[1]
    monkeypatch.setattr(lg, "ADRESSE", f"http://127.0.0.1:{frei}")
    start = time.time()
    assert lg.mit_notfall(["a"], {}) == ["a"]
    assert time.time() - start < 1

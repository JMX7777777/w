"""Wächter je nach Ziel (Wunsch JMX, 16.12.2026):
- fremde Gehirne: immer geschützt, auch wenn der Schalter aus ist
- dein eigenes Claude Code / dein ChatGPT-Plan: Schalter entscheidet über das Gespräch,
  hochgeladene Dokumente und gelesene Daten (Werkzeug-Ergebnisse) bleiben immer geschützt
- Claude-Kontingent ab 95 % verbraucht: Wächter wird von selbst wach."""
import pytest

import claude_code
import waechter

DOK = "Schreib Jan Müller zurück\n\n[Dokument „brief.txt“]\nKundin Erika Wohlgemuth, erika@web.de, Tel 0511 123456"


def nachrichten():
    return [{"role": "system", "content": "Du bist Walter."},
            {"role": "user", "content": DOK},
            {"role": "tool", "tool_call_id": "1", "content": "Mail von max@firma.de gelesen"}]


@pytest.fixture
def ws(monkeypatch):
    import watson_studio as ws
    gesendet = []

    def roh(model, messages, api_key, tools=None, timeout=180, erstes_wort=None):
        gesendet.append(messages)
        return {"content": "ok", "tool_calls": []}, model
    monkeypatch.setattr(ws, "_brain_message_roh", roh)
    monkeypatch.setattr(claude_code, "fast_leer", lambda: False)
    waechter.sitzung_setzen("ziel", speichern=False)
    yield ws, gesendet


def test_nur_daten_laesst_gespraech_und_schuetzt_dokument_und_werkzeug():
    waechter.sitzung_setzen("ziel-kern", speichern=False)
    out, _ = waechter.schuetze_nachrichten(nachrichten(), nur_daten=True)
    assert out[0]["content"] == "Du bist Walter."
    assert out[1]["content"].startswith("Schreib Jan Müller zurück\n\n[Dokument „brief.txt“]\n")
    assert "erika@web.de" not in out[1]["content"] and "0511 123456" not in out[1]["content"]
    assert "max@firma.de" not in out[2]["content"]


def test_eigenes_claude_schalter_aus_nur_daten_geschuetzt(ws, monkeypatch):
    ws, gesendet = ws
    monkeypatch.setattr(ws, "load_config", lambda: {"waechter": False})
    ws.brain_message("claude-code/sonnet", nachrichten(), "k")
    raus = str(gesendet[0])
    assert "Jan Müller" in raus                                    # Gespräch geht so raus
    assert "erika@web.de" not in raus and "max@firma.de" not in raus  # Daten bleiben geschützt


def test_eigenes_chatgpt_schalter_aus_ebenso(ws, monkeypatch):
    ws, gesendet = ws
    monkeypatch.setattr(ws, "load_config", lambda: {"waechter": False})
    ws.brain_message("chatgpt/gpt-5", [{"role": "user", "content": "Ruf 0511 123456 an"}], "k")
    assert "0511 123456" in str(gesendet[0])


def test_fremdes_gehirn_immer_geschuetzt_auch_schalter_aus(ws, monkeypatch):
    ws, gesendet = ws
    monkeypatch.setattr(ws, "load_config", lambda: {"waechter": False})
    ws.brain_message("openrouter/free", [{"role": "user", "content": "Mail an jan@x.de"}], "k")
    assert "jan@x.de" not in str(gesendet[0])


def test_eigenes_claude_schalter_an_alles_geschuetzt(ws, monkeypatch):
    ws, gesendet = ws
    monkeypatch.setattr(ws, "load_config", lambda: {"waechter": True})
    ws.brain_message("claude-code/sonnet", [{"role": "user", "content": "Mail an jan@x.de"}], "k")
    assert "jan@x.de" not in str(gesendet[0])


def test_kontingent_fast_leer_weckt_waechter(ws, monkeypatch):
    ws, gesendet = ws
    monkeypatch.setattr(ws, "load_config", lambda: {"waechter": False})
    monkeypatch.setattr(claude_code, "fast_leer", lambda: True)
    ws.brain_message("claude-code/sonnet", [{"role": "user", "content": "Mail an jan@x.de"}], "k")
    assert "jan@x.de" not in str(gesendet[0])


def test_systemtext_hat_platzhalter_hinweis_immer(ws):
    ws, _ = ws
    assert "[PERSON_1]" in ws.build_system({"waechter": False})

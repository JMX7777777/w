"""Satz für Satz: Einbau in Walters Antwort-Ablauf (17.12.2026)."""
import claude_code
import satzstrom
import waechter


def test_brain_message_reicht_satz_rueckruf_an_claude_weiter(monkeypatch):
    import watson_studio as ws
    gesehen = {}

    def nachricht(model, messages, tools=None, timeout=180, satz_cb=None, **kw):
        gesehen["cb"] = satz_cb
        return {"content": "ok", "tool_calls": []}, model
    monkeypatch.setattr(claude_code, "nachricht", nachricht)
    monkeypatch.setattr(claude_code, "fast_leer", lambda: False)
    monkeypatch.setattr(ws, "load_config", lambda: {"waechter": False})
    waechter.sitzung_setzen("strom", speichern=False)
    f = lambda s: None
    ws.brain_message("claude-code/sonnet", [{"role": "user", "content": "Hi"}], "", satz_cb=f)
    assert gesehen["cb"] is f


def test_chat_gibt_den_noch_nicht_gesprochenen_rest_mit(monkeypatch):
    import watson_studio as ws

    class Fake:
        def _chat(self, payload):
            satzstrom.satz("Hallo Ben.")             # schon gesprochen, während Claude schrieb
            return {"text": "Hallo Ben. Bis bald.", "chat_id": "c1"}
    r = ws.Api.chat(Fake(), {"text": "Hi", "strom_id": "laptop-xyz"})
    assert r["strom"] == {"anzahl": 1, "rest": "Bis bald."}
    assert satzstrom.laeuft() is False               # Strom ist danach immer zu


def test_chat_ohne_strom_id_wie_bisher(monkeypatch):
    import watson_studio as ws

    class Fake:
        def _chat(self, payload):
            satzstrom.satz("Hallo Ben.")
            return {"text": "Hallo Ben.", "chat_id": "c1"}
    r = ws.Api.chat(Fake(), {"text": "Hi"})
    assert "strom" not in r


def test_chat_fehler_schliesst_den_strom(monkeypatch):
    import watson_studio as ws

    class Fake:
        def _chat(self, payload):
            raise RuntimeError("kaputt")
    try:
        ws.Api.chat(Fake(), {"text": "Hi", "strom_id": "s-1"})
    except RuntimeError:
        pass
    assert satzstrom.holen("s-1", 0)["fertig"] is True


class _FakeMund:
    def __init__(self):
        self.aufrufe = []
    def weiter(self, text, voice="thorsten", anfang=False, ende=False, on_done=None):
        self.aufrufe.append((text, anfang, ende))


def test_laptop_spricht_satz_fuer_satz(monkeypatch):
    import watson_studio as ws
    import handy
    mund = _FakeMund()
    monkeypatch.setattr(ws, "MUND", mund)
    monkeypatch.setattr(ws, "OHREN", None)
    monkeypatch.setattr(handy, "handy_modus", lambda: False)
    monkeypatch.setattr(ws, "load_config", lambda: {"piper_voice": "pocket:anna"})
    ws.Api.voice_weiter(None, "Hallo Ben.", True, False)
    ws.Api.voice_weiter(None, "Bis bald.", False, True)
    assert mund.aufrufe == [("Hallo Ben.", True, False), ("Bis bald.", False, True)]


def test_laptop_bleibt_still_wenn_nutzer_am_handy_ist(monkeypatch):
    import watson_studio as ws
    import handy
    mund = _FakeMund()
    monkeypatch.setattr(ws, "MUND", mund)
    monkeypatch.setattr(ws, "OHREN", None)
    monkeypatch.setattr(handy, "handy_modus", lambda: True)
    r = ws.Api.voice_weiter(None, "Hallo Ben.", True, False)
    assert r.get("still") and mund.aufrufe == []

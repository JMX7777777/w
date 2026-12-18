"""Hintergrund-Team darf selbst lesen: suchen, Seiten lesen, YouTube – sonst nichts (18.12.2026)."""
import json
import suche
import youtube
import watson_studio as ws


def _call(name, args):
    return {"id": name, "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}


def test_nur_lese_werkzeuge_werden_angeboten_und_ausgefuehrt(monkeypatch):
    angeboten, ergebnisse, schritt = [], [], [0]

    def brain(model, msgs, key, tools, **kw):
        angeboten.append({t["function"]["name"] for t in tools})
        schritt[0] += 1
        if schritt[0] == 1:
            return {"content": "", "tool_calls": [_call("watson__programm_oeffnen", {"name": "calc"}),
                                                  _call(suche.NAME, {"suchbegriffe": "etsy ki regeln"})]}, model
        ergebnisse.extend(m["content"] for m in msgs if m.get("role") == "tool")
        return {"content": "Fertige Recherche mit Quellen und ehrlichen Angaben zu allen Punkten.", "tool_calls": []}, model

    monkeypatch.setattr(ws, "brain_message", brain)
    monkeypatch.setattr(suche, "suchen", lambda begriffe, seiten=3: "GEFUNDEN: etsy")
    monkeypatch.setattr(ws, "load_config", lambda: {"waechter": False, "use_hands": False, "use_n8n": False})
    api = ws.Api()
    text, _, _ = api._ask_tools("claude-code/sonnet", [{"role": "system", "content": "s"},
                                                       {"role": "user", "content": "Recherchiere"}],
                                "", use_tools=True, screen=False, nur_werkzeuge=ws.LESE_WERKZEUGE)
    assert angeboten[0] and angeboten[0] <= ws.LESE_WERKZEUGE | {n for n in angeboten[0] if n.endswith("__fetch")}
    assert suche.NAME in angeboten[0] and youtube.NAME in angeboten[0]
    assert any("nicht erlaubt" in e for e in ergebnisse)
    assert any("GEFUNDEN: etsy" in e for e in ergebnisse)
    assert "Fertige Recherche" in text


def test_rechercheur_bekommt_lese_werkzeuge_die_anderen_nicht(monkeypatch):
    aufrufe = []

    def ask_tools(self, model, messages, key, use_tools=True, screen=True, nur_werkzeuge=None):
        aufrufe.append((messages[0]["content"], use_tools, screen, nur_werkzeuge))
        return "ok", "m", []

    def lauf(auftrag, frage, melde, **kw):
        frage("Rechercheur", "Du bist der Rechercheur.", "p", False)
        frage("Texter", "Du bist der Texter.", "p", False)
        return {"text": "", "anfragen": 2, "luecken": [], "nachgebessert": False}

    monkeypatch.setattr(ws.Api, "_ask_tools", ask_tools)
    monkeypatch.setattr(ws.Api, "_context", lambda self, *a, **k: "")
    monkeypatch.setattr(ws, "build_system", lambda cfg: "")
    monkeypatch.setattr(ws, "load_config", lambda: {"api_key": "", "waechter": False})
    monkeypatch.setattr(ws.TEAM_MODUL, "lauf", lauf)
    monkeypatch.setattr(ws, "protokoll", lambda *a, **k: None)
    ws.Api()._team_lauf("Auftrag", None)
    rech = [a for a in aufrufe if "Rechercheur" in a[0]][0]
    tex = [a for a in aufrufe if "Texter" in a[0]][0]
    assert rech[1:] == (True, False, ws.LESE_WERKZEUGE)
    assert tex[1] is False

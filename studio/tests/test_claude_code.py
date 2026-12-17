"""Claude Code als Gehirn (claude_code.py): Umwandeln, Werkzeug-Aufrufe, Aufruf von `claude -p`, Fehler -> Rückfall."""
import json
import subprocess
import time

import pytest

import claude_code


@pytest.fixture
def cfg(tmp_path, monkeypatch):
    daten = {"claude_code_an": True}
    claude_code.init(load_config=lambda: daten, save_config=lambda c: daten.update(c), daten=tmp_path)
    monkeypatch.setattr(claude_code, "finden", lambda: "C:/fake/claude.exe")
    return daten


def lauf(ergebnis, fehler=False, merken=None):
    """Falscher subprocess.run: merkt sich den Aufruf und gibt eine JSON-Antwort wie `claude -p --output-format json`."""
    def starten(args, **kw):
        if merken is not None:
            merken.update(args=args, **kw)
            i = args.index("--system-prompt-file")
            merken["system_text"] = open(args[i + 1], encoding="utf-8").read()
        out = json.dumps({"type": "result", "subtype": "error" if fehler else "success", "is_error": fehler,
                          "result": ergebnis})
        return subprocess.CompletedProcess(args, 1 if fehler else 0, out, "")
    return starten


def test_kennung_und_standardmodell(cfg):
    assert claude_code.ist_claude("claude-code/opus")
    assert not claude_code.ist_claude("chatgpt/gpt-5")
    assert claude_code.modell_id(cfg) == "claude-code/sonnet"
    cfg["claude_code_modell"] = "opus"
    assert claude_code.modell_id(cfg) == "claude-code/opus"


def test_bereit_nur_wenn_an_gefunden_und_ohne_pause(cfg, monkeypatch):
    assert claude_code.bereit(cfg)
    cfg["claude_code_pause_bis"] = time.time() + 60
    assert not claude_code.bereit(cfg)
    cfg["claude_code_pause_bis"] = 0
    cfg["claude_code_an"] = False
    assert not claude_code.bereit(cfg)
    cfg["claude_code_an"] = True
    monkeypatch.setattr(claude_code, "finden", lambda: None)
    assert not claude_code.bereit(cfg)


def test_umwandeln_gespraech_werkzeuge_und_bilder():
    tools = [{"type": "function", "function": {"name": "uhrzeit", "description": "Sagt die Uhrzeit",
                                               "parameters": {"type": "object", "properties": {"ort": {"type": "string"}}}}}]
    messages = [
        {"role": "system", "content": "Du bist Watson."},
        {"role": "user", "content": [{"type": "text", "text": "Wie spät ist es?"},
                                     {"type": "image_url", "image_url": {"url": "data:image/png;base64,AAAA"}}]},
        {"role": "assistant", "content": "", "tool_calls": [
            {"id": "c1", "type": "function", "function": {"name": "uhrzeit", "arguments": "{\"ort\": \"Berlin\"}"}}]},
        {"role": "tool", "tool_call_id": "c1", "content": "14:05"},
    ]
    system, prompt = claude_code.umwandeln(messages, tools)
    assert system.startswith("Du bist Watson.")
    assert "uhrzeit" in system and "Sagt die Uhrzeit" in system and "<werkzeug>" in system
    assert "[Nutzer]\nWie spät ist es?" in prompt
    assert "base64" not in prompt                       # Bilder kann dieser Weg nicht mitschicken
    assert '<werkzeug>{"name": "uhrzeit", "arguments": {"ort": "Berlin"}}</werkzeug>' in prompt
    assert "[Ergebnis uhrzeit]\n14:05" in prompt


def test_umwandeln_ohne_werkzeuge_erwaehnt_keine():
    system, _ = claude_code.umwandeln([{"role": "system", "content": "S"}, {"role": "user", "content": "Hallo"}])
    assert "<werkzeug>" not in system


def test_antwort_lesen_text_und_werkzeug():
    assert claude_code.antwort_lesen("Hallo Jim.") == {"role": "assistant", "content": "Hallo Jim.", "tool_calls": []}
    msg = claude_code.antwort_lesen('Moment.\n<werkzeug>{"name": "uhrzeit", "arguments": {"ort": "Rom"}}</werkzeug>')
    assert msg["content"] == "Moment."
    [aufruf] = msg["tool_calls"]
    assert aufruf["type"] == "function" and aufruf["id"]
    assert aufruf["function"]["name"] == "uhrzeit"
    assert json.loads(aufruf["function"]["arguments"]) == {"ort": "Rom"}


def test_antwort_lesen_kaputter_block_bleibt_text():
    msg = claude_code.antwort_lesen("<werkzeug>{kein json}</werkzeug>")
    assert msg["tool_calls"] == [] and "kein json" in msg["content"]


def test_nachricht_ruft_claude_sicher_auf(cfg, tmp_path, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-geheim")
    cfg["claude_code_modell"] = "opus"
    m = {}
    msg, benutzt = claude_code.nachricht("claude-code/opus", [{"role": "system", "content": "Du bist Watson."},
                                                             {"role": "user", "content": "Hallo"}],
                                         starten=lauf("Hallo Jim!", merken=m))
    assert msg["content"] == "Hallo Jim!" and benutzt == "claude-code/opus"
    a = m["args"]
    assert a[0] == "C:/fake/claude.exe" and "-p" in a
    assert a[a.index("--tools") + 1] == ""                       # Claude Code darf selbst NICHTS am PC tun
    assert a[a.index("--model") + 1] == "opus"
    assert "--no-session-persistence" in a and "--strict-mcp-config" in a
    assert a[a.index("--output-format") + 1] == "stream-json"
    assert m["system_text"] == "Du bist Watson."
    assert "[Nutzer]\nHallo" in m["input"]
    assert "ANTHROPIC_API_KEY" not in m["env"]                    # immer über das Abo, nie still über bezahlte API
    assert str(m["cwd"]).startswith(str(tmp_path))                # leerer eigener Ordner, keine fremde CLAUDE.md
    assert not list(tmp_path.rglob("*.txt"))                      # Anweisungs-Datei wieder gelöscht


def test_grenze_erreicht_macht_pause_und_meldet(cfg):
    with pytest.raises(RuntimeError) as e:
        claude_code.nachricht("claude-code/sonnet", [{"role": "user", "content": "Hi"}],
                              starten=lauf("Claude usage limit reached. Your limit will reset at 5pm", fehler=True))
    assert str(e.value).startswith("Claude Code:")
    assert cfg["claude_code_status"] == "grenze"
    assert not claude_code.bereit(cfg)


def test_nicht_angemeldet(cfg):
    with pytest.raises(RuntimeError) as e:
        claude_code.nachricht("claude-code/sonnet", [{"role": "user", "content": "Hi"}],
                              starten=lauf("Invalid API key · Please run /login", fehler=True))
    assert str(e.value).startswith("Claude Code:")
    assert cfg["claude_code_status"] == "anmelden"
    assert not claude_code.aktiv(cfg)


def test_nicht_installiert(cfg, monkeypatch):
    monkeypatch.setattr(claude_code, "finden", lambda: None)
    with pytest.raises(RuntimeError, match="^Claude Code:"):
        claude_code.nachricht("claude-code/sonnet", [{"role": "user", "content": "Hi"}], starten=lauf("x"))


def test_zeitueberschreitung(cfg):
    def haengt(args, **kw):
        raise subprocess.TimeoutExpired(args, kw.get("timeout"))
    with pytest.raises(RuntimeError, match="^Claude Code:.*[Tt]imeout"):
        claude_code.nachricht("claude-code/sonnet", [{"role": "user", "content": "Hi"}], timeout=5, starten=haengt)


def test_status_fuer_oberflaeche(cfg):
    s = claude_code.status()
    assert s["gefunden"] and s["an"] and s["modell"] == "sonnet"
    assert set(s["modelle"]) == {"sonnet", "opus", "haiku"}


def lauf_strom(auslastung, zuruecksetzen_in=3600, merken=None):
    """Wie `claude -p --output-format stream-json --verbose`: Zeilen mit Ereignissen, zuletzt das Ergebnis."""
    def starten(args, **kw):
        if merken is not None:
            merken.update(args=args)
        zeilen = [
            {"type": "system", "subtype": "init"},
            {"type": "rate_limit_event", "rate_limit_info": {"status": "allowed", "unifiedWindows": {
                "five_hour": {"utilization": auslastung, "resetsAt": time.time() + zuruecksetzen_in, "status": "allowed"},
                "seven_day": {"utilization": 0.10, "resetsAt": time.time() + 86400, "status": "allowed"}}}},
            {"type": "result", "subtype": "success", "is_error": False, "result": "Hallo Jim!"}]
        return subprocess.CompletedProcess(args, 0, "\n".join(json.dumps(z) for z in zeilen), "")
    return starten


def test_strom_ausgabe_und_kontingent_fast_leer(cfg):
    m = {}
    msg, _ = claude_code.nachricht("claude-code/sonnet", [{"role": "user", "content": "Hi"}],
                                   starten=lauf_strom(0.96, merken=m))
    assert msg["content"] == "Hallo Jim!"
    a = m["args"]
    assert a[a.index("--output-format") + 1] == "stream-json" and "--verbose" in a
    assert claude_code.fast_leer() is True
    assert "95" in claude_code.fast_leer_hinweis()


def test_kontingent_unter_95_prozent(cfg):
    claude_code.nachricht("claude-code/sonnet", [{"role": "user", "content": "Hi"}], starten=lauf_strom(0.94))
    assert claude_code.fast_leer() is False and claude_code.fast_leer_hinweis() == ""


def test_kontingent_nach_zuruecksetzen_wieder_frei(cfg):
    claude_code.nachricht("claude-code/sonnet", [{"role": "user", "content": "Hi"}],
                          starten=lauf_strom(0.99, zuruecksetzen_in=-60))
    assert claude_code.fast_leer() is False


class _FakeProzess:
    """Wie subprocess.Popen bei `claude -p … --include-partial-messages`: Text kommt in Stücken."""
    def __init__(self, args, stuecke, ergebnis, merken):
        merken.update(args=args, eingabe="")
        self.merken = merken
        zeilen = [{"type": "system", "subtype": "init"}]
        zeilen += [{"type": "stream_event", "event": {"type": "content_block_delta",
                    "delta": {"type": "text_delta", "text": s}}} for s in stuecke]
        zeilen += [{"type": "result", "subtype": "success", "is_error": False, "result": ergebnis}]
        self.stdout = iter(json.dumps(z) + "\n" for z in zeilen)
        self.returncode = 0
        prozess = self

        class _Ein:
            def write(self, t): prozess.merken["eingabe"] += t
            def close(self): pass
        self.stdin = _Ein()
    def wait(self, timeout=None): return 0
    def kill(self): pass


def test_satz_fuer_satz_waehrend_claude_schreibt(cfg):
    m, gehoert = {}, []
    stuecke = ["Hallo Jim. Heute ", "ist ein schöner Tag! ", "Bis bald."]
    msg, _ = claude_code.nachricht(
        "claude-code/sonnet", [{"role": "user", "content": "Hi"}], satz_cb=gehoert.append,
        oeffnen=lambda args, **kw: _FakeProzess(args, stuecke, "".join(stuecke), m))
    assert gehoert == ["Hallo Jim.", "Heute ist ein schöner Tag!"]     # der letzte Satz kommt mit der fertigen Antwort
    assert msg["content"] == "Hallo Jim. Heute ist ein schöner Tag! Bis bald."
    assert "--include-partial-messages" in m["args"] and "Hi" in m["eingabe"]


def test_ohne_satz_rueckruf_wie_bisher(cfg):
    m = {}
    msg, _ = claude_code.nachricht("claude-code/sonnet", [{"role": "user", "content": "Hi"}],
                                   starten=lauf_strom(0.1, merken=m))
    assert "--include-partial-messages" not in m["args"] and msg["content"] == "Hallo Jim!"


def test_werkzeug_im_strom_wird_nicht_gesprochen(cfg):
    m, gehoert = {}, []
    stuecke = ["Ich schaue nach. ", '<werkzeug>{"name": "uhrzeit", "arguments": {}}</werkzeug>']
    msg, _ = claude_code.nachricht(
        "claude-code/sonnet", [{"role": "user", "content": "Hi"}], satz_cb=gehoert.append,
        oeffnen=lambda args, **kw: _FakeProzess(args, stuecke, "".join(stuecke), m))
    assert gehoert == ["Ich schaue nach."]
    assert msg["tool_calls"][0]["function"]["name"] == "uhrzeit"

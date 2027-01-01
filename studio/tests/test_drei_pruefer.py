"""Drei Prüfer mit eigener Rolle vor jedem Selbst-Einbau (25.12.2026, Wunsch des Nutzers)."""
import json
import types

import programmierer
import pytest

JA = "URTEIL: JA\nSCHUTZ: NEIN\nAUSSEN: NEIN\nBEGRÜNDUNG: passt."
NEIN = "URTEIL: NEIN\nSCHUTZ: NEIN\nAUSSEN: NEIN\nBEGRÜNDUNG: Das kann er schon."


@pytest.fixture
def welt(monkeypatch):
    w = {"claude": "C:/claude.exe", "gratis": JA, "gefragt": [], "befehl": None, "claude_text": JA}

    def gratis(messages, modelle):
        w["gefragt"].append((modelle[0], messages[-1]["content"]))
        if isinstance(w["gratis"], Exception):
            raise w["gratis"]
        return w["gratis"], modelle[0]

    def lauf(args, **kw):
        w["befehl"] = (args, kw)
        return types.SimpleNamespace(stdout=json.dumps({"type": "result", "result": w["claude_text"]}), stderr="")
    monkeypatch.setattr(programmierer, "H", {"gratis_frage": gratis, "stark": ["a", "b"], "chatgpt_bereit": lambda: False,
                                             "claude_pruefer": lambda m: (w["claude_text"], "Claude Code")})
    monkeypatch.setattr(programmierer.claude_code, "finden", lambda: w["claude"])
    echt = programmierer.code_lesen
    monkeypatch.setattr(programmierer, "code_lesen", lambda b, m: echt(b, m, starten=lauf))
    return w


def _urteil(tmp_path):
    return programmierer.ratgeber_urteil("+x", "Reparatur", "Maßstab", programmierer.ratgeber_liste(tmp_path))


def test_drei_rollen_und_verschiedene_gehirne(welt, tmp_path):
    r = _urteil(tmp_path)
    assert r["ja"] == 3 and [u["wer"] for u in r["urteile"]] == ["Fehler-Sucher (Claude Code)", "Schutz-Prüfer (a)", "Aufräumer (b)"]
    assert "Schutz-Prüfer" in welt["gefragt"][0][1] and "Aufräumer" in welt["gefragt"][1][1]


def test_fehler_sucher_darf_nur_lesen(welt, tmp_path):
    _urteil(tmp_path)
    args, kw = welt["befehl"]
    assert args[args.index("--tools") + 1] == "Read,Glob,Grep" and kw["cwd"] == str(tmp_path)
    assert not {"Edit", "Write", "Bash", "acceptEdits"} & set(args) and "Fehler-Sucher" in kw["input"]


def test_nein_wird_nicht_weggefragt(welt, tmp_path):
    welt["gratis"] = NEIN
    r = _urteil(tmp_path)
    assert r["ja"] == 1 and len(welt["gefragt"]) == 2
    assert "Aufräumer (b) sagt Nein: Das kann er schon." in programmierer.einwaende(r["urteile"])


def test_ersatz_wenn_jemand_ausfaellt(welt, tmp_path):
    welt["gratis"] = RuntimeError("überlastet")
    assert _urteil(tmp_path)["ja"] == 3                      # Claude springt ein
    welt.update(claude=None, gratis=JA)
    assert _urteil(tmp_path)["ja"] == 3                      # ohne Claude: Gratis-Gehirne


def test_antwortet_niemand_gibt_es_kein_ja(welt, tmp_path):
    welt.update(claude=None, gratis=RuntimeError("weg"))
    r = _urteil(tmp_path)
    assert r["ja"] == 0 and len(r["urteile"]) == 3 and "kein klares Urteil" in programmierer.einwaende(r["urteile"])

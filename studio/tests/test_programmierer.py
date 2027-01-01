"""Programmierer (Claude Code in der Werkbank) und Ratgeber-Urteile – ohne echtes Claude."""
import json
import subprocess

import programmierer


class FakeLauf:
    def __init__(self, rueckgabe=0, stdout=None, stderr=""):
        self.rueckgabe, self.stdout, self.stderr, self.aufrufe = rueckgabe, stdout, stderr, []

    def __call__(self, args, **kw):
        self.aufrufe.append((args, kw))
        out = self.stdout if self.stdout is not None else json.dumps(
            {"type": "result", "subtype": "success", "is_error": False,
             "result": "Fertig.\nERKLÄRUNG FÜR DEN NUTZER: Ich habe den Absturz beim Vorlesen behoben."})
        return subprocess.CompletedProcess(args, self.rueckgabe, out, self.stderr)


def test_bauen_ruft_claude_nur_mit_erlaubten_werkzeugen(tmp_path, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "geheim")
    monkeypatch.setattr(programmierer.claude_code, "finden", lambda: "claude.exe")
    lauf = FakeLauf()
    r = programmierer.bauen(tmp_path, "Repariere den Fehler X", "reparatur", starten=lauf)
    assert r["ok"] is True and "Absturz beim Vorlesen" in r["text"]
    args, kw = lauf.aufrufe[0]
    assert "Bash(python -m pytest:*)" in args
    assert "--dangerously-skip-permissions" not in args and "bypassPermissions" not in args
    assert kw["cwd"] == str(tmp_path)
    assert "ANTHROPIC_API_KEY" not in kw["env"]
    assert "Repariere den Fehler X" in kw["input"] and "Test" in kw["input"]


def test_bauen_abo_grenze(tmp_path, monkeypatch):
    monkeypatch.setattr(programmierer.claude_code, "finden", lambda: "claude.exe")
    lauf = FakeLauf(rueckgabe=1, stdout=json.dumps({"type": "result", "subtype": "error", "is_error": True,
                                                     "result": "Claude AI usage limit reached"}))
    r = programmierer.bauen(tmp_path, "x", "reparatur", starten=lauf)
    assert r["ok"] is False and "Grenze" in r["grund"]


def test_bauen_ohne_claude(tmp_path, monkeypatch):
    monkeypatch.setattr(programmierer.claude_code, "finden", lambda: None)
    r = programmierer.bauen(tmp_path, "x", "reparatur", starten=FakeLauf())
    assert r["ok"] is False and "Claude Code fehlt" in r["grund"]


def _ratgeber(antwort, wer="fake"):
    return lambda messages: (antwort, wer)


def test_ratgeber_zwei_ja():
    ja = "URTEIL: JA\nSCHUTZ: NEIN\nAUSSEN: NEIN\nBEGRÜNDUNG: passt."
    r = programmierer.ratgeber_urteil("patch", "Reparatur", "Maßstab", [_ratgeber(ja, "a"), _ratgeber(ja, "b")])
    assert r["ja"] == 2 and [u["wer"] for u in r["urteile"]] == ["a", "b"]


def test_ratgeber_schutz_markiert():
    r = programmierer.ratgeber_urteil("p", "z", "m", [_ratgeber("URTEIL: JA\nSCHUTZ: JA\nAUSSEN: NEIN\nBEGRÜNDUNG: PIN")])
    assert r["urteile"][0]["schutz"] is True and r["urteile"][0]["aussen"] is False


def test_ratgeber_unlesbar_zaehlt_nicht():
    def kaputt(messages):
        raise RuntimeError("weg")
    r = programmierer.ratgeber_urteil("p", "z", "m", [_ratgeber("Sieht gut aus!"), kaputt, lambda m: None])
    assert r["ja"] == 0 and [u["urteil"] for u in r["urteile"]] == [None, None, None]


def test_prompt_enthaelt_massstab():
    gesehen = []

    def r(messages):
        gesehen.append(" ".join(m["content"] for m in messages))
        return "URTEIL: NEIN\nSCHUTZ: NEIN\nAUSSEN: NEIN\nBEGRÜNDUNG: -", "x"
    programmierer.ratgeber_urteil("+neu", "Reparatur", "Die Bibel ist der Maßstab.", [r])
    assert "Die Bibel ist der Maßstab." in gesehen[0] and "+neu" in gesehen[0] and "Maßstab" in gesehen[0]

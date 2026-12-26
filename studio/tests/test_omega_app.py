"""Omega-Bibel-App aus Walter öffnen (23.12.2026): Knopf nur, wenn sie installiert ist."""
import watson_studio as ws


def test_ohne_installation(monkeypatch, tmp_path):
    monkeypatch.setattr(ws, "OMEGA_ORDNER", tmp_path / "OmegaBibel")
    api = ws.Api()
    assert api.omega_status() == {"installiert": False}
    assert "error" in api.omega_oeffnen()


def test_mit_installation_startet_ohne_claude_variablen(monkeypatch, tmp_path):
    o = tmp_path / "OmegaBibel"
    (o / ".venv" / "Scripts").mkdir(parents=True)
    (o / ".venv" / "Scripts" / "pythonw.exe").write_bytes(b"")
    (o / "omega.py").write_text("", encoding="utf-8")
    monkeypatch.setattr(ws, "OMEGA_ORDNER", o)
    monkeypatch.setenv("CLAUDE_CODE_TEST", "1")
    monkeypatch.setenv("PYTHONHOME", "C:/falsch")
    monkeypatch.setenv("VIRTUAL_ENV", "C:/falsch")
    gestartet = {}

    def popen(args, **kw):
        gestartet.update(args=args, **kw)
    monkeypatch.setattr(ws.subprocess, "Popen", popen)
    api = ws.Api()
    assert api.omega_status() == {"installiert": True}
    assert api.omega_oeffnen() == {"ok": True}
    assert gestartet["args"][0].endswith("pythonw.exe") and gestartet["args"][1].endswith("omega.py")
    assert not any(k.upper().startswith(("CLAUDE", "PYTHON")) or k.upper() == "VIRTUAL_ENV" for k in gestartet["env"])
    assert gestartet["cwd"] == str(o)


def test_knopf_in_der_oberflaeche():
    from pathlib import Path
    t = (Path(ws.__file__).parent / "app.html").read_text(encoding="utf-8")
    assert 'data-tab="omega"' in t and "omega_status" in t and "omega_oeffnen" in t

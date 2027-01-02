"""Alles von Watson liegt in EINEM Ordner (Wunsch des Nutzers, 02.01.2027)."""
import importlib.util
import shutil
import sqlite3
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

import einbau_retter
import pfade

HIER = Path(__file__).resolve().parent.parent
SKRIPT = HIER.parent / "installer" / "ein_ordner.ps1"


def _pfade(ordner, monkeypatch, tmp_path):
    ordner.mkdir(parents=True)
    shutil.copy(HIER / "pfade.py", ordner)
    (ordner / "installiert.txt").write_text("x")
    monkeypatch.delenv("WATSON_DATEN", raising=False)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "lokal"))
    spec = importlib.util.spec_from_file_location("pfade_probe", ordner / "pfade.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_liegt_das_programm_im_einen_ordner_liegt_alles_dort(tmp_path, monkeypatch):
    m = _pfade(tmp_path / "Watson" / "Programm", monkeypatch, tmp_path)
    w = tmp_path / "Watson"
    assert (m.DATEN, m.WATSON_HOME, m.GEHIRN, m.APP_DATEN) == (w / "Daten", w, w / "Gehirn", w / "Daten")
    assert einbau_retter._daten_ordner(w / "Programm") == w / "Daten"


def test_alte_einbauten_bleiben_wo_sie_sind(tmp_path, monkeypatch):
    alt = tmp_path / "lokal" / "Programs" / "Watson"
    monkeypatch.setattr(Path, "home", lambda: tmp_path / "nutzer")
    m = _pfade(alt, monkeypatch, tmp_path)
    assert m.DATEN == tmp_path / "lokal" / "Watson" == einbau_retter._daten_ordner(alt)
    assert m.GEHIRN == tmp_path / "lokal" / "Watson-Gehirn"


def test_cloud_sicherung_nimmt_die_neuen_ordner_nie_mit(tmp_path, monkeypatch):
    import sicherung
    w = tmp_path / "Watson"
    for n in ("Daten", "Programm", "Gehirn", "Sicherungen", "Quelltext", "Bitte prüfen", "gedaechtnis"):
        (w / n).mkdir(parents=True)
        (w / n / "x.txt").write_text(n)
    (w / "Daten" / "finanzen.dat").write_text("geheim")
    db = sqlite3.connect(w / "Daten" / "watson.db")
    db.executescript("create table chats (a); create table messages (a); create table facts (a);")
    db.close()
    (w / "Daten" / "einstellungen.json").write_text("{}")
    monkeypatch.setattr(sicherung, "WATSON", w)
    monkeypatch.setattr(sicherung, "STUDIO", w / "Daten")
    monkeypatch.setattr(sicherung, "ZIEL", tmp_path / "cloud")
    namen = zipfile.ZipFile(sicherung.sichern()["datei"]).namelist()
    assert "gedaechtnis/x.txt" in namen and "studio/x.txt" in namen
    assert not [n for n in namen if n.split("/")[0] in ("Daten", "Programm", "Gehirn", "Sicherungen", "Quelltext", "Bitte prüfen") or "finanzen" in n]


# ---------------- Der Umzug ----------------
def umziehen(tmp_path, *mehr):
    return subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(SKRIPT), "-Haus", str(tmp_path / "Watson"),
                           "-Lokal", str(tmp_path / "lokal"), "-NurOrdner", *mehr], capture_output=True, text=True, timeout=60)


@pytest.fixture
def alt(tmp_path):
    l = tmp_path / "lokal"
    for n, d in (("Programs/Watson", "watson_studio.py"), ("Watson", "finanzen.dat"), ("Watson-Gehirn", "modell.gguf")):
        (l / n).mkdir(parents=True)
        (l / n / d).write_text(d)
    (l / "Watson" / "mcp.json").write_text('{"a": "' + str(l / "Programs" / "Watson" / "x.py").replace("\\", "\\\\") + '"}', encoding="utf-8")
    (tmp_path / "Watson" / "gedaechtnis").mkdir(parents=True)
    (tmp_path / "Watson" / "gedaechtnis" / "n.md").write_text("notiz")
    return l


@pytest.mark.skipif(sys.platform != "win32" or not SKRIPT.exists(), reason="nur im Quelltext")
def test_umzug_alles_ist_da_und_alte_wege_fuehren_hin(tmp_path, alt):
    r = umziehen(tmp_path)
    assert r.returncode == 0, r.stdout + r.stderr
    w = tmp_path / "Watson"
    assert (w / "Programm" / "watson_studio.py").exists() and (w / "Daten" / "finanzen.dat").exists() and (w / "Gehirn" / "modell.gguf").exists()
    assert (w / "gedaechtnis" / "n.md").read_text() == "notiz"
    assert (alt / "Watson").is_junction() and (alt / "Watson" / "finanzen.dat").exists()
    assert str(w / "Programm" / "x.py").replace("\\", "\\\\") in (w / "Daten" / "mcp.json").read_text(encoding="utf-8")
    assert umziehen(tmp_path).returncode == 0                       # zweimal schadet nicht


@pytest.mark.skipif(sys.platform != "win32" or not SKRIPT.exists(), reason="nur im Quelltext")
def test_klappt_etwas_nicht_bleibt_alles_am_alten_platz(tmp_path, alt):
    with open(alt / "Watson-Gehirn" / "modell.gguf"):               # wird gerade benutzt
        r = umziehen(tmp_path)
    assert r.returncode == 1
    assert not (alt / "Programs" / "Watson").is_junction() and (alt / "Programs" / "Watson" / "watson_studio.py").exists()
    assert not (alt / "Watson").is_junction() and (alt / "Watson" / "finanzen.dat").exists()
    assert not (tmp_path / "Watson" / "Daten").exists()


def test_n8n_protokoll_liegt_bei_den_daten():
    import n8n_hub
    assert n8n_hub.LOG == pfade.DATEN / "n8n.log"

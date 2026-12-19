"""Gesprächsmodus am Handy mit der eingebauten Spracherkennung des Handys (Node spielt handy.html durch)."""
import pathlib
import shutil
import subprocess

import pytest

HIER = pathlib.Path(__file__).parent


@pytest.mark.skipif(not shutil.which("node"), reason="Node.js nicht installiert")
def test_gespraechsmodus_mit_handy_erkennung():
    r = subprocess.run(["node", str(HIER / "js" / "handy_erkennung.js"), str(HIER.parent / "handy.html")],
                       capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0 and r.stdout.strip().endswith("ok"), r.stdout + r.stderr


@pytest.mark.skipif(not shutil.which("node"), reason="Node.js nicht installiert")
def test_diktat_knopf_im_browser_nachgespielt():
    r = subprocess.run(["node", str(HIER / "js" / "handy_diktat.js"), str(HIER.parent / "handy.html")],
                       capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0 and r.stdout.strip().endswith("ok"), r.stdout + r.stderr


@pytest.mark.skipif(not shutil.which("node"), reason="Node.js nicht installiert")
def test_fingerabdruck_direkt_beim_skill():
    r = subprocess.run(["node", str(HIER / "js" / "handy_finger.js"), str(HIER.parent / "handy.html")],
                       capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0 and r.stdout.strip().endswith("ok"), r.stdout + r.stderr

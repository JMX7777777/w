"""PowerPoint-Knopf im Menü am Laptop (27.12.2026)."""
from pathlib import Path

import praesentation as pr
import watson_studio as ws


def test_knopf_und_seite():
    t = (Path(ws.__file__).parent / "app.html").read_text(encoding="utf-8")
    assert 'data-tab="powerpoint"' in t and 'powerpoint: "pagePowerpoint"' in t and 'id="pagePowerpoint"' in t
    for n in ("pp_liste", "pp_neu", "pp_loeschen", "pp_oeffnen", "pp_ordner", "pp_datei_waehlen"):
        assert f'call("{n}"' in t and callable(getattr(ws.Api, n)), n


def test_datei_waehlen_kopiert_nur_fremde(tmp_path, monkeypatch):
    ablage, fremd = tmp_path / "ablage", tmp_path / "usb"
    fremd.mkdir()
    monkeypatch.setattr(pr.pfade, "ABLAGE", ablage)
    monkeypatch.setattr(pr, "ORDNER", ablage / "powerpoint")
    monkeypatch.setattr(pr, "_dokumente_ordner", lambda: [ablage / "vom-handy"])
    monkeypatch.setattr(pr, "_liste", {"zeit": 0, "daten": []})
    q = fremd / "Predigt.pptx"
    q.write_bytes(b"eins")
    a = pr.aufnehmen(q)
    assert a["name"] == "Predigt" and pr._vorlage_pfad(a["id"]).read_bytes() == b"eins" and q.exists()
    assert pr.aufnehmen(q) == a and len(list((ablage / "vom-handy").iterdir())) == 1      # keine doppelte Kopie
    q.write_bytes(b"zwei")
    assert pr.aufnehmen(q)["name"] == "Predigt (2)"
    (fremd / "x.txt").write_text("x")
    assert "error" in pr.aufnehmen(fremd / "x.txt") and "error" in pr.aufnehmen(fremd / "weg.pptx")


def test_oeffnen_nur_aus_dem_eigenen_ordner(tmp_path, monkeypatch):
    monkeypatch.setattr(pr, "ORDNER", tmp_path)
    (tmp_path / "a.pptx").write_bytes(b"x")
    auf = []
    monkeypatch.setattr("os.startfile", auf.append, raising=False)
    api = ws.Api()
    assert api.pp_oeffnen("a.pptx") == {"ok": True} and auf == [str(tmp_path / "a.pptx")]
    assert "error" in api.pp_oeffnen("C:/Windows/System32/calc.exe") and len(auf) == 1

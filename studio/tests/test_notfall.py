"""Startet Watson nicht mehr, holt die Helferin den letzten guten Stand zurück (notfall.py)."""
import json

import pytest

import notfall as n


@pytest.fixture
def w(tmp_path, monkeypatch):
    p, d = tmp_path / "prog", tmp_path / "daten"
    p.mkdir(); d.mkdir()
    (p / "watson_studio.py").write_text("x = 1\n", encoding="utf-8")
    (p / "mcp.json").write_text("geheim", encoding="utf-8")
    gestartet = []
    monkeypatch.setattr(n, "_watson_starten", lambda programm: gestartet.append(1))
    monkeypatch.setattr(n, "_lebt", lambda pid: False)
    return p, d, gestartet


def startet(d, seit=60):
    n.melden(d, "startet", jetzt=n.time.time() - seit)


def test_guter_stand_wird_gemerkt_ohne_private_dateien(w):
    p, d, _ = w
    n.merken(p, d)
    assert (d / n.GUT / "watson_studio.py").exists() and not (d / n.GUT / "mcp.json").exists()


def test_zweimal_nicht_gestartet_holt_den_guten_stand_zurueck(w):
    p, d, gestartet = w
    n.merken(p, d)
    (p / "watson_studio.py").write_text("kaputt(", encoding="utf-8")
    (p / "neu.py").write_text("y = 1\n", encoding="utf-8")
    startet(d)
    assert n.pruefen(p, d) is None and gestartet == [1]              # erst noch ein normaler Versuch
    startet(d)
    assert "zurückgeholt" in n.pruefen(p, d) and len(gestartet) == 2
    assert (p / "watson_studio.py").read_text(encoding="utf-8") == "x = 1\n"
    b = json.loads((d / n.BERICHT).read_text(encoding="utf-8"))
    assert "watson_studio.py" in b["dateien"] and (n.Path(b["kaputt"]) / "watson_studio.py").read_text(encoding="utf-8") == "kaputt("
    startet(d)
    n.pruefen(p, d)
    startet(d)
    n.pruefen(p, d)
    assert len(gestartet) <= 3                                       # nie eine endlose Schleife


def test_bewusst_beendet_abgestuerzt_oder_beim_einbau_passiert_nichts(w):
    p, d, gestartet = w
    n.merken(p, d)
    for was in ("beendet", "laeuft"):
        n.melden(d, was)
        assert n.pruefen(p, d) is None
    startet(d, seit=3)
    assert n.pruefen(p, d) is None                                   # startet gerade erst
    startet(d)
    (d / "einbau-laeuft.json").write_text("{}", encoding="utf-8")
    assert n.pruefen(p, d) is None and gestartet == []


def test_programm_unveraendert_dann_wird_nichts_ueberschrieben(w):
    p, d, _ = w
    n.merken(p, d)
    startet(d); n.pruefen(p, d); startet(d)
    assert "nicht am Programm" in n.pruefen(p, d)


def test_nur_was_wirklich_gestartet_ist_gilt_als_gut(w, monkeypatch):
    p, d, _ = w
    n.melden(d, "laeuft", programm=p, jetzt=n.time.time() - 900)
    monkeypatch.setattr(n, "_lebt", lambda pid: True)
    (p / "watson_studio.py").write_text("neu = 1\n", encoding="utf-8")      # erst nach dem Start kopiert
    assert not n.gut_merken(p, d)
    (p / "watson_studio.py").write_text("x = 1\n", encoding="utf-8")
    assert n.gut_merken(p, d)


def test_schreibfehler_im_programm_wird_auch_ohne_start_bemerkt(w):
    """Mit einem Schreibfehler in der Hauptdatei kommt Watson nicht einmal dazu, „startet“ zu melden."""
    p, d, gestartet = w
    n.merken(p, d)
    n.melden(d, "beendet")
    (p / "watson_studio.py").write_text("kaputt(", encoding="utf-8")
    assert n.pruefen(p, d) is None                                          # vielleicht wird gerade kopiert
    import os
    os.utime(p / "watson_studio.py", (1, 1))
    assert "zurückgeholt" in n.pruefen(p, d) and gestartet == []            # beendet bleibt beendet
    assert (p / "watson_studio.py").read_text(encoding="utf-8") == "x = 1\n"

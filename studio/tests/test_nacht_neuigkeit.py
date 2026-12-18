"""Walter erzählt bei der ersten Frage nach der Nacht, was er gelernt hat – genau einmal (Wunsch JMX, 17.12.2026)."""
import time
import nacht_neuigkeit as nn


def _datei(monkeypatch, tmp_path):
    monkeypatch.setattr(nn, "DATEI", tmp_path / "nacht_neuigkeit.json")


def test_gelernter_skill_wird_einmal_erzaehlt(monkeypatch, tmp_path):
    _datei(monkeypatch, tmp_path)
    nn.merken({"aufgeraeumt": {"zusammengefuehrt": []}, "gesucht": {"neu": "Täglichen Bibelvers finden"}})
    text = nn.abholen()
    assert "Täglichen Bibelvers finden" in text
    assert nn.abholen() == ""                     # beim zweiten Mal nichts mehr


def test_zusammengefuehrt_wird_erzaehlt(monkeypatch, tmp_path):
    _datei(monkeypatch, tmp_path)
    nn.merken({"aufgeraeumt": {"zusammengefuehrt": [{"aus": ["A", "B"], "neu": "AB"}]}, "gesucht": {"neu": None}})
    text = nn.abholen()
    assert "„A“" in text and "„B“" in text and "„AB“" in text


def test_nichts_gelernt_nichts_erzaehlen(monkeypatch, tmp_path):
    _datei(monkeypatch, tmp_path)
    nn.merken({"aufgeraeumt": {"zusammengefuehrt": []}, "gesucht": {"neu": None}})
    assert nn.abholen() == ""


def test_leere_nacht_loescht_alte_neuigkeit_nicht(monkeypatch, tmp_path):
    _datei(monkeypatch, tmp_path)
    nn.merken({"gesucht": {"neu": "X"}})
    nn.merken({"gesucht": {"neu": None}})        # nächste Nacht ohne Neues, Jim hat noch nicht gefragt
    assert "X" in nn.abholen()


def test_alte_neuigkeit_verfaellt(monkeypatch, tmp_path):
    _datei(monkeypatch, tmp_path)
    nn.merken({"gesucht": {"neu": "X"}})
    spaeter = time.time() + 3 * 86400
    monkeypatch.setattr(nn.time, "time", lambda: spaeter)
    assert nn.abholen() == ""


def test_kaputte_datei_stoert_nicht(monkeypatch, tmp_path):
    _datei(monkeypatch, tmp_path)
    nn.DATEI.write_text("{kaputt", encoding="utf-8")
    assert nn.abholen() == ""


def test_systemhinweis_sagt_kurz_und_einmal():
    h = nn.systemhinweis("Heute Nacht habe ich gelernt: „X“.")
    assert "„X“" in h and "einem Satz" in h
    assert nn.systemhinweis("") == ""


def test_dazu_haengt_an_eine_frische_neuigkeit_an(monkeypatch, tmp_path):
    _datei(monkeypatch, tmp_path)
    nn.merken({"aufgeraeumt": {"zusammengefuehrt": []}, "gesucht": {"neu": "Skill A"}})
    nn.dazu("Ich habe mir ein neues Ziel gesetzt.")
    text = nn.abholen()
    assert "Skill A" in text and "neues Ziel" in text


def test_dazu_ohne_alte_neuigkeit_und_leer(monkeypatch, tmp_path):
    _datei(monkeypatch, tmp_path)
    nn.dazu("")
    assert nn.abholen() == ""
    nn.dazu("Nur das Ziel.")
    assert nn.abholen() == "Nur das Ziel."

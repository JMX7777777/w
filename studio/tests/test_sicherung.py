"""Sicherung: nie eine halbe Datei, und der Papierkorb der Finanzen."""
import os
import sqlite3
import time
import zipfile

import pytest

import sicherung as s


@pytest.fixture
def ort(tmp_path, monkeypatch):
    haus, daten, ziel = tmp_path / "haus", tmp_path / "daten", tmp_path / "ziel"
    for o in (haus / "gedaechtnis", daten / "uv-cache", daten / "finanzen-kopien", ziel):
        o.mkdir(parents=True)
    (haus / "gedaechtnis" / "a.md").write_text("Notiz", encoding="utf-8")
    (daten / "uv-cache" / "gross.bin").write_bytes(b"x")
    (daten / "finanzen-kopien" / "tag.dat").write_bytes(b"x")
    c = sqlite3.connect(str(daten / "watson.db"))
    for t in ("chats", "messages", "facts"):
        c.execute(f"create table {t}(id integer)")
    c.commit(); c.close()
    monkeypatch.setattr(s, "WATSON", haus); monkeypatch.setattr(s, "STUDIO", daten); monkeypatch.setattr(s, "ZIEL", ziel)
    return ziel


def test_sicherung_ist_lesbar_und_ohne_zwischenspeicher_und_bankdaten(ort):
    info = s.sichern()
    assert s.pruefen(s._letzte())["ok"] and info["anzahl"] == 1
    namen = zipfile.ZipFile(s._letzte()).namelist()
    assert "gedaechtnis/a.md" in namen and not [n for n in namen if "uv-cache" in n or "finanzen-kopien" in n]


def test_abgebrochene_sicherung_hinterlaesst_nichts(ort, monkeypatch):
    def bricht_ab(*a):
        raise KeyboardInterrupt
    monkeypatch.setattr(s, "_add_tree", bricht_ab)
    with pytest.raises(KeyboardInterrupt):
        s.sichern()
    assert not list(ort.iterdir())


def test_unlesbare_sicherung_wird_nicht_abgelegt(ort, monkeypatch):
    monkeypatch.setattr(s, "pruefen", lambda p: {"ok": False, "fehler": ["beschädigt"]})
    with pytest.raises(OSError):
        s.sichern()
    assert not list(ort.iterdir())


def test_halbe_datei_macht_sofort_eine_neue_faellig(ort):
    s.sichern()
    assert not s.faellig()
    (ort / "Watson-Sicherung_2999-01-01_0000.zip").write_bytes(b"PK\x03\x04halb")
    assert s.faellig() and s.pruefen(s._letzte())["ok"] is False


def test_kaputte_verdraengen_keine_guten(ort, monkeypatch):
    monkeypatch.setattr(s, "BEHALTEN", 3)
    for i in (1, 2, 3):
        with zipfile.ZipFile(ort / f"Watson-Sicherung_2020-01-0{i}_0000.zip", "w") as z:
            z.writestr("a", "b")
    (ort / "Watson-Sicherung_2020-01-04_0000.zip").write_bytes(b"halb")
    s.sichern()
    namen = sorted(p.name[17:27] for p in ort.iterdir())
    assert namen[:3] == ["2020-01-02", "2020-01-03", "2020-01-04"] and len(namen) == 4

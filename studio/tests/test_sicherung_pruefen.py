"""Sicherungs-Prüfung: Seit W installiert wird, liegt der Programm-Code nicht mehr in der Sicherung (er kommt mit
W-Setup.exe). Die Prüfung darf ihn nicht mehr als „fehlt“ melden (Fehlalarm im Selbsttest, 17.12.2026)."""
import sqlite3
import zipfile

import sicherung


def _zip(tmp_path, namen, mit_db=True):
    p = tmp_path / "s.zip"
    with zipfile.ZipFile(p, "w") as z:
        for n in namen:
            z.writestr(n, "x")
        if mit_db:
            db = tmp_path / "w.db"
            c = sqlite3.connect(str(db))
            c.executescript("create table chats(id); create table messages(id); create table facts(id);")
            c.close()
            z.write(db, "studio/watson.db")
    return p


def test_nur_daten_ohne_programm_ist_vollstaendig(tmp_path):
    r = sicherung.pruefen(_zip(tmp_path, ["CLAUDE.md", "studio/einstellungen-ohne-schluessel.json"]))
    assert not any("watson_studio.py" in f or "app.html" in f for f in r["fehler"])


def test_ohne_gespraeche_fehlt_etwas(tmp_path):
    r = sicherung.pruefen(_zip(tmp_path, ["CLAUDE.md"], mit_db=False))
    assert r["ok"] is False and any("watson.db" in f for f in r["fehler"])

"""Skill-Gehirn Teil 1: Fertigkeiten liegen als Notizen im Obsidian-Tresor (06_Skills)."""
import json

import pytest

import rezepte


@pytest.fixture(autouse=True)
def ordner(tmp_path, monkeypatch):
    monkeypatch.setattr(rezepte, "ORDNER", tmp_path / "06_Skills")
    monkeypatch.setattr(rezepte, "ARCHIV", tmp_path / "06_Skills" / "_Archiv")
    monkeypatch.setattr(rezepte, "NUTZUNG", tmp_path / "skills.json")
    monkeypatch.setattr(rezepte, "DATEI", tmp_path / "rezepte.json")
    return tmp_path


def test_speichern_legt_notiz_an(ordner):
    rid = rezepte.speichern("Wochenplanung", "woche plan termine", ["Termine ansehen", "Plan schreiben"], quelle="Watson")
    p = ordner / "06_Skills" / "Wochenplanung.md"
    assert rid == "Wochenplanung" and p.exists()
    text = p.read_text(encoding="utf-8")
    assert "wann: woche plan termine" in text and "quelle: Watson" in text
    assert "# Wochenplanung" in text and "1. Termine ansehen" in text and "2. Plan schreiben" in text


def test_liste_liest_zurueck():
    rezepte.speichern("Brief schreiben", "brief", ["Anrede", "Text", "Gruß"])
    r = rezepte.liste()
    assert len(r) == 1
    assert r[0]["id"] == "Brief schreiben" and r[0]["titel"] == "Brief schreiben"
    assert r[0]["schritte"] == ["Anrede", "Text", "Gruß"] and r[0]["wann"] == "brief" and r[0]["quelle"] == "Nutzer"


def test_handgeschriebene_notiz_ohne_frontmatter(ordner):
    d = ordner / "06_Skills"
    d.mkdir(parents=True)
    (d / "Kaffee.md").write_text("Wasser kochen\nPulver in den Filter\n\nAufgießen\n", encoding="utf-8")
    (d / "Tee.md").write_text("# Grüner Tee\n- Wasser 80 Grad\n- 2 Minuten ziehen\nNicht zu lange!\n", encoding="utf-8")
    r = {x["id"]: x for x in rezepte.liste()}
    assert r["Kaffee"]["titel"] == "Kaffee" and r["Kaffee"]["schritte"] == ["Wasser kochen", "Pulver in den Filter", "Aufgießen"]
    assert r["Tee"]["titel"] == "Grüner Tee" and r["Tee"]["schritte"] == ["Wasser 80 Grad", "2 Minuten ziehen"]


def test_gleicher_titel_bekommt_eigene_datei(ordner):
    a = rezepte.speichern("Plan", "x", ["a"])
    b = rezepte.speichern("Plan", "y", ["b"])
    assert a == "Plan" and b == "Plan 2"
    assert (ordner / "06_Skills" / "Plan 2.md").exists()


def test_mit_id_wird_dieselbe_datei_geaendert(ordner):
    rid = rezepte.speichern("Plan", "x", ["a"])
    assert rezepte.speichern("Plan neu", "z", ["c"], rid=rid) == rid
    r = rezepte.liste()
    assert len(r) == 1 and r[0]["titel"] == "Plan neu" and r[0]["schritte"] == ["c"]


def test_verbotene_zeichen_im_titel(ordner):
    rid = rezepte.speichern('Was/ist: "das"?', "x", ["a"])
    assert "/" not in rid and ":" not in rid and "?" not in rid and '"' not in rid
    assert (ordner / "06_Skills" / f"{rid}.md").exists()


def test_loeschen_verschiebt_ins_archiv(ordner):
    rid = rezepte.speichern("Weg damit", "x", ["a"])
    rezepte.loeschen(rid)
    assert rezepte.liste() == []
    assert (ordner / "06_Skills" / "_Archiv" / "Weg damit.md").exists()


def test_benutzt_zaehlt_ausserhalb_der_notiz(ordner):
    rid = rezepte.speichern("Zählen", "x", ["a"])
    vorher = (ordner / "06_Skills" / "Zählen.md").read_text(encoding="utf-8")
    rezepte.benutzt([rid]); rezepte.benutzt([rid])
    assert rezepte.liste()[0]["benutzt"] == 2
    assert (ordner / "06_Skills" / "Zählen.md").read_text(encoding="utf-8") == vorher


def test_umziehen_uebernimmt_alte_eintraege(ordner):
    (ordner / "rezepte.json").write_text(json.dumps({"naechste": 2, "rezepte": [
        {"id": 1, "titel": "Alt", "wann": "alt", "schritte": ["eins"], "quelle": "Watson", "benutzt": 4}]}), encoding="utf-8")
    rezepte.umziehen()
    r = rezepte.liste()
    assert r[0]["titel"] == "Alt" and r[0]["benutzt"] == 4 and r[0]["quelle"] == "Watson"
    assert not (ordner / "rezepte.json").exists() and (ordner / "rezepte.json.umgezogen").exists()


def test_passend_findet_skill():
    rezepte.speichern("Bewerbung schreiben", "bewerbung anschreiben job", ["a"])
    rezepte.speichern("Kuchen backen", "kuchen", ["b"])
    assert [r["titel"] for r in rezepte.passend("Hilf mir bei meiner Bewerbung")] == ["Bewerbung schreiben"]

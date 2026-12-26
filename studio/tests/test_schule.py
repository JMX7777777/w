"""Stufe 4: Bibelschule – Lektionen (ohne Claude), Lesepläne; Stufe 3b: Zeitleiste und Karte."""
import datetime as dt
import json

import bibel
import pytest
import bibliothek
import schule

BEISPIEL = {
    "titel": "Von neuem geboren", "bibelstelle": "Johannes 3,1-21", "ziel": "Ziel.", "merkvers": "Johannes 3,16",
    "einstieg": "Frage.", "hintergrund": "Zusammenhang.",
    "abschnitte": [{"ueberschrift": "Nikodemus", "stellen": "Johannes 3,1-2", "erklaerung": "A\nB"}],
    "grundtext": [{"wort": "ἄνωθεν", "strong": "G509", "bedeutung": "von oben", "erklaerung": "doppeldeutig"}],
    "querverweise": [{"stelle": "Hesekiel 36,26", "warum": "neues Herz"}],
    "anwendung": ["Heute"], "gespraech": [{"frage": "F?", "hinweis": "H"}],
    "wiederholung": [{"frage": "Wer kam bei Nacht?", "antwort": "Nikodemus"}],
    "arbeitsblatt": {"lueckentext": "Nikodemus kam bei ____.", "loesungen": ["Nacht"], "aufgaben": ["Lies V. 3"]},
    "folien": [{"titel": "Wer war Nikodemus?", "punkte": ["Pharisäer"], "stelle": "Johannes 3,1"}],
    "zeitplan": [{"minuten": 5, "teil": "Einstieg"}]}


def test_stellen_lesen():
    assert len(schule.stellen_lesen("Johannes 3,1-21")) == 21
    assert len(schule.stellen_lesen("Ps 23")) == 6
    assert len(schule.stellen_lesen("1. Mose 1,1-2,3")) == 34
    assert len(schule.stellen_lesen("Röm 8,28; 1Kor 13,4")) == 2
    assert schule.stellen_lesen("Quatsch 1") == []


def test_material_mit_belegen_ohne_kommentare():
    verse, mat = schule.material("Johannes 3,1-21")
    assert len(verse) == 21 and "GRUNDTEXT" in mat and "QUERVERWEISE" in mat and "ZEIT (Johannes)" in mat
    assert "KOMMENTAR" not in mat and "Rieger" not in mat
    assert "Gallio-Inschrift" in schule.material("Apostelgeschichte 18,1-17")[1]


@pytest.mark.skipif(not bibel.laden(uebersetzung="walter"), reason="Omega-Bibel nicht angelegt")
def test_lektion_erstellen_und_seiten(tmp_path, monkeypatch):
    monkeypatch.setattr(schule, "ORDNER", tmp_path)
    gesehen = {}

    def falsch_claude(prompt):
        gesehen["prompt"] = prompt
        return "Hier: " + json.dumps(BEISPIEL, ensure_ascii=False) + " Ende"
    lid = schule.lektion_erstellen("Johannes 3,1-21", "Jugendliche", 45, aufruf=falsch_claude)
    assert "Zielgruppe: Jugendliche" in gesehen["prompt"]
    liste = schule.lektionen()["lektionen"]
    assert liste[0]["id"] == lid and liste[0]["titel"] == "Von neuem geboren"
    lek = schule.datei(lid, "lektion")["html"]
    assert "Denn so hat Gott die Welt geliebt" in lek and "Nikodemus" in lek and "Lösungen" in lek
    blatt = schule.datei(lid, "arbeitsblatt")["html"]
    assert "_______________" in blatt and "Nacht" not in blatt.split("Lückentext")[1].split("</p>")[0]
    folien = schule.datei(lid, "folien")["html"]
    assert folien.count('class="folie') == 3 and "Pharisäer" in folien
    schule.lektion_loeschen(lid)
    assert schule.lektionen()["lektionen"] == []


def test_leseplaene(tmp_path, monkeypatch):
    monkeypatch.setattr(schule, "PLAN_DATEI", tmp_path / "plan.json")
    tage = schule.plan_tage("jahr")
    assert len(tage) == 365 and tage[0][0] == ("GEN", 1) and tage[-1][-1] == ("REV", 22)
    assert sum(len(t) for t in tage) == 1189
    assert len(schule.plan_tage("nt90")) == 90 and len(schule.plan_tage("psalmen31")) == 31
    assert {c for t in schule.plan_tage("evangelien30") for c, _ in t} == {"MAT", "MAR", "LUK", "JOH"}
    schule.plan_starten("nt90", dt.date(2026, 12, 20))
    schule.plan_haken("nt90", 1, True)
    p = next(x for x in schule.plaene(dt.date(2026, 12, 22)) if x["id"] == "nt90")
    assert p["heute"] == 3 and p["erledigt"] == 1 and p["rueckstand"] == 1
    assert p["tage_liste"][0]["lesen"] == "Matthäus 1–4"
    assert "Tag 90" in schule.plan_html("nt90")["html"]


def test_zeitleiste_und_karte():
    z = bibliothek.zeitleiste("walter")
    assert len(z) > 400 and z[0]["epoche"] == "Urgeschichte" and z[0]["stelle"]["code"] == "GEN"
    assert z[-1]["epoche"] == "Urgemeinde und Apostel"
    k = bibliothek.karte()
    assert k["land"] and any(o["name"] == "Jerusalem" for o in k["orte"])


@pytest.mark.skipif(not bibel.laden(uebersetzung="walter"), reason="Omega-Bibel nicht angelegt")
def test_volltext():
    import bibel
    r = bibel.volltext('"Licht der Welt"', "walter")
    assert [t["stelle"] for t in r["treffer"]] == ["Matthäus 5,14", "Johannes 8,12", "Johannes 9,5"]
    assert bibel.volltext("Gnade", "walter", "ROM")["anzahl"] > 5
    assert bibel.volltext("Gnade", "walter", "NT")["anzahl"] < bibel.volltext("Gnade", "walter")["anzahl"]
    assert bibel.volltext("", "walter")["anzahl"] == 0


def test_lektion_bearbeiten_und_aendern(tmp_path, monkeypatch):
    import time
    monkeypatch.setattr(schule, "ORDNER", tmp_path)
    monkeypatch.setattr(schule, "JOBS", {})
    lid = schule.lektion_erstellen("Johannes 3,1-21", aufruf=lambda p: json.dumps(BEISPIEL, ensure_ascii=False))
    assert schule.lektion_speichern(lid, {"titel": "Neu", "meine_notizen": "Kekse mitbringen"})["ok"]
    L = schule.lektion_laden(lid)["lektion"]
    assert L["titel"] == "Neu" and L["merkvers"] == "Johannes 3,16"
    assert "Kekse mitbringen" in schule.datei(lid, "lektion")["html"]
    assert list((tmp_path / "fruehere-fassungen").glob("*.json"))
    geaendert = dict(BEISPIEL, titel="Für Kinder", meine_notizen="VERSUCH")
    schule.aendern_starten(lid, "einfacher", aufruf=lambda p: json.dumps(geaendert, ensure_ascii=False))
    for _ in range(100):
        if all(j["stand"] != "laeuft" for j in schule.JOBS.values()):
            break
        time.sleep(0.05)
    L = schule.lektion_laden(lid)["lektion"]
    assert L["titel"] == "Für Kinder" and L["meine_notizen"] == "Kekse mitbringen"


def test_lektion_nennt_die_wirklich_benutzte_bibel(monkeypatch):
    monkeypatch.setattr(schule, "_ue", lambda: bibel.STANDARD)
    assert schule._bibelname() == bibel.TITEL[bibel.STANDARD]

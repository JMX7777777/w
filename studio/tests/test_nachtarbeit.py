"""Fehler, an denen Watsons Nachtarbeit bis 01.01.2027 gescheitert ist – und die Fehler, die er selbst gefunden hatte."""

import threading
import time
from pathlib import Path

import pytest

import finanzen
import gesundheit
import glaubensquellen
import ki_test
import praesentation
import schule
import selbstverbesserung as sv
import suche
import wachstum
import werkbank
import youtube
from test_finanzen import HEUTE, ordner, voll  # noqa: F401
from test_selbstverbesserung import umgebung  # noqa: F401

HIER = Path(__file__).resolve().parent.parent


def _stand(*rot, bestanden=5):
    return {"ok": not rot, "tests": {"bestanden": bestanden, "fehlgeschlagen": len(rot), "ausgabe": "", "rot": list(rot)}, "pyflakes": [], "js": []}


def test_werkbank_hat_alle_programm_dateien(tmp_path):
    for name in ("n8n_bausteine.json", "mcp.json", "a.py", "folien-design/x.pptx"):
        (tmp_path / name).parent.mkdir(exist_ok=True)
        (tmp_path / name).write_text("{}", encoding="utf-8")
    w = werkbank.anlegen(tmp_path, tmp_path / "ziel")
    assert (w / "n8n_bausteine.json").exists() and (w / "folien-design" / "x.pptx").exists() and not (w / "mcp.json").exists()


def test_gesundheit_nennt_rote_tests(tmp_path):
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_x.py").write_text("def test_gut(): pass\ndef test_rot(): assert 0\n", encoding="utf-8")
    assert gesundheit.pruefen(tmp_path)["tests"]["rot"] == ["tests/test_x.py::test_rot"]


def test_schon_vorher_roter_test_blockiert_nicht(umgebung):  # noqa: F811
    umgebung["gesund"] = [_stand("tests/test_b.py::alt")]
    sv.nachtlauf()
    assert sv.liste()[0]["status"] == "eingebaut", sv.liste()[0]


def test_neuer_roter_test_blockiert_weiter(umgebung):  # noqa: F811
    umgebung["gesund"] = [_stand("tests/test_b.py::alt"), _stand("tests/test_b.py::neu")]
    sv.nachtlauf()
    e = sv.liste()[-1]                                   # die erste Aufgabe dieser Nacht
    assert e["status"] == "abgelehnt" and "neu" in e["grund"]
    assert (umgebung["daten"] / "selbstverbessert" / f"{e['nr']}.patch").exists()      # die Arbeit geht nicht verloren


def test_abbruch_der_tests_ist_nie_in_ordnung(umgebung):  # noqa: F811
    kaputt = {"ok": False, "tests": {"bestanden": 5, "fehlgeschlagen": 1, "ausgabe": "dauerte zu lange", "rot": []}, "pyflakes": [], "js": []}
    umgebung["gesund"] = [kaputt]
    sv.nachtlauf()
    assert sv.liste()[0]["status"] == "abgelehnt"


def test_meldet_wenn_nichts_mehr_klappt(umgebung):  # noqa: F811
    import herzschlag
    d = sv._laden()
    d["eintraege"] = [{"nr": i, "zeit": time.time(), "status": "abgelehnt", "titel": "x", "grund": "Tests nicht grün: abc"} for i in range(4)]
    sv._speichern(d)
    b = herzschlag.pruef_selbstverbesserung({})
    assert len(b) == 1 and "abc" in b[0]["text"] and "nicht voran" in b[0]["text"]
    d["eintraege"][-1]["status"] = "nichts_geaendert"
    sv._speichern(d)
    assert herzschlag.pruef_selbstverbesserung({}) == []


@pytest.mark.parametrize("lesen", [wachstum._json_aus, schule._json_aus])
def test_json_mit_text_dahinter(lesen):
    assert lesen('Hier: {"a": {"b": "x\ny"}} Ich hoffe, {das} hilft.') == {"a": {"b": "x\ny"}}


def test_eine_ungeeignete_ki_haelt_die_nacht_nicht_auf(monkeypatch, tmp_path):
    monkeypatch.setattr(ki_test, "DATEI", tmp_path / "r.json")
    monkeypatch.setattr(ki_test, "anwenden", lambda: None)
    gefragt = []

    def frage(modell, messages):
        gefragt.append(modell)
        if modell == "x/toolcall:free":
            raise RuntimeError("Fehler 400: The toolcall model requires a non-empty 'tools' array")
        return "1: nein"
    monkeypatch.setitem(ki_test.H, "frage", frage)
    monkeypatch.setitem(ki_test.H, "modelle", lambda: ["x/toolcall:free", "y/gut:free"])
    monkeypatch.setattr(ki_test, "code_note", lambda a, b: 1.0)
    r = ki_test.runde()
    assert "y/gut:free" in gefragt and any(x["modell"] == "y/gut:free" and x["erreichbar"] for x in r["getestet"]), r
    gefragt.clear()
    ki_test.runde()
    assert "x/toolcall:free" not in gefragt


def test_betrag_mit_punkt():
    assert finanzen.cent("12.50") == 1250 and finanzen.cent("1.200") == 120000 and finanzen.cent("1.234,56") == 123456
    assert finanzen.cent("12,5") == 1250


def test_predigt_teile_passen_zusammen(monkeypatch):
    text = " ".join(f"Satz {i}." for i in range(9000))
    monkeypatch.setattr(youtube, "_laden", lambda vid, sprache: ("Kopf", text, None))
    eins = youtube.lesen("dQw4w9WgXcQ", max_zeichen=12000)
    zwei = youtube.lesen("dQw4w9WgXcQ", teil=2)
    letzter = [int(x) for x in __import__("re").findall(r"Satz (\d+)\.", eins)][-1]
    assert int(__import__("re").search(r"Satz (\d+)\.", zwei).group(1)) == letzter + 1


@pytest.mark.parametrize("meldung", ["Kopf\nFehler beim Lesen der Untertitel (x).", "Kopf\nDie Untertitel waren leer.", "Fehler: nichts"])
def test_youtube_fehler_gilt_nicht_als_gelesen(monkeypatch, meldung):
    monkeypatch.setattr(youtube, "_laden", lambda vid, sprache: ("Kopf", None, meldung + " " * 400 + "x"))
    assert suche._lesen("T", "https://www.youtube.com/watch?v=dQw4w9WgXcQ", 3500)[2] == ""


def test_lehrer_nur_als_ganzes_wort(monkeypatch, tmp_path):
    n = tmp_path / "n.md"
    n.write_text("- Max Lee: www.lee-beispiel.org\n", encoding="utf-8")
    monkeypatch.setattr(glaubensquellen, "NOTIZ", n)
    assert glaubensquellen.genannt("Was sagt Max Lee dazu?") and not glaubensquellen.genannt("Wo wohnt Max Leers?")
    assert glaubensquellen._passt("https://lee-beispiel.org/a", glaubensquellen.lehrer()["Max Lee"])


def test_zwei_powerpoints_gleichzeitig(monkeypatch):
    monkeypatch.setattr(praesentation, "JOBS", {})
    monkeypatch.setattr(praesentation, "_vorlage_pfad", lambda v: time.sleep(0.05) or "x")
    halt = threading.Event()
    monkeypatch.setattr(praesentation, "erstellen", lambda *a, **k: halt.wait(5) and {})
    out = []
    t = [threading.Thread(target=lambda: out.append(praesentation.starten("Ein Thema"))) for _ in range(5)]
    [x.start() for x in t]; [x.join() for x in t]
    halt.set()
    assert sum("job" in x for x in out) == 1


def test_ausgaben_mit_artikel(voll):  # noqa: F811
    ohne = finanzen.schnellantwort("Was habe ich im Oktober für Miete ausgegeben?", HEUTE)
    assert "650,00 €" in ohne and finanzen.schnellantwort("Was habe ich im Oktober für die Miete ausgegeben?", HEUTE) == ohne


def test_programmierer_weiss_dass_der_datenordner_schon_umgestellt_ist():
    import programmierer
    assert "Datenordner" in programmierer._prompt("x", "reparatur")


def test_fehlversuche_verfallen_nach_zwei_wochen(umgebung):  # noqa: F811
    d = sv._laden()
    d["versuche"] = {"a.py:ValueError": 3}
    d["versuche_seit"] = time.time() - 15 * 86400
    d["jagd"]["a.py"] = time.time()
    sv._speichern(d)
    assert len(sv.nachtlauf()["gemacht"]) == 1
    d = sv._laden()
    d["versuche"] = {"a.py:ValueError": 3}
    d["jagd"]["a.py"] = time.time()
    sv._speichern(d)
    assert sv.nachtlauf()["gemacht"] == []

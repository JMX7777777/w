"""Übung, Prüfung und Regeln: wachsen heißt, dass die Note steigt (uebung.py)."""
import random

import pytest

import codepruefer as c
import lernheft
import qwen_lokal
import uebung as u

GUT = 'def groesser(a, b):\n    """Ist a größer als b?"""\n    if a > b:\n        return True\n    return False\n'
TEST = "from mathe import groesser\n\n\ndef test_g():\n    assert groesser(1, 1) is False\n    assert groesser(2, 1) is True\n"


@pytest.fixture
def prog(tmp_path):
    p = tmp_path / "prog"
    (p / "tests").mkdir(parents=True)
    (p / "mathe.py").write_text(GUT, encoding="utf-8", newline="\n")
    (p / "tests" / "test_mathe.py").write_text(TEST, encoding="utf-8")
    return p


@pytest.fixture
def qwen(monkeypatch):
    """Spielt das Gehirn: findet den Fehler nur, wenn er da ist."""
    def frage(m, **k):
        text, auftrag = m[-1]["content"], m[0]["content"]
        if auftrag.startswith(c.KOENNEN["finden"][:60]):
            da = "a >= b" in text or "a < b" in text or "a <= b" in text
            a = "FEHLER: Bei gleichen Zahlen falsch.\n```python\n" + TEST + "```" if da else "KEIN FEHLER"
        elif auftrag == c.KOENNEN["reparieren"]:
            a = f"```python\n{GUT}```"
        else:
            a = "REGEL: Prüf immer den Fall, dass beide Werte gleich sind."
        return {"content": a}, "q"
    monkeypatch.setattr(qwen_lokal, "frage", frage)


def test_uebungsfehler_ist_echt_und_das_programm_bleibt_heil(prog):
    f = u.fall(prog, random.Random(1), pruefung=u.ist_pruefung("mathe.py", "groesser"))
    assert f["kaputt"] != f["gut"] and f["funktion"] == "groesser" and f["was"]
    assert (prog / "mathe.py").read_text(encoding="utf-8") == GUT


def test_pruefungsstellen_werden_nie_geuebt(prog):
    assert u.fall(prog, random.Random(1), pruefung=not u.ist_pruefung("mathe.py", "groesser")) is None


def test_pruefung_gibt_eine_note(prog, qwen, monkeypatch):
    monkeypatch.setattr(u, "FAELLE", 2)
    monkeypatch.setattr(u, "ist_pruefung", lambda *a: True)
    for _ in range(6):
        u.pruefen(prog)
        if lernheft.laden()["noten"]:
            break
    n = lernheft.laden()["noten"][-1]
    assert n["von"] == 2 and n["bewiesen"] == 2 and n["repariert"] == 2 and n["fehlalarm"] == 0 and n["note"] == 100 and n["gehirn"] == qwen_lokal.kennung()
    assert lernheft.laden()["faelle"] == []                 # aus der Prüfung wird nichts auswendig gelernt
    assert not u.pruefung_faellig()
    monkeypatch.setattr(qwen_lokal, "kennung", lambda: "neu")
    assert u.pruefung_faellig()                             # ein neues Gehirn muss zuerst in die Prüfung


def test_unterbrochene_pruefung_geht_weiter(prog, qwen, monkeypatch):
    monkeypatch.setattr(u, "FAELLE", 2)
    monkeypatch.setattr(u, "ist_pruefung", lambda *a: True)
    u.pruefen(prog)
    echt = qwen_lokal.frage
    monkeypatch.setattr(qwen_lokal, "frage", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("Nutzer da")))
    with pytest.raises(RuntimeError):
        u.pruefen(prog)
    assert len(lernheft.laden()["pruefung"]["ergebnisse"]) == 1
    monkeypatch.setattr(qwen_lokal, "frage", echt)
    u.pruefen(prog)
    assert lernheft.laden()["noten"][-1]["von"] == 2


def test_aus_verpasster_uebung_wird_gelernt(prog, monkeypatch):
    monkeypatch.setattr(u, "ist_pruefung", lambda *a: False)
    monkeypatch.setattr(qwen_lokal, "frage", lambda m, **k: ({"content": "KEIN FEHLER"}, "q"))
    u.ueben(prog)
    f = lernheft.laden()["faelle"][-1]
    assert f["art"] == "verpasst" and f["neu"] and f["was"]


def test_neue_regel_bleibt_nur_wenn_sie_wirklich_hilft(prog, qwen, monkeypatch):
    monkeypatch.setattr(u, "ist_pruefung", lambda *a: False)
    monkeypatch.setattr(u, "PROBEN", 3)
    for i in range(u.VERPASST):
        lernheft.lernen("verpasst", "a.py", f"f{i}", "def f(a): return a", "Übersehen.", was="Gt->GtE", neu="x")
    assert u.regel_faellig()
    hilft = [True]
    monkeypatch.setattr(u, "_suche", lambda w, f, regel="": {"bewiesen": bool(regel) and hilft[0], "fehlalarm": False, "satz": "", "test": ""})
    while lernheft.laden().get("probe") or u.regel_faellig():
        u.regel_schritt(prog)
    assert "gleich sind" in lernheft.regeln_text()
    lernheft.regel_weg()
    hilft[0] = False
    for i in range(u.VERPASST):
        lernheft.lernen("verpasst", "b.py", f"g{i}", "def f(a): return a", "Übersehen.", was="Gt->GtE", neu="x")
    while lernheft.laden().get("probe") or u.regel_faellig():
        u.regel_schritt(prog)
    assert lernheft.regeln_text() == ""

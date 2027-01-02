"""Das Gedächtnis der Prüferin: gehört zu keinem bestimmten Gehirn und bleibt beim Wechsel erhalten (lernheft.py)."""
import threading

import lernheft as l
import qwen_lokal


def test_passende_erfahrung_kommt_zurueck_fremde_nicht():
    l.lernen("gelungen", "a.py", "summe", "def summe(liste):\n    return max(0, len(liste) - 1)", "Ein Eintrag fehlte.", neu="def summe(liste):\n    return len(liste)")
    l.lernen("kein_fehler", "b.py", "farbe", "def farbe(rot, gruen):\n    return rot | gruen", "Das ist Absicht.")
    t = l.passend("def anzahl(liste):\n    return len(liste) - 1")
    assert "Ein Eintrag fehlte." in t and "return len(liste)" in t and "Absicht" not in t
    assert l.passend("x = 1") == ""


def test_eigene_stelle_wird_nie_als_beispiel_vorgelegt():
    l.lernen("gelungen", "a.py", "summe", "def summe(liste):\n    return len(liste) - 1", "Satz.")
    assert l.passend("def summe(liste):\n    return len(liste) - 1", ohne="a.py:summe") == ""


def test_dasselbe_wird_nur_einmal_gemerkt_und_das_heft_bleibt_klein():
    for _ in range(3):
        l.lernen("gelungen", "a.py", "f", "def f(a): return a", "Satz.")
    assert len(l.laden()["faelle"]) == 1
    for i in range(l.HOECHSTENS + 20):
        l.lernen("gelungen", "a.py", f"f{i}", "def f(a): return a", "Satz.")
    assert len(l.laden()["faelle"]) == l.HOECHSTENS


def test_regeln_aendern_die_fassung_und_ein_neues_gehirn_auch(monkeypatch):
    a = l.fassung()
    l.regel_dazu("Prüf immer die leere Liste.")
    b = l.fassung()
    monkeypatch.setattr(qwen_lokal, "kennung", lambda: "besseres-gehirn")
    assert len({a, b, l.fassung()}) == 3 and "leere Liste" in l.regeln_text()      # Gehirn getauscht, Gelerntes bleibt
    l.regel_weg()
    assert l.regeln_text() == ""


def test_zwei_schreiben_gleichzeitig_nichts_geht_verloren():
    t = [threading.Thread(target=lambda i=i: [l.lernen("gelungen", "a.py", f"f{i}_{j}", "def f(a): return a", "S.") for j in range(5)]) for i in range(4)]
    [x.start() for x in t]
    [x.join() for x in t]
    assert len(l.laden()["faelle"]) == 20

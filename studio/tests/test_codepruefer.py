"""Qwen als Codeprüfer: jeder Fund wird mit einem roten Test bewiesen, jede Reparatur mit einem grünen (codepruefer.py)."""
import time
from pathlib import Path

import pytest

import codepruefer as c
import gesundheit
import qwen_lokal

KAPUTT = 'def groesste(zahlen):\n    """Die größte Zahl, None bei leerer Liste."""\n    # Kommentar bleibt\n    return sorted(zahlen)[0] if zahlen else None\n'
HEIL = KAPUTT.replace("[0]", "[-1]")
TEST = "from mathe import groesste\n\n\ndef test_groesste():\n    assert groesste([1, 3, 2]) == 3\n"
FUND = f"1. Soll die größte liefern.\n```python\n{TEST}```\nFEHLER: Sie liefert die kleinste Zahl."


@pytest.fixture
def prog(tmp_path, monkeypatch):
    p = tmp_path / "prog"
    (p / "tests").mkdir(parents=True)
    (p / "mathe.py").write_text("X = 1\n\n\n" + KAPUTT + "\n\ndef danach(a):\n    b = a\n    c = b\n    return c\n", encoding="utf-8", newline="\n")
    (p / "tests" / "test_mathe.py").write_text("from mathe import danach\n\n\ndef test_danach():\n    assert danach(2) == 2\n", encoding="utf-8")
    monkeypatch.setattr(c, "DATEI", tmp_path / "codepruefer.json")
    return p


def antworten(monkeypatch, *texte):
    gefragt, rest = [], list(texte)

    def frage(m, **k):
        gefragt.append(m[-1]["content"])
        if not rest:
            raise RuntimeError("Qwen 4 darf gerade nicht arbeiten.")
        return {"content": rest.pop(0)}, "qwen"
    monkeypatch.setattr(qwen_lokal, "frage", frage)
    return gefragt


def test_fund_wird_bewiesen_repariert_und_liegt_bereit(prog, monkeypatch):
    antworten(monkeypatch, FUND, f"```python\n{HEIL}```", "KEIN FEHLER")
    r = c.schritt(prog)
    assert r["gelesen"] == 2 and r["bewiesen"] == 1 and r["repariert"] == 1
    f = c.offene()[0]
    assert f["datei"] == "mathe.py" and f["funktion"] == "groesste" and f["neu"] and "kleinste" in f["satz"]
    assert (prog / "mathe.py").read_text(encoding="utf-8").count("[0]") == 1           # das echte Programm bleibt unberührt
    assert len(list((prog / "tests").iterdir())) == 1


def test_reparatur_wird_in_die_werkbank_gesetzt_und_nur_die_funktion_aendert_sich(prog, monkeypatch):
    antworten(monkeypatch, FUND, f"```python\n{HEIL}```")
    c.schritt(prog)
    a = c.auftraege(prog)[0]
    vorher = (prog / "mathe.py").read_bytes()
    r = a["bauen"](prog, "", "reparatur")                  # hier dient der Ordner selbst als Werkbank
    nachher = (prog / "mathe.py").read_bytes()
    assert r["ok"] and nachher == vorher.replace(b"[0]", b"[-1]")
    assert (prog / "tests" / "test_fund_mathe_groesste.py").exists() and "ERKLÄRUNG FÜR DEN NUTZER" in r["text"]


def test_behauptung_ohne_beweis_zaehlt_nicht(prog, monkeypatch):
    gruen = FUND.replace("== 3", "== 1")                   # der Test ist schon jetzt grün: nichts bewiesen
    kaputter_test = FUND.replace("groesste([1, 3, 2])", "gibtsnicht()")
    for antwort in (gruen, kaputter_test, "FEHLER: Ich glaube, da stimmt etwas nicht."):
        c.DATEI.unlink(missing_ok=True)
        antworten(monkeypatch, antwort, "KEIN FEHLER")
        assert c.schritt(prog)["bewiesen"] == 0 and c.offene() == []


def test_gefaehrliche_tests_werden_nie_ausgefuehrt():
    gut = lambda x: c.erlaubt("from mathe import f\n\ndef test_a(tmp_path):\n    " + x + "\n", "mathe")
    assert gut("assert f(1) == 2") and gut("(tmp_path / 'a').write_text('x')")
    for x in ("import os", "__import__('os')", "eval('1')", "f.__globals__", "open('C:/x')", "from pathlib import Path; Path('C:/Users').rmdir()",
              "import subprocess", "f('/etc/passwd')", "f('..\\\\x')", "from pathlib import Path; Path.home()"):
        assert not gut(x), x
    assert not c.erlaubt("x = 1\n", "mathe") and not c.erlaubt("def test_a(:", "mathe")


def test_funktion_die_loescht_oder_sendet_wird_nicht_ausprobiert():
    text = "import os\n\n\ndef weg(p):\n    os.remove(p)\n\n\ndef a(p):\n    return weg(p)\n\n\ndef b(p):\n    return p\n"
    assert c.gefaehrlich(text, "weg") and c.gefaehrlich(text, "a") and not c.gefaehrlich(text, "b")


def test_probelauf_sperrt_netz_programme_und_loeschen(prog):
    for zeile in ("socket.create_connection(('127.0.0.1', 9))", "subprocess.run(['cmd'])", "os.remove('x')", "shutil.rmtree('x')"):
        t = f"import os, shutil, socket, subprocess\n\n\ndef test_a():\n    {zeile}\n"
        rc, text = c.probe(prog, {"tests/test_x.py": t})
        assert rc == 1 and "in der Probe gesperrt" in text
    assert not (prog / "tests" / "test_x.py").exists()


def test_reparatur_bekommt_drei_versuche_und_lernt_aus_dem_fehlschlag(prog, monkeypatch):
    schlecht = HEIL.replace("[-1]", "[1]")
    gefragt = antworten(monkeypatch, FUND, f"```python\n{schlecht}```", "ohne Code", f"```python\n{HEIL}```", "KEIN FEHLER")
    assert c.schritt(prog)["repariert"] == 1 and "assert" in gefragt[2]


def test_reparatur_darf_name_und_eingaben_nicht_aendern(prog, monkeypatch):
    anders = HEIL.replace("def groesste(zahlen)", "def groesste(liste)")
    antworten(monkeypatch, FUND, *[f"```python\n{anders}```"] * 3, "KEIN FEHLER")
    assert c.schritt(prog)["repariert"] == 0
    a = c.auftraege(prog)[0]                                 # bewiesen, aber nicht repariert: das übernimmt Claude
    assert "bauen" not in a and "test_groesste" in a["auftrag"] and "kleinste" in a["auftrag"]


def test_unterbrochen_macht_spaeter_dort_weiter(prog, monkeypatch):
    antworten(monkeypatch, "KEIN FEHLER")
    r = c.schritt(prog)
    assert r["gelesen"] == 1 and r["abgebrochen"]
    gefragt = antworten(monkeypatch, "KEIN FEHLER", "KEIN FEHLER")
    r = c.schritt(prog)
    assert r["gelesen"] == 1 and not r["abgebrochen"] and len(gefragt) == 1 and c.stand(prog)["rest"] == 0


def test_geaenderte_funktion_wird_neu_gelesen_und_alter_fund_verfaellt(prog, monkeypatch):
    antworten(monkeypatch, FUND, f"```python\n{HEIL}```", "KEIN FEHLER")
    c.schritt(prog)
    p = prog / "mathe.py"
    p.write_text(p.read_text(encoding="utf-8").replace("sorted(zahlen)", "sorted(set(zahlen))"), encoding="utf-8", newline="\n")
    assert c.auftraege(prog) == [] and c.stand(prog)["rest"] == 1


def test_aus_einem_abgelehnten_fund_lernt_es(prog, monkeypatch):
    antworten(monkeypatch, FUND, f"```python\n{HEIL}```", "KEIN FEHLER")
    c.schritt(prog)
    nr = c.offene()[0]["id"]
    c.abhaken(nr, "abgelehnt", "Das Verhalten ist so gewollt.")
    assert c.offene() == []
    p = prog / "mathe.py"
    p.write_text(p.read_text(encoding="utf-8").replace("b = a", "b = a + 0"), encoding="utf-8", newline="\n")
    gefragt = antworten(monkeypatch, "KEIN FEHLER")
    c.schritt(prog)
    assert "so gewollt" in gefragt[0]


def test_geschuetzte_dateien_bleiben_aussen_vor(prog):
    (prog / "schutz.py").write_text(KAPUTT, encoding="utf-8")
    (prog / "waechter_x.py").write_text(KAPUTT, encoding="utf-8")
    assert {d for d, *_ in c.warteschlange(prog)} == {"mathe.py"}


def test_bewiesener_fund_kommt_in_die_reparatur(prog, monkeypatch, tmp_path):
    import selbstverbesserung as sv
    antworten(monkeypatch, FUND, f"```python\n{HEIL}```", "KEIN FEHLER")
    c.schritt(prog)
    monkeypatch.setitem(sv.H, "programm", prog)
    monkeypatch.setitem(sv.H, "fehler_gruppen", lambda: [])
    monkeypatch.setitem(sv.H, "fehler_datei", tmp_path / "f.jsonl")
    monkeypatch.setitem(sv.H, "wuensche_datei", tmp_path / "w.md")
    a = sv._aufgaben({"versuche": {}, "jagd": {}})[0]
    assert a["art"] == "reparatur" and a["fund"] and callable(a["bauen"])


def test_testlauf_haengt_nie_an_einem_unterprogramm(tmp_path):
    """Beim Abbrechen endete nur die Hülle von Python, und Watson wartete für immer auf den Rest (02.01.2027)."""
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_a.py").write_text("import time\n\n\ndef test_a():\n    time.sleep(40)\n", encoding="utf-8")
    t = time.time()
    r = gesundheit._tests(Path(tmp_path), 4)
    assert r["fehlgeschlagen"] == 1 and "zu lange" in r["ausgabe"] and time.time() - t < 25


def test_stand_steht_bei_den_verbesserungen(monkeypatch):
    import watson_studio as ws
    zahlen = {"gelesen": 3, "rest": 7, "bewiesen": 2, "repariert": 1}
    monkeypatch.setattr(c, "stand", lambda programm: zahlen)
    r = ws.Api().selbst_liste()["pruefer"]
    assert {k: r[k] for k in zahlen} == zahlen and r["noten"] == [] and "dienst" in r


FALSCHER_TEST = TEST.replace("== 3", "== 9")


def test_vertan_beim_test_wird_berichtigt(prog, monkeypatch):
    """02.01.2027 gemessen: Qwen benannte den Fehler richtig, sein Test verlangte aber etwas Falsches. Dann war jede Reparatur vergeblich."""
    antworten(monkeypatch, FUND.replace("== 3", "== 9"), f"```python\n{HEIL}```", f"```python\n{TEST}```", "KEIN FEHLER")
    assert c.schritt(prog)["repariert"] == 1
    f = c.offene()[0]
    assert "== 3" in f["test"] and "== 9" not in f["test"] and "[-1]" in f["neu"]


def test_berichtigter_test_muss_vorher_rot_und_nachher_gruen_sein(prog, monkeypatch):
    monkeypatch.setattr(c, "VERSUCHE", 1)
    for falsch in (TEST.replace("== 3", "> 0"), FALSCHER_TEST, "import os\n" + TEST):          # war nie rot, ist immer noch rot, darf nicht laufen
        c.DATEI.unlink(missing_ok=True)
        antworten(monkeypatch, FUND.replace("== 3", "== 9"), *[f"```python\n{HEIL}```", f"```python\n{falsch}```"], "KEIN FEHLER")
        assert c.schritt(prog)["repariert"] == 0 and "== 9" in c.offene()[0]["test"]


def test_reparatur_die_einen_gruenen_test_bricht_gilt_nicht_auch_wenn_ein_anderer_schon_rot_war(prog, monkeypatch):
    (prog / "tests" / "test_mathe.py").write_text("import mathe\n\n\ndef test_schon_immer_rot():\n    assert mathe.X == 2\n\n\ndef test_leer():\n    assert mathe.groesste([]) is None\n", encoding="utf-8")
    monkeypatch.setattr(c, "VERSUCHE", 1)
    bricht = HEIL.replace(" if zahlen else None", "")
    antworten(monkeypatch, FUND, f"```python\n{bricht}```", "KEIN FEHLER")
    assert c.schritt(prog)["repariert"] == 0
    c.DATEI.unlink()
    antworten(monkeypatch, FUND, f"```python\n{HEIL}```", "KEIN FEHLER")
    assert c.schritt(prog)["repariert"] == 1

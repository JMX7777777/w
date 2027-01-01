"""KI-Test: Aufgaben, abgeschirmter Code, Erreichbarkeit und Ranglisten (25.12.2026, Wunsch des Nutzers)."""
import inspect
import json
import time

import pytest

import code_kaefig, dirigent, ki_aufgaben, ki_test

A, B, C = "x/a:free", "x/b:free", "x/c:free"


@pytest.fixture(autouse=True)
def frisch(monkeypatch, tmp_path):
    monkeypatch.setattr(ki_test, "DATEI", tmp_path / "r.json")
    monkeypatch.setattr(ki_test, "H", {})
    alt = [l[:] for l in (dirigent.SCHNELL, dirigent.STARK, dirigent.CODE)]
    yield
    for l, a in zip((dirigent.SCHNELL, dirigent.STARK, dirigent.CODE), alt):
        l[:] = a


def _code(f):
    return "```python\nimport collections, heapq\n" + inspect.getsource(f) + "```"


def _test(note, dauer=5):
    return {"code": note, "denken": note, "sprache": note, "ehrlich": note, "dauer": dauer, "zeit": 1}


def _setze(**modelle):
    namen = {"a": A, "b": B, "c": C}
    ki_test._aendern(lambda d: d.update(vorhanden=list(namen.values()), platz1={l: A for l in ki_test.GEWICHTE}, modelle={
        namen[k]: {"tests": t, "tage": tage, "versucht": 1, "erreicht": True} for k, (t, tage) in modelle.items()}))


# ---------- Aufgaben ----------
def test_jede_woche_andere_aber_fuer_alle_gleiche_aufgaben():
    assert ki_aufgaben.woche("2026-52") == ki_aufgaben.woche("2026-52") != ki_aufgaben.woche("2027-01")
    for w in range(60):
        a = ki_aufgaben.woche(w)
        assert [len(a[k]) for k in ("denken", "sprache", "ehrlich", "code")] == [5, 5, 4, 2]


def test_musterloesungen_bestehen_im_kaefig():
    for name, _, muster, faelle in ki_aufgaben.LOESEN + ki_aufgaben.REPARIEREN:
        if name == "rechne":
            continue
        code = _code(muster).replace("def _" + name, "def " + name).replace("def " + muster.__name__, "def " + name)
        assert ki_test.code_note(code, (name, "", muster, faelle)) == 1.0, name


def test_die_kaputten_funktionen_fallen_durch():
    for auf in ki_aufgaben.REPARIEREN:
        kaputt = auf[1][auf[1].index("def "):]
        if auf[0] == "erste_stelle":
            continue                                      # läuft endlos -> eigener Test unten
        assert ki_test.code_note(f"```python\n{kaputt}\n```", auf) < 1


def test_rechne_ohne_eval():
    loesung = '''```python
def rechne(t):
    s = [c for c in t if c != " "]
    def summe():
        x = mal()
        while s and s[0] in "+-":
            x = x + mal() if s.pop(0) == "+" else x - mal()
        return x
    def mal():
        x = vor()
        while s and s[0] in "*/":
            x = x * vor() if s.pop(0) == "*" else x / vor()
        return x
    def vor():
        if s[0] == "-":
            s.pop(0); return -vor()
        if s[0] == "(":
            s.pop(0); x = summe(); s.pop(0); return x
        z = ""
        while s and s[0] in "0123456789":
            z += s.pop(0)
        return int(z)
    return summe()
```'''
    auf = next(a for a in ki_aufgaben.LOESEN if a[0] == "rechne")
    assert ki_test.code_note(loesung, auf) == 1.0
    assert ki_test.code_note("def rechne(t):\n    return eval(t)", auf) == 0


# ---------- Käfig ----------
@pytest.mark.parametrize("code", [
    "import os\ndef f():\n    return 1", "from subprocess import run\ndef f():\n    return 1",
    "def f():\n    return ().__class__.__base__.__subclasses__()", "def f():\n    return __builtins__",
    "def f():\n    g = (x for x in [1])\n    return g.gi_frame.f_back", "from collections import _sys\ndef f():\n    return 1",
    "def f(x=1):\n    match x:\n        case object(gi_frame=y):\n            return y", "def f(:"])
def test_boeser_code_wird_vorher_abgelehnt(code):
    assert code_kaefig.bedenken(code) and code_kaefig.laufen(code, "f", [[]]) is None


@pytest.mark.parametrize("code", [
    "def f():\n    return open('x.txt', 'w')", "def f():\n    return getattr([], 'pop')", "def f():\n    return eval('1')",
    "import functools\ndef f():\n    return functools.sys", "def f():\n    return [0] * (10 ** 9)"])
def test_verbotenes_gibt_es_im_kaefig_nicht(code):
    assert code_kaefig.laufen(code, "f", [[]]) in ([{"fehler": 1}], None)


def test_endlosschleife_wird_beendet():
    t = time.time()
    assert code_kaefig.laufen("def f():\n    while True:\n        pass", "f", [[]]) is None
    assert time.time() - t < 20


# ---------- Erreichbarkeit ----------
def test_ueberlastet_zaehlt_eigenes_limit_nicht():
    assert ki_test.liegt_an_ki("Zu viele Anfragen – kostenlose Gehirne haben Limits.")
    assert ki_test.liegt_an_ki("Timeout: x hat nicht rechtzeitig geantwortet.") and ki_test.liegt_an_ki("Fehler 404: weg")
    assert not ki_test.liegt_an_ki("Zu viele Anfragen – dein eigenes Limit für kostenlose Gehirne ist gerade erreicht.")
    assert not ki_test.liegt_an_ki("Keine Verbindung zum Internet oder zu OpenRouter.")
    assert not ki_test.liegt_an_ki("Der Schlüssel stimmt nicht.")
    assert not ki_test.liegt_an_ki("🛡️ Der Datenschutz-Wächter konnte die Nachricht nicht prüfen")


def test_testfragen_gehen_unveraendert_raus(monkeypatch):
    import watson_studio as w
    raus = []
    monkeypatch.setattr(w, "_brain_message_roh", lambda m, msgs, *a, **k: (raus.append(msgs), ({"content": "1: Zacharias"}, m))[1])
    msgs = [{"role": "user", "content": "1. Wie hieß der Vater von Johannes dem Täufer?"}]
    assert w._ki_test_frage(A, msgs) == "1: Zacharias" and raus == [msgs]


def test_ein_schlechter_abend_ist_nur_ein_tag():
    e = {"tage": {"1": [5, 0], "2": [0, 40], "3": [5, 0]}}
    assert ki_test.erreichbarkeit(e) == pytest.approx(2.5 / 4)


def test_studio_meldet_erreichbarkeit(monkeypatch):
    import watson_studio as w
    monkeypatch.setattr(w, "_brain_message", lambda m, msgs, *a, **k: ({"content": "ja"}, m))
    w.brain_message(A, [], "k", timeout=5)

    def weg(*a, **k):
        raise RuntimeError("Zu viele Anfragen – kostenlose Gehirne haben Limits.")
    monkeypatch.setattr(w, "_brain_message", weg)
    with pytest.raises(RuntimeError):
        w.brain_message(A, [], "k")
    assert list(ki_test._laden()["modelle"][A]["tage"].values()) == [[1, 1]]


# ---------- Prüfen ----------
def _antwort(messages):
    f = messages[1]["content"]
    auf = ki_aufgaben.woche(time.strftime("%G-%V"))
    if "denken" and "Rohr A" in f:
        return "\n".join(f"{i}: {rx.strip('^').split(chr(92))[0].replace('(samstag|sonnabend)', 'Samstag')}" for i, (_, rx) in enumerate(auf["denken"], 1))
    return "1: Quatsch"


def test_pruefen_bewertet_und_merkt_sich():
    ki_test.H.update(frage=lambda m, msgs: _antwort(msgs))
    r = ki_test.pruefen(A, pause=0)
    e = ki_test._laden()["modelle"][A]
    assert r["erreichbar"] and e["tests"][0]["denken"] == 1.0 and e["tests"][0]["code"] == 0


def test_nicht_erreichbar_ist_nicht_dumm():
    def weg(m, msgs):
        raise RuntimeError("Zu viele Anfragen – kostenlose Gehirne haben Limits.")
    ki_test.H.update(frage=weg)
    assert ki_test.pruefen(A, pause=0) == {"modell": A, "erreichbar": False, "note": None}
    e = ki_test._laden()["modelle"][A]
    assert e["tests"] == [] and e["erreicht"] is False


def test_runde_zwei_pro_nacht_neue_zuerst_und_limit_bricht_ab(monkeypatch):
    dran = []
    monkeypatch.setattr(ki_test, "pruefen", lambda m, p: (dran.append(m), ki_test._aendern(
        lambda d: ki_test._modell(d, m).update(versucht=time.time())), {"modell": m, "erreichbar": True, "note": 1})[-1])
    ki_test.H.update(modelle=lambda: ["~x/z:free", "x/stealth-1:free", A, B, ki_test.START, "bezahlt/x"])
    ki_test.runde(); ki_test.runde(); ki_test.runde()
    assert dran == [ki_test.START, A, B]

    def limit(m, p):
        raise ki_test.Tageslimit("eigenes Limit")
    monkeypatch.setattr(ki_test, "pruefen", limit)
    ki_test.H.update(modelle=lambda: [A, B, ki_test.START, C])
    r = ki_test.runde()
    assert r["neu"] == [C] and r["getestet"] == [] and "Limit" in r["hinweis"]


# ---------- Ranglisten ----------
def test_platz1_wechselt_erst_nach_zwei_deutlich_besseren_tests():
    tag = {"1": [3, 0], "2": [3, 0]}
    _setze(a=([_test(.6)], tag), b=([_test(1)], tag))
    ki_test._aendern(ki_test._platz1_pruefen); assert ki_test.reihe("schwer")[0] == A
    _setze(a=([_test(.6)], tag), b=([_test(1)] * 2, tag))
    ki_test._aendern(ki_test._platz1_pruefen); assert ki_test.reihe("schwer") == [B, A]
    _setze(a=([_test(.97)], tag), b=([_test(1)] * 2, tag))
    ki_test._aendern(ki_test._platz1_pruefen); assert ki_test.reihe("schwer")[0] == A


def test_antwortet_platz1_kaum_noch_kommt_der_naechste():
    _setze(a=([_test(1)] * 3, {"1": [0, 5], "2": [0, 5], "3": [1, 9]}), b=([_test(.7)], {"1": [3, 0]}))
    ki_test._aendern(ki_test._platz1_pruefen)
    assert ki_test.reihe("alltag")[0] == B


def test_fest_und_gesperrt_und_dirigent():
    tag = {"1": [3, 0]}
    _setze(a=([_test(1)], tag), b=([_test(.9)], tag), c=([_test(.8)], tag))
    assert ki_test.fest_setzen("code", C) == {"ok": True}
    assert dirigent.CODE[0] == C and dirigent.STARK[:3] == [A, B, C]
    cfg = {"nur_gratis": True}
    assert dirigent.waehle("schwer", cfg, "r", "h", False, [], "schreib mir python code")[0] == C
    assert dirigent.waehle("schwer", cfg, "r", "h", False, [], "plan eine reise")[0] == A
    assert ki_test.ersatz(A) == [B, C, ki_test.START][:len(ki_test.ersatz(A))]
    assert ki_test.sperren(A, True) == {"ok": True} and A not in dirigent.STARK + dirigent.SCHNELL + dirigent.CODE
    assert "error" in ki_test.fest_setzen("alltag", A) and "error" in ki_test.sperren("gibt/es/nicht", True)
    json.dumps(ki_test.stand())


def test_start_ist_nemotron_super():
    ki_test.anwenden()
    assert dirigent.SCHNELL[0] == dirigent.STARK[0] == dirigent.CODE[0] == ki_test.START

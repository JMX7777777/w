"""Schneller zählt nur, wenn es gemessen ist und das Ergebnis genau gleich bleibt (tempo.py)."""
import pytest

import codepruefer as c
import qwen_lokal
import tempo

LANGSAM = 'def doppelte(liste):\n    """Alle Werte, die mehrmals vorkommen."""\n    out = []\n    for x in liste:\n        if liste.count(x) > 1 and x not in out:\n            out.append(x)\n    return out\n'
SCHNELL = 'def doppelte(liste):\n    """Alle Werte, die mehrmals vorkommen."""\n    gesehen, mehr = set(), set()\n    for x in liste:\n        (mehr if x in gesehen else gesehen).add(x)\n    return [x for x in dict.fromkeys(liste) if x in mehr]\n'


@pytest.fixture
def prog(tmp_path):
    p = tmp_path / "prog"
    (p / "tests").mkdir(parents=True)
    (p / "mathe.py").write_text(LANGSAM, encoding="utf-8", newline="\n")
    (p / "tests" / "test_mathe.py").write_text("from mathe import doppelte\n\n\ndef test_d():\n    assert doppelte(list(range(5000)) + [7, 3]) == [3, 7]\n    assert doppelte([]) == []\n", encoding="utf-8")
    return p


def antwort(monkeypatch, text):
    monkeypatch.setattr(qwen_lokal, "frage", lambda m, **k: ({"content": text}, "q"))


def test_schneller_und_gleich_wird_vorgeschlagen(prog, monkeypatch):
    antwort(monkeypatch, f"```python\n{SCHNELL}```")
    assert "schneller" in tempo.schritt(prog)
    f = c.offene()[0]
    assert f["art"] == "tempo" and "gesehen" in f["neu"]
    a = c.auftraege(prog)[0]
    assert a["art"] == "verbesserung" and a["bauen"](prog, "", "verbesserung")["ok"]
    assert "gesehen" in (prog / "mathe.py").read_text(encoding="utf-8") and len(list((prog / "tests").iterdir())) == 1


def test_schneller_aber_anders_oder_nicht_schneller_zaehlt_nicht(prog, monkeypatch):
    for text in (SCHNELL.replace("dict.fromkeys(liste)", "sorted(set(liste), reverse=True)"), LANGSAM.replace("out = []", "out = list()"), "SCHON GUT"):
        c.DATEI.unlink(missing_ok=True)
        antwort(monkeypatch, f"```python\n{text}```" if "def" in text else text)
        assert "nichts Schnelleres" in tempo.schritt(prog)
        assert c.offene() == []

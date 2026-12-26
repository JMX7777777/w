"""Nachtwartung meldet einen roten Gesundheits-Check an den Fehler-Sammler."""
import gesundheit
import wartung


def test_roter_check_wird_gemeldet(monkeypatch):
    gemeldet = []
    monkeypatch.setitem(wartung.H, "fehler_melden", lambda ort, exc=None, text="": gemeldet.append((ort, text)))
    monkeypatch.setattr(gesundheit, "pruefen", lambda ordner, timeout=600: {
        "ok": False, "tests": {"bestanden": 3, "fehlgeschlagen": 1, "ausgabe": "FAILED tests/test_x.py::test_y"},
        "pyflakes": [], "js": []})
    r = wartung.gesundheit_nacht()
    assert r["ok"] is False
    assert gemeldet and gemeldet[0][0] == "Gesundheits-Check" and "test_y" in gemeldet[0][1]


def test_gruener_check_meldet_nichts(monkeypatch):
    gemeldet = []
    monkeypatch.setitem(wartung.H, "fehler_melden", lambda *a, **k: gemeldet.append(a))
    monkeypatch.setattr(gesundheit, "pruefen", lambda ordner, timeout=600: {
        "ok": True, "tests": {"bestanden": 3, "fehlgeschlagen": 0, "ausgabe": ""}, "pyflakes": [], "js": []})
    assert wartung.gesundheit_nacht()["ok"] is True and not gemeldet

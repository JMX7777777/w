"""Dauerarbeit (01.01.2027): kleine Aufgaben, sobald Watson nicht gebraucht wird – Tag und Nacht, der Nutzer hat Vorrang."""
import time

import pytest

import dauerarbeit as da
import leerlauf


@pytest.fixture(autouse=True)
def frisch(monkeypatch, tmp_path):
    monkeypatch.setattr(da, "DATEI", tmp_path / "dauer.json")
    monkeypatch.setattr(da, "H", {})
    monkeypatch.setattr(da, "AUFGABEN", [])
    monkeypatch.setattr(da, "am_netz", lambda: True)
    monkeypatch.setattr(leerlauf, "_stand", {"gespraeche": 0, "zuletzt": 0})


def dazu(name, f=None, **k):
    lief = []
    da.AUFGABEN.append(da.Aufgabe(name, name, k.pop("alle", 3600), f or (lambda: lief.append(name)), **k))
    return lief


def test_arbeitet_nur_wenn_der_nutzer_ihn_nicht_braucht():
    lief = dazu("a")
    with leerlauf.gespraech():
        assert da.schritt() is None
    assert da.schritt() is None                         # gerade erst benutzt: 15 Minuten Ruhe
    leerlauf._stand["zuletzt"] = 0
    assert da.schritt()["name"] == "a" and lief == ["a"]


def test_wichtigstes_zuerst_dann_das_am_laengsten_faellige():
    dazu("unwichtig", vorrang=9)
    dazu("wichtig", vorrang=1)
    assert [da.schritt()["name"], da.schritt()["name"], da.schritt()] == ["wichtig", "unwichtig", None]


def test_erst_wieder_wenn_die_zeit_um_ist():
    dazu("a", alle=3600)
    jetzt = time.time()
    assert da.schritt(jetzt) and da.schritt(jetzt + 3000) is None and da.schritt(jetzt + 3700)


def test_schweres_nur_am_netzteil(monkeypatch):
    dazu("schwer", netzteil=True)
    monkeypatch.setattr(da, "am_netz", lambda: False)
    assert da.schritt() is None
    monkeypatch.setattr(da, "am_netz", lambda: True)
    assert da.schritt()["name"] == "schwer"


def test_claude_hat_eine_tagesgrenze():
    dazu("bauen", alle=0, claude=True)
    n = 0
    while da.schritt() and n < 50:
        n += 1
    assert n == da.CLAUDE_AM_TAG


def test_ohne_arbeit_zaehlt_kein_claude_auftrag():
    dazu("bauen", f=lambda: {"claude": 0}, alle=0, claude=True)
    for _ in range(da.CLAUDE_AM_TAG + 2):
        assert da.schritt()


def test_fehler_bremst_und_wird_gemeldet():
    gemeldet = []
    da.H["fehler_melden"] = lambda ort, e: gemeldet.append(ort)
    def kaputt():
        raise ValueError("x")
    dazu("a", f=kaputt, alle=60)
    jetzt = time.time()
    assert da.schritt(jetzt)["ok"] is False and gemeldet == ["Dauerarbeit/a"]
    da.schritt(jetzt + 200)
    assert da.schritt(jetzt + 400) is None               # nach zwei Fehlern wird die Pause länger


def test_aufgabe_kann_frueher_wiederkommen():
    dazu("a", f=lambda: {"weiter": 30}, alle=9999)
    jetzt = time.time()
    assert da.schritt(jetzt) and da.schritt(jetzt + 40)


def test_ueberfaelliges_wartet_nicht_ewig_auf_ruhe():
    eilt = []
    dazu("taeglich", alle=60, dringend=lambda: bool(eilt))
    leerlauf._stand["zuletzt"] = time.time()
    assert da.schritt() is None
    eilt.append(1)
    assert da.schritt()["name"] == "taeglich"


def test_was_gerade_nichts_zu_tun_hat_wird_uebersprungen():
    dazu("leer", vorrang=1, faellig=lambda: False)
    dazu("kaputt", vorrang=2, faellig=lambda: 1 / 0)
    dazu("a", vorrang=3)
    assert da.schritt()["name"] == "a" and da.schritt() is None


def test_ausschalten():
    dazu("a")
    da.H["an"] = lambda: False
    assert da.schritt() is None


def test_stand_fuer_die_anzeige():
    dazu("a", alle=3600)
    da.schritt()
    s = da.stand()
    assert s["heute"]["schritte"] == 1 and s["letzte"][0]["text"] == "a" and s["an"] is True


def test_neustart_nur_nachts_und_nur_wenn_etwas_neu_ist():
    um = lambda h: time.mktime(time.strptime(f"02.01.2027 {h:02d}:30", "%d.%m.%Y %H:%M"))
    assert da.neustart_noetig(um(3), gestartet=um(1), eingebaut=um(2))
    assert not da.neustart_noetig(um(14), gestartet=um(1), eingebaut=um(2))
    assert not da.neustart_noetig(um(3), gestartet=um(2), eingebaut=um(1))
    assert not da.neustart_noetig(um(3), gestartet=um(1), eingebaut=None)


def test_selbstkontrolle_meldet_erst_beim_zweiten_mal(monkeypatch):
    import selbsttest
    gemeldet = []
    da.H["fehler_melden"] = lambda ort, e=None, text="": gemeldet.append((ort, text))
    monkeypatch.setattr(selbsttest, "lauf", lambda: {"ok": 5, "kaputt": ["Finanzen", "Internet-Suche"], "uebersprungen": 0})
    assert da.selbstkontrolle()["weiter"] < 3600 and gemeldet == []
    da.selbstkontrolle()
    assert len(gemeldet) == 1 and gemeldet[0][0] == "Selbst-Kontrolle"
    assert "Finanzen" in gemeldet[0][1] and "Internet" not in gemeldet[0][1]      # kein Internet ist kein Programmfehler


def test_verlorene_faehigkeit_nimmt_die_letzte_verbesserung_zurueck(monkeypatch):
    import alltag
    import selbstverbesserung
    zurueck = []
    monkeypatch.setattr(alltag, "fest_pruefen", lambda: [])
    monkeypatch.setattr(alltag, "rueckschritte", lambda: [{"name": "Kontostand", "fest": True, "zuletzt_ok": 1000, "grund": ""}])
    monkeypatch.setattr(selbstverbesserung, "liste", lambda tage: [{"nr": 7, "status": "eingebaut", "fertig": 2000, "titel": "x"},
                                                                   {"nr": 6, "status": "eingebaut", "fertig": 500, "titel": "y"}])
    monkeypatch.setattr(selbstverbesserung, "rueckgaengig", lambda nr: zurueck.append(nr) or {"ok": True})
    da.alltag_fest()
    assert zurueck == [7]

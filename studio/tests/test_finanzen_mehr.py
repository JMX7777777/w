"""Finanzen, zweiter Teil (01.01.2027): Hinweise, Zahlungskalender, Sparziele, Verlauf, Spenden, Export. Alle Daten erfunden."""
import datetime

import pytest

import finanzen as f
from test_finanzen import HEUTE, KOPF, muster, ordner, voll, zeile  # noqa: F401


def lies(text):
    f.einlesen("a.csv", text.encode())
    return f.stand("2026-12", HEUTE)


def arten(s):
    return [h["art"] for h in s["hinweise"]]


# ---------- Hinweise ----------
def test_doppelt_abgebucht(ordner):
    s = lies(KOPF + zeile("10.12.26", "Laden Muster", "-49,90") + zeile("11.12.26", "Laden Muster", "-49,90"))
    h = next(h for h in s["hinweise"] if h["art"] == "doppelt")
    assert "Laden Muster" in h["text"] and "49,90 €" in h["text"]
    f.hinweis_ok(h["id"])
    assert "doppelt" not in arten(f.stand("2026-12", HEUTE))


def test_gewohnte_doppelte_sind_kein_hinweis(ordner):
    t = KOPF + "".join(zeile(f"{d:02}.{m}.26", "Schulessen", "-6,00") for m in (10, 11, 12) for d in (3, 4))
    assert "doppelt" not in arten(lies(t))


def test_ungewoehnlich_hoch(ordner):
    t = KOPF + "".join(zeile(f"{d:02}.11.26", "REWE Markt", f"-{40 + d},00") for d in (2, 6, 10, 15, 20, 25)) + zeile("12.12.26", "REWE Markt", "-210,00")
    assert "hoch" in arten(lies(t))


def test_teurer_frist_budget_und_minus(voll):
    assert "teurer" in arten(voll)
    v = next(x for x in voll["vertraege"] if "Netflix" in x["name"])
    f.vertrag_setzen(v["id"], {"frist": "2027-01-10"}); f.budget_setzen("Lebensmittel", "105")
    s = f.stand("2026-12", HEUTE)
    assert {"frist", "budget"} <= set(arten(s)) and "minus" not in arten(s)


def test_warnung_vor_minus(ordner):
    assert "minus" in arten(lies(muster().replace("1.500,00 €", "300,00 €").replace('"Gehalt"', '"Sonstiges"').replace("2.100,00", "10,00")))


def test_ruecklastschrift(ordner):
    assert "bank" in arten(lies(KOPF + zeile("10.12.26", "DKB AG", "-5,00", "Entgelt Rücklastschrift")))


# ---------- Kalender, Verlauf, Vergleich ----------
def test_kommende_zahlungen(voll):
    k = voll["kommend"]
    assert [x["tag"] for x in k] == sorted(x["tag"] for x in k)
    assert {"tag": "2027-01-01", "name": "Hausverwaltung Muster", "cent": -65000} in k
    assert any(x["cent"] == 210000 and x["tag"] == "2027-01-15" for x in k) and all(x["tag"] > "2026-12-20" for x in k)


def test_verlauf(voll):
    v = voll["verlauf"]
    assert [x["monat"] for x in v] == ["2026-10", "2026-11", "2026-12"]
    assert v[2]["ein"] == 210000 and v[2]["aus"] == voll["ausgaben"] and [x["teil"] for x in v] == [False, False, True]
    assert voll["sparquote"] == round(100 * (420000 - v[0]["aus"] - v[1]["aus"]) / 420000)


def test_vergleich_mit_dem_ueblichen(voll):
    k = next(x for x in voll["kategorien"] if x["name"] == "Lebensmittel")
    assert k["schnitt"] == round((8530 + 7245) / 2)


def test_pro_tag(voll):
    assert voll["pro_tag"] == voll["frei"] // 12                # 20. bis 31. Dezember


def test_pro_tag_nicht_bei_altem_stand(voll):
    assert f.stand("2026-12", datetime.date(2027, 1, 20))["pro_tag"] is None


# ---------- Sparziele ----------
def test_sparziel(voll):
    f.ziel_setzen({"name": "Urlaub", "ziel": "1.200", "gespart": "200", "bis": "2027-10-31"})
    z = f.stand("2026-12", HEUTE)["ziele"][0]
    assert (z["name"], z["ziel"], z["gespart"], z["pro_monat"]) == ("Urlaub", 120000, 20000, 10000)
    f.ziel_dazu(z["id"], "50")
    assert f.stand("2026-12", HEUTE)["ziele"][0]["gespart"] == 25000
    f.ziel_dazu(z["id"], "-9999")
    assert f.stand("2026-12", HEUTE)["ziele"][0]["gespart"] == 0
    f.ziel_weg(z["id"])
    assert f.stand("2026-12", HEUTE)["ziele"] == []


@pytest.mark.parametrize("was", [{"name": "", "ziel": "5"}, {"name": "x", "ziel": "0"}, {"name": "x", "ziel": "viel"}, {"name": "x", "ziel": "5", "bis": "bald"}])
def test_sparziel_falsch_ausgefuellt(voll, was):
    with pytest.raises(ValueError):
        f.ziel_setzen(was)


# ---------- Spenden, Export, Aufräumen ----------
def mit_spenden():
    return muster() + zeile("06.12.26", "Muster Kirche", "-100,00", "Spende") + zeile("08.11.26", "Muster Kirche", "-50,00", "Spende")


def test_spenden_je_jahr(ordner):
    s = lies(mit_spenden())["spenden"]
    assert s == [{"jahr": "2026", "cent": 15000, "wer": [{"name": "Muster Kirche", "cent": 15000, "anzahl": 2}]}]


def test_export(ordner):
    lies(mit_spenden() + zeile("09.12.26", "=HYPERLINK(1)", "-1,00"))
    e = f.export("spenden", "2026")
    assert e["name"] == "Spenden-2026.csv" and e["text"].startswith("\ufeff") and "06.12.2026;Muster Kirche" in e["text"] and "REWE" not in e["text"]
    a = f.export("umsaetze", "2026")["text"]
    assert "REWE Markt" in a and "'=HYPERLINK" in a and ";-1,00" in a            # Excel führt nichts aus
    with pytest.raises(ValueError):
        f.export("umsaetze", "../x")


def test_unsortiert(ordner):
    s = lies(KOPF + zeile("10.12.26", "Xyz Quark", "-9,00") * 2 + zeile("10.12.26", "REWE Markt", "-9,00"))
    assert [(u["wer"], u["anzahl"], u["cent"]) for u in s["unsortiert"]] == [("Xyz Quark", 2, 1800)]


def test_daten_von_gestern_laufen_weiter(ordner):
    lies(muster())
    d = f._laden()
    for k in ("ziele", "ok"):
        d.pop(k, None)
    f._speichern(d)
    s = f.stand("2026-12", HEUTE)
    assert s["ziele"] == [] and s["einnahmen"] == 210000
    f.ziel_setzen({"name": "Auto", "ziel": "100"})
    assert len(f._laden()["buchungen"]) == 16


# ---------- Fragen ----------
@pytest.mark.parametrize("frage, teile", [
    ("Wie viel habe ich dieses Jahr gespendet?", ["150,00 €", "2026"]),
    ("Wo kann ich sparen?", ["Netflix"]),
    ("Welche Abbuchungen kommen noch bei mir?", ["Hausverwaltung Muster", "01.01."]),
    ("Wurde bei mir etwas doppelt abgebucht?", ["nichts"])])
def test_neue_fragen(ordner, frage, teile):
    lies(mit_spenden())
    a = f.schnellantwort(frage, HEUTE)
    assert a and all(t in a for t in teile), a


@pytest.mark.parametrize("frage", ["Wo kann ich in der Stadt parken?", "Wie spende ich Blut?", "Wie kann ich Strom sparen?"])
def test_andere_fragen(ordner, frage):
    lies(muster())
    assert f.schnellantwort(frage, HEUTE) is None

def test_laptop_speichert_tabelle_ohne_zu_ueberschreiben(tmp_path, monkeypatch):
    import watson_studio as ws
    monkeypatch.setattr(ws.Path, "home", classmethod(lambda c: tmp_path))
    monkeypatch.setattr(f, "export", lambda art, jahr: {"name": "Spenden-2026.csv", "text": "\ufeffDatum;ä"})
    api = ws.Api.__new__(ws.Api)
    assert api.finanzen_export("spenden", "2026")["name"] == "Spenden-2026.csv"
    assert api.finanzen_export("spenden", "2026")["name"] == "Spenden-2026 (2).csv"
    assert api.finanzen_export("spenden", "2026")["name"] == "Spenden-2026 (3).csv"
    assert (tmp_path / "Downloads" / "Spenden-2026.csv").read_bytes().startswith(b"\xef\xbb\xbfDatum")

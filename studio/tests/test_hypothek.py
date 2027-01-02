"""Hypothek, Haus und Vermögen (02.01.2027). Alle Zahlen sind erfunden."""
import datetime

import pytest

import finanzen as f
import hypothek as h
from test_finanzen import HEUTE, KOPF, ordner, zeile  # noqa: F401
from test_kontoauszug import pdf

GUT = {"name": "Musterbank", "rest": "200.000", "zins": "3,6", "rate": "1.000", "bindung": "2036-12-31", "wert": "300.000", "stand": "2026-12-01"}


@pytest.fixture
def da(ordner):
    f.einlesen("u.csv", (KOPF + zeile("01.12.26", "REWE", "-50,00", "Einkauf") + zeile("02.12.26", "Beispiel GmbH", "2.000,00", "Gehalt")).encode("utf-8-sig"))


def test_plan_rechnet_auf_den_cent():
    p = h.plan(20_000_000, 3600, 100_000)
    assert p[0] == (60_000, 40_000, 19_960_000) and p[1] == (59_880, 40_120, 19_919_880)
    assert p[-1][2] == 0 and sum(t for _, t, _ in p) == 20_000_000 and len(p) == 306
    assert all(z + t == 100_000 for z, t, _ in p[:-1]) and sum(p[-1][:2]) <= 100_000


def test_plan_ohne_zins_und_zu_kleine_rate():
    assert len(h.plan(1_200_00, 0, 100_00)) == 12
    assert h.plan(20_000_000, 3600, 60_000) is None                 # nur Zinsen: wird nie weniger


def test_eintragen_und_bild(da):
    f.kredit_setzen(GUT)
    x = f.stand("2026-12", HEUTE)["hypothek"]
    k = x["kredite"][0]
    assert (x["wert"], k["name"], k["zins"], k["rate"], k["bindung"]) == (30_000_000, "Musterbank", 3600, 100_000, "2036-12-31")
    assert k["naechste"]["zins"] + k["naechste"]["tilgung"] == 100_000 and k["ende"] and k["rest_bindung"] < k["rest"]
    assert x["eigen"] == 30_000_000 - x["schuld"]
    mehr = {m["plus"]: m for m in k["mehr"]}
    assert mehr[10_000]["monate"] > 0 and mehr[10_000]["gespart"] > 0 and mehr[20_000]["monate"] > mehr[10_000]["monate"]


def test_restschuld_sinkt_mit_der_zeit():
    k = {"id": "a", "name": "x", "rest": 20_000_000, "zins": 3600, "rate": 100_000, "bindung": "", "stand": "2026-01-15"}
    assert h.bild(k, datetime.date(2026, 2, 14))["rest"] == 20_000_000
    assert h.bild(k, datetime.date(2026, 2, 15))["rest"] == 19_960_000
    assert h.bild(k, datetime.date(2025, 12, 1))["gilt"] is False
    assert h.bild(k, datetime.date(2090, 1, 1))["rest"] == 0


def test_vermoegen_zaehlt_haus_erst_ab_auszahlung(da):
    vorher = f.stand("2026-12", HEUTE)
    f.kredit_setzen({**GUT, "stand": "2027-06-01"})
    s = f.stand("2026-12", HEUTE)
    assert s["hypothek"]["ab"] == "2027-06-01" and s["hypothek"]["vermoegen"] == vorher["zusammen"]
    f.kredit_setzen({**GUT, "id": s["hypothek"]["kredite"][0]["id"]})
    s = f.stand("2026-12", HEUTE)
    assert len(s["hypothek"]["kredite"]) == 1 and s["hypothek"]["ab"] == ""
    assert s["hypothek"]["vermoegen"] == (vorher["zusammen"] or 0) + s["hypothek"]["eigen"]
    assert (s["ausgaben"], s["einnahmen"], s["verlauf_alle"]) == (vorher["ausgaben"], vorher["einnahmen"], vorher["verlauf_alle"])


def test_zwei_kredite_und_loeschen(da):
    f.kredit_setzen(GUT)
    f.kredit_setzen({**GUT, "name": "KfW", "rest": "50000", "rate": "300"})
    x = f.stand("2026-12", HEUTE)["hypothek"]
    assert len(x["kredite"]) == 2 and x["schuld"] == sum(k["rest"] for k in x["kredite"])
    f.kredit_weg(x["kredite"][0]["id"])
    assert len(f.stand("2026-12", HEUTE)["hypothek"]["kredite"]) == 1


@pytest.mark.parametrize("falsch", [{"rest": ""}, {"rest": "-5"}, {"zins": "abc"}, {"zins": "36"}, {"rate": "0"}, {"rate": ""}, {"stand": "morgen"}, {"bindung": "x"}])
def test_falsche_angaben_werden_erklaert(da, falsch):
    with pytest.raises(ValueError, match="[Bb]itte"):
        f.kredit_setzen({**GUT, **falsch})
    assert not f.stand("2026-12", HEUTE)["hypothek"]["kredite"]


ZEILEN = ["Darlehensvertrag Nr. 1234567", "Nettodarlehensbetrag 245.000,00 EUR", "Gebundener Sollzinssatz 3,65 % p.a.", "Effektiver Jahreszins 3,79 %",
          "Monatliche Rate 1.102,50 EUR", "Sollzinsbindung bis 30.12.2036", "Restschuld am Ende der Sollzinsbindung 180.000,00 EUR", "Kaufpreis des Objekts 310.000,00 EUR"]


def _pdf(zeilen):
    return pdf([[(50, 60 + 20 * i, z) for i, z in enumerate(zeilen)]])


def test_pdf_der_bank_wird_gelesen(da):
    r = f.einlesen("vertrag.pdf", _pdf(ZEILEN))["hypothek"]
    assert {k: v["wert"] for k, v in r.items()} == {"rest": "245.000,00", "zins": "3,65", "rate": "1.102,50", "bindung": "2036-12-30", "wert": "310.000,00"}
    assert "Nettodarlehensbetrag" in r["rest"]["stelle"]
    assert not f.stand("2026-12", HEUTE)["hypothek"]["kredite"]                 # erst der Nutzer speichert


def test_jahresauszug_nimmt_restschuld_mit_datum(da):
    r = f.einlesen("x.pdf", _pdf(["Darlehenskonto", "Darlehensbetrag 245.000,00", "Restschuld am 31.12.2026 240.100,55 EUR", "Sollzinssatz 3,65 %"]))["hypothek"]
    assert r["rest"]["wert"] == "240.100,55" and r["stand"]["wert"] == "2026-12-31"


def test_anderes_pdf_bleibt_abgelehnt(da):
    with pytest.raises(ValueError, match="kein Kontoauszug"):
        f.einlesen("x.pdf", _pdf(["Hallo Welt", "Rechnung 12,00 EUR"]))


def test_rueckblick_in_drei_saetzen(ordner):
    z = ""
    for m, e in ((9, "-100,00"), (10, "-100,00"), (11, "-400,00")):
        z += zeile(f"02.{m:02}.26", "Beispiel GmbH", "2.000,00", "Gehalt") + zeile(f"03.{m:02}.26", "REWE", e, "Einkauf") + zeile(f"28.{m:02}.26", "Netflix", "-10,00", "Abo")
    f.einlesen("u.csv", (KOPF + z + zeile("01.12.26", "REWE", "-5,00", "x")).encode("utf-8-sig"))
    r = f.stand("2026-12", HEUTE)["rueckblick"]
    assert r["monat"] == "2026-11" and len(r["saetze"]) == 3
    assert "2.000,00 €" in r["saetze"][0] and "410,00 €" in r["saetze"][0] and "1.590,00 €" in r["saetze"][0]
    assert "Lebensmittel" in r["saetze"][1] and "300,00 € mehr" in r["saetze"][2]


def test_frage_nach_der_restschuld(da):
    assert "noch nicht eingetragen" in f.schnellantwort("Wie viel schulden wir noch für unser Haus?", HEUTE)
    f.kredit_setzen(GUT)
    assert "€" in f.schnellantwort("Wie hoch ist unsere Restschuld?", HEUTE)

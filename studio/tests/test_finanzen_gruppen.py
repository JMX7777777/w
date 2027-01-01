"""Eigene Gruppen (02.01.2027): anlegen, umbenennen, löschen und zurückholen. Alles erfunden."""
import pytest

import finanzen as f
from test_finanzen import HEUTE, KOPF, ordner, zeile  # noqa: F401


def stand():
    return f.stand("2026-12", HEUTE)


@pytest.fixture
def da(ordner):
    f.einlesen("u.csv", (KOPF + zeile("01.12.26", "REWE", "-50,00", "Einkauf") + zeile("02.12.26", "Muster Apotheke", "-20,00", "Salbe") + zeile("03.12.26", "Erika Fremd", "-30,00", "Hund")
                         + zeile("04.12.26", "Erika Fremd", "10,00", "zurueck")).encode("utf-8-sig"))
    return stand()


def namen(s):
    return {g["id"]: g["name"] for g in s["gruppen"]}


def summen(s):
    n = namen(s)
    return {n[k["name"]]: k["cent"] for k in s["kategorien"]}


def test_neue_gruppe_laesst_sich_benutzen(da):
    gid = f.gruppe_neu("  Unser   Hund ")["id"]
    s = stand()
    assert namen(s)[gid] == "Unser Hund" and gid in s["kategorien_liste"] and gid in s["budget_liste"]
    f.kategorie_setzen("Erika Fremd", gid)
    f.budget_setzen(gid, "100")
    s = stand()
    assert summen(s)["Unser Hund"] == 2000                                                                # 30 bezahlt, 10 zurück
    assert s["budgets"] == [{"kategorie": gid, "grenze": 10000, "benutzt": 2000}]
    assert "Unser Hund" in f.export("umsaetze", 2026, HEUTE)["text"] and gid not in f.export("umsaetze", 2026, HEUTE)["text"]
    assert "20,00" in f.schnellantwort("Wie viel habe ich im Dezember für Unser Hund ausgegeben?", HEUTE)


def test_umbenennen_behaelt_alle_buchungen(da):
    f.gruppe_name("Lebensmittel", "Essen daheim")
    s = stand()
    assert summen(s)["Essen daheim"] == 5000 and "Lebensmittel" not in namen(s).values()
    assert next(g for g in s["gruppen"] if g["id"] == "Lebensmittel")["anzahl"] == 1
    f.gruppe_name("Lebensmittel", "Lebensmittel")
    assert "Lebensmittel" in namen(stand()).values()


@pytest.mark.parametrize("name", ["", "   ", "einkaufen", "Gehalt", "Umbuchung", "x" * 31])
def test_ungueltige_und_doppelte_namen(da, name):
    with pytest.raises(ValueError):
        f.gruppe_neu(name)
    with pytest.raises(ValueError):
        f.gruppe_name("Haushalt", name)


def test_loeschen_verschiebt_die_buchungen_und_laesst_sich_zuruecknehmen(da):
    f.budget_setzen("Lebensmittel", "300")
    f.gruppe_weg("Lebensmittel", "Haushalt")
    s = stand()
    assert summen(s)["Haushalt"] == 5000 and "Lebensmittel" not in namen(s) and "Lebensmittel" not in s["kategorien_liste"] and s["budgets"] == []
    assert s["gruppen_weg"] == [{"id": "Lebensmittel", "name": "Lebensmittel", "nach": "Haushalt"}]
    with pytest.raises(ValueError):
        f.kategorie_setzen("REWE", "Lebensmittel")
    f.gruppe_weg("Haushalt", "Einkaufen")                                                                 # auch über zwei Schritte
    assert summen(stand())["Einkaufen"] == 5000
    f.gruppe_zurueck("Lebensmittel")
    s = stand()
    assert summen(s)["Lebensmittel"] == 5000 and s["budgets"][0]["grenze"] == 30000


def test_im_kreis_loeschen_geht_nicht(da):
    f.gruppe_weg("Haushalt", "Einkaufen")
    with pytest.raises(ValueError):
        f.gruppe_weg("Einkaufen", "Haushalt")
    f.gruppe_weg("Einkaufen", "Wohnen")
    f.gruppe_zurueck("Haushalt")
    with pytest.raises(ValueError):
        f.gruppe_weg("Haushalt", "Haushalt")
    f.gruppe_weg("Wohnen", "Haushalt")
    assert stand()["ausgaben"] == da["ausgaben"]                                                           # kein Cent verschwindet


def test_feste_gruppen_bleiben(da):
    for gid in ("Sonstiges", "Gehalt", "Umbuchung", "gibtsnicht"):
        with pytest.raises(ValueError):
            f.gruppe_weg(gid, "Haushalt")


def test_geloeschte_gruppe_neu_anlegen_holt_sie_zurueck(da):
    f.gruppe_weg("Lebensmittel", "Sonstiges")
    assert f.gruppe_neu("lebensmittel")["id"] == "Lebensmittel" and summen(stand())["Lebensmittel"] == 5000


def test_vertippte_leere_gruppe_verschwindet_ganz(da):
    f.gruppe_weg(f.gruppe_neu("Hunt")["id"], "Sonstiges")
    assert stand()["gruppen_weg"] == []


def test_gruppen_ueberleben_das_loeschen_der_umsaetze(da):
    gid = f.gruppe_neu("Hund")["id"]
    f.loeschen("umsaetze")
    assert gid in {g["id"] for g in f.stand(None, HEUTE)["gruppen"]}

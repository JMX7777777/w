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


@pytest.mark.parametrize("name", ["", "   ", "einkaufen", "Gehalt", "eigenes konto", "x" * 31])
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
    for gid in ("Sonstiges", "Zinsen", "gibtsnicht"):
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


# ---------- Jeder Eintrag der Auswahlliste gehört dem Nutzer, auch Gehalt, Elterngeld und eigenes Konto ----------
def test_auch_feste_eintraege_lassen_sich_aus_der_liste_nehmen(da):
    for gid in ("Lohnersatz", "Kindergeld", "Umbuchung", "Sparen", "Hauskauf", "Erstattung", "Andere Eingänge"):
        f.gruppe_weg(gid)
        s = stand()
        assert gid not in s["eingang_liste"] + s["kategorien_liste"] + [e["id"] for e in s["eintraege"]]
        assert {"id": gid, "name": s["namen"].get(gid, gid), "nach": ""} in s["gruppen_weg"]
    assert (stand()["ausgaben"], stand()["einnahmen"]) == (da["ausgaben"], da["einnahmen"])               # nur die Liste ist kürzer, die Rechnung bleibt
    f.gruppe_zurueck("Lohnersatz")
    assert "Lohnersatz" in stand()["eingang_liste"] and "Lohnersatz" not in {g["id"] for g in stand()["gruppen_weg"]}


def test_gehalt_zaehlt_weiter_auch_wenn_es_nicht_mehr_in_der_liste_steht(ordner):
    f.einlesen("u.csv", (KOPF + zeile("01.12.26", "Muster GmbH", "2000,00", "Gehalt Dezember")).encode("utf-8-sig"))
    f.gruppe_weg("Gehalt")
    assert stand()["einnahmen"] == 200000


def test_feste_eintraege_umbenennen(da):
    f.gruppe_name("Umbuchung", "Unser Konto")
    f.gruppe_name("Gehalt", "Lohn")
    s = stand()
    assert s["namen"]["Umbuchung"] == "Unser Konto" and {"id": "Gehalt", "name": "Lohn"} in s["eintraege"]
    with pytest.raises(ValueError):
        f.gruppe_neu("lohn")


def test_loeschen_ohne_ziel_geht_nach_sonstiges(da):
    f.gruppe_weg("Lebensmittel")
    assert summen(stand())["Sonstiges"] >= 5000 and stand()["ausgaben"] == da["ausgaben"]


def test_sonstiges_darf_anders_heissen_aber_bleibt(da):
    f.gruppe_name("Sonstiges", "Rest")
    with pytest.raises(ValueError, match="Rest"):
        f.gruppe_weg("Sonstiges")


def test_weggenommener_eintrag_kommt_beim_anlegen_zurueck(da):
    f.gruppe_weg("Kindergeld")
    assert f.gruppe_neu("kindergeld")["id"] == "Kindergeld" and "Kindergeld" in stand()["eingang_liste"]


# ---------- Funde des zweiten Prüfers (02.01.2027) ----------
@pytest.fixture
def viel(ordner):
    z = "".join(zeile(f"0{t}.{m}.26", "ALDI Beispiel", "-44,10", "Einkauf") for m in ("09", "10", "11", "12") for t in (3,))
    f.einlesen("u.csv", (KOPF + z + zeile("05.12.26", "REWE", "-50,00", "Einkauf") + zeile("06.12.26", "REWE", "20,00", "Ruecksendung")
                         + zeile("07.12.26", "Muster Apotheke", "-30,00", "Salbe") + zeile("08.12.26", "Muster Krankenversicherung", "12,00", "Leistung")
                         + zeile("09.12.26", "Spende Beispielhilfe", "-25,00", "Spende")).encode("utf-8-sig"))
    return stand()


def zahlen(s):
    return {k: s[k] for k in ("ausgaben", "einnahmen", "andere_eingaenge", "fix", "frei", "offen", "arzt", "spenden") if k in s}


@pytest.mark.parametrize("gid", ["Lebensmittel", "Gesundheit", "Spenden & Gemeinde"])
def test_loeschen_aendert_keine_summe_und_stellt_keine_neuen_fragen(viel, gid):
    f.gruppe_weg(gid)
    s = stand()
    assert zahlen(s) == zahlen(viel)
    for k in ("vertraege", "unsortiert", "eingaenge_offen", "vorschlaege"):
        assert len(s[k]) == len(viel[k]), k


def test_ruecksendung_an_geloeschte_eigene_gruppe_senkt_weiter_die_ausgaben(viel):
    gid = f.gruppe_neu("Markt")["id"]
    f.kategorie_setzen("REWE", gid)
    f.gruppe_weg(gid)
    assert stand()["ausgaben"] == viel["ausgaben"]


def test_kein_name_doppelt_beim_zurueckholen(da):
    f.gruppe_weg("Umbuchung")
    f.gruppe_name("Wohnen", "Eigenes Konto")
    with pytest.raises(ValueError, match="gibt es schon"):
        f.gruppe_zurueck("Umbuchung")


def test_unsichtbare_namen_sind_frei(da):
    assert f.gruppe_neu("Umbuchung")["id"].startswith("gruppe-")


def test_zuordnung_laesst_sich_rueckgaengig_machen(da):
    vorher = summen(da)
    r = f.mit_zurueck(f.kategorie_setzen, "REWE", "Freizeit")
    assert summen(stand())["Freizeit"] == 5000
    f.zurueck(r["zurueck"])
    assert summen(stand()) == vorher
    with pytest.raises(ValueError):
        f.zurueck(r["zurueck"])


def test_rueckgaengig_ueberschreibt_nichts_neueres(da):
    r = f.mit_zurueck(f.kategorie_setzen, "REWE", "Freizeit")
    f.gruppe_neu("Hund")
    with pytest.raises(ValueError):
        f.zurueck(r["zurueck"])
    assert "Hund" in namen(stand()).values()

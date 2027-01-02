"""Finanzen, dritter Teil (01.01.2027): einzeln zuordnen, Amazon-Bestellnummer, Daten löschen und neu laden, Renault Bank, Hauskauf. Alles erfunden."""
import datetime

import pytest

import finanzen as f
import kontoauszug as k
from test_finanzen import HEUTE, KOPF, ordner, zeile  # noqa: F401
from test_kontoauszug import JAN24, neu, pdf

AM = "AMAZON PAYMENTS EUROPE S.C.A."
A, B = "303-1111111-1111111", "303-2222222-2222222"


def lies(*zeilen):
    f.einlesen("u.csv", (KOPF + "".join(zeilen)).encode("utf-8-sig"))
    return stand()


def stand(monat="2026-12"):
    return f.stand(monat, HEUTE)


def familie():
    return lies(zeile("01.11.26", "Maria Beispiel", "-500,00", "Garage November"), zeile("01.12.26", "Maria Beispiel", "-500,00", "Garage Dezember"),
                zeile("02.12.26", "Maria Beispiel", "-200,00", "Ruecklage Kinder"), zeile("03.12.26", "Maria Beispiel", "-35,00", "Danke fuers Auslegen"))


def kats(s):
    return {b["zweck"]: b["kat"] for b in s["buchungen"]}


# ---------- genauer zuordnen ----------
def test_ueberweisungen_an_dieselbe_person_werden_nach_zweck_getrennt(ordner):
    s = familie()
    assert {(v["kategorie"], g["zweck"], g["anzahl"]) for v in s["vorschlaege"] for g in v["gruppen"]} == {("Wohnen", "Garage", 2), ("Sparen", "Ruecklage Kinder", 1)}
    assert [(u["wer"], u["anzahl"]) for u in s["unsortiert"]] == [("Maria Beispiel", 1)]                     # nur der Rest wird noch gefragt


def test_zuordnung_nach_zweck_laesst_die_anderen_in_ruhe(ordner):
    b = next(x for x in familie()["buchungen"] if x["zweck"] == "Garage Dezember")
    f.kategorie_setzen("Maria Beispiel", "Wohnen", "zweck", b["id"])
    assert kats(stand()) == {"Garage Dezember": "Wohnen", "Ruecklage Kinder": "Sonstiges", "Danke fuers Auslegen": "Sonstiges"}
    assert kats(stand("2026-11")) == {"Garage November": "Wohnen"}


def test_nur_diese_buchung_schlaegt_zweck_und_name(ordner):
    b = next(x for x in familie()["buchungen"] if x["zweck"] == "Ruecklage Kinder")
    f.kategorie_setzen("Maria Beispiel", "Freizeit")
    f.kategorie_setzen("Maria Beispiel", "Sparen", "nur", b["id"])
    assert kats(stand()) == {"Garage Dezember": "Freizeit", "Ruecklage Kinder": "Sparen", "Danke fuers Auslegen": "Freizeit"}
    f.kategorie_setzen("Maria Beispiel", "", "nur", b["id"])                                # zurücknehmen
    assert kats(stand())["Ruecklage Kinder"] == "Freizeit"
    with pytest.raises(ValueError):
        f.kategorie_setzen("Maria Beispiel", "Sparen", "nur", "gibtsnicht")


def test_alte_sammel_zuordnung_wird_noch_einmal_gefragt(ordner):
    familie()
    d = f._laden(); d["eigene"]["maria beispiel"] = "Sparen"; f._speichern(d)               # so hat es die alte Fassung gespeichert
    u = stand()["unsortiert"][0]
    assert u["wer"] == "Maria Beispiel" and u["bisher"] == "Sparen"
    f.kategorie_setzen("Maria Beispiel", "Sparen")                                          # ausdrücklich für alle bestätigt
    assert stand()["unsortiert"] == []


def test_gemerktes_laesst_sich_ansehen_und_vergessen(ordner):
    b = familie()["buchungen"][-1]
    f.kategorie_setzen("Maria Beispiel", "Wohnen", "zweck", b["id"])
    g = stand()["gemerkt"]
    assert [(x["wer"], x["zweck"], x["kategorie"]) for x in g] == [("maria beispiel", "garage", "Wohnen")]
    f.zuordnung_weg(g[0]["id"])
    assert stand()["gemerkt"] == [] and {b["zweck"] for b in stand()["buchungen"] if b["vermutet"]} == {"Garage Dezember"}


def test_hinweis_vergleicht_nur_gleichen_zweck_und_zeigt_die_buchungen(ordner):
    s = lies(*[zeile(f"{t:02}.11.26", "Maria Beispiel", "-10,00", "Taschengeld") for t in (1, 5, 9, 13, 17, 21)], zeile("05.12.26", "Maria Beispiel", "-500,00", "Miete"))
    assert "hoch" not in [h["art"] for h in s["hinweise"]]
    s = lies(zeile("06.12.26", "Maria Beispiel", "-90,00", "Taschengeld"))
    h = next(h for h in s["hinweise"] if h["art"] == "hoch")
    assert [b["cent"] for b in h["buchungen"]] == [-9000]


# ---------- Amazon ----------
def test_gleicher_betrag_aber_verschiedene_bestellungen_ist_nicht_doppelt(ordner):
    s = lies(zeile("10.12.26", AM, "-17,49", A + " Amazon.de 1AB"), zeile("11.12.26", AM, "-17,49", B + " Amazon.de 2CD"))
    assert "doppelt" not in [h["art"] for h in s["hinweise"]]
    s = lies(zeile("14.12.26", AM, "-20,00", A + " Amazon.de 1AB"), zeile("15.12.26", AM, "-20,00", A + " Amazon.de 1AB"))
    assert "doppelt" in [h["art"] for h in s["hinweise"]]


def test_amazon_kauf_einzeln_benennen_und_zuordnen(ordner):
    s = lies(zeile("10.12.26", AM, "-17,49", A + " Amazon.de 1AB"), zeile("11.12.26", AM, "-17,49", B + " Amazon.de 2CD"))
    assert [b["bestellung"] for b in s["kaeufe"]] == [[B], [A]]
    b = s["kaeufe"][0]
    f.notiz_setzen(b["id"], "Kuchenform")
    f.kategorie_setzen(b["wer"], "Geschenke", "nur", b["id"])
    s = stand()
    assert [(x["notiz"], x["kat"]) for x in s["buchungen"]] == [("Kuchenform", "Geschenke"), ("", "Einkaufen")]
    assert [x["bestellung"] for x in s["kaeufe"]] == [[A]]


def test_bestellnummer_nur_bei_amazon(ordner):
    assert lies(zeile("10.12.26", "Anderer Laden", "-17,49", A))["buchungen"][0]["bestellung"] == []


# ---------- löschen und neu laden ----------
def test_umsaetze_loeschen_behaelt_zuordnungen_und_alles_loeschen_nicht(ordner):
    b = familie()["buchungen"][0]
    f.kategorie_setzen("", "Essen gehen", "nur", b["id"]); f.notiz_setzen(b["id"], "Pizza"); f.budget_setzen("Wohnen", "600")
    assert f.loeschen("umsaetze")["anzahl"] == 4
    assert stand()["leer"] and not f._laden()["konten"]
    familie()
    x = stand()["buchungen"][0]
    assert x["kat"] == "Essen gehen" and x["notiz"] == "Pizza" and stand()["budgets"]
    f.loeschen()
    assert not f.DATEI.exists()
    assert familie()["buchungen"][0]["notiz"] == "" and not stand()["budgets"]


def test_zeitraum_loeschen_und_kontoauszug_neu_einlesen(ordner):
    roh = neu(1, "29.12.2023", "01.02.2024", "1.000,00", "2.396,02", JAN24)
    n = f.einlesen("a.pdf", roh)["neu"]
    assert f.loeschen("umsaetze", von="2024-01-10", bis="2024-01-31")["anzahl"] == 2
    assert f.einlesen("a.pdf", roh)["neu"] == 2 and len(f._laden()["buchungen"]) == n          # nur das Gelöschte kommt wieder
    assert f.einlesen("a.pdf", roh)["neu"] == 0
    with pytest.raises(ValueError):
        f.loeschen("umsaetze", von="2024-02-10", bis="2024-01-31")


def test_ein_konto_loeschen(ordner):
    familie(); f.einlesen("r.pdf", renault())
    kid = next(x["id"] for x in stand()["konten"] if x["sparen"])
    f.loeschen("umsaetze", konto=kid)
    assert [x["name"] for x in stand()["konten"]] == ["Girokonto"] and len(f._laden()["buchungen"]) == 4


def test_csv_ersetzt_pdf_und_behaelt_notiz(ordner):
    f.einlesen("a.pdf", neu(1, "29.12.2023", "01.02.2024", "1.000,00", "2.396,02", JAN24))
    b = next(x for x in f.stand("2024-01", HEUTE)["buchungen"] if x["cent"] == -1399)
    f.notiz_setzen(b["id"], "Filmabend")
    lies(zeile("08.01.24", "Hausverwaltung Muster", "-650,00", "Miete"), zeile("15.01.24", "Netflix", "-12,99", "Abo"), zeile("16.01.24", "Telekom Deutschland GmbH", "-34,95", "x"), zeile("01.02.24", "Beispiel GmbH", "2.100,00", "Gehalt"))
    alle = f.stand("2024-01", HEUTE)["buchungen"]
    assert [x["notiz"] for x in alle if x["cent"] == -1399] == ["Filmabend"]


# ---------- Renault Bank ----------
REN = [("08.12. 08.12. Überweisungsgutschr.", ["Erika Muster", "Uebertrag Notgroschen"], "1.000,00 H"),
       ("15.12. 15.12. Überweisungsauftrag", ["Erika Muster", "Auszahlung TAN1:1 IBAN: DE00 BIC: X"], "250,00 S"),
       ("18.12. 30.12. Abschluss", ["2,00000% Habenzins 3112 1,50H", "Abschluss vom 01.12.2026 bis 18.12.2026"], "1,50 H"),
       ("18.12. 30.12. Kapitalertragsteuer aus", ["EUR 1,50 Habenzins per 18.12.2026"], "0,38 S")]


def renault(ende="5.751,12 H", buchungen=REN):
    s = [(50, 40, "Tagesgeld"), (50, 52, "EUR-Konto Kontonummer 470000001"), (50, 64, "Renault Bank direkt - Postfach 269 - 45952 Gladbeck"), (50, 76, "Kontoauszug Nr. 12/2026"),
         (50, 88, "IBAN: DE00 3052 0037 0000 0000 01 BIC: RCIDDE3NPAY"), (50, 110, "Bu-Tag Wert Vorgang"), (50, 122, "alter Kontostand vom 30.11.2026"), (550, 122, "5.000,00 H", "r")]
    y = 124
    for kopf, zeilen, betrag in buchungen:
        y += 12
        s += [(50, y, kopf), (550 if betrag.endswith("H") else 470, y, betrag, "r")]
        for z in zeilen:
            y += 10
            s.append((90, y, z))
    return pdf([s + [(150, y + 14, "neuer Kontostand vom 18.12.2026"), (550, y + 14, ende, "r"), (50, y + 40, "Allgemeiner Hinweis:")]])


def test_renault_auszug(ordner):
    a = k.lesen(renault())
    assert (a["name"], a["anfang"], a["ende"], a["bis"]) == ("Renault Tagesgeld", 500000, 575112, datetime.date(2026, 12, 18))
    assert [(b["tag"].isoformat(), b["cent"]) for b in a["buchungen"]] == [("2026-12-08", 100000), ("2026-12-15", -25000), ("2026-12-18", 150), ("2026-12-18", -38)]
    with pytest.raises(ValueError, match="passen nicht genau"):
        k.lesen(renault("5.751,13 H"))


def test_renault_neues_konto_ohne_datum_beim_alten_stand():
    text = "Tagesgeld\nRenault Bank direkt\nIBAN: DE00 3052 0037 0000 0000 01\nalter Kontostand 0,00 H\n02.01. 02.01. Überweisungsgutschr. 50,00 H\nErika Muster\nneuer Kontostand vom 31.01.2027 50,00 H"
    r = k._renault(text)
    assert r["stimmt"] and r["von"] == datetime.date(2027, 1, 2) and r["buchungen"][0]["text"] == "Erika Muster"


def test_gespartes_ist_nicht_frei_und_umbuchung_zaehlt_nicht(ordner):
    lies(zeile("07.12.26", "Erika Muster", "-1.000,00", "Uebertrag Notgroschen"), zeile("05.12.26", "REWE Markt", "-20,00", "x"))
    f.einlesen("r.pdf", renault())
    s = stand()
    assert s["kontostand"] == 150000 and s["zusammen"] == 150000 + 575112
    assert {x["name"]: x["sparen"] for x in s["konten"]} == {"Girokonto": False, "Renault Tagesgeld": True}
    assert s["ausgaben"] == 2000 + 38                                                        # zwischen den eigenen Konten ist nichts ausgegeben
    assert next(b["kat"] for b in s["buchungen"] if b["cent"] == 150) == "Zinsen"


# ---------- Hauskauf ----------
def test_hauskauf_steht_fuer_sich(ordner):
    s = lies(zeile("05.12.26", "Notariat Muster", "-1.200,00", "Kaufvertrag"), zeile("06.12.26", "Finanzkasse Muster", "-9.000,00", "Grunderwerbsteuer"), zeile("07.12.26", "REWE Markt", "-20,00", "x"))
    assert s["haus"]["cent"] == 1020000 and len(s["haus"]["buchungen"]) == 2
    assert s["ausgaben"] == 2000                                                             # der Alltag bleibt vergleichbar
    assert "Hauskauf" in s["kategorien_liste"] and "Hauskauf" not in s["budget_liste"]


def test_hauskauf_steht_beim_monat_getrennt_dabei(ordner):
    """02.01.2027: Im Monat muss klar stehen, was Nebenkosten fürs Haus waren und was wirklich zu viel ausgegeben wurde."""
    s = lies(zeile("01.12.26", "Muster GmbH", "1.000,00", "Gehalt Dezember"), zeile("05.12.26", "Notariat Muster", "-1.200,00", "Kaufvertrag"), zeile("07.12.26", "REWE Markt", "-1.100,00", "x"), zeile("30.12.26", "REWE Markt", "-50,00", "x"))
    assert s["haus_monat"] == 120000 and s["ausgaben"] - s["einnahmen"] == 15000
    assert [(m["monat"], m["haus"]) for m in s["verlauf"]] == [("2026-12", 120000)] and s["jahre"][0]["haus"] == 120000
    assert s["namen"]["Hauskauf"] == "Hauskauf und Nebenkosten"
    import datetime
    saetze = f.stand("2026-12", datetime.date(2027, 1, 2))["rueckblick"]["saetze"]
    assert "150,00" in saetze[0] and "1.200,00" in saetze[1] and "Hauskauf" in saetze[1] and "nicht mit" in saetze[1]


def test_ohne_hauskauf_kein_satz_dazu(ordner):
    import datetime
    lies(zeile("01.12.26", "Muster GmbH", "1.000,00", "Gehalt Dezember"), zeile("30.12.26", "REWE Markt", "-50,00", "x"))
    s = f.stand("2026-12", datetime.date(2027, 1, 2))
    assert s["haus_monat"] == 0 and not any("Hauskauf" in x for x in s["rueckblick"]["saetze"])

def test_anbindung(ordner):
    import watson_studio as ws
    b = familie()["buchungen"][0]
    api = ws.Api.__new__(ws.Api)
    assert api.finanzen("kategorie", {"wer": "x", "kategorie": "Geschenke", "umfang": "nur", "id": b["id"]})["ok"]
    assert api.finanzen("notiz", {"id": b["id"], "text": "Test"}) == {"ok": True}
    assert api.finanzen("loeschen", {"umfang": "umsaetze"})["anzahl"] == 4 and f.DATEI.exists()
    assert "error" in api.finanzen("loeschen", {"umfang": "quatsch"}) and f.DATEI.exists()

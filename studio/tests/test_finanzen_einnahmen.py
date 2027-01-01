"""Was wirklich Einkommen ist (01.01.2027): nur Gehalt, Kindergeld und Lohnersatz. Eigenes Geld und Erstattungen zählen nicht. Alles erfunden."""
import pytest

import finanzen as f
from test_finanzen import HEUTE, KOPF, ordner, zeile  # noqa: F401


def lies(*zeilen, haushalt=()):
    if haushalt:
        f.haushalt_setzen(list(haushalt))
    f.einlesen("u.csv", (KOPF + "".join(zeilen)).encode("utf-8-sig"))
    return f.stand("2026-12", HEUTE)


def kats(s):
    return {(b["wer"], b["cent"] > 0): b["kat"] for b in s["buchungen"]}


LOHN = zeile("01.12.26", "Muster Werk GmbH", "2.000,00", "Gehalt Dezember")


def test_nur_gehalt_kindergeld_und_lohnersatz_sind_einnahmen(ordner):
    s = lies(LOHN, zeile("02.12.26", "Bundesagentur für Arbeit - Familien", "250,00", "KG123"), zeile("03.12.26", "Bundesagentur für Arbeit-Service-Haus", "900,00", "A12"),
             zeile("04.12.26", "Erika Fremd", "5.000,00", "Danke"), zeile("05.12.26", "Muster Bausparkasse AG", "7.000,00", "Auszahlung"), zeile("06.12.26", "FA Musterstadt", "400,00", "ESt"))
    assert s["einnahmen"] == 315000 and s["verlauf"][-1]["ein"] == 315000 and s["jahre"][0]["ein"] == 315000
    assert s["einkommen"] == [{"name": "Gehalt", "cent": 200000}, {"name": "Lohnersatz", "cent": 90000}, {"name": "Kindergeld", "cent": 25000}]
    assert kats(s)[("Erika Fremd", True)] == "Andere Eingänge" and kats(s)[("Muster Bausparkasse AG", True)] == "Sparen"
    assert s["andere_eingaenge"] == 540000


def test_geld_von_eigenen_konten_ist_weder_einnahme_noch_ausgabe(ordner):
    s = lies(LOHN, zeile("02.12.26", "A. Beispiel und B. Beispiel", "-800,00", "Rücklage Strom"), zeile("03.12.26", "A. Beispiel und B. Beispiel", "900,00", "Urlaub"),
             zeile("04.12.26", "Anna Beispiel", "300,00", "zurück"), zeile("05.12.26", "Opa Karl Beispiel", "-50,00", "Strom"), haushalt=["Anna Beispiel", "Bernd Beispiel"])
    assert s["einnahmen"] == 200000 and s["ausgaben"] == 5000                                             # der Opa gehört nicht zum Haushalt
    assert {k for (w, _), k in kats(s).items() if w.startswith(("A.", "Anna"))} == {"Umbuchung"}
    assert s["eigene_bewegung"] == {"weg": 80000, "zurueck": 120000} and s["haushalt"] == ["Anna Beispiel", "Bernd Beispiel"]


def test_haushalt_braucht_vor_und_nachnamen(ordner):
    with pytest.raises(ValueError):
        f.haushalt_setzen(["Anna"])
    assert f.haushalt_setzen([" Anna  Beispiel ", "", "Anna Beispiel"])["haushalt"] == ["Anna Beispiel"]


def test_lastschrift_mit_dem_eigenen_namen_bleibt_ausgabe(ordner):
    s = lies(zeile("05.12.26", "Kita Musterverein Anna Beispiel", "-90,00", "Beitrag", "DE1", "M1"), haushalt=["Anna Beispiel"])
    assert s["ausgaben"] == 9000


def test_eigene_entscheidung_geht_vor(ordner):
    s = lies(LOHN, zeile("04.12.26", "Anna Beispiel", "-300,00", "Miete"), haushalt=["Anna Beispiel"])
    f.kategorie_setzen("Anna Beispiel", "Wohnen", "nur", next(b["id"] for b in s["buchungen"] if b["cent"] < 0))
    assert f.stand("2026-12", HEUTE)["ausgaben"] == 30000


def test_arztkosten_kommen_zurueck_und_senken_die_ausgaben(ordner):
    s = lies(LOHN, zeile("02.12.26", "Kinderarztpraxis Muster", "-200,00", "Rechnung 1"), zeile("03.12.26", "Privatärztliche Verrechnungsstelle", "-100,00", "Rechnung 2"),
             zeile("20.12.26", "Muster Kranken-Versicherung-Verein", "90,00", "Leistung"), zeile("21.12.26", "Beihilfestelle Muster", "150,00", "Bescheid"),
             zeile("22.12.26", "Muster Krankenversicherung AG", "-300,00", "Beitrag"))
    assert s["einnahmen"] == 200000 and s["ausgaben"] == 6000 + 30000                                     # der Beitrag ist eine Versicherung
    assert s["arzt"] == [{"jahr": "2026", "bezahlt": 30000, "zurueck": 24000}]


def test_ruecksendung_senkt_die_ausgabe_beim_laden(ordner):
    s = lies(zeile("02.12.26", "AMAZON EU S.A R.L.", "-80,00", "Kauf"), zeile("09.12.26", "AMAZON EU S.A R.L.", "80,00", "Retoure"))
    assert s["einnahmen"] == 0 and s["ausgaben"] == 0


def test_arbeitgeber_wird_auch_ohne_das_wort_gehalt_erkannt(ordner):
    s = lies(zeile("28.10.26", "Verein Musterhilfe eV Nord", "1.500,00", "Gehalt"), zeile("28.11.26", "Verein Musterhilfe eV Sued", "1.500,00", "11/26"), zeile("28.12.26", "Verein Musterhilfe eV Nord", "1.500,00", "12/26"))
    assert [m["ein"] for m in s["verlauf"]] == [150000] * 3


def test_unklare_eingaenge_werden_gefragt_und_gemerkt(ordner):
    s = lies(LOHN, zeile("04.12.26", "Erika Fremd", "500,00", "Dez"), zeile("05.12.26", "Erika Fremd", "-20,00", "Kuchen"))
    assert [(u["wer"], u["anzahl"], u["cent"]) for u in s["eingaenge_offen"]] == [("Erika Fremd", 1, 50000)]
    assert s["eingang_liste"] == ["Gehalt", "Kindergeld", "Lohnersatz", "Umbuchung", "Sparen", "Gesundheit", "Erstattung", "Andere Eingänge"]      # kurz genug für das Handy
    f.eingang_setzen("Erika Fremd", "Gehalt")
    s = f.stand("2026-12", HEUTE)
    assert s["einnahmen"] == 250000 and s["eingaenge_offen"] == [] and kats(s)[("Erika Fremd", False)] == "Sonstiges"
    g = next(g for g in s["gemerkt"] if g["kategorie"] == "Gehalt")
    f.zuordnung_weg(g["id"])
    assert f.stand("2026-12", HEUTE)["einnahmen"] == 200000
    f.eingang_setzen("Erika Fremd", "Andere Eingänge")                                                    # „kein Einkommen“ ist auch eine Antwort
    assert f.stand("2026-12", HEUTE)["eingaenge_offen"] == []
    with pytest.raises(ValueError):
        f.eingang_setzen("Erika Fremd", "Quatsch")


def test_schnellantwort_nennt_nur_echtes_einkommen(ordner):
    lies(LOHN, zeile("04.12.26", "Erika Fremd", "500,00", "Dez"))
    assert "2.000,00" in f.schnellantwort("Wie viel habe ich im Dezember verdient?", HEUTE)


def test_konto_bei_einer_reinen_sparbank_zaehlt_nicht(ordner):
    """Die Renault Bank hat nur Tages- und Festgeld (Bankleitzahl 30520000 und 30520037). Eine Autorate dort ist trotzdem eine Ausgabe."""
    spar = "DE00305200370000000001"
    roh = LOHN + (zeile("02.12.26", "Chris Anders", "-400,00", "Urlaub") + zeile("03.12.26", "Chris Anders", "100,00", "Urlaub") + zeile("04.12.26", "RCI Autobank", "-90,00", "Autokredit Rate", "DE1", "M1")).replace('"DE99"', f'"{spar}"')
    s = lies(roh)
    assert s["einnahmen"] == 200000 and s["ausgaben"] == 9000 and s["eigene_bewegung"] == {"weg": 40000, "zurueck": 10000}


def test_bankleitzahl_kommt_beim_erneuten_einlesen_dazu(ordner):
    roh = zeile("02.12.26", "Chris Anders", "-400,00", "Urlaub").replace('"DE99"', '"DE00 3052 0000 0000 0000 01"')
    lies(roh)
    d = f._laden()
    d["buchungen"][0].pop("blz")                                 # so sahen Buchungen bisher aus
    f._speichern(d)
    assert f.stand("2026-12", HEUTE)["ausgaben"] == 40000
    s = lies(roh)
    assert s["ausgaben"] == 0 and len(s["buchungen"]) == 1
    assert "0000000001" not in str(f._laden())                   # nur die Bank wird gemerkt, nie die fremde Kontonummer

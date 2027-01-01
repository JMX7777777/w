"""Finanzen erkennt selbst, was gekauft wurde, und legt Unsicheres zum Abnicken vor (01.01.2027). Alle Daten hier sind erfunden."""
import datetime

import pytest

import finanzen as f
import finanzen_worte as w
from test_finanzen import KOPF, zeile

HEUTE = datetime.date(2026, 12, 20)


@pytest.fixture
def ordner(tmp_path, monkeypatch):
    monkeypatch.setattr(f, "DATEI", tmp_path / "finanzen.dat")
    return tmp_path


def lesen(*zeilen):
    f.einlesen("a.csv", (KOPF + "".join(zeilen)).encode("utf-8-sig"))


def kat(wer, n=0):
    return [b for b in f._alles(HEUTE)[1] if wer.lower() in b["wer"].lower()][n]["kat"]


# ---------- Wörter ----------
@pytest.mark.parametrize("text, erwartet", [
    ("Waschmaschine 8 kg Frontlader", "Haushalt"), ("Akku-Staubsauger kabellos, tolles Geschenk für Mama", "Haushalt"), ("Kühlschrank mit Gefrierfach", "Haushalt"),
    ("Bratpfanne 28 cm", "Haushalt"), ("Spielzeug Waschmaschine für Kinder", "Kinder & Schule"), ("Buntstifte 24 Stück", "Kinder & Schule"), ("Windeln Größe 4", "Kinder & Schule"),
    ("Scheibenwischer vorne", "Auto & Reise"), ("Vitamin D3 Tropfen", "Gesundheit"), ("Geburtstagsgeschenk Staubsauger", "Geschenke")])
def test_ware(text, erwartet):
    assert w.ware(text)[0] == erwartet


@pytest.mark.parametrize("text", ["", "Rechnung 4711", "Autor Lesung", "Stromboli", "Automatik", "Geschenkidee"])
def test_keine_ware(text):
    assert w.ware(text) is None and w.hinweis(text) is None


def test_ware_im_verwendungszweck_schlaegt_den_laden(ordner):
    lesen(zeile("01.12.26", "MediaMarkt Musterstadt", "-399,00", "Waschmaschine"), zeile("02.12.26", "MediaMarkt Musterstadt", "-20,00", "Danke"))
    assert kat("mediamarkt") == "Haushalt" and kat("mediamarkt", 1) == "Einkaufen"


def test_amazon_artikel_bestimmen_die_kategorie_auch_gegen_die_alte_sammel_antwort(ordner):
    lesen(zeile("01.12.26", "AMAZON PAYMENTS EUROPE", "-89,00", "303-1111111-1111111 AMZN"), zeile("02.12.26", "AMAZON PAYMENTS EUROPE", "-9,00", "303-2222222-2222222 AMZN"))
    f.kategorie_setzen("AMAZON PAYMENTS EUROPE", "Geschenke")
    f.einlesen("b.csv", b"Order ID,Product Name\n303-1111111-1111111,Staubsauger ohne Beutel\n")
    assert kat("amazon") == "Haushalt" and kat("amazon", 1) == "Geschenke"


def test_eigene_antwort_fuer_eine_buchung_gewinnt_immer(ordner):
    lesen(zeile("01.12.26", "MediaMarkt Musterstadt", "-399,00", "Waschmaschine"))
    b = f._alles(HEUTE)[1][0]
    f.kategorie_setzen("", "Geschenke", "nur", b["id"])
    assert kat("mediamarkt") == "Geschenke"


def test_notiz_sagt_was_es_war(ordner):
    lesen(zeile("01.12.26", "AMAZON PAYMENTS EUROPE", "-89,00", "303-1111111-1111111 AMZN"))
    f.notiz_setzen(f._alles(HEUTE)[1][0]["id"], "Kühlschrank")
    assert kat("amazon") == "Haushalt"


@pytest.mark.parametrize("wer, erwartet", [("Dirk Rossmann GmbH", "Lebensmittel"), ("JYSK SE", "Haushalt"), ("SMYTHS TOYS", "Kinder & Schule"), ("Deichmann SE", "Einkaufen"), ("STAR Tankstelle", "Auto & Reise"), ("Backhaus Muster", "Essen gehen")])
def test_bekannte_laeden(ordner, wer, erwartet):
    lesen(zeile("01.12.26", wer, "-10,00", "VISA Debitkartenumsatz vom 01.12.2026"))
    assert kat(wer) == erwartet


# ---------- Zum Abnicken ----------
def unsicher():
    return [zeile("01.12.26", "Peter Beispiel", "-50,00", "Auto Anteil"), zeile("02.12.26", "Peter Beispiel", "-70,00", "Auto Anteil"),
            zeile("03.12.26", "Peter Beispiel", "-30,00", "Urlaub"), zeile("04.12.26", "Eva Beispiel", "-20,00", "Auto"), zeile("05.12.26", "Xyz Qrs", "-5,00", "Danke")]


def test_vorschlaege_stehen_nach_kategorie_zusammen(ordner):
    lesen(*unsicher())
    s = f.stand(heute=HEUTE)
    auto = next(v for v in s["vorschlaege"] if v["kategorie"] == "Auto & Reise")
    assert auto["anzahl"] == 4 and auto["cent"] == 17000 and len(auto["gruppen"]) == 3
    assert {g["wort"].lower() for g in auto["gruppen"]} == {"auto", "urlaub"}
    assert [u["wer"] for u in s["unsortiert"]] == ["Xyz Qrs"]  # was schon einen Vorschlag hat, wird nicht doppelt gefragt


def test_abnicken_gilt_auch_fuer_spaetere_buchungen(ordner):
    lesen(*unsicher())
    gruppen = [g for v in f.stand(heute=HEUTE)["vorschlaege"] for g in v["gruppen"] if g["wort"].lower() == "auto"]
    assert f.bestaetigen([g["id"] for g in gruppen]) == {"ok": True, "anzahl": 3}
    lesen(zeile("10.12.26", "Peter Beispiel", "-90,00", "Auto Anteil"))
    assert [b["kat"] for b in f._alles(HEUTE)[1] if "Auto" in b["zweck"]] == ["Auto & Reise"] * 4
    assert [g["wort"] for v in f.stand(heute=HEUTE)["vorschlaege"] for g in v["gruppen"]] == ["Urlaub"]


def test_vorschlag_aendern(ordner):
    lesen(*unsicher())
    g = next(g for v in f.stand(heute=HEUTE)["vorschlaege"] for g in v["gruppen"] if g["wort"] == "Urlaub")
    f.bestaetigen([g["id"]], "Freizeit")
    assert [b["kat"] for b in f._alles(HEUTE)[1] if b["zweck"] == "Urlaub"] == ["Freizeit"]


def test_dein_einkauf_ist_kein_hinweis_auf_lebensmittel():
    assert f.finanzen_worte.hinweis("Dein Einkauf") is None and f.finanzen_worte.hinweis("Einkauf Samstag")[0] == "Lebensmittel"


def test_unbekannter_vorschlag_und_falsche_kategorie(ordner):
    lesen(*unsicher())
    assert f.bestaetigen(["gibtsnicht"])["anzahl"] == 0
    with pytest.raises(ValueError):
        f.bestaetigen(["x"], "Quatsch")


# ---------- PayPal ----------
PP = '"Datum","Uhrzeit","Zeitzone","Name","Typ","Status","Währung","Brutto","Entgelt","Netto","Transaktionscode","Artikelbezeichnung","Zugehöriger Transaktionscode","Bankreferenz"\n'


def pp(tag, name, typ, betrag, code, was="", zu="", ref="", waehrung="EUR"):
    return f'"{tag}","10:00:00","CET","{name}","{typ}","Abgeschlossen","{waehrung}","{betrag}","0,00","{betrag}","{code}","{was}","{zu}","{ref}"\n'


def bank(tag, nr, betrag, wer=""):
    return zeile(tag, "PayPal Europe S.a.r.l. et Cie S.C.A", betrag, f"{nr}/PP.1234.PP/. {wer}, Ihr Einkauf bei {wer}")


def test_paypal_ueber_die_nummer(ordner):
    lesen(bank("05.12.26", "1000000000001", "-49,90"), bank("05.12.26", "1000000000002", "-49,90"))
    r = f.einlesen("pp.csv", (PP + pp("03.12.2026", "Muster Technik", "Zahlung", "-49,90", "A1", "Staubsauger Beutel") + pp("03.12.2026", "", "Bankgutschrift auf PayPal-Konto", "49,90", "A2", zu="A1", ref="1000000000002")).encode("utf-8-sig"))
    assert r["paypal"] == 1 and r["zugeordnet"] == 1
    b = f._alles(HEUTE)[1]
    assert not b[0].get("kauf") and b[1]["kauf"] == ["Staubsauger Beutel"] and b[1]["wer"] == "Muster Technik (PayPal)" and b[1]["kat"] == "Haushalt"


def test_paypal_ueber_betrag_und_datum_nur_wenn_eindeutig(ordner):
    lesen(bank("05.12.26", "1000000000001", "-12,34"), bank("06.12.26", "1000000000002", "-20,00"), bank("06.12.26", "1000000000003", "-20,00"))
    f.einlesen("pp.csv", (PP + pp("03.12.2026", "Muster Technik", "Zahlung", "-12,34", "A1", "Lampe") + pp("04.12.2026", "Anders", "Zahlung", "-20,00", "B1", "Buch")).encode())
    b = f._alles(HEUTE)[1]
    assert b[0]["kauf"] == ["Lampe"] and not b[1].get("kauf") and not b[2].get("kauf")


def test_paypal_haendler_entscheidet_bei_gleichem_betrag(ordner):
    lesen(bank("06.12.26", "1000000000002", "-20,00", "Laden Eins"), bank("06.12.26", "1000000000003", "-20,00", "Laden Zwei"))
    f.einlesen("pp.csv", (PP + pp("04.12.2026", "Laden Zwei", "Zahlung", "-20,00", "B1", "Lampe") + pp("04.12.2026", "Laden Eins", "Zahlung", "-20,00", "B2", "Buch")).encode())
    assert [x["kauf"] for x in f._alles(HEUTE)[1]] == [["Buch"], ["Lampe"]]


def test_paypal_fremde_waehrung_zaehlt_was_die_bank_abbucht(ordner):
    lesen(bank("05.12.26", "1000000000001", "-9,20"))
    f.einlesen("pp.csv", (PP + pp("03.12.2026", "Shop US", "Zahlung", "-10,00", "A1", "Kabel", waehrung="USD") + pp("03.12.2026", "", "Bankgutschrift auf PayPal-Konto", "9,20", "A2", zu="A1")).encode())
    assert f._alles(HEUTE)[1][0]["kauf"] == ["Kabel"]


def test_zwei_paypal_konten_und_zweimal_dieselbe_datei(ordner):
    lesen(bank("05.12.26", "1000000000001", "-12,34"), bank("05.12.26", "1000000000002", "-5,00"))
    eins, zwei = (PP + pp("03.12.2026", "M", "Zahlung", "-12,34", "A1", "Lampe")).encode(), (PP + pp("03.12.2026", "N", "Zahlung", "-5,00", "Z1", "Topf")).encode()
    for roh in (eins, zwei, eins):
        f.einlesen("pp.csv", roh)
    assert len(f._laden()["paypal"]) == 2 and [x["kauf"] for x in f._alles(HEUTE)[1]] == [["Lampe"], ["Topf"]]


def test_paypal_englisch_und_mit_strichpunkt(ordner):
    lesen(bank("05.12.26", "1000000000001", "-12,34"))
    f.einlesen("pp.csv", b"Date;Time;TimeZone;Name;Type;Status;Currency;Gross;Transaction ID;Item Title\n03/12/2026;10:00:00;CET;Shop;Payment;Completed;EUR;-12,34;A1;Lamp\n")
    assert f._alles(HEUTE)[1][0]["kauf"] == ["Lamp"]


def test_paypal_ohne_artikel_zeigt_wenigstens_den_haendler(ordner):
    lesen(bank("05.12.26", "1000000000001", "-12,34"))
    f.einlesen("pp.csv", (PP + pp("03.12.2026", "Muster Technik", "Zahlung", "-12,34", "A1")).encode())
    b = f._alles(HEUTE)[1][0]
    assert b["wer"] == "Muster Technik (PayPal)" and not b.get("kauf")


def test_paypal_datei_geht_an_kein_gehirn_im_internet():
    assert f.ist_bankdatei(PP + pp("03.12.2026", "M", "Zahlung", "-12,34", "A1"))


def test_paypal_nummer_zum_nachsehen(ordner):
    lesen(bank("19.12.26", "1000000000001", "-12,34"))
    k = f.stand(heute=HEUTE)["kaeufe"]
    assert len(k) == 1 and k[0]["paypal"] == "1000000000001" and k[0]["bestellung"] == []


# ---------- Nachschlagen statt raten ----------
KARTE = "VISA Debitkartenumsatz vom 01.12.2026"


@pytest.mark.parametrize("wer, zweck, soll", [
    ("Sparkasse Musterstadt", KARTE, "Bargeld"), ("Volksbank eG", KARTE, "Bargeld"), ("Raiffeisen Markt", KARTE, "Haushalt"),
    ("Backer Muster", KARTE, "Essen gehen"), ("Backerei Muster", KARTE, "Essen gehen"), ("Kitabeitrag Musterverein", "Beitrag", "Kinder & Schule"),
    ("STADT.MUSTERHAUSEN", KARTE, "Steuern & Gebühren"), ("Tiefgarage Musterplatz", KARTE, "Auto & Reise"), ("EDEKA Tankstelle", KARTE, "Auto & Reise"),
    ("IKEA Deutschland", KARTE, "Haushalt"), ("OBI Markt", KARTE, "Haushalt"), ("Kruidvat 1234", KARTE, "Lebensmittel"), ("Vergölst GmbH", KARTE, "Auto & Reise"),
    ("Union Investment Service Bank AG", "Sparplan 1", "Sparen"), ("Union Investment Service Bank AG", "x", "Sparen")])
def test_laeden_richtig(ordner, wer, zweck, soll):
    lesen(zeile("01.12.26", wer, "-50,00", zweck))
    assert f._alles(HEUTE)[1][0]["kat"] == soll


def test_marken_nur_bei_laeden_nicht_bei_menschen(ordner):
    """„Kruidvat“ ist ein Laden. Heißt ein Mensch wie eine Marke, darf eine Überweisung an ihn nicht einsortiert werden."""
    import finanzen_worte as w
    assert w.marke("Kruidvat 1234") == "Lebensmittel" and w.marke("Ganz Unbekannt") is None and len(w._marken()) > 2500
    lesen(zeile("01.12.26", "Kruidvat", "-50,00", "Danke"), zeile("02.12.26", "Kruidvat", "-50,00", KARTE))
    assert {b["tag"]: b["kat"] for b in f._alles(HEUTE)[1]} == {"2026-12-01": "Sonstiges", "2026-12-02": "Lebensmittel"}


def test_geprueft_gilt_fest_aber_der_nutzer_hat_recht(ordner):
    lesen(zeile("01.12.26", "Qrstu Laden", "-77,77", KARTE), zeile("02.12.26", "Vwxyz GmbH", "-5,00", KARTE))
    assert f.geprueft_setzen({"qrstu laden": "Freizeit", "vwxyz gmbh": "Quatsch"}) == 1
    b = {x["wer"]: x for x in f._alles(HEUTE)[1]}
    assert b["Qrstu Laden"]["kat"] == "Freizeit" and not b["Qrstu Laden"].get("vermutet") and b["Vwxyz GmbH"]["kat"] == "Sonstiges"
    assert f.stand(heute=HEUTE)["vorschlaege"] == []
    f.kategorie_setzen("Qrstu Laden", "Geschenke")
    assert kat("qrstu") == "Geschenke"


def test_kein_gehirn_raet_mehr_bei_den_finanzen():
    import dauerarbeit
    assert not hasattr(f, "vermuten") and not hasattr(dauerarbeit, "finanzen_vorschlagen")


def test_haeufigste_namen_zuerst(ordner):
    lesen(zeile("01.12.26", "Einmal Teuer", "-500,00", KARTE), *[zeile(f"0{i}.12.26", "Oft Klein", "-2,00", KARTE) for i in (2, 3, 4)])
    assert [u["wer"] for u in f.stand(heute=HEUTE)["unsortiert"]] == ["Oft Klein", "Einmal Teuer"]


# ---------- Vermutungen gelten sofort, der Nutzer muss nichts tun ----------
def test_vermutung_gilt_sofort_und_bleibt_aenderbar(ordner):
    lesen(*unsicher())
    s = f.stand(heute=HEUTE)
    auto = [b for b in s["buchungen"] if "Auto" in b["zweck"]]
    assert [(b["kat"], b["vermutet"]) for b in auto] == [("Auto & Reise", True)] * 3
    assert next(k["cent"] for k in s["kategorien"] if k["name"] == "Auto & Reise") == 17000
    assert sum(v["anzahl"] for v in s["vorschlaege"]) == 4                       # steht weiter zum Nachsehen da
    f.kategorie_setzen("", "Geschenke", "nur", auto[0]["id"])
    b = next(b for b in f.stand(heute=HEUTE)["buchungen"] if b["id"] == auto[0]["id"])
    assert b["kat"] == "Geschenke" and not b["vermutet"]


def test_sparen_wird_nur_vorgeschlagen_weil_es_aus_den_ausgaben_verschwindet(ordner):
    lesen(zeile("01.12.26", "Peter Beispiel", "-50,00", "Ruecklage"))
    s = f.stand(heute=HEUTE)
    assert s["buchungen"][0]["kat"] == "Sonstiges" and s["vorschlaege"][0]["kategorie"] == "Sparen" and s["vorschlaege"][0]["fragt"] and s["ausgaben"] == 5000

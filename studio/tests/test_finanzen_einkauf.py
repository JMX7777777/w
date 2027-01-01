"""PayPal-Händler und Amazon-Bestellungen zuordnen, Bankdateien vom Chat fernhalten (01.01.2027). Alle Daten sind erfunden."""
import io
import zipfile

import pytest

import finanzen as f
from test_finanzen import HEUTE, KOPF, ordner, zeile  # noqa: F401

PP = "PayPal Europe S.a.r.l. et Cie S.C.A"
AMA = ('"Website","Order ID","Order Date","Currency","Unit Price","Total Owed","Product Name"\n'
       '"Amazon.de","303-1234567-7654321","2026-12-01T10:00:00Z","EUR","19.99","19.99","Kinderbuch, Arche Noah"\n'
       '"Amazon.de","303-1234567-7654321","2026-12-01T10:00:00Z","EUR","5.00","5.00","Buntstifte"\n'
       '"Amazon.de","D01-1111111-2222222","2026-12-02T10:00:00Z","EUR","3.99","3.99","Film leihen"\n')


def lies(*zeilen):
    f.einlesen("u.csv", (KOPF + "".join(zeilen)).encode("utf-8-sig"))


def amazon_umsatz():
    lies(zeile("03.12.26", "AMAZON PAYMENTS EUROPE S.C.A.", "-24,99", "303-1234567-7654321 Amazon.de 2ABC"))


@pytest.mark.parametrize("zweck,name", [
    ("1049999999999/PP.1234.PP/. Spotify AB, Ihr Einkauf bei Spotify AB", "Spotify AB (PayPal)"),
    ("1049999999999 PP.1234.PP . Muster Schuhe GmbH, Ihr Einkauf bei Muster Schuhe GmbH", "Muster Schuhe GmbH (PayPal)"),
    ("1049999999999/. Blumen Beispiel, Ihr Einkauf bei Blumen Beispiel, Artikel-77", "Blumen Beispiel (PayPal)"),
    ("PP.1234.PP ABBUCHUNG VOM PAYPAL-KONTO", PP),
])
def test_paypal_zeigt_den_haendler(ordner, zweck, name):
    lies(zeile("03.12.26", PP, "-9,99", zweck))
    assert f.stand("2026-12", HEUTE)["buchungen"][0]["wer"] == name
    assert f._laden()["buchungen"][0]["wer"] == PP                     # gespeichert bleibt, was die Bank schrieb


def test_paypal_haendler_bekommt_eigene_kategorie_und_eigenen_vertrag(ordner):
    z = []
    for m in (10, 11, 12):
        z += [zeile(f"05.{m}.26", PP, "-9,99", "1/. Spotify AB, Ihr Einkauf bei Spotify AB", "LU1", "PP1"),
              zeile(f"09.{m}.26", PP, "-20,00", "1/. Zalando SE, Ihr Einkauf bei Zalando SE", "LU1", "PP1")]
    lies(*z)
    s = f.stand("2026-12", HEUTE)
    assert {b["wer"]: b["kat"] for b in s["buchungen"]} == {"Spotify AB (PayPal)": "Abos & Medien", "Zalando SE (PayPal)": "Einkaufen"}
    assert "Spotify AB (PayPal)" in {v["name"] for v in s["vertraege"]}


def test_alte_zuordnung_fuer_paypal_gilt_weiter_wenn_nichts_besseres_bekannt_ist(ordner):
    lies(zeile("03.12.26", PP, "-9,99", "1/. Xyzzy, Ihr Einkauf bei Xyzzy"), zeile("04.12.26", PP, "-9,99", "1/. Spotify AB, Ihr Einkauf bei Spotify AB"))
    f.kategorie_setzen(PP, "Freizeit")
    assert {b["wer"]: b["kat"] for b in f.stand("2026-12", HEUTE)["buchungen"]} == {"Xyzzy (PayPal)": "Freizeit", "Spotify AB (PayPal)": "Abos & Medien"}


def test_amazon_bestellungen_werden_der_buchung_zugeordnet(ordner):
    amazon_umsatz()
    r = f.einlesen("Retail.OrderHistory.2.csv", AMA.encode("utf-8-sig"))
    assert r["amazon"] == 2 and r["zugeordnet"] == 1 and r["neu"] == 0
    b = f.stand("2026-12", HEUTE)["buchungen"][0]
    assert b["kauf"] == ["Kinderbuch, Arche Noah", "Buntstifte"]
    assert len(f._laden()["buchungen"]) == 1                            # Bestellungen sind keine zusätzlichen Ausgaben


def test_amazon_als_zip_und_zweimal(ordner):
    amazon_umsatz()
    p = io.BytesIO()
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("Retail.OrderHistory.1/Retail.OrderHistory.1.csv", AMA)
        z.writestr("Sonstiges/liesmich.csv", "a,b\n1,2\n")
    for _ in range(2):
        r = f.einlesen("Your Orders.zip", p.getvalue())
    assert r["amazon"] == 2 and f.stand("2026-12", HEUTE)["buchungen"][0]["kauf"] == ["Kinderbuch, Arche Noah", "Buntstifte"]


def test_amazon_vor_den_umsaetzen(ordner):
    f.einlesen("a.csv", AMA.encode())
    assert f.stand(None, HEUTE)["leer"]
    amazon_umsatz()
    assert f.stand("2026-12", HEUTE)["buchungen"][0]["kauf"]


def test_fremdes_zip_wird_erklaert(ordner):
    p = io.BytesIO()
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("foto.txt", "x")
    with pytest.raises(ValueError, match="Amazon"):
        f.einlesen("x.zip", p.getvalue())
    with pytest.raises(ValueError):
        f.einlesen("x.zip", b"PK\x03\x04kaputt")


def test_bankdateien_werden_erkannt():
    assert f.ist_bankdatei(KOPF + zeile("03.12.26", "REWE", "-9,99"))
    assert f.ist_bankdatei("Kontoauszug 12/2024\nIBAN DE12 1203 0000 0000 0000 01\nKontostand am 04.12.2024 1.000,00 EUR")
    assert f.ist_bankdatei(AMA)
    for harmlos in ("", None, "Bitte überweise 20 Euro an DE12 1203 0000 0000 0000 01.", "Was steht auf einem Kontoauszug?",
                    "Gemeindebrief\nSpendenkonto: DE12 1203 0000 0000 0000 01"):
        assert not f.ist_bankdatei(harmlos)


def test_bankdatei_kommt_nicht_in_den_chat(tmp_path):
    import watson_studio as w
    p = tmp_path / "umsaetze.csv"
    p.write_text(KOPF + zeile("03.12.26", "Geheimer Laden", "-9,99"), encoding="utf-8")
    r = w.Api.dokument_lesen(w.Api.__new__(w.Api), str(p))
    assert r.get("bank") and "Finanzen" in r["error"] and not r.get("text") and "Geheimer" not in str(r)


def test_werkzeug_ergebnis_mit_bankdaten_geht_nicht_ans_gehirn():
    import watson_studio as w
    r = w.ohne_bankdaten(KOPF + zeile("03.12.26", "Geheimer Laden", "-9,99"))
    assert "Geheimer" not in r and "Finanzen" in r
    assert w.ohne_bankdaten("Wetter: sonnig") == "Wetter: sonnig"


def test_wohin_gehoert_das_zeigt_die_buchungen_dahinter(ordner):
    lang = "Rechnung 4711 vom 01.12.2026 Kundennummer 99 " + "Lieferung Posten " * 7
    lies(zeile("03.12.26", "Xyz Quark", "-9,00", lang), zeile("08.12.26", "Xyz Quark", "-12,00", "Rechnung 4712"))
    u = f.stand("2026-12", HEUTE)["unsortiert"][0]
    assert u["wer"] == "Xyz Quark" and [b["tag"] for b in u["buchungen"]] == ["2026-12-08", "2026-12-03"]      # neueste zuerst
    b = u["buchungen"][1]
    assert b["cent"] == -900 and b["zweck"] == lang.strip() and b["konto"] == "Girokonto" and b["art"] == "Ausgang"
    assert f.stand("2026-12", HEUTE)["buchungen"][1]["zweck"] == lang.strip()                                  # auch unter „Umsätze“ ungekürzt


def test_wohin_gehoert_das_zeigt_hoechstens_zwoelf_und_den_paypal_namen(ordner):
    lies(*[zeile(f"{t:02}.12.26", PP, "-5,00", f"{t}/. Xyzzy, Ihr Einkauf bei Xyzzy") for t in range(1, 16)])
    u = f.stand("2026-12", HEUTE)["unsortiert"][0]
    assert u["anzahl"] == 15 and len(u["buchungen"]) == 12 and u["buchungen"][0]["bank"] == PP


def test_buchung_aus_pdf_nennt_den_kontoauszug(ordner):
    from test_kontoauszug import jan24
    f.einlesen("a.pdf", jan24())
    b = f.stand("2024-01", HEUTE)["buchungen"] or f.stand(None, HEUTE)["buchungen"]
    assert b and all(len(x["auszug"]) == 2 and x["auszug"][0] <= x["tag"] <= x["auszug"][1] for x in b)

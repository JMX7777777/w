"""Kontoauszüge als PDF (01.01.2027, Wunsch des Nutzers): altes DKB-Format bis 2023, neues seit Herbst 2023. Alles hier ist erfunden."""
import datetime

import pytest

import finanzen as f
import kontoauszug as k
from test_finanzen import KOPF, ordner, zeile  # noqa: F401

IBAN = "DE00 1203 0000 0000 0000 01"


def pdf(seiten):
    """Kleines echtes PDF. seiten: Listen aus (x, y von oben, Text[, 'r' = x ist der rechte Rand]); Schrift Courier 8, also 4,8 breit."""
    teile, kinder = [b"<< /Type /Catalog /Pages 2 0 R >>", None, b"<< /Type /Font /Subtype /Type1 /BaseFont /Courier /Encoding /WinAnsiEncoding >>"], []
    for s in seiten:
        strom = b"BT /F1 8 Tf\n"
        for x, y, text, *r in s:
            x = x - 4.8 * len(text) if r else x
            roh = text.encode("cp1252").replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")
            strom += b"1 0 0 1 %.1f %.1f Tm (%s) Tj\n" % (x, 842 - y, roh)
        strom += b"ET"
        teile.append(b"<< /Length %d >>\nstream\n%s\nendstream" % (len(strom), strom))
        teile.append(b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents %d 0 R /Resources << /Font << /F1 3 0 R >> >> >>" % len(teile))
        kinder.append(b"%d 0 R" % len(teile))
    teile[1] = b"<< /Type /Pages /Kids [%s] /Count %d >>" % (b" ".join(kinder), len(kinder))
    out, orte = b"%PDF-1.4\n", []
    for i, t in enumerate(teile, 1):
        orte.append(len(out))
        out += b"%d 0 obj\n%s\nendobj\n" % (i, t)
    start = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(teile) + 1) + b"".join(b"%010d 00000 n \n" % o for o in orte)
    return out + b"trailer << /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF" % (len(teile) + 1, start)


def neu(nr, von, bis, alt, ende, buchungen, versatz=0, iban=IBAN, pro_seite=12):
    """Format seit Herbst 2023. buchungen: (Tag, Art, [Zeilen], Betrag). versatz: der Betrag steht etwas höher als das Datum."""
    jahr, out = bis[-4:], []
    stuecke = [buchungen[i:i + pro_seite] for i in range(0, len(buchungen), pro_seite)] or [[]]
    for n, teil in enumerate(stuecke):
        s = [(50, 60, f"Kontoauszug {nr}/{jahr} Seite {n + 1} von {len(stuecke)}"), (50, 72, f"Girokonto 1000000001, {iban}, DKB-Cash"),
             (50, 100, "Datum"), (120, 100, "Erläuterung"), (460, 100, "Betrag Soll EUR", "r"), (550, 100, "Betrag Haben EUR", "r")]
        y = 114
        if n == 0:
            s += [(120, y, f"Kontostand am {von}, Auszug Nr. {nr - 1}"), (550, y - versatz, alt, "r")]
        for tag, art, zeilen, betrag in teil:
            y += 14
            s += [(50, y, tag), (120, y, art), (460 if betrag[0] == "-" else 550, y - versatz, betrag, "r")]
            for z in zeilen:
                y += 10
                s.append((120, y, z))
        if n == len(stuecke) - 1:
            y += 16
            s += [(120, y, f"Kontostand am {bis} um 18:05 Uhr"), (550, y - versatz, ende, "r"), (50, y + 20, "Gesamtumsatzsummen Summe Soll EUR Anzahl")]
            s += [(50, y + 40, "01.01.2020"), (120, y + 40, "gehört nicht dazu"), (550, y + 40, "9,99", "r")]
        s.append((50, 800, "Deutsche Kreditbank AG Vorsitzender des Aufsichtsrats"))
        out.append(s)
    return pdf(out)


def alt(nr, von, bis, anfang, ende, buchungen, iban=IBAN):
    """Format bis Sommer 2023: Datum ohne Jahr, kein Vorzeichen, der Kontostand steht am Schluss."""
    s = [(50, 60, f"Kontoauszug Nummer 00{nr} / {bis[-4:]} vom {von} bis {bis}"), (50, 72, f"Kontonummer 1000000001 / IBAN {iban}"),
         (50, 100, "Bu.Tag"), (90, 100, "Wert"), (130, 100, "Wir haben für Sie gebucht"), (460, 100, "Belastung in EUR", "r"), (550, 100, "Gutschrift in EUR", "r")]
    y = 104
    for tag, art, zeilen, betrag in buchungen:
        y += 14
        s += [(50, y, tag), (90, y, tag), (130, y, art), (460 if betrag[0] == "-" else 550, y, betrag.lstrip("-"), "r")]
        for z in zeilen:
            y += 10
            s.append((130, y, z))
    s += [(130, y + 20, f"ALTER KONTOSTAND {anfang} EUR"), (130, y + 32, f"NEUER KONTOSTAND {ende} EUR"), (50, y + 50, "31.12."), (90, y + 50, "31.12."), (460, y + 50, "5,00", "r"),
          (50, 800, "DEUTSCHE KREDITBANK AG IBAN: DE00 Seite 1 von 1")]
    return pdf([s])


JAN24 = [("08.01.2024", "Überweisung / Wert: 09.01.2024", ["Hausverwaltung Muster Miete Januar 2024"], "-650,00"),
         ("15.01.2024", "Kartenzahlung", ["NETFLIX.COM/18665797172/../DE 2024-01-14T01:56", "Debitk.09 2099-12 Zahl.System VISA Debit"], "-13,99"),
         ("16.01.2024", "Basislastschrift", ["Vodafone GmbH Kundennummer 123456789", "Gläubiger-ID: DE68VFW00000020935"], "-39,99"),
         ("01.02.2024", "Zahlungseingang", ["Beispiel GmbH Gehalt"], "2.100,00")]


def jan24(**kw):
    return neu(2, "04.01.2024", "02.02.2024", "1.000,00", "2.396,02", JAN24, **kw)


@pytest.mark.parametrize("versatz", [0, 3, 5])
def test_neues_format(ordner, versatz):
    r = f.einlesen("Kontoauszug.pdf", jan24(versatz=versatz))
    assert r["neu"] == 4 and r["konto"] == "Girokonto" and r["von"] == "2024-01-04" and r["bis"] == "2024-02-02"
    b = f._laden()["buchungen"]
    assert [(x["tag"], x["cent"]) for x in b] == [("2024-01-08", -65000), ("2024-01-15", -1399), ("2024-01-16", -3999), ("2024-02-01", 210000)]
    assert b[1]["wer"] == "NETFLIX.COM" and b[2]["wer"].startswith("Vodafone GmbH") and b[2]["gl"] == "DE68VFW00000020935"
    assert b[0]["art"] == "Überweisung" and "Vorsitzender" not in str(b) and "gehört nicht" not in str(b)


def test_altes_format_und_jahreswechsel(ordner):
    r = f.einlesen("a.pdf", alt(1, "05.12.2022", "04.01.2023", "100,00 S", "1.846,01 H", [
        ("28.12.", "Kartenzahlung", ["REWE Markt", "SVWZ+2022-12-27T15.52 Debitk.0 2024", "ABWA+REWE//Musterstadt/DE"], "-54,00"),
        ("02.01.", "Lastschrift", ["Netflix International B.V.", "EREF+123MREF+N1CRED+NL48ZZZ012345670000SVWZ+Abo"], "-99,99"),
        ("03.01.", "Lohn, Gehalt, Rente", ["Beispiel GmbH", "SVWZ+Gehalt Dezember"], "2.100,00")]))
    b = f._laden()["buchungen"]
    assert r["neu"] == 3 and [(x["tag"], x["cent"], x["wer"]) for x in b] == [
        ("2022-12-28", -5400, "REWE Markt"), ("2023-01-02", -9999, "Netflix International B.V."), ("2023-01-03", 210000, "Beispiel GmbH")]
    assert b[1]["gl"] == "NL48ZZZ012345670000" and b[1]["ma"] == "N1"


def test_mehrere_seiten(ordner):
    l = [(f"{i:02}.03.2024", "Kartenzahlung", [f"Laden {i}", "2024-03-01T10:00"], "-1,00") for i in range(1, 29)]
    assert f.einlesen("a.pdf", neu(4, "01.03.2024", "02.04.2024", "100,00", "72,00", l))["neu"] == 28


def test_auszug_der_nicht_aufgeht_wird_nicht_uebernommen(ordner):
    with pytest.raises(ValueError, match="nichts übernommen"):
        f.einlesen("a.pdf", neu(2, "04.01.2024", "02.02.2024", "1.000,00", "2.396,03", JAN24))
    assert not f._laden()["buchungen"]


def test_andere_pdfs_werden_erklaert(ordner):
    for s, wort in (([(50, 50, "Depotauszug 2024")], "kein Kontoauszug"), ([], "kein lesbarer Text")):
        with pytest.raises(ValueError, match=wort):
            f.einlesen("a.pdf", pdf([s]))
    with pytest.raises(ValueError, match="nicht öffnen"):
        f.einlesen("a.pdf", b"%PDF-1.4 kaputt")


def test_auszug_ohne_buchungen(ordner):
    assert f.einlesen("a.pdf", neu(3, "02.02.2024", "04.03.2024", "5,00", "5,00", []))["neu"] == 0


def test_zweimal_derselbe_auszug(ordner):
    f.einlesen("a.pdf", jan24())
    r = f.einlesen("b.pdf", jan24())
    assert r["neu"] == 0 and r["doppelt"] == 4 and len(f._laden()["buchungen"]) == 4


CSV24 = KOPF.replace("DE00120300000000000001", "%s") + zeile("08.01.24", "Hausverwaltung Muster", "-650", "Miete") + zeile("16.01.24", "Netflix International B.V.", "-13,99", "Abo", "NL1", "N1") + \
    zeile("16.01.24", "Vodafone GmbH", "-39,99", "Rechnung", "DE68", "V1") + zeile("01.02.24", "Beispiel GmbH", "2.100,00", "Gehalt") + zeile("10.02.24", "REWE Markt", "-20,00")


@pytest.mark.parametrize("nummer", ["DE00120300000000000001", IBAN, "1000000001"])
@pytest.mark.parametrize("zuerst", ["csv", "pdf"])
def test_pdf_und_csv_zaehlen_nicht_doppelt(ordner, nummer, zuerst):
    """Auch wenn die Kontonummer anders geschrieben ist oder eine Buchung einen Tag früher steht."""
    teile = [lambda: f.einlesen("a.csv", (CSV24 % nummer).encode()), lambda: f.einlesen("a.pdf", jan24())]
    for t in teile if zuerst == "csv" else teile[::-1]:
        t()
    d = f._laden()
    assert sorted(x["cent"] for x in d["buchungen"]) == [-65000, -3999, -2000, -1399, 210000] and len(d["konten"]) == 1
    assert {x["wer"] for x in d["buchungen"]} >= {"Netflix International B.V.", "Vodafone GmbH"}      # die Namen aus der CSV sind besser


def test_zwei_gleiche_kaeufe_im_pdf_bleiben_zwei(ordner):
    f.einlesen("a.pdf", neu(2, "04.01.2024", "02.02.2024", "10,00", "5,00", [("08.01.2024", "Kartenzahlung", ["Bäcker"], "-2,50")] * 2))
    assert len(f._laden()["buchungen"]) == 2


def test_anderes_konto_bleibt_getrennt_und_alter_stand_zaehlt_nicht(ordner):
    f.einlesen("a.csv", (CSV24 % "DE00120300000000000001").encode())
    f.einlesen("a.pdf", neu(2, "04.01.2024", "02.02.2024", "500,00", "600,00", [("09.01.2024", "Zahlungseingang", ["Zinsen"], "100,00")], iban="DE00 1203 0000 0000 0000 99"))
    d = f._laden()
    assert len(d["konten"]) == 2 and f._kontostand(d)[0] == 150000       # nicht der fast drei Jahre alte Stand dazu


def test_name_aus_der_csv_wird_wiedererkannt(ordner):
    f.einlesen("a.csv", (KOPF + zeile("01.12.26", "Hausverwaltung Muster", "-650")).encode())
    f.einlesen("a.pdf", jan24())
    assert f._laden()["buchungen"][0]["wer"] == "Hausverwaltung Muster"


def test_alte_jahre_stoeren_heutige_vertraege_nicht(ordner):
    heute = datetime.date(2026, 12, 20)
    t = KOPF + "".join(zeile(f"05.{m:02}.26", "Netflix International B.V.", "-19,99", "Abo", "NL1", "N1") for m in range(7, 13))
    f.einlesen("a.csv", t.encode())
    vorher = f.stand("2026-12", heute)["vertraege"]
    for m in range(1, 9):
        f.einlesen("a.pdf", neu(m + 1, f"03.{m:02}.2024", f"02.{m + 1:02}.2024", "100,00", "75,01", [
            (f"05.{m:02}.2024", "Basislastschrift", ["Netflix International B.V. Abo"], "-9,99"), (f"06.{m:02}.2024", "Basislastschrift", ["Altes Fitness-Studio"], "-15,00")]))
    nachher = f.stand("2026-12", heute)
    assert nachher["vertraege"] == vorher and len(vorher) == 1
    assert [j["jahr"] for j in nachher["jahre"]] == ["2026", "2024"] and nachher["jahre"][1]["aus"] == 8 * 2499
    assert len(nachher["verlauf_alle"]) == 14 and len(nachher["verlauf"]) == 12


def test_fehlende_auszuege_werden_genannt(ordner):
    f.einlesen("a.pdf", jan24())
    f.einlesen("c.pdf", neu(4, "04.03.2024", "04.04.2024", "50,00", "40,00", [("08.03.2024", "Kartenzahlung", ["Laden"], "-10,00")]))
    f.einlesen("x.csv", (KOPF + zeile("01.12.24", "Laden", "-1,00")).encode())
    l = f.stand(None, datetime.date(2024, 12, 20))["luecken"]
    assert l == ["02.02.2024 bis 04.03.2024", "04.04.2024 bis 01.12.2024"]


def test_kreditkarten_abrechnung(ordner):
    s = [(50, 60, "Ihre Abrechnung vom 22.01.2023 bis 22.02.2023 Abrechnungsdatum: 22. Februar 2023"), (50, 72, "DKB-VISA-Card: 4930 00XX XXXX 1111"),
         (50, 100, "22.01.23 Saldo letzte Abrechnung"), (550, 100, "50,00-", "r"), (50, 112, "25.01.23 26.01.23 Laden GmbH, Ort"), (550, 112, "19,36 -", "r"),
         (50, 124, "20.02.23 21.02.23 Einzahlung"), (550, 124, "50,00+", "r"), (50, 136, "Neuer Saldo"), (550, 136, "19,36 -", "r")]
    f.einlesen("k.pdf", pdf([s]))
    d = f._laden()
    assert [(x["tag"], x["cent"]) for x in d["buchungen"]] == [("2023-01-25", -1936), ("2023-02-20", 5000)]
    assert f.stand("2023-02", datetime.date(2023, 2, 25))["einnahmen"] == 0                     # der Ausgleich ist kein Einkommen


def test_kontostand_allein_auf_der_letzten_seite(ordner):
    """Die zweite Seite hat dann keine Spaltenüberschrift."""
    s1 = [(50, 60, "Kontoauszug 12/2024 Seite 1 von 2"), (50, 72, f"Girokonto 1000000001, {IBAN}, DKB-Cash"), (50, 100, "Datum"), (120, 100, "Erläuterung"),
          (460, 100, "Betrag Soll EUR", "r"), (550, 100, "Betrag Haben EUR", "r"), (120, 114, "Kontostand am 04.12.2024, Auszug Nr. 11"), (550, 114, "10,00", "r"),
          (50, 130, "05.12.2024"), (120, 130, "Kartenzahlung"), (460, 130, "-4,00", "r"), (120, 140, "Laden"), (50, 800, "Deutsche Kreditbank AG Vorsitzender")]
    s2 = [(50, 60, "Kontoauszug 12/2024 Seite 2 von 2"), (50, 72, f"Girokonto 1000000001, {IBAN}, DKB-Cash"), (120, 100, "Kontostand am 30.12.2024 um 18:05 Uhr"), (550, 100, "6,00", "r")]
    assert f.einlesen("a.pdf", pdf([s1, s2]))["neu"] == 1


def test_name_der_bank_im_buchungstext_beendet_die_seite_nicht(ordner):
    l = [("05.12.2024", "sonstige Entgelte", ["Rechnung", "DEUTSCHE KREDITBANK AG IBAN DE00", "Kontoauszug per Post"], "-4,00"), ("06.12.2024", "Kartenzahlung", ["Laden"], "-1,00")]
    assert f.einlesen("a.pdf", neu(12, "04.12.2024", "30.12.2024", "10,00", "5,00", l))["neu"] == 2


def test_ablehnung_hilft_weiter(ordner):
    with pytest.raises(ValueError, match="Steuerbescheinigung"):
        f.einlesen("a.pdf", pdf([[(50, 50, "Jahressteuerbescheinigung 2024")]]))
    with pytest.raises(ValueError, match=r"Prüfcode: 1-1-4") as e:
        f.einlesen("a.pdf", neu(2, "04.01.2024", "02.02.2024", "1.000,00", "2.396,03", JAN24))
    assert "396" not in str(e.value)                              # keine Beträge in der Meldung


def test_zwischen_eigenen_konten_ist_umbuchung(ordner):
    zwei = "DE00 1203 0000 0000 0000 99"
    f.einlesen("a.pdf", neu(2, "04.01.2024", "02.02.2024", "1.000,00", "470,00", [
        ("10.01.2024", "Überweisung", ["Erika Muster Haushalt"], "-500,00"), ("12.01.2024", "Kartenzahlung", ["Laden"], "-30,00")]))
    f.einlesen("b.pdf", neu(2, "04.01.2024", "02.02.2024", "0,00", "530,00", [
        ("11.01.2024", "Zahlungseingang", ["Erika Muster Haushalt"], "500,00"), ("12.01.2024", "Zahlungseingang", ["Oma Geschenk"], "30,00")], iban=zwei))
    s = f.stand("2024-01", datetime.date(2024, 2, 3))
    assert s["andere_eingaenge"] == 3000 and s["einnahmen"] == 0 and s["ausgaben"] == 3000          # die 500 sind hin und her gebucht, Omas Geschenk ist kein Einkommen


def test_monate_ohne_girokonto_gelten_als_unvollstaendig(ordner):
    roh = neu(1, "01.01.2024", "31.03.2024", "0,00", "1,00", [("02.01.2024", "Zinsen", ["Abrechnung"], "1,00")], iban="DE00 1203 0000 0000 0000 99")
    f.einlesen("t.pdf", roh.replace(b"(Girokonto 1000000001", b"(Tagesgeld 1000000001"))
    f.einlesen("g.pdf", neu(7, "01.06.2024", "31.07.2024", "50,00", "30,00", [("05.06.2024", "Kartenzahlung", ["A"], "-10,00"), ("28.07.2024", "Kartenzahlung", ["A"], "-10,00")]))
    v = {m["monat"]: m["teil"] for m in f.stand(None, datetime.date(2024, 9, 1))["verlauf_alle"]}
    assert v == {"2024-01": True, "2024-06": False, "2024-07": False}


def test_betrag_klebt_am_text(ordner):
    """Langer Buchungstext reicht bis an den Betrag, das PDF liefert beides als ein Wort."""
    roh = jan24()
    lang = "Echtzeitüberweisung/Wert:16.01.2024-LangerText"
    breit = 460 - 4.8 * len("-7,00") - 4.8 * len(lang)
    l = [(50, 60, "Kontoauszug 2/2024 Seite 1 von 1"), (50, 72, f"Girokonto 1000000001, {IBAN}"), (50, 100, "Datum"), (120, 100, "Erläuterung"), (460, 100, "Betrag Soll EUR", "r"),
         (550, 100, "Betrag Haben EUR", "r"), (120, 114, "Kontostand am 04.01.2024, Auszug Nr. 1"), (550, 114, "10,00", "r"), (50, 130, "16.01.2024"), (breit, 130, lang), (460, 130, "-7,00", "r"),
         (50, 150, "17.01.2024"), (120, 150, "Kartenzahlung"), (460, 150, "-1,00", "r"), (120, 180, "Kontostand am 02.02.2024 um 18:05 Uhr"), (550, 180, "2,00", "r")]
    assert roh and f.einlesen("a.pdf", pdf([l]))["neu"] == 2
    assert [b["cent"] for b in f._laden()["buchungen"]] == [-700, -100]


def test_betrag_im_buchungstext_stoert_nicht(ordner):
    """Im Text steht rechts ein fremder Betrag, und der echte steht etwas höher als das Datum."""
    l = [("08.01.2024", "Kartenzahlung", ["Laden"], "-4,00"), ("09.01.2024", "Kartenzahlung", ["Laden"], "-1,00")]
    roh = neu(2, "04.01.2024", "02.02.2024", "10,00", "5,00", l, versatz=5)
    stoer = b"1 0 0 1 385.0 708.0 Tm (Original 99,00) Tj\nET"
    i = roh.index(b"ET\nendstream")
    import re as _re
    alt_len = int(_re.search(rb"/Length (\d+)", roh).group(1))
    roh = (roh[:i] + stoer + roh[i + 2:]).replace(b"/Length %d" % alt_len, b"/Length %d" % (alt_len + len(stoer) - 2), 1)
    assert f.einlesen("a.pdf", roh)["neu"] == 2


def test_bauplan_verraet_nichts(ordner):
    with pytest.raises(ValueError, match="Prüfcode"):
        f.einlesen("a.pdf", neu(2, "04.01.2024", "02.02.2024", "1.000,00", "2.396,03", JAN24))
    t = (ordner / "finanzen-bauplan.json").read_text(encoding="utf-8")
    assert "9.999,99" in t and "xxxxxxxxxxxxxxx" in t
    for geheim in ("650", "2.100", "Hausverwaltung", "Vodafone", "2024", "1203", "NETFLIX"):
        assert geheim.lower() not in t.lower()
    f.einlesen("a.pdf", jan24())
    f.loeschen()
    assert not (ordner / "finanzen-bauplan.json").exists()


def test_unbekanntes_pdf_zeigt_seine_ueberschrift(ordner):
    with pytest.raises(ValueError, match="Überschrift: „Freistellungsauftrag“"):
        f.einlesen("a.pdf", pdf([[(50, 90, "irgendein Text")]]).replace(b"(irgendein Text)", b"(Freistellungsauftrag)").replace(b"/Length 61", b"/Length 67"))


def _zerrissen(*ersatz):
    """Ein Auszug mit drei Buchungen; die Datumszeile der zweiten wird durch ersatz ersetzt."""
    s = [(50, 60, "Kontoauszug 1/2024 Seite 1 von 1"), (50, 72, f"Girokonto 1000000001, {IBAN}, DKB-Cash"),
         (50, 100, "Datum"), (120, 100, "Erläuterung"), (460, 100, "Betrag Soll EUR", "r"), (550, 100, "Betrag Haben EUR", "r"),
         (120, 114, "Kontostand am 31.12.2023, Auszug Nr. 0"), (550, 114, "100,00", "r"),
         (50, 130, "05.01.2024"), (120, 130, "Kartenzahlung"), (460, 130, "-10,00", "r"), (120, 140, "Laden Eins"),
         *ersatz, (460, 156, "-20,00", "r"), (120, 166, "Laden Zwei"),
         (50, 182, "09.01.2024"), (120, 182, "Kartenzahlung"), (460, 182, "-5,00", "r"), (120, 192, "Laden Drei"),
         (120, 210, "Kontostand am 31.01.2024 um 18:05 Uhr"), (550, 210, "65,00", "r"), (50, 800, "Deutsche Kreditbank AG Vorsitzender des Aufsichtsrats")]
    return pdf([s])


@pytest.mark.parametrize("ersatz,tag", [
    ([(50, 156, "0"), (57.5, 156, "8.01.2024Kartenzahlung")], "2024-01-08"),             # so stand es auf einem echten Auszug
    ([(50, 156, "08.0"), (72, 156, "1.2024"), (120, 156, "Kartenzahlung")], "2024-01-08"),
    ([(50, 156, "#8.#1.2024"), (120, 156, "Kartenzahlung")], "2024-01-05")])              # unlesbar: Tag der Buchung davor
def test_zerrissenes_datum(ordner, ersatz, tag):
    import kontoauszug
    a = kontoauszug.lesen(_zerrissen(*ersatz))
    assert [(b["tag"].isoformat(), b["cent"]) for b in a["buchungen"]] == [("2024-01-05", -1000), (tag, -2000), ("2024-01-09", -500)]
    assert "Laden Zwei" in a["buchungen"][1]["text"] and a["buchungen"][1]["art"] == "Kartenzahlung"


def test_bauplaene_aller_abgelehnten_dateien_bleiben(ordner):
    import json
    for text in ("Geheimes Schreiben", "Vertrauliche Saldenmitteilung für Frau Muster 4711"):
        with pytest.raises(ValueError):
            f.einlesen("a.pdf", pdf([[(50, 60, text)]]))
    roh = (ordner / "finanzen-bauplan.json").read_text(encoding="utf-8")
    assert len(json.loads(roh)) == 2
    assert "saldenmitteilung" in roh and not any(x in roh for x in ("Geheim", "Muster", "4711", "Vertraulich"))


def _erster(ende):
    return pdf([[(50, 60, "Kontoauszug 1/2023 Seite 1 von 1"), (50, 72, f"Tagesgeld 1000000001, {IBAN}"),
                 (50, 100, "Datum"), (120, 100, "Erläuterung"), (460, 100, "Betrag Soll EUR", "r"), (550, 100, "Betrag Haben EUR", "r"),
                 (50, 114, "20.11.2023Zahlungseingang"), (550, 114, "250,00", "r"), (120, 126, "Übertrag von Konto eins"),
                 (120, 140, "Kontostand am 04.12.2023 um 18:05 Uhr"), (550, 140, ende, "r"),
                 (50, 800, "Deutsche Kreditbank AG Vorsitzender des Aufsichtsrats")]])


def test_allererster_auszug_eines_neuen_kontos_hat_keinen_alten_kontostand(ordner):
    r = f.einlesen("a.pdf", _erster("250,00"))
    assert r["neu"] == 1 and r["konto"] == "Tagesgeld" and (r["von"], r["bis"]) == ("2023-11-20", "2023-12-04")
    with pytest.raises(ValueError, match="Prüfcode"):                        # fehlt der Kontostand aus anderem Grund, geht es nicht auf
        f.einlesen("b.pdf", _erster("260,00"))

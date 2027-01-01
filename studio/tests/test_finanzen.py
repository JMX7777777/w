"""Bereich „Finanzen“ (31.12.2026): DKB-Umsätze lesen, Verträge erkennen, Budgets, Vorschau. Alle Daten hier sind erfunden."""
import datetime
import json

import pytest

import finanzen as f

HEUTE = datetime.date(2026, 12, 20)
KOPF = ('"Girokonto";"DE00120300000000000001"\n"Kontostand vom 18.12.2026:";"1.500,00 €"\n""\n'
        '"Buchungsdatum";"Wertstellung";"Status";"Zahlungspflichtige*r";"Zahlungsempfänger*in";"Verwendungszweck";"Umsatztyp";"IBAN";"Betrag (€)";"Gläubiger-ID";"Mandatsreferenz";"Kundenreferenz"\n')


def zeile(tag, wer, betrag, zweck="", glaeubiger="", mandat="", status="Gebucht"):
    ein = not betrag.startswith("-")
    von, an = (wer, "Erika Muster") if ein else ("Erika Muster", wer)
    return f'"{tag}";"{tag}";"{status}";"{von}";"{an}";"{zweck}";"{"Eingang" if ein else "Ausgang"}";"DE99";"{betrag}";"{glaeubiger}";"{mandat}";""\n'


def muster():
    t = KOPF
    for m in (10, 11, 12):
        t += zeile(f"01.{m}.26", "Hausverwaltung Muster", "-650", "Miete")
        t += zeile(f"05.{m}.26", "Netflix International B.V.", "-13,99" if m < 12 else "-15,99", "Abo", "NL1", "N1")
        t += zeile(f"15.{m}.26", "Beispiel GmbH", "2.100,00", "Gehalt")
    for m in (10, 11):
        t += zeile(f"27.{m}.26", "Stadtwerke Muster", "-80,00", "Strom Abschlag", "DE5", "S1")
    for tag, b in (("03.10.26", "-54,20"), ("20.10.26", "-31,10"), ("08.11.26", "-72,45"), ("02.12.26", "-40,00"), ("10.12.26", "-60,50")):
        t += zeile(tag, "REWE Markt", b, "Einkauf")
    return t


@pytest.fixture
def ordner(tmp_path, monkeypatch):
    monkeypatch.setattr(f, "DATEI", tmp_path / "finanzen.dat")
    return tmp_path


@pytest.fixture
def voll(ordner):
    f.einlesen("umsaetze.csv", muster().encode("utf-8-sig"))
    return f.stand("2026-12", HEUTE)


# ---------- Lesen ----------
def test_dkb_datei_wird_gelesen(ordner):
    r = f.einlesen("umsaetze.csv", muster().encode("utf-8-sig"))
    assert r["neu"] == 16 and r["doppelt"] == 0 and r["konto"] == "Girokonto"
    b = f._laden()["buchungen"]
    assert b[0]["cent"] == -65000 and b[0]["tag"] == "2026-10-01" and b[0]["wer"] == "Hausverwaltung Muster"
    assert [x["wer"] for x in b if x["cent"] > 0][0] == "Beispiel GmbH"      # bei Eingängen zählt, wer bezahlt hat


def test_zweimal_dieselbe_datei_verdoppelt_nichts(ordner):
    f.einlesen("a.csv", muster().encode())
    r = f.einlesen("a.csv", muster().encode())
    assert r["neu"] == 0 and r["doppelt"] == 16 and len(f._laden()["buchungen"]) == 16


def test_zwei_gleiche_kaeufe_am_selben_tag_bleiben_zwei(ordner):
    t = KOPF + zeile("01.12.26", "Bäcker", "-2,50") * 2
    assert f.einlesen("a.csv", t.encode())["neu"] == 2
    assert f.einlesen("b.csv", (t + zeile("02.12.26", "Bäcker", "-2,50")).encode())["neu"] == 1


def test_vorgemerktes_zaehlt_erst_wenn_gebucht(ordner):
    r = f.einlesen("a.csv", (KOPF + zeile("19.12.26", "Laden", "-9,00", status="Vorgemerkt")).encode())
    assert r["neu"] == 0 and r["vorgemerkt"] == 1


def test_alte_windows_zeichen(ordner):
    f.einlesen("a.csv", (KOPF + zeile("01.12.26", "Bäcker Müller", "-2,50")).encode("cp1252"))
    assert f._laden()["buchungen"][0]["wer"] == "Bäcker Müller"


def test_kreditkarte(ordner):
    t = ('"Karte";"Visa Kreditkarte"\n"Saldo vom 18.12.2026:";"-20,00 €"\n""\n"Belegdatum";"Wertstellung";"Status";"Beschreibung";"Umsatztyp";"Betrag (€)";"Fremdwährungsbetrag"\n'
         '"03.12.26";"04.12.26";"Gebucht";"LIDL SAGT DANKE";"Im Geschäft";"-20,00 €";""\n')
    assert f.einlesen("k.csv", t.encode())["neu"] == 1
    assert f._laden()["buchungen"][0]["wer"] == "LIDL SAGT DANKE"


def test_debitkarte_wuerde_doppelt_zaehlen(ordner):
    t = '"Karte";"Visa Debit"\n""\n"Belegdatum";"Status";"Beschreibung";"Umsatztyp";"Betrag (€)"\n"03.12.26";"Gebucht";"LIDL";"x";"-20,00"\n'
    with pytest.raises(ValueError, match="doppelt"):
        f.einlesen("k.csv", t.encode())


@pytest.mark.parametrize("roh", [b"", b"%PDF-1.4 irgendwas", b"a;b;c\n1;2;3\n", b"\x00\xff\x00" * 50])
def test_fremde_datei_wird_freundlich_abgelehnt(ordner, roh):
    with pytest.raises(ValueError) as e:
        f.einlesen("x", roh)
    assert "DKB" in str(e.value) and not f.DATEI.exists()


def test_kaputte_zeile_bricht_nichts_ab(ordner):
    r = f.einlesen("a.csv", (KOPF + '"kein Datum";"x"\n' + zeile("01.12.26", "Laden", "-1,00")).encode())
    assert r["neu"] == 1 and r["unlesbar"] == 1


@pytest.mark.parametrize("text, cent", [("-1.234,56", -123456), ("1.234,56 €", 123456), ("-650", -65000), ("0,5", 50), ("−3,20", -320), ("1.500", 150000)])
def test_betraege(text, cent):
    assert f.cent(text) == cent


# ---------- Schutz ----------
def test_datei_ist_verschluesselt(voll):
    roh = f.DATEI.read_bytes()
    for wort in (b"REWE", b"Netflix", b"buchungen", b"DE00120300000000000001"):
        assert wort not in roh


def test_sicherung_nimmt_finanzen_nicht_mit(tmp_path):
    import sicherung
    import zipfile
    (tmp_path / "finanzen.dat").write_bytes(b"geheim"); (tmp_path / "ziele.json").write_text("{}")
    with zipfile.ZipFile(tmp_path / "z.zip", "w") as z:
        sicherung._add_tree(z, tmp_path, "studio")
        assert "studio/ziele.json" in z.namelist() and "studio/finanzen.dat" not in z.namelist()


def test_iban_kommt_nicht_in_die_oberflaeche(voll):
    assert "DE0012" not in json.dumps(voll)


def test_beschaedigte_datei_wird_nicht_ueberschrieben(ordner):
    f.DATEI.write_bytes(b"kaputt")
    with pytest.raises(ValueError):
        f.einlesen("a.csv", muster().encode())
    assert f.DATEI.read_bytes() == b"kaputt"


# ---------- Auswertung ----------
def test_monat(voll):
    assert voll["einnahmen"] == 210000
    assert voll["ausgaben"] == 65000 + 1599 + 4000 + 6050
    k = {x["name"]: x["cent"] for x in voll["kategorien"]}
    assert k["Wohnen"] == 65000 and k["Lebensmittel"] == 10050 and k["Abos & Medien"] == 1599


def test_vertraege_erkannt_einkaeufe_nicht(voll):
    v = {x["name"]: x for x in voll["vertraege"]}
    assert "Hausverwaltung Muster" in v and "Netflix" in " ".join(v)
    assert not any("REWE" in n for n in v)
    assert v["Hausverwaltung Muster"]["rhythmus"] == "monatlich"


def test_preiserhoehung(voll):
    n = next(x for x in voll["vertraege"] if "Netflix" in x["name"])
    assert n["vorher"] == 1399 and n["cent"] == 1599


def test_frei_bis_monatsende_rechnet_nur_offene_abbuchungen_ab(ordner):
    t = muster() + zeile("27.09.26", "Stadtwerke Muster", "-80,00", "Strom Abschlag", "DE5", "S1")
    f.einlesen("a.csv", t.encode())
    r = f.stand("2026-12", HEUTE)
    assert r["kontostand"] == 150000 and r["kontostand_vom"] == "2026-12-18"
    assert r["offen"] == 8000 and r["frei"] == 142000


def test_gekuendigtes_verschwindet_aus_den_aktiven(ordner):
    t = KOPF + "".join(zeile(f"05.{m:02}.26", "Fitness Muster", "-30,00", "Beitrag", "DE7", "F1") for m in range(3, 8)) + zeile("18.12.26", "Laden", "-1,00")
    f.einlesen("a.csv", t.encode())
    assert [v["aktiv"] for v in f.stand("2026-12", HEUTE)["vertraege"]] == [False]


def test_jaehrlicher_vertrag(ordner):
    t = KOPF + zeile("10.12.24", "Muster Versicherung", "-120,00", "Beitrag", "DE8", "V1") + zeile("10.12.25", "Muster Versicherung", "-126,00", "Beitrag", "DE8", "V1")
    f.einlesen("a.csv", t.encode())
    v = f.stand("2025-12", datetime.date(2025, 12, 20))["vertraege"][0]
    assert v["rhythmus"] == "jährlich" and v["pro_monat"] == 1050


def test_zwei_abos_beim_selben_zahlungsdienst(ordner):
    t = KOPF + "".join(zeile(f"0{t}.{m}.26", "PayPal Europe", b, "Dein Einkauf", "LU9", "P1") for m in (10, 11, 12) for t, b in ((3, "-4,99"), (7, "-11,99")))
    f.einlesen("a.csv", t.encode())
    assert sorted(v["cent"] for v in f.stand("2026-12", HEUTE)["vertraege"]) == [499, 1199]


def test_eigene_kategorie_bleibt(voll):
    f.kategorie_setzen("REWE Markt", "Freizeit")
    assert not any(k["name"] == "Lebensmittel" for k in f.stand("2026-12", HEUTE)["kategorien"])
    with pytest.raises(ValueError):
        f.kategorie_setzen("REWE Markt", "Gibt es nicht")


def test_umbuchungen_zaehlen_nicht(ordner):
    f.einlesen("a.csv", (KOPF + zeile("01.12.26", "Erika Muster", "-500,00", "Umbuchung Tagesgeld")).encode())
    assert f.stand("2026-12", HEUTE)["ausgaben"] == 0


def test_budget(voll):
    f.budget_setzen("Lebensmittel", "100")
    b = f.stand("2026-12", HEUTE)["budgets"][0]
    assert b == {"kategorie": "Lebensmittel", "grenze": 10000, "benutzt": 10050}
    f.budget_setzen("Lebensmittel", "")
    assert f.stand("2026-12", HEUTE)["budgets"] == []


def test_vorschau(voll):
    v = voll["vorschau"]
    assert len(v) == 31 and v[0]["cent"] == 150000 and v[0]["tag"] == "2026-12-18"
    assert v[-1]["cent"] < 150000 + 210000                       # Miete, Netflix und der Alltag gehen ab


def test_kuendigung_und_frist(voll):
    v = next(x for x in voll["vertraege"] if "Netflix" in x["name"])
    f.vertrag_setzen(v["id"], {"frist": "2027-03-01"})
    r = f.kuendigung(v["id"], HEUTE)
    assert "Netflix" in r["text"] and "N1" in r["text"] and "nächstmöglichen" in r["text"] and "[Dein Name]" in r["text"]
    link = f.erinnerung(v["id"], HEUTE)["link"]
    assert link.startswith("https://calendar.google.com/") and "20270215" in link and "15%2C99" not in link
    with pytest.raises(ValueError):
        f.vertrag_setzen(v["id"], {"frist": "morgen"})


def test_ausgeblendeter_vertrag(voll):
    v = voll["vertraege"][0]
    f.vertrag_setzen(v["id"], {"weg": True})
    assert v["id"] not in [x["id"] for x in f.stand("2026-12", HEUTE)["vertraege"]]


def test_alles_loeschen(voll):
    f.loeschen()
    assert not f.DATEI.exists() and f.stand("2026-12", HEUTE)["leer"] is True


# ---------- Fragen im Gespräch ----------
@pytest.mark.parametrize("frage, teile", [
    ("Wie viel habe ich im Dezember für Lebensmittel ausgegeben?", ["100,50 €", "Dezember 2026"]),
    ("Wieviel habe ich diesen Monat für Essen ausgegeben?", ["100,50 €"]),
    ("Was habe ich letzten Monat bei REWE ausgegeben?", ["72,45 €", "November 2026"]),
    ("Welche Verträge habe ich?", ["Netflix", "Hausverwaltung"]),
    ("Zeig mir meine Abos", ["Netflix"]),
    ("Wie viel Geld habe ich noch übrig?", ["1.500,00 €"]),
    ("Wie ist mein Kontostand?", ["1.500,00 €", "18.12.2026"]),
    ("Wie viel habe ich im Dezember verdient?", ["2.100,00 €"])])
def test_fragen(voll, frage, teile):
    a = f.schnellantwort(frage, HEUTE)
    assert a and all(t in a for t in teile), a


@pytest.mark.parametrize("frage", ["Wie viel Geld hat der reichste Mann?", "Was ist ein Vertrag?", "Hallo Watson", "Wie viele Kalorien habe ich gegessen?",
                                   "Schreib mir einen Vertrag für die Gemeinde", "Trag morgen Zahnarzt ein", "Wie viel kostet ein Auto?", ""])
def test_andere_fragen_gehen_weiter(voll, frage):
    assert f.schnellantwort(frage, HEUTE) is None


def test_ohne_daten_sagt_er_was_zu_tun_ist(ordner):
    assert "Finanzen" in f.schnellantwort("Wie ist mein Kontostand?", HEUTE)


def test_antwort_geht_nie_ins_gedaechtnis_und_nie_an_ein_gehirn(voll, monkeypatch):
    import watson_studio as ws
    gespeichert, protokoll = [], []
    monkeypatch.setattr(ws, "load_config", lambda: {"api_key": "k", "model": "x", "charakter": {}})
    monkeypatch.setattr(ws, "protokoll", lambda *a: protokoll.append(a))
    monkeypatch.setattr(ws, "brain_message", lambda *a, **k: pytest.fail("Finanzfrage ging an ein Gehirn"))
    monkeypatch.setattr(ws.MEM, "new_chat", lambda *a: 1)
    monkeypatch.setattr(ws.MEM, "add_message", lambda *a, **k: gespeichert.append(a) or len(gespeichert))
    r = ws.Api()._chat({"text": "Wie ist mein Kontostand?", "von_handy": True})
    assert "1.500,00 €" in r["text"]
    assert len(gespeichert) == 2 and "1.500" not in str(gespeichert) and "1.500" not in str(protokoll)


@pytest.mark.parametrize("angemeldet", [False, True])
def test_handy_weg_am_echten_server(ordner, monkeypatch, angemeldet):
    import threading
    import urllib.error
    import urllib.request
    from http.server import ThreadingHTTPServer
    import handy
    import watson_studio as ws
    klasse = next(k for k in vars(handy).values() if isinstance(k, type) and hasattr(k, "_finanzen_datei"))
    monkeypatch.setattr(klasse, "_angemeldet", lambda self: angemeldet)
    monkeypatch.setitem(handy.H, "api", ws.Api())
    s = ThreadingHTTPServer(("127.0.0.1", 0), klasse)
    threading.Thread(target=s.serve_forever, daemon=True).start()

    def post(weg, daten, art):
        q = urllib.request.Request(f"http://127.0.0.1:{s.server_port}/api/handy/{weg}", daten, {"Content-Type": art})
        try:
            with urllib.request.urlopen(q, timeout=10) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, {}
    try:
        a = post("finanzen_datei?name=umsaetze.csv", muster().encode(), "text/csv")
        b = post("finanzen", b'{"was": "stand", "monat": "2026-12"}', "application/json")
        assert (a[0], b[0]) == ((200, 200) if angemeldet else (401, 401))
        assert f.DATEI.exists() is angemeldet
        if angemeldet:
            assert a[1]["neu"] == 16 and b[1]["einnahmen"] == 210000
    finally:
        s.shutdown(); s.server_close()

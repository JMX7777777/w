"""Wächter-Regeln nach Mascoros Vorbild (16.12.2026). Eigene Beispielsätze – Mascoros Katalog bleibt die Prüfung."""
import pytest

import waechter_regeln as wr


def gefunden(text, wert):
    return any(text[f.start:f.ende] == wert or (wert in text[f.start:f.ende]) for f in wr.finde_regeln(text))


@pytest.mark.parametrize("text, wert", [
    # Telefon mit Schrägstrich und Leerzeichen-Gruppen
    ("Ruf mich an unter 0511 / 12 34 56, danke.", "0511 / 12 34 56"),
    ("Zentrale 0 89 / 44 55 - 0", "0 89 / 44 55 - 0"),
    # verschleierte E-Mail
    ("Schreib an karl.otto [at] beispiel-gmbh [dot] de", "karl.otto [at] beispiel-gmbh [dot] de"),
    ("mail: lisa(at)web(dot)de", "lisa(at)web(dot)de"),
    # Anschriften
    ("Wir wohnen jetzt Am Lindenhof 7b.", "Am Lindenhof 7b"),
    ("Treffen bei An der Mühle 12.", "An der Mühle 12"),
    ("Büro: Konrad-Adenauer-Allee 3, 53113 Bonn", "Konrad-Adenauer-Allee 3"),
    ("Büro: Konrad-Adenauer-Allee 3, 53113 Bonn", "53113 Bonn"),
    ("Lieferung nach D-20095 Hamburg", "D-20095 Hamburg"),
    ("Post an Postfach 22 03 11 bitte", "Postfach 22 03 11"),
    ("Sitz in 61348 Bad Homburg vor der Höhe", "61348 Bad Homburg"),
    # Geburtsdaten und Alter
    ("Sie ist geboren am 12. Oktober 1988 in Kiel.", "12. Oktober 1988"),
    ("Geburtsdatum: 1975-03-21", "1975-03-21"),
    ("Herr Brandt (geb. 1962) hat angerufen.", "1962"),
    ("Frau Kühn, Jahrgang 1949, wohnt allein.", "1949"),
    ("Der Bewohner (77 Jahre) ist gestürzt.", "77"),
    ("ein 34-jähriger Mann aus Celle", "34"),
    # Steuer
    ("Meine IdNr. 86095742719 für die Steuer", "86095742719"),
    ("Die Steuer-Identifikationsnummer lautet 47036892816.", "47036892816"),
    ("St.-Nr. 143/236/09876 beim Finanzamt", "143/236/09876"),
    ("USt-IdNr. DE987654321", "DE987654321"),
    ("Steuer-ID 86095742719", "86095742719"),
    # Sozialversicherung
    ("Versicherungsnummer 53 010776 K 011", "53 010776 K 011"),
    ("Meine Rentennummer ist 12150185M001.", "12150185M001"),
    # IPv6
    ("Server unter 2a00:1450:4001:82a::200e erreichbar", "2a00:1450:4001:82a::200e"),
    ("lokal fe80::abcd:12", "fe80::abcd:12"),
    # Passwörter
    ("Mein Passwort: Blume!2026", "Blume!2026"),
    ("Das Kennwort ist Hund_Katze9 – nicht weitersagen", "Hund_Katze9"),
    ("WLAN-Passwort=gR4!nK8#x", "gR4!nK8#x"),
    ("PIN 9264", "9264"),
    ("Benutzer m.schmidt, Passwort Sonne77", "m.schmidt"),
    # Kunden-/Vertragsnummern
    ("Kundennr. 552918 bitte angeben", "552918"),
    ("Vertragsnummer: VK 2211-0934", "VK 2211-0934"),
    ("Rechnungs-Nr. R-2025-11834", "R-2025-11834"),
    ("Aktenzeichen 3 O 112/24", "3 O 112/24"),
    ("Ihr Zeichen: MB/2026/44", "MB/2026/44"),
    ("Mitgliedsnummer 004-88-1925", "004-88-1925"),
])
def test_wird_erkannt(text, wert):
    assert gefunden(text, wert), (text, [(f.art, f.wert) for f in wr.finde_regeln(text)])


@pytest.mark.parametrize("text", [
    "Wir treffen uns am 3. Mai um 14:30 im Café.",
    "Das kostet 12500 Euro und dauert 3 Wochen.",
    "Die Stadt hat 85000 Einwohner.",
    "Version 1.8.0 ist fertig, Seite 12 von 40.",
    "Ich habe 2026 viel gelernt.",
    "Psalm 23 und Johannes 3,16 sind schön.",
    "Die Rechnung kommt nächste Woche.",
    "Das Passwort solltest du regelmäßig ändern.",
    "Bitte gib deine Kundennummer an.",
    "Am Montag gehen wir wandern.",
    "Im Jahr 1990 fiel die Mauer.",
    "Er lief 10000 Meter in 31 Minuten.",
])
def test_kein_fehlalarm(text):
    assert wr.finde_regeln(text) == [], [(f.art, f.wert) for f in wr.finde_regeln(text)]


@pytest.mark.parametrize("text", [
    "**Phase:** 9 · **Datum:** 2026-12-04 · **Autor:** James",
    "Das User interface ist neu.",
    "Nach dem Login nach Hause gehen.",
    "Das Passwort lesbar machen ist gefährlich.",
    "Die PIN (mindestens 4 Ziffern) wählst du selbst.",
    "Ein Benutzer ohne Konto kann nichts sehen.",
    "The user has no access.",
    "Hast du dein **Passwort vergessen.**",
    "Die Norm DIN EN 1555 gilt für Kunststoffrohre.",
])
def test_kein_fehlalarm_normale_texte(text):
    assert wr.finde_regeln(text) == [], [(f.art, f.wert) for f in wr.finde_regeln(text)]


def test_passwort_nur_aus_buchstaben_nach_doppelpunkt():
    assert gefunden("Mein Passwort: Sonnenschein", "Sonnenschein")


@pytest.mark.parametrize("text, wert", [
    # Namen im E-Mail-Kopf
    ("-----Ursprüngliche Nachricht-----\nVon: Petra Kranz <p.kranz@x.de>\nAn: Ole Brinkmann\nBetreff: Termin",
     "Ole Brinkmann"),
    ("Von: Petra Kranz <p.kranz@x.de>\nAn: Ole Brinkmann", "Petra Kranz"),
    ("From: Tom Weller\nTo: Ana Silva\nSubject: hi", "Ana Silva"),
    # Tabelle mit Spalten Name / Vorname
    ("Name;Vorname;Telefon\nSchlüter;Marianne;0511 123456\nBerger;Kai;0511 654321", "Schlüter"),
    ("Name;Vorname;Telefon\nSchlüter;Marianne;0511 123456\nBerger;Kai;0511 654321", "Kai"),
    ("Nachname,Vorname,Ort\nOltmanns,Hilke,Emden", "Oltmanns"),
    # Nachname, Vorname nach Bezeichnung
    ("Eigentümer: Tiedemann, Roswitha, wohnhaft Ulmenweg 2", "Tiedemann"),
    ("Mieterin: Kaya, Elif", "Kaya"),
    # Hausnummer vor der Straße
    ("Leck vor Haus Nr. 21 in der Lindenstraße.", "21"),
    ("Leck vor Haus Nr. 21 in der Lindenstraße.", "Lindenstraße"),
])
def test_namen_und_anschriften_in_sonderformen(text, wert):
    assert gefunden(text, wert)


@pytest.mark.parametrize("text", [
    "Betreff: Neue Regeln\nAn: alle Mitarbeiter",
    "Name;Preis;Menge\nSchraube;0,10;100",
    "Ergebnis: Gut, Danke",
])
def test_sonderformen_ohne_fehlalarm(text):
    assert not [f for f in wr.finde_regeln(text) if f.art in ("PERSON", "ADRESSE")]

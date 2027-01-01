"""Seite „Prüfen“ (01.01.2027): Geldversprechen, Bibelverse, Wochen-Zettel. Dazu: Watson wiederholt seine Ideen nicht."""
import base64
import io
import zipfile

import pytest

import bibel
import erfinder
import pruefen as p


def arten(text):
    return [z["id"] for z in p.geldversprechen(text)["zeichen"]]


@pytest.mark.parametrize("text, art", [
    ("Verdiene 1000 Euro am Tag ohne Arbeit!", "reich"), ("In 30 Tagen finanziell frei", "reich"), ("Garantierte Rendite von 12 Prozent, kein Risiko", "garantie"),
    ("Nur noch heute: Geld verdienen, es gibt nur noch 3 Plätze", "druck"), ("Schreib meinem Berater auf WhatsApp", "messenger"), ("Zahle zuerst eine Gebühr, dann bekommst du den Gewinn ausgezahlt", "vorkasse"),
    ("Installiere AnyDesk, dann helfe ich dir", "zugriff"), ("Nenne mir die TAN", "zugriff"), ("Bezahle mit Gutscheinkarten", "vorkasse"), ("Erzähl deiner Bank nichts davon", "geheim"),
    ("Wirb drei Freunde und verdiene an jedem mit", "werben")])
def test_warnzeichen(text, art):
    assert art in arten(text)


@pytest.mark.parametrize("text", ["Ich biete Rasenmähen für 15 Euro die Stunde an.", "Das ist kein Weg, schnell reich zu werden.", "Der Kurs dauert zwei Jahre und kostet 300 Euro. Ein Risiko bleibt."])
def test_ehrliches_angebot_ohne_warnzeichen(text):
    r = p.geldversprechen(text)
    assert r["zeichen"] == [] and r["stufe"] == "ruhig" and "nicht, dass es sicher ist" in r["urteil"]


def test_stufen_und_echte_bibelverse():
    r = p.geldversprechen("Verdiene 1000 Euro am Tag ohne Arbeit, nur heute!")
    assert r["stufe"] == "warnung" and p.geldversprechen("Nenne mir die TAN")["stufe"] == "stopp"
    assert r["verse"] and all(bibel.stelle(v["stelle"])[0]["text"].rstrip(" –") == v["text"] for v in r["verse"])
    assert not p.zettel_html("Sprüche 13,11", "menge", "", False).count("–</p>")
    for s in {s for z in p.ZEICHEN for s in z[3]}:
        assert bibel.stelle(s), s


def vers(s, ue="menge"):
    return bibel.stelle(s, uebersetzung=ue)[0]["text"]


def test_vers_genau_und_mit_richtiger_stelle():
    r = p.vers_echt(f"„{vers('Johannes 3,16')}“ (Johannes 3,16)")
    assert r["stand"] == "genau" and r["stelle"] == "Johannes 3,16" and not r["andere_stelle"]


def test_luther_und_ausschnitt_zaehlen_auch():
    assert p.vers_echt(vers("Psalm 23,1", "luther"))["stand"] == "genau"
    worte = vers("Johannes 3,16").split()
    assert p.vers_echt(" ".join(worte[:10]))["stand"] == "genau"


def test_falsche_stelle_faellt_auf():
    r = p.vers_echt(vers("Johannes 3,16") + " Römer 8,28")
    assert r["stand"] == "genau" and r["andere_stelle"] == "Römer 8,28"


def test_ein_weggelassenes_nicht_faellt_auf():
    r = p.vers_echt("Du sollst töten", )
    assert r["stand"] != "genau" and "nicht" in r["fehlt"]


def test_veraenderter_vers():
    worte = vers("Johannes 3,16").split()
    worte[5] = "Auto"
    r = p.vers_echt(" ".join(worte))
    assert r["stand"] == "fast" and r["stelle"] == "Johannes 3,16" and "auto" in [w.lower() for w in r["dazu"]]


def test_zwei_verse_hintereinander():
    assert p.vers_echt(vers("Psalm 23,1") + " " + vers("Psalm 23,2"))["stand"] == "genau"


def test_erfundener_vers_wird_nicht_gefunden():
    r = p.vers_echt("Hilf dir selbst, dann hilft dir Gott")
    assert r["stand"] == "nicht" and "andere Übersetzung" in r["urteil"]
    with pytest.raises(ValueError):
        p.vers_echt("Gott")


def test_wochenzettel_word():
    r = p.wochenzettel("Psalm 23,1", "menge", "Gemeinde <Muster>", True, "docx")
    assert r["name"] == "Wochen-Zettel Psalm 23,1.docx"
    xml = zipfile.ZipFile(io.BytesIO(base64.b64decode(r["inhalt"]))).read("word/document.xml").decode()
    assert xml.count("Psalm 23,1") == 10 and "Gemeinde &lt;Muster&gt;" in xml and "Apostelgeschichte 17,11" in xml


def test_wochenzettel_seite_ist_sicher_und_hat_zehn_karten():
    h = p.zettel_html("Psalm 23,1", "menge", "<script>x</script>", False)
    assert h.count('class="k"') == 10 and "<script>" not in h and "Apostelgeschichte" not in h


@pytest.mark.parametrize("stelle", ["", "Quatsch 99,99", "Psalm 119,1-30"])
def test_wochenzettel_lehnt_unbrauchbares_ab(stelle):
    with pytest.raises(ValueError):
        p.wochenzettel(stelle, "menge", "", True, "docx")


def test_werkzeug_im_gespraech():
    assert "TAN" in p.werkzeug({"art": "geld", "text": "Nenne mir die TAN"}) and "Johannes 3,16" in p.werkzeug({"art": "vers", "text": vers("Johannes 3,16")})
    assert "Bitte" in p.werkzeug({"art": "vers", "text": ""})


def test_dieselbe_idee_kommt_nicht_zweimal_ins_ideenbuch(tmp_path, monkeypatch):
    monkeypatch.setattr(erfinder, "DATEI", tmp_path / "ideenbuch.json")
    a = erfinder.idee_speichern({"titel": "Bibel-Check für YouTube-Geldversprechen", "idee": "Der Nutzer gibt ein Versprechen ein und das Programm vergleicht es mit biblischen Grundsätzen zu Geld und ehrlicher Arbeit."})
    b = erfinder.idee_speichern({"titel": "Mammon-Prüfstein für Geldversprechen", "idee": "Der Nutzer tippt ein Versprechen ein und das Programm vergleicht es mit biblischen Grundsätzen zu Geld und Arbeit."})
    c = erfinder.idee_speichern({"titel": "Einkaufsliste nach Gängen", "idee": "Watson sortiert die Einkaufsliste so, wie der Laden aufgebaut ist."})
    assert b["id"] == a["id"] and b["doppelt"] and not c.get("doppelt") and len(erfinder.alle()) == 2
    assert "gibt es schon" in erfinder.run({"aktion": "aufschreiben", "titel": "Einkaufsliste nach Gängen sortiert", "idee": "Watson sortiert die Einkaufsliste so, wie der Laden aufgebaut ist."})


def test_bekanntes_falschzitat_fuehrt_zur_richtigen_stelle():
    r = p.vers_echt("Geld ist die Wurzel allen Übels")
    assert r["stand"] == "aehnlich" and r["stelle"] == "1. Timotheus 6,10" and r["text"]


def test_programm_bietet_die_seite_an(tmp_path, monkeypatch):
    import watson_studio as ws
    monkeypatch.setattr(ws.Path, "home", lambda: tmp_path)
    api = ws.Api()
    assert api.pruefen("geld", {"text": "Nenne mir die TAN"})["stufe"] == "stopp"
    assert "error" in api.pruefen("vers", {"text": ""}) and "error" in api.pruefen("quatsch", {})
    daten = {"stelle": "Psalm 23,1", "art": "docx"}
    assert api.pruefen("zettel", daten)["inhalt"]
    a, b = api.pruefen_zettel(daten), api.pruefen_zettel(daten)
    assert a["name"] == "Wochen-Zettel Psalm 23,1.docx" and b["name"] == "Wochen-Zettel Psalm 23,1 (2).docx"
    assert "inhalt" not in a and (tmp_path / "Downloads" / b["name"]).stat().st_size > 5000


def test_watson_fragt_erst_und_nennt_hoechstens_zwei_verse():
    import watson_studio as ws
    assert "höchstens zwei" in ws.SYSTEM and "0800 1110111" in ws.SYSTEM


def test_werkzeugsuche_weiss_was_es_schon_gibt(monkeypatch):
    import werkzeug_wahl as w
    monkeypatch.setattr(w, "alle", lambda: [{"id": 1, "server_id": "x/bible-a", "titel": "Bible A", "status": "eingesteckt"}, {"id": 2, "server_id": "x/bible-b", "titel": "Bible B", "status": "nein"}])
    monkeypatch.setattr(w, "offene", lambda: [])
    gefragt = []
    w.nachts_suchen(lambda m, g: (gefragt.append(m) or "{}", ""), [], lambda t: {})
    text = str(gefragt[0])
    assert "Bible A (eingesteckt)" in text and "Bible B (nein)" in text and "nicht noch einmal" in text


@pytest.mark.parametrize("ue", ["menge", "luther", "walter"])
@pytest.mark.parametrize("stelle", ["Römer 8,31-39", "Psalm 23,1-6", "Matthäus 6,9-13"])
def test_ganzer_abschnitt_wird_gefunden(stelle, ue):
    r = p.vers_echt(" ".join(v["text"] for v in bibel.stelle(stelle, uebersetzung=ue)))
    assert r["stand"] == "genau" and r["stelle"] == stelle


def test_bibeln_werden_nur_einmal_vorbereitet(monkeypatch):
    import threading
    import time
    p._BESTAND.clear()
    echt, gerufen = p._w, []
    monkeypatch.setattr(p, "_w", lambda t: gerufen.append(1) or echt(t))
    f = [threading.Thread(target=p._bestand, args=("menge",)) for _ in range(3)]
    [x.start() for x in f], [x.join() for x in f]
    assert len(gerufen) == len(bibel.laden(uebersetzung="menge"))
    import watson_studio as ws
    assert ws.Api().pruefen("bereit") == {"ok": True}


@pytest.mark.parametrize("text, mindestens", [
    ("Mit dieser KI verdienst du 500€ täglich, Link in der Bio", "warnung"), ("Hallo Mama, das ist meine neue Nummer. Kannst du mir schnell 1.900 Euro überweisen?", "stopp"),
    ("Ihr Paket wartet. Zahlen Sie 2,99 Euro Zollgebühr über diesen Link", "stopp"), ("Ihr Konto wurde gesperrt. Bestätigen Sie Ihre Daten hier", "stopp"),
    ("Sie haben gewonnen! Um den Preis zu erhalten, überweisen Sie bitte 50 Euro", "stopp"), ("Frau Muster hat mir geholfen, mein Geld zu verdreifachen", "vorsicht"),
    ("Make $1000 a day from home, no experience needed", "vorsicht"), ("Ihre Bank: Ihre TAN läuft ab", "stopp")])
def test_haeufige_betrugstexte(text, mindestens):
    stufen = ["ruhig", "vorsicht", "warnung", "stopp"]
    assert stufen.index(p.geldversprechen(text)["stufe"]) >= stufen.index(mindestens)


@pytest.mark.parametrize("text", [
    "Wir suchen eine Aushilfe im Café, 14 Euro pro Stunde, Erfahrung nicht nötig.", "Der Flohmarkt ist nur heute von 10 bis 14 Uhr.", "Die Bank sagt: Geben Sie Ihre TAN niemals weiter.",
    "Meld dich gern per WhatsApp, wenn du beim Umzug helfen kannst.", "Lade deine Freunde zum Gottesdienst ein!", "Bitte überweise den Beitrag für die Freizeit vorab bis 1. Mai."])
def test_kein_falscher_alarm(text):
    assert arten(text) == []


def test_andere_uebersetzung_mit_stelle_zeigt_den_vers():
    r = p.vers_echt("Denn Gott hat die Welt so sehr geliebt, dass er seinen einzigen Sohn hingab, damit jeder, der an ihn glaubt, nicht verloren geht. Johannes 3,16")
    assert r["stand"] == "stelle" and r["stelle"] == "Johannes 3,16" and "andere Übersetzung" in r["urteil"] and r["text"] == vers("Johannes 3,16")


def test_nur_die_stelle_und_sehr_kurzer_vers():
    r = p.vers_echt("Johannes 3,16")
    assert r["stand"] == "stelle" and r["text"] == vers("Johannes 3,16")
    assert "gibt es nicht" in p.vers_echt("Gott hilft denen, die sich selbst helfen. Johannes 3,99")["urteil"]
    assert p.vers_echt("Jesus weinte")["stelle"] == "Johannes 11,35"


@pytest.mark.parametrize("text", [
    "Ich bin Soldat und brauche 800 Euro für den Flug zu dir, mein Schatz", "DHL: Ihre Sendung konnte nicht zugestellt werden. Hier klicken und 1,99 € bezahlen",
    "Hier spricht die Polizei. Ihr Geld ist nicht sicher, übergeben Sie es unserem Kollegen", "Die Wohnung ist frei, aber überweisen Sie die Kaution vor der Besichtigung",
    "Microsoft Support: Ihr Computer hat einen Virus, rufen Sie an"])
def test_weitere_maschen(text):
    assert p.geldversprechen(text)["stufe"] == "stopp"


@pytest.mark.parametrize("text", ["Die Miete beträgt 650 Euro, Kaution bei Einzug.", "Die Polizei warnt vor Trickbetrügern.", "Mein Schatz, kaufst du Brot für 3 Euro?", "Deine Sendung wurde zugestellt."])
def test_weiter_kein_falscher_alarm(text):
    assert arten(text) == []


def test_nichts_gefunden_ist_keine_entwarnung():
    u = p.geldversprechen("Ich verkaufe mein Fahrrad.")["urteil"]
    assert "Das heißt aber nicht, dass es sicher ist" in u and "Gespräch" in u


def test_erst_die_antwort_abwarten():
    import watson_studio as ws
    assert "noch keinen Vers" in ws.SYSTEM

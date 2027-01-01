"""Lebenszeichen: echte Schritte statt Zufallswörter, Fortschritt der Hintergrund-Aufträge."""
import threading
import time

import lebenszeichen as lz
import tatpruefung


def test_chat_schritte_nur_aus_dem_gespraechs_thread():
    lz.chat_beginn()
    lz.chat_schritt("Denkt nach")
    lz.chat_schritt("Denkt nach")                      # doppelt -> nur einmal
    t = threading.Thread(target=lz.chat_schritt, args=("Helfer aus dem Team",))
    t.start(); t.join()
    z = lz.zustand([])
    assert [s["text"] for s in z["chat"]["schritte"]] == ["Denkt nach"]
    lz.chat_ende()
    assert lz.zustand([])["chat"] is None


def test_werkzeug_in_einfachen_worten():
    assert lz.werkzeug_text("watson__internet_suchen", {"suchbegriffe": "Ghidra"}) == "Sucht im Internet: „Ghidra“"
    assert lz.werkzeug_text("watson__youtube_lesen", {"teil": 2}) == "Liest das YouTube-Video · Teil 2"
    assert lz.werkzeug_text("webseiten__fetch", {"url": "https://www.heise.de/x"}) == "Liest die Seite heise.de"
    assert lz.werkzeug_text("rea__katalog_benutzen", {"werkzeug": "inspect_pe"}) == "Benutzt rea: inspect_pe"


def test_auftrag_fortschritt_und_schaetzung():
    jetzt = time.time()
    liste = [{"id": "a1", "titel": "Alt", "status": "fertig", "gestartet": jetzt - 1000, "fertig": jetzt - 700},
             {"id": "a2", "titel": "Alt2", "status": "fertig", "gestartet": jetzt - 900, "fertig": jetzt - 400},
             {"id": "a3", "titel": "Deep Research", "status": "läuft", "gestartet": jetzt - 60},
             {"id": "a4", "titel": "Danach", "status": "wartet"}]
    lz.auftrag_schritt("a3", {"helfer": "Chef", "status": "fertig", "info": "Plan", "plan": [{}, {}, {}]})
    lz.auftrag_schritt("a3", {"helfer": "Rechercheur", "nr": 0, "status": "arbeitet", "info": "liest 3 Quellen"})
    lz.auftrag_schritt("a3", {"helfer": "Rechercheur", "nr": 0, "status": "fertig", "info": "Regeln"})
    z = lz.zustand(liste)
    a = z["auftraege"][0]
    assert a["titel"] == "Deep Research" and a["aufgaben"] == 3 and a["erledigt"] == 1
    assert 55 <= a["seit"] <= 70
    assert a["typisch"] in (300, 500)
    assert a["schritte"][0]["text"] == "Chef hat geplant: 3 Aufgaben"
    assert z["wartend"] == 1
    lz.auftrag_vergessen("a3")


def test_angekuendigter_auftrag_ohne_werkzeug_wird_erkannt():
    text = ("Ja, Ben, ich gehe tiefer. Ich starte jetzt einen neuen, deutlich ausführlicheren Hintergrund-Auftrag. "
            "Das Team arbeitet im Hintergrund. Ich melde mich von selbst hier, sobald der Bericht fertig ist.")
    befund = tatpruefung.pruefen(text, [])
    assert befund["falsch"] and befund["falsch"][0]["art"] == "auftrag"
    ok = tatpruefung.pruefen(text, [{"name": "watson__auftrag_hintergrund", "ok": True}])
    assert not ok["falsch"]


def test_normale_saetze_sind_keine_auftrags_behauptung():
    for s in ["Soll ich einen Hintergrund-Auftrag starten?",
              "Wenn du willst, starte ich eine Recherche im Hintergrund.",
              "Ich kann dir den Bericht zusammenfassen."]:
        assert not tatpruefung.pruefen(s, [])["falsch"], s


def test_hinweis_sagt_klar_dass_nichts_laeuft():
    befund = tatpruefung.pruefen("Ich starte jetzt die Deep Research im Hintergrund.", [])
    assert "kein Hintergrund-Auftrag" in tatpruefung.hinweis(befund)
    assert not tatpruefung.pruefen("Starte mit einer Recherche zu den Kosten.", [])["falsch"]

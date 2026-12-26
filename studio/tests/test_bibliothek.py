"""Bibel-Hintergrund: Fakten statt Meinungen (ohne Netz, ohne Claude)."""
import json
import re
import time

import bibel
import bibel_warum
import bibliothek


def test_keine_kommentare_und_kein_easton():
    assert not (bibel.ORDNER / "kommentare").exists() and not hasattr(bibliothek, "kommentare")
    for t in ("Abraham", "Bethlehem", "Paulus"):
        e = bibliothek.eintrag(bibliothek.suche(t)[0]["art"], bibliothek.suche(t)[0]["id"])
        assert "text" not in e and "geboren" not in e and "Easton" not in json.dumps(e)
    assert all(x["art"] in "po" for x in bibliothek.suche("al"))


def test_namen_und_orte():
    a = bibliothek.suche("abraham")[0]
    e = bibliothek.eintrag("p", a["id"])
    assert "1. Mose 17,5" in e["bedeutung"] and any(v["name"] == "Isaak" for v in e["verwandt"])
    o = bibliothek.eintrag("o", bibliothek.suche("bethlehem")[0]["id"])
    assert "Haus des Brotes" in o["bedeutung"] and o["lat"]
    assert "Fels" in next(x for x in bibliothek.suche("petrus"))["bedeutung"]
    assert bibliothek.suche("x") == []
    assert bibliothek._heute("; now Zahrat al Kula") == "Zahrat al Kula" and bibliothek._heute("from tyndale") == ""
    namen = bibliothek._json("namen_fakten.json.gz")
    assert len(namen) > 3500 and not any("_" in v[4] or re.search(r"\([HG]\d{4}", v[4]) for v in namen.values())


def test_geschichte_ist_vollstaendig_und_stellen_gibt_es():
    g = bibliothek._geschichte()
    assert set(g["wann"]) == {c for c, _ in bibel.BUECHER}
    luther = {(v["buch"], v["kapitel"], v["vers"]) for v in bibel.laden(uebersetzung="luther")}
    for f in g["fakten"]:
        assert f["titel"] and f["jahr"] and f["text"] and f["quelle"] and f["link"].startswith("https://"), f
        for b, (k, v), (k2, v2) in f["_bereiche"]:
            assert (b, k, v) in luther, (f["titel"], b, k, v)
            assert (b, k2, 1 if v2 == 999 else v2) in luther, (f["titel"], b, k2, v2)


def test_hintergrund():
    h = bibliothek.hintergrund("ACT", 18, 12)
    assert any("Gallio" in f["titel"] for f in h["belege"]) and "Etwa 30 bis 62" in h["zeit"]
    assert any(p["name"] == "Paulus" for p in h["personen"])
    h = bibliothek.hintergrund("LUK", 2, 1)
    assert any(f["titel"] == "Kaiser Augustus" for f in h["belege"]) and not any(f["offen"] for f in bibliothek._geschichte()["fakten"] if "offen" in f)
    h = bibliothek.hintergrund("JOH", 3, 16)
    assert not h["belege"] and h["zeit"]
    for c, _ in bibel.BUECHER:                    # jedes Buch lässt sich öffnen
        assert bibliothek.hintergrund(c, 1, 1)["zeit"]


def test_zeitleiste_ohne_ussher():
    z = bibliothek.zeitleiste()
    assert all(x["jahr"] and x["quelle"] for x in z if x["beleg"]) and not any(x["jahr"] for x in z if not x["beleg"])
    assert sum(x["beleg"] for x in z) == len(bibliothek._geschichte()["fakten"])
    ep = {x["titel"]: x["epoche"] for x in z if x["beleg"]}
    assert ep["Samaria fällt"] == "Königszeit und Propheten" and ep["Gallio in Korinth"] == "Urgemeinde und Apostel"
    assert ep["Babylon fällt an die Perser"] == "Exil und Rückkehr" and ep["Pontius Pilatus"] == "Leben Jesu"


def _claude(punkte, gedeckt):
    def f(auftrag):
        return json.dumps({"gedeckt": gedeckt} if "Prüfe streng" in auftrag else {"punkte": punkte}, ensure_ascii=False)
    return f


def test_warum_zeigt_nur_belegtes():
    zitat = "Jews have no dealings with the Samaritans at that time"
    p = [{"satz": "Gut belegt.", "url": "https://a.de/1", "seite": "Museum", "zitat": zitat},
         {"satz": "Zitat erfunden.", "url": "https://a.de/1", "zitat": "this sentence is nowhere on the page at all"},
         {"satz": "Bibelstelle.", "bibelstelle": "Johannes 4,9"},
         {"satz": "Gibt es nicht.", "bibelstelle": "Johannes 99,1"},
         {"satz": "Zu viel behauptet.", "bibelstelle": "Johannes 4,10"},
         {"satz": "Ohne Beleg."}]
    r = bibel_warum.erstellen("JOH", 4, 9, claude=_claude(p, [1, 2]), seite=lambda u: f"<p>{zitat}.</p>")
    assert [x["satz"] for x in r["punkte"]] == ["Gut belegt.", "Bibelstelle."] and r["verworfen"] == 4
    assert r["punkte"][1]["stelle"]["code"] == "JOH" and "_rundum" not in r["punkte"][0]
    s = "<p>nation of the Cutheans, 256 who dwelt at the temple[12] there</p>"
    assert "cutheans 256 who" in bibel_warum._umgebung("the Cutheans, who dwelt at the temple there", s)
    assert bibel_warum._umgebung("the Cutheans, who dwelt in the temple there", s) == ""


def test_warum_merkt_sich_ergebnis_und_fehler(tmp_path, monkeypatch):
    monkeypatch.setattr(bibel_warum, "DATEI", tmp_path / "w.json")
    monkeypatch.setattr(bibel_warum, "JOBS", {})

    def warte(*a):
        for _ in range(100):
            if not bibel_warum.stand(*a).get("laeuft"):
                break
            time.sleep(.02)
        return bibel_warum.stand(*a)
    assert bibel_warum.stand("JOH", 4, 9) == {}
    bibel_warum.starten("JOH", 4, 9, claude=_claude([{"satz": "S.", "bibelstelle": "Johannes 4,9"}], [1]))
    assert warte("JOH", 4, 9)["punkte"][0]["satz"] == "S."
    bibel_warum.starten("JOH", 4, 10, claude=lambda t: "kein JSON")
    assert warte("JOH", 4, 10).get("error")
    assert bibel_warum.stand("JOH", 4, 9)["fertig"] and "error" in bibel_warum.starten("XXX", 1, 1)


def test_namen_ohne_erfundene_deutungen():
    # 26.12.2026: alte Wort-Deutungen wie „Kyrus = besitze du den Ofen“ sind keine Fakten
    alle = " | ".join(v[3] for v in bibliothek._json("namen_fakten.json.gz").values() if "," not in v[3])   # mit Bibelstelle = die Bibel selbst
    for unsinn in ("Ofen", "Sackweber", "Kopten", "Aschehaufen", "Jehova", "ich werde"):
        assert unsinn not in alle, unsinn
    jakob = next(t for t in bibliothek.suche("jakob") if t["name"].startswith("Jakob (Israel)"))
    assert "1. Mose 25,26" in jakob["bedeutung"]
    for name, stelle in (("samaria", "1. Könige 16,24"), ("gott", "2. Mose 3,14")):      # die Bibel erklärt den Namen selbst
        assert stelle in bibliothek.suche(name)[0]["bedeutung"]

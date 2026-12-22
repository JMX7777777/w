"""Stufe 3: Bibliothek – Kommentare, Personen, Orte, Lexikon (ohne Netz, ohne Claude)."""
import bibliothek


def test_kommentare_zum_vers():
    k = bibliothek.kommentare("JOH", 3, 16, "walter")
    namen = [x["name"] for x in k]
    assert any("Rieger" in n for n in namen)
    assert any("Tyndale" in n for n in namen)
    rieger = next(x for x in k if "Rieger" in x["name"])
    assert rieger["deutsch"] and "Nicodemus" in rieger["text"]
    jfb = next(x for x in k if x["id"] == "jamieson-fausset-brown")
    assert jfb["ab"] == 16 and not jfb["deutsch"]
    assert any(x["id"] == "jamieson-fausset-brown" for x in bibliothek.kommentare("MAT", 2, 1, "walter"))


def test_personen_und_orte_im_vers():
    namen = {p["name"] for p in bibliothek.im_vers("MAT", 2, 1, "walter")}
    assert {"Herodes", "Bethlehem", "Jerusalem"} <= namen


def test_eintrag_und_suche():
    t = bibliothek.suche("abraham")
    assert t and t[0]["name"] == "Abraham" and t[0]["art"] == "p"
    e = bibliothek.eintrag("p", t[0]["id"], "walter")
    assert e["anzahl"] > 200 and e["stellen"][0]["text"]
    assert any(v["rolle"] == "Vater" and v["name"] == "Terach" for v in e["verwandt"])
    o = bibliothek.eintrag("o", bibliothek.suche("bethlehem")[0]["id"], "walter")
    assert o["lat"] and o["lon"]
    assert bibliothek.suche("x") == []


def test_uebersetzung_wird_gemerkt(tmp_path, monkeypatch):
    monkeypatch.setattr(bibliothek, "DE_DATEI", tmp_path / "de.json")
    k = next(x for x in bibliothek.kommentare("JOH", 3, 16, "walter") if x["id"] == "tyndale")
    monkeypatch.setattr(bibliothek, "_uebersetze", lambda text: "Deutsch: " + text[:10])
    bibliothek.uebersetzen_starten(k["schluessel"])
    import time
    for _ in range(50):
        if bibliothek.uebersetzung_stand(k["schluessel"]).get("fertig"):
            break
        time.sleep(0.05)
    assert bibliothek.uebersetzung_stand(k["schluessel"])["text"].startswith("Deutsch: ")
    k2 = next(x for x in bibliothek.kommentare("JOH", 3, 16, "walter") if x["id"] == "tyndale")
    assert k2["deutsch"] and k2["text"].startswith("Deutsch: ")

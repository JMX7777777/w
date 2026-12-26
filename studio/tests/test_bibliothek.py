"""Stufe 3: Bibliothek – Kommentare, Personen, Orte, Lexikon (ohne Netz, ohne Claude)."""
import bibel
import pytest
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


@pytest.mark.skipif(not bibel.laden(uebersetzung="walter"), reason="Omega-Bibel nicht angelegt")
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


def test_kopiervorlage_fuer_eigene_ki():
    k = next(x for x in bibliothek.kommentare("JOH", 3, 16, "walter") if x["id"] == "tyndale")
    v = bibliothek.kopiervorlage(k["schluessel"])
    assert "Übersetze" in v["text"] and "Joh 3,16" in v["text"]          # Anweisung dabei
    assert k["text"][:40] in v["text"]                                  # englisches Original dabei
    assert "error" in bibliothek.kopiervorlage("k:gibtsnicht:JHN 1:1")


def test_eigene_uebersetzung_einfuegen(tmp_path, monkeypatch):
    monkeypatch.setattr(bibliothek, "DE_DATEI", tmp_path / "de.json")
    monkeypatch.setattr(bibliothek, "HERKUNFT_DATEI", tmp_path / "herkunft.json")
    k = next(x for x in bibliothek.kommentare("JOH", 3, 16, "walter") if x["id"] == "tyndale")
    assert "error" in bibliothek.eigene_uebersetzung(k["schluessel"], "   ")
    assert "error" in bibliothek.eigene_uebersetzung("k:gibtsnicht:JHN 1:1", "Text")
    assert bibliothek.eigene_uebersetzung(k["schluessel"], "  Gott hat die Welt so sehr geliebt …  ") == {"ok": True}
    neu = next(x for x in bibliothek.kommentare("JOH", 3, 16, "walter") if x["id"] == "tyndale")
    assert neu["deutsch"] and neu["selbst"] and neu["text"] == "Gott hat die Welt so sehr geliebt …"
    p = bibliothek.suche("abraham")[0]
    assert bibliothek.eigene_uebersetzung(f"p:{p['id']}", "Abraham war …") == {"ok": True}
    e = bibliothek.eintrag("p", p["id"], "walter")
    assert e["deutsch"] and e["selbst"] and e["text"] == "Abraham war …"


def test_kopiervorlage_nennt_tyndale_nicht_gemeinfrei():
    # Tyndale-Notizen sind CC BY-SA 4.0, nicht gemeinfrei (Fund 23.12.2026)
    k = next(x for x in bibliothek.kommentare("JOH", 3, 16, "walter") if x["id"] == "tyndale")
    v = bibliothek.kopiervorlage(k["schluessel"])
    assert "gemeinfrei" not in v["text"]

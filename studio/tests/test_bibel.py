"""Bibel offline (Luther 1912): laden, suchen, Bibelstellen, Glaubensfragen, Werkzeug."""
import gzip

import pytest

import bibel

PROBE = """GEN 1:1 Am Anfang schuf Gott Himmel und Erde.
PSA 23:1 Ein Psalm Davids. Der HERR ist mein Hirte; mir wird nichts mangeln.
MAT 2:1 Da Jesus geboren war zu Bethlehem im jüdischen Lande, zur Zeit des Königs Herodes, siehe, da kamen die Weisen vom Morgenland nach Jerusalem und sprachen:
MAT 2:23 und kam und wohnte in der Stadt, die da heißt Nazareth.
JOH 3:16 Also hat Gott die Welt geliebt, daß er seinen eingeborenen Sohn gab, auf daß alle, die an ihn glauben, nicht verloren werden, sondern das ewige Leben haben.
JOH 3:17 Denn Gott hat seinen Sohn nicht gesandt in die Welt, daß er die Welt richte, sondern daß die Welt durch ihn selig werde.
"""


@pytest.fixture
def probe(tmp_path):
    p = tmp_path / "probe.txt.gz"
    p.write_bytes(gzip.compress(PROBE.encode("utf-8")))
    bibel._CACHE.clear()
    yield p
    bibel._CACHE.clear()


def test_laden(probe):
    verse = bibel.laden(probe)
    assert len(verse) == 6 and verse[0]["stelle"] == "1. Mose 1,1"


def test_suchen_findet_geburtsort(probe):
    t = bibel.suchen("In welcher Stadt wurde Jesus geboren?", pfad=probe)
    assert t and t[0]["stelle"] == "Matthäus 2,1" and "Bethlehem" in t[0]["text"]


def test_suchen_ohne_treffer(probe):
    assert bibel.suchen("Wie funktioniert ein Elektroauto?", pfad=probe) == []


def test_stelle_lesen(probe):
    assert bibel.stelle("Johannes 3,16", pfad=probe)[0]["text"].startswith("Also hat Gott")
    assert [v["stelle"] for v in bibel.stelle("Joh 3,16-17", pfad=probe)] == ["Johannes 3,16", "Johannes 3,17"]
    assert bibel.stelle("Psalm 23:1", pfad=probe)[0]["stelle"] == "Psalm 23,1"
    assert bibel.stelle("Quatsch 99,1", pfad=probe) == []


def test_glaubensfrage():
    assert bibel.glaubensfrage("Wo wurde Jesus geboren?")
    assert bibel.glaubensfrage("Was sagt die Bibel über Vergebung?")
    assert not bibel.glaubensfrage("Was ist 12 mal 12?")


def test_werkzeug(probe, monkeypatch):
    monkeypatch.setattr(bibel, "PFAD", probe)
    assert "Johannes 3,16" in bibel.werkzeug({"stelle": "Johannes 3,16"})
    assert "Bethlehem" in bibel.werkzeug({"suche": "Jesus geboren Stadt"})
    assert bibel.NAME == "watson__bibel_nachschlagen"


def test_ganze_bibel_liegt_bei():
    verse = bibel.laden()
    assert len(verse) > 31000
    assert any(v["stelle"] == "Matthäus 2,1" and "Bethlehem" in v["text"] for v in verse)


def test_menge_ist_standard_luther_auf_wunsch():
    bibel._CACHE.clear()
    assert bibel.STANDARD == "menge" and "Menge" in bibel.TITEL["menge"]
    menge = bibel.stelle("Johannes 3,16")[0]["text"]
    luther = bibel.stelle("Johannes 3,16", uebersetzung="luther")[0]["text"]
    assert menge.startswith("Denn so sehr hat Gott") and luther.startswith("Also hat Gott")
    assert len(bibel.laden(uebersetzung="menge")) > 31000


def test_menge_ohne_fussnoten_und_markup():
    import re
    verse = bibel.laden(uebersetzung="menge")
    assert not [v for v in verse if re.search(r"[<>{}✲*]", v["text"])]
    assert {v["buch"] for v in verse} == set(bibel.BUCHNAME)


def test_werkzeug_waehlt_uebersetzung():
    assert "Also hat Gott" in bibel.werkzeug({"stelle": "Johannes 3,16", "uebersetzung": "luther"})
    assert "Denn so sehr" in bibel.werkzeug({"stelle": "Johannes 3,16"})
    beide = bibel.werkzeug({"stelle": "Johannes 3,16", "uebersetzung": "beide"})
    assert "Menge" in beide and "Luther" in beide and "Also hat Gott" in beide and "Denn so sehr" in beide


def test_lesetext_ohne_versnummern(probe):
    verse = bibel.stelle("Johannes 3,16-17", pfad=probe)
    t = bibel.als_lesetext(verse, "Menge-Bibel 1939")
    kopf, text = t.split("\n\n", 1)
    assert kopf == "**Johannes 3,16–17** (Menge-Bibel 1939)"
    assert text.startswith("Also hat Gott") and "selig werde." in text
    assert not any(ch.isdigit() for ch in text)


def test_lesetext_mehrere_abschnitte(probe):
    verse = bibel.stelle("Matthäus 2,1", pfad=probe) + bibel.stelle("Johannes 3,16", pfad=probe)
    t = bibel.als_lesetext(verse)
    assert "**Matthäus 2,1**" in t and "**Johannes 3,16**" in t and "Bethlehem" in t


def test_werkzeug_zeigt_lesetext():
    bibel._CACHE.clear()
    t = bibel.werkzeug({"stelle": "Hosea 1,1-8"})
    assert t.startswith("**Hosea 1,1–8** (Menge-Bibel 1939)")
    assert "Hosea 1,2:" not in t
    einzeln = bibel.werkzeug({"stelle": "Hosea 1,4"})
    assert einzeln.startswith("**Hosea 1,4**") and "\n\n" in einzeln


def _stellen(frage):
    bibel._CACHE.clear()
    return [v["stelle"] for v in bibel.suchen(frage, anzahl=6)]


def test_kernstellen_zu_themen():
    assert "Matthäus 6,14" in _stellen("Was sagt die Bibel über Vergebung?")
    assert "Matthäus 22,37" in _stellen("Was ist das größte Gebot?")
    assert "Matthäus 6,9" in _stellen("Wie soll ich beten?")


def test_seltenes_wort_reicht():
    assert any(s.startswith("1. Samuel 17") for s in _stellen("Wer hat Goliath besiegt?"))


def test_nachbarverse_beim_besten_treffer():
    s = _stellen("Was ist das vornehmste und größte Gebot?")
    assert "Matthäus 22,37" in s and "Matthäus 22,38" in s


def test_walter_fassung_waechst_mit(tmp_path, monkeypatch):
    monkeypatch.setattr(bibel, "WALTER_ORDNER", tmp_path)
    bibel._CACHE.clear()
    assert "nicht zu finden" in bibel.werkzeug({"stelle": "Johannes 3,16", "uebersetzung": "omega"})
    (tmp_path / "JOH.txt").write_text("JOH 3:16 So hat Gott die Welt geliebt.\n", encoding="utf-8")
    t = bibel.werkzeug({"stelle": "Johannes 3,16", "uebersetzung": "walter"})
    assert t == "**Johannes 3,16** (Omega-Bibel (nach Luther 1912))\n\nSo hat Gott die Welt geliebt."
    bibel._CACHE.clear()

def test_leser_inhalt_kapitel_springen():
    inh = bibel.inhalt("menge")
    assert inh[0]["code"] == "GEN" and inh[-1]["code"] == "REV" and len(inh) == 66
    ps = next(b for b in inh if b["code"] == "PSA")
    assert len(ps["verse"]) == 150 and ps["verse"][22] == 6
    k = bibel.kapitel("PSA", 23, "menge")
    assert [v["vers"] for v in k] == [1, 2, 3, 4, 5, 6]
    assert bibel.springen("Hos 1,8") == {"code": "HOS", "kapitel": 1, "vers": 8}
    assert bibel.springen("1. Mose 3") == {"code": "GEN", "kapitel": 3, "vers": 1}
    assert bibel.springen("joh 3:16") == {"code": "JOH", "kapitel": 3, "vers": 16}
    assert bibel.springen("Psalm") == {"code": "PSA", "kapitel": 1, "vers": 1}
    assert bibel.springen("xyz 1") is None


def test_markierungen(tmp_path):
    d = tmp_path / "m.json"
    assert bibel.markierungen("JOH", 3, d) == []
    bibel.markieren("JOH", 3, 16, "gelb", datei=d)
    bibel.markieren("JOH", 3, 16, "blau", w=[4, 2], ue="walter", datei=d)
    m = bibel.markierungen("JOH", 3, d)
    assert {(x["farbe"], tuple(x["w"]) if x["w"] else None) for x in m} == {("gelb", None), ("blau", (2, 4))}
    bibel.markieren("JOH", 3, 16, "gruen", datei=d)                 # Vers neu einfärben ersetzt
    bibel.markieren("JOH", 3, 16, "rosa", w=[3, 3], ue="walter", datei=d)   # überlappende Wörter ersetzen
    m = bibel.markierungen("JOH", 3, d)
    assert sorted(x["farbe"] for x in m) == ["gruen", "rosa"]
    bibel.markieren("JOH", 3, 16, None, datei=d)
    bibel.markieren("JOH", 3, 16, None, w=[3, 3], ue="walter", datei=d)
    assert bibel.markierungen("JOH", 3, d) == []
    import pytest
    with pytest.raises(ValueError):
        bibel.markieren("JOH", 3, 16, "schwarz", datei=d)


def test_register(tmp_path):
    import time
    d = tmp_path / "m.json"
    bibel.markieren("PSA", 23, 1, "gelb", datei=d)
    time.sleep(0.01)
    bibel.markieren("JOH", 3, 16, "blau", w=[1, 3], ue="menge", datei=d)
    r = bibel.register("menge", datei=d, notiz_datei=tmp_path / "keine.json")
    assert [x["stelle"] for x in r] == ["Johannes 3,16", "Psalm 23,1"]        # neueste zuerst
    assert r[0]["text"] == " ".join(bibel.stelle("Johannes 3,16", uebersetzung="menge")[0]["text"].split()[:3])
    assert r[1]["text"].startswith("Ein Psalm") and r[0]["zeit"] > r[1]["zeit"] > 0


def test_verszaehlung_menge():
    assert bibel.nach_luther("menge", "MAL", 3, 19) == ("MAL", 4, 1)
    assert bibel.von_luther("menge", "MAL", 4, 1) == [("MAL", 3, 19)]
    assert bibel.nach_luther("menge", "PSA", 51, 3) == ("PSA", 51, 1)
    assert bibel.von_luther("walter", "PSA", 51, 1) == [("PSA", 51, 1)]
    assert bibel.nach_luther("menge", "JOH", 3, 16) == ("JOH", 3, 16)


@pytest.mark.skipif(not bibel.laden(uebersetzung="walter"), reason="Omega-Bibel nicht angelegt")
def test_querverweise():
    q = bibel.querverweise("JOH", 3, 16, "walter", 5)
    assert q[0]["stelle"] == "Römer 5,8" and q[0]["text"] and q[0]["stimmen"] >= q[1]["stimmen"]
    assert any(x["stelle"] == "1. Johannes 4,9-10" for x in q)
    m = bibel.querverweise("MAL", 3, 19, "menge", 50)            # Menge-Zählung wird umgerechnet
    assert m and all(x["text"] for x in m)


def test_markierung_vers_gilt_ueber_zaehlungen(tmp_path):
    d = tmp_path / "m.json"
    bibel.markieren("MAL", 3, 19, "gelb", ue="menge", datei=d)
    assert [x["vers"] for x in bibel.markierungen("MAL", 4, d, "walter")] == [1]
    assert [x["vers"] for x in bibel.markierungen("MAL", 3, d, "menge")] == [19]


def test_notizen(tmp_path):
    d = tmp_path / "n.json"
    bibel.notiz_setzen("JOH", 3, 16, "Kernvers für Lektion 1", ue="walter", datei=d)
    n = bibel.notizen("JOH", 3, d, "menge")
    assert n[0]["vers"] == 16 and n[0]["text"] == "Kernvers für Lektion 1" and n[0]["zeit"] > 0
    r = bibel.register("walter", datei=tmp_path / "leer.json", notiz_datei=d)
    assert r[0]["art"] == "notiz" and r[0]["stelle"] == "Johannes 3,16"
    bibel.notiz_setzen("JOH", 3, 16, "  ", ue="walter", datei=d)
    assert bibel.notizen("JOH", 3, d) == []


@pytest.mark.skipif(not bibel.laden(uebersetzung="walter"), reason="Omega-Bibel nicht angelegt")
def test_parallel():
    p = bibel.parallel("MAL", 4, "walter")
    assert p["fassungen"][:2] == ["walter", "menge"]
    z = p["zeilen"][0]
    assert z["vers"] == 1 and z["texte"]["menge"].startswith("Denn wisset") and "[3:19]" not in z["texte"]["luther"]


@pytest.mark.skipif(not bibel.laden(uebersetzung="walter"), reason="Omega-Bibel nicht angelegt")
def test_grundtext_und_lexikon():
    g = bibel.grundtext("JOH", 3, 16, "walter")
    assert g["sprache"] == "griech" and g["woerter"][2]["strong"] == "G0025"
    assert g["woerter"][2]["grammatik"].startswith("Verb, Aorist, Aktiv, Indikativ")
    h = bibel.grundtext("GEN", 1, 1)
    assert h["sprache"] == "hebr" and h["woerter"][1]["strong"].startswith("H1254")
    assert bibel.grundtext("MAL", 3, 19, "menge")["woerter"][1]["strong"] == bibel.grundtext("MAL", 4, 1)["woerter"][1]["strong"]
    lx = bibel.lexikon("G0025", "walter", 5)
    assert lx["grundform"] == "ἀγαπάω" and lx["anzahl"] > 100 and len(lx["stellen"]) == 5 and lx["stellen"][0]["text"]
    assert bibel.grammatik("HVqp3ms") == "Verb Qal Perfekt 3. Person maskulin Singular"


def test_jesusworte_nur_bei_unveraendertem_text(tmp_path, monkeypatch):
    import gzip, hashlib, json
    v = bibel.kapitel("JOH", 3, "luther")[15]
    h = hashlib.md5(v["text"].encode("utf-8")).hexdigest()[:8]
    (tmp_path / "jesus_luther.json.gz").write_bytes(gzip.compress(json.dumps(
        {"JOH 3:16": {"w": [[1, 5]], "t": h}, "JOH 3:17": {"w": [[1, 2]], "t": "falsch"}}).encode("utf-8")))
    import shutil
    shutil.copy(bibel.ORDNER / bibel.DATEI["luther"], tmp_path / bibel.DATEI["luther"])
    monkeypatch.setattr(bibel, "ORDNER", tmp_path)
    bibel._JESUS.clear()
    assert bibel.jesusworte("JOH", 3, "luther") == {16: [[1, 5]]}

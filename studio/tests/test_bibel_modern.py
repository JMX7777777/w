"""Walter-Fassung: Prüfung der umgeschriebenen Verse und Lese-Seite ohne Versnummern (ohne Claude-Aufruf)."""
import bibel_modern as m

ORIGINAL = [{"vers": 1, "text": "Es war aber ein Mensch unter den Pharisäern mit Namen Nikodemus, ein Oberster unter den Juden."},
            {"vers": 2, "text": "Der kam zu Jesu bei der Nacht und sprach zu ihm: Meister, wir wissen, daß du bist ein Lehrer."}]


def test_pruefen_gut():
    neu = {1: "Es war aber ein Mensch unter den Pharisäern namens Nikodemus, ein Oberster der Juden.",
           2: "Der kam bei Nacht zu Jesus und sprach zu ihm: Meister, wir wissen, dass du ein Lehrer bist."}
    assert m.pruefen(ORIGINAL, neu) == []


def test_pruefen_fehlender_vers_und_laenge():
    assert any("fehlen [2]" in p for p in m.pruefen(ORIGINAL, {1: ORIGINAL[0]["text"]}))
    assert any("Länge" in p for p in m.pruefen(ORIGINAL, {1: "Kurz.", 2: ORIGINAL[1]["text"]}))


def test_pruefen_zahlen_und_fremdtext():
    orig = [{"vers": 1, "text": "Und es waren 153 große Fische im Netz, und das Netz zerriß nicht, obwohl so viele."}]
    assert any("Zahlen" in p for p in m.pruefen(orig, {1: "Und es waren 150 große Fische im Netz, und das Netz riss nicht."}))
    assert any("fremd" in p for p in m.pruefen(orig, {1: "Anmerkung: Und es waren 153 große Fische im Netz, riss nicht."}))


def test_lesefassung_ohne_versnummern(tmp_path):
    d = m.ordner(tmp_path)
    (d / "JOH.txt").write_text("JOH 1:1 Im Anfang war das Wort.\nJOH 1:2 Dasselbe war im Anfang bei Gott.\n"
                               "JOH 2:1 Und am dritten Tag war eine Hochzeit.\n", encoding="utf-8")
    seite = m.lesefassung("JOH", tmp_path).read_text(encoding="utf-8")
    assert "<h1>Johannes</h1>" in seite and 'id="k1"' in seite and 'id="k2"' in seite and "<h2>" not in seite
    assert "Im Anfang war das Wort. Dasselbe war im Anfang bei Gott." in seite
    assert "1:1" not in seite


def test_reihenfolge_ganze_bibel_nt_zuerst():
    assert m.REIHENFOLGE[0] == "JOH" and m.REIHENFOLGE[26] == "REV" and len(set(m.REIHENFOLGE)) == 66


def test_pause_wenn_kontingent_hoch(tmp_path):
    import json, time
    d = m.ordner(tmp_path)
    (d / "MAT.json").write_text(json.dumps({"kontingent_danach": {"five_hour": 0.85, "seven_day": 0.1},
                                            "frei_ab": {"five_hour": time.time() + 600}}), encoding="utf-8")
    geschlafen = []
    assert m.warten_falls_noetig(tmp_path, protokoll=lambda t: None, schlafen=geschlafen.append) > 600
    (d / "MAT.json").write_text(json.dumps({"kontingent_danach": {"five_hour": 0.3}}), encoding="utf-8")
    assert m.warten_falls_noetig(tmp_path, protokoll=lambda t: None, schlafen=geschlafen.append) == 0

def test_grenzen_reparieren_schiebt_satz_zurueck():
    orig = [{"vers": 53, "text": "Der Gott Abrahams und der Gott Nahors, der Gott ihres Vaters sei Richter zwischen uns."},
            {"vers": 54, "text": "Und Jakob schwur ihm bei der Furcht seines Vaters Isaak. Und Jakob opferte auf dem Berge und lud seine Brüder zum Essen."}]
    neu = {53: "Der Gott Abrahams und der Gott Nahors, der Gott ihres Vaters, sei Richter zwischen uns. Und Jakob schwor bei der Furcht seines Vaters Isaak.",
           54: "Und Jakob opferte auf dem Berg und lud seine Brüder zum Essen ein."}
    r = m.grenzen_reparieren(orig, neu)
    assert r[53].endswith("zwischen uns.") and r[54].startswith("Und Jakob schwor")
    assert m.pruefen(orig, r) == []


def test_grenzen_reparieren_gibt_auf_wenn_unpassend():
    orig = [{"vers": 1, "text": "Ein Dieb kommt nur, daß er stehle, würge und umbringe."}]
    assert m.grenzen_reparieren(orig, {1: "Ein Dieb kommt nur, um zu stehlen. Ich bin gekommen, damit sie das Leben haben und volle Genüge."}) is None

def test_laengerer_vers_erlaubt_wenn_menge_auch_laenger():
    orig = [{"vers": 14, "text": "und mit ihm zehn oberste Fürsten unter ihren Vaterhäusern, aus jeglichem Stamm Israels einen.",
             "menge_len": 190}]
    neu = {14: "und mit ihm zehn oberste Fürsten, aus jedem Vaterhaus einen, aus jedem Stamm Israels, jeder ein Haupt "
               "seines Vaterhauses unter den Tausendschaften Israels."}
    assert m.pruefen(orig, neu) == []
    assert m.pruefen([{**orig[0], "menge_len": 0}], neu) != []
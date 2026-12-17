"""Satz für Satz sprechen, während das Gehirn noch schreibt (Wunsch JMX, 17.12.2026)."""
import satzstrom as ss


def _alle(stuecke):
    s = ss.Saetzer()
    out = []
    for st in stuecke:
        out += s.futter(st)
    return out, s


def test_ganze_saetze_kommen_einzeln():
    out, s = _alle(["Hallo Jim, schön dich zu hören. Heute ", "ist ein guter Tag! Und", " morgen auch."])
    assert out == ["Hallo Jim, schön dich zu hören.", "Heute ist ein guter Tag!"]
    assert s.rest() == "Und morgen auch."


def test_abkuerzungen_und_zahlen_trennen_nicht():
    out, _ = _alle(["Das ist z. B. am 3. Dezember so gewesen, siehe Nr. 5 oben. Danach ging es weiter. "])
    assert out == ["Das ist z. B. am 3. Dezember so gewesen, siehe Nr. 5 oben.", "Danach ging es weiter."]


def test_absatz_ist_satzende():
    out, _ = _alle(["Erste Zeile ohne Punkt\n\nZweite Zeile kommt. "])
    assert out == ["Erste Zeile ohne Punkt", "Zweite Zeile kommt."]


def test_werkzeug_block_stoppt_das_sprechen():
    out, s = _alle(["Ich schaue kurz nach. ", "<werk", 'zeug>{"name": "uhrzeit"}</werkzeug> Es ist spät. '])
    assert out == ["Ich schaue kurz nach."]
    assert s.werkzeug


def test_halber_tag_am_ende_wird_zurueckgehalten():
    out, _ = _alle(["Gleich geht es los. <"])
    assert out == ["Gleich geht es los."]


def test_codeblock_wird_nicht_gesprochen():
    out, s = _alle(["So geht es: ", "```\nprint(1)\n```", " Fertig. "])
    assert all("print" not in x for x in out)


def test_strom_nur_fuer_eigene_kennung(monkeypatch):
    ss.beginnen("laptop-1")
    ss.satz("Hallo.")
    assert ss.holen("laptop-1", 0) == {"saetze": ["Hallo."], "fertig": False}
    assert ss.holen("handy-2", 0) == {"saetze": [], "fertig": True}    # fremde Kennung bekommt nie etwas
    ss.beenden()
    assert ss.holen("laptop-1", 1)["fertig"] is True


def test_ohne_strom_kein_satz():
    ss.beenden()
    assert ss.laeuft() is False
    ss.satz("Niemand hört zu.")                     # darf nichts tun und nicht abstürzen


def test_gestoppt_kommen_keine_saetze_mehr():
    ss.beginnen("a")
    ss.satz("Eins.")
    ss.stoppen()
    ss.satz("Zwei.")
    assert ss.holen("a", 0)["saetze"] == ["Eins."]
    ss.beenden()


def test_rueckruf_prueft_jeden_satz():
    ss.beginnen("b")
    cb = ss.rueckruf(pruefen=lambda s: "geöffnet" not in s, zurueck=lambda s: s.replace("[PERSON_1]", "Jim"))
    cb("Hallo [PERSON_1].")
    cb("Ich habe den Ordner geöffnet.")            # Behauptung ohne Beleg -> wird nicht gesprochen, Strom stoppt
    cb("Noch ein Satz.")
    assert ss.holen("b", 0)["saetze"] == ["Hallo Jim."]
    ss.beenden()


def test_rest_spricht_nur_was_noch_fehlt():
    gesprochen = ["Hallo Jim.", "Heute ist ein guter Tag!"]
    assert ss.rest("Hallo Jim. Heute ist ein guter Tag! Und morgen auch.", gesprochen) == "Und morgen auch."
    assert ss.rest("Hallo Jim.  Heute  ist ein guter Tag!", gesprochen) == ""
    assert ss.rest("Ganz andere Antwort.", gesprochen) == "Ganz andere Antwort."
    assert ss.rest("Hallo Jim.", []) == "Hallo Jim."


def test_rest_ohne_punkt_am_ende_geht_nicht_verloren():
    assert ss.rest("Hallo Jim. Bis gleich", ["Hallo Jim."]) == "Bis gleich"

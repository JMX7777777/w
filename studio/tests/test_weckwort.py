"""Aufwach-Wort folgt dem Namen der Assistentin (z. B. „Hey Wendy“ statt „Hey Watson“)."""
import stimme


def test_watson_bleibt_wie_bisher():
    r = stimme.weckwort_re("Watson")
    assert r is stimme.WAKE_RE
    assert r.search("Hey Watson, wie spät ist es?")


def test_wendy_mit_typischen_hoerfehlern():
    r = stimme.weckwort_re("Wendy")
    for satz in ("Hey Wendy, wie spät ist es?", "hallo wendi wie spät", "Vendy, mach Musik", "ok Wendie."):
        m = r.search(satz)
        assert m, satz
    m = r.search("Hey Wendy, wie spät ist es?")
    assert "Hey Wendy, wie spät ist es?"[m.end():].startswith("wie spät")


def test_anderer_name_weckt_nicht_mit_watson():
    assert not stimme.weckwort_re("Wendy").search("Hey Watson, wie spät ist es?")


def test_kein_treffer_mitten_im_wort():
    assert not stimme.weckwort_re("Wendy").search("Die Gwendy-Straße")


def test_ohren_nimmt_namen_aus_einstellung():
    ohren = object.__new__(stimme.Ohren)
    ohren.name_holen = lambda: "Wendy"
    assert ohren.weckwort().search("hey wendy")
    ohren.name_holen = lambda: ""
    assert ohren.weckwort() is stimme.WAKE_RE

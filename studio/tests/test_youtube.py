"""YouTube komplett lesen (19.12.2026, Wunsch des Nutzers): lange Videos kommen in Teilen, nichts wird mehr abgeschnitten."""
import youtube

SATZ = "Das ist ein Satz aus dem Video. "


def _falsches_youtube(monkeypatch, text, zaehler=None):
    spur = {"languageCode": "de", "baseUrl": "https://example/untertitel?x=1"}
    player = {"videoDetails": {"title": "Langes Video", "author": "Kanal"},
              "playabilityStatus": {"status": "OK"},
              "captions": {"playerCaptionsTracklistRenderer": {"captionTracks": [spur]}}}
    xml = "<transcript>" + "".join(f"<text>{t}</text>" for t in text) + "</transcript>"

    def player_holen(vid):
        if zaehler is not None:
            zaehler.append(vid)
        return player
    monkeypatch.setattr(youtube, "_player", player_holen)
    monkeypatch.setattr(youtube, "_holen", lambda url, *a, **k: xml)
    youtube._ZWISCHENSPEICHER.clear()


def test_kurzes_video_kommt_ganz_ohne_teile(monkeypatch):
    _falsches_youtube(monkeypatch, [SATZ] * 3)
    r = youtube.lesen("dQw4w9WgXcQ").replace(youtube.BOTSCHAFT, "")
    assert "Teil" not in r and "gekürzt" not in r
    assert r.count("Das ist ein Satz") == 3


def test_langes_video_wird_in_teilen_komplett_gelesen(monkeypatch):
    saetze = [f"Satz Nummer {i} aus dem Video. " for i in range(300)]
    _falsches_youtube(monkeypatch, saetze)
    gesamt, teil, teile = "", 1, None
    while True:
        r = youtube.lesen("dQw4w9WgXcQ", teil=teil, max_zeichen=2000)
        assert "gekürzt" not in r
        kopf = r.split("\n\n", 1)[0]
        assert f"Teil {teil} von " in kopf
        teile = teile or int(kopf.split(f"Teil {teil} von ")[1].split()[0].rstrip(".,)"))
        gesamt += r.split("\n\n", 1)[1]
        if teil == teile:
            assert "letzte Teil" in r
            break
        assert f"teil={teil + 1}" in r
        teil += 1
    assert teile > 1
    for i in range(300):                       # kein Satz fehlt
        assert f"Satz Nummer {i} aus" in gesamt


def test_teile_brechen_nicht_mitten_im_wort(monkeypatch):
    _falsches_youtube(monkeypatch, [f"Wort{i} " for i in range(2000)])
    r = youtube.lesen("dQw4w9WgXcQ", teil=1, max_zeichen=500)
    text = r.split("\n\n", 1)[1].split("\n\n")[0]
    assert text.rstrip().split()[-1].startswith("Wort") and len(text) <= 500


def test_weitere_teile_holen_das_video_nicht_neu(monkeypatch):
    aufrufe = []
    _falsches_youtube(monkeypatch, [SATZ] * 200, aufrufe)
    youtube.lesen("dQw4w9WgXcQ", teil=1, max_zeichen=1000)
    youtube.lesen("dQw4w9WgXcQ", teil=2, max_zeichen=1000)
    youtube.lesen("dQw4w9WgXcQ", teil=3, max_zeichen=1000)
    assert len(aufrufe) == 1


def test_teil_zu_gross_sagt_ehrlich_wie_viele_es_gibt(monkeypatch):
    _falsches_youtube(monkeypatch, [SATZ] * 200)
    r = youtube.lesen("dQw4w9WgXcQ", teil=99, max_zeichen=1000)
    assert r.startswith("Fehler") and "Teile" in r


def test_werkzeug_kennt_teil():
    props = youtube.TOOL["function"]["parameters"]["properties"]
    assert "teil" in props
    assert "alle Teile" in youtube.HINWEIS


def test_youtube_teile_werden_beim_weiterarbeiten_nicht_vergessen():
    import werkzeug_auswahl
    yt = youtube.KENNZEICHEN + "Video: X\nKanal: Y\n" + "gesprochen " * 2000
    andere = "Browser-Abbild " * 2000
    msgs = [{"role": "tool", "content": yt}, {"role": "tool", "content": andere},
            {"role": "tool", "content": "a"}, {"role": "tool", "content": "b"}]
    werkzeug_auswahl.kuerzen(msgs)
    assert msgs[0]["content"] == yt                 # Video-Text bleibt ganz
    assert "gekürzt" in msgs[1]["content"]          # anderes wird weiter gekürzt


def test_original_statt_kuenstlicher_uebersetzung():
    spuren = [{"languageCode": "de", "kind": "asr"}, {"languageCode": "en", "kind": "asr"}]
    liste = {"audioTracks": [{"audioTrackId": "de-DE.10"}, {"audioTrackId": "en-US.4"}]}
    assert youtube._original(liste) == "en"
    assert youtube._spur_waehlen(spuren, "de", "en")["languageCode"] == "en"
    # echte deutsche Untertitel (von Menschen) bleiben erste Wahl
    assert "kind" not in youtube._spur_waehlen(spuren + [{"languageCode": "de"}], "de", "en")


def test_ohne_uebersetzte_tonspur_wie_bisher():
    assert youtube._original({}) == "" and youtube._original({"audioTracks": [{"audioTrackId": "en.4"}]}) == ""
    assert youtube._spur_waehlen([{"languageCode": "en", "kind": "asr"}, {"languageCode": "de", "kind": "asr"}], "")["languageCode"] == "de"


def test_text_bringt_anweisung_fuer_die_botschaft_mit(monkeypatch):
    _falsches_youtube(monkeypatch, "Liebe " * 50)
    assert youtube.BOTSCHAFT in youtube.lesen("https://youtu.be/abcdefghijk")

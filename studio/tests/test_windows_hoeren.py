"""Laptop hört mit der Windows-Spracherkennung zu, Whisper springt bei Problemen ein (18.12.2026)."""
import threading
import time

import pytest

import stimme
import windows_hoeren


class FakeMund:
    def __init__(self):
        self.speaking = threading.Event()
    def stop(self):
        pass


@pytest.fixture
def ohren(monkeypatch):
    o = stimme.Ohren(FakeMund())
    o.windows_erkennung = True
    monkeypatch.setattr(windows_hoeren, "verfuegbar", lambda sprache="de": True)
    monkeypatch.setattr(o, "_whisper", lambda: (_ for _ in ()).throw(AssertionError("Whisper darf nicht laden")))
    return o


def _warte(bed, sek=3):
    ende = time.time() + sek
    while time.time() < ende and not bed():
        time.sleep(0.02)
    return bed()


def test_gespraech_gibt_windows_text_an_walter(ohren, monkeypatch):
    saetze = iter(["Wie spät ist es?"])
    monkeypatch.setattr(windows_hoeren, "erkennen", lambda **kw: next(saetze, ""))
    befehle = []
    ohren.on_gespraech_befehl = befehle.append
    ohren.gespraech_start()
    assert _warte(lambda: befehle)
    ohren.gespraech_stop()
    assert befehle == ["Wie spät ist es?"]


def test_gespraech_ende_satz_beendet(ohren, monkeypatch):
    monkeypatch.setattr(windows_hoeren, "erkennen", lambda **kw: "Gespräch beenden")
    ohren.gespraech_start()
    assert _warte(lambda: not ohren.gespraech_an)


def test_bei_windows_fehler_springt_whisper_ein(monkeypatch):
    o = stimme.Ohren(FakeMund())
    o.windows_erkennung = True
    monkeypatch.setattr(windows_hoeren, "verfuegbar", lambda sprache="de": True)

    def kaputt(**kw):
        raise windows_hoeren.Fehler("datenschutz", "Online-Spracherkennung ist aus")
    monkeypatch.setattr(windows_hoeren, "erkennen", kaputt)
    meldungen = []
    o.on_gespraech = lambda p, t: meldungen.append((p, t))
    geladen = []
    monkeypatch.setattr(o, "_whisper", lambda: geladen.append(1))
    monkeypatch.setattr(o, "_record", lambda *a, **k: (time.sleep(0.05), None)[1])
    monkeypatch.setattr(stimme.sd, "RawInputStream", _FakeStream)
    o.gespraech_start()
    assert _warte(lambda: geladen)
    o.gespraech_stop()
    assert o._win_kaputt
    assert any(p == "fehler" and "Online-Spracherkennung" in t for p, t in meldungen)


class _FakeStream:
    def __init__(self, *a, **k):
        pass
    def __enter__(self):
        return self
    def __exit__(self, *a):
        return False


def test_mikrofon_knopf_mit_windows_und_live_text(ohren, monkeypatch):
    gesehen = {}

    def erkennen(**kw):
        gesehen.update(kw)
        kw["live"]("Hallo")
        return "Hallo Walter"
    monkeypatch.setattr(windows_hoeren, "erkennen", erkennen)
    monkeypatch.setattr(stimme, "_beep", lambda *a, **k: None)
    live = []
    assert ohren.listen_once(wait_seconds=8, live=live.append) == "Hallo Walter"
    assert live == ["Hallo"] and gesehen["erstes_warten"] == 8


def test_ausgeschaltet_wird_whisper_benutzt(monkeypatch):
    o = stimme.Ohren(FakeMund())
    o.windows_erkennung = False
    monkeypatch.setattr(windows_hoeren, "verfuegbar", lambda sprache="de": True)
    assert o._win_an() is False


def test_fehler_art_erkennt_datenschutz_schalter():
    e = OSError(-2147199735, "Die Datenschutzrichtlinie wurde nicht akzeptiert")
    e.winerror = -2147199735
    assert windows_hoeren.fehler_art(e) == "datenschutz"
    assert windows_hoeren.fehler_art(RuntimeError("x")) == "sonst"


def test_sprachcode_fuer_windows():
    assert windows_hoeren.sprach_tag("de") == "de-DE"
    assert windows_hoeren.sprach_tag("en") == "en-US"


def test_tschuess_mit_eigenem_namen_beendet():
    assert stimme.weckwort_ende("Tschüss, Walter!", "Walter")
    assert not stimme.weckwort_ende("Tschüss Walter, bis morgen sag ich dann noch was", "Walter")


def test_einstellung_schaltet_windows_erkennung(monkeypatch):
    import watson_studio as ws
    o = stimme.Ohren(FakeMund())
    monkeypatch.setattr(ws, "OHREN", o)
    ws.sprache_anwenden({"charakter": {"sprache": "de"}})
    assert o.windows_erkennung is True                       # Standard: Windows
    ws.sprache_anwenden({"charakter": {"sprache": "de"}, "spracherkennung_laptop": "whisper"})
    assert o.windows_erkennung is False


def test_neues_gespraech_versucht_windows_wieder(ohren, monkeypatch):
    ohren._win_kaputt = True
    monkeypatch.setattr(windows_hoeren, "erkennen", lambda **kw: "")
    ohren.gespraech_start()
    ohren.gespraech_stop()
    assert ohren._win_kaputt is False


def test_erkennen_laeuft_im_eigenen_faden(monkeypatch):
    faeden = []

    async def einmal(stop_flag, live, erstes_warten, tag):
        faeden.append(threading.current_thread().name)
        return "Hallo", False
    monkeypatch.setattr(windows_hoeren, "_einmal", einmal)
    assert windows_hoeren.erkennen() == "Hallo"
    assert windows_hoeren.erkennen() == "Hallo"
    assert faeden == ["windows-hoeren", "windows-hoeren"]
    assert threading.current_thread().name != "windows-hoeren"


def test_fehler_im_faden_wird_gemeldet(monkeypatch):
    async def einmal(stop_flag, live, erstes_warten, tag):
        e = OSError(22, "privacy"); e.winerror = windows_hoeren.DATENSCHUTZ_HRESULT
        raise e
    monkeypatch.setattr(windows_hoeren, "_einmal", einmal)
    with pytest.raises(windows_hoeren.Fehler) as f:
        windows_hoeren.erkennen()
    assert f.value.art == "datenschutz"


def test_stapel_waechter_schreibt_faeden_auf(tmp_path):
    import watson_studio as ws
    (tmp_path / "bitte").write_text("x")
    ws.stapel_waechter(tmp_path / "bitte", tmp_path / "stapel.txt", einmal=True)
    assert "stapel_waechter" in (tmp_path / "stapel.txt").read_text(encoding="utf-8")
    assert not (tmp_path / "bitte").exists()

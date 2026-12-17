"""Handy-Modus: Laptop bleibt still, bis Jim wirklich am Laptop ist (Wunsch JMX, 17.12.2026)."""
import time
import handy


def _setup(monkeypatch, tmp_path):
    monkeypatch.setattr(handy, "_server", object())
    monkeypatch.setattr(handy, "ZULETZT_DATEI", tmp_path / "zuletzt.txt")
    handy.LETZTE_NUTZUNG[0] = 0.0


def test_handy_modus_bleibt_nach_stunden(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    handy.LETZTE_NUTZUNG[0] = time.time() - 9 * 3600     # vor 9 Stunden am Handy
    assert handy.handy_modus() is True


def test_laptop_benutzt_beendet_handy_modus(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    handy._benutzt()
    assert handy.handy_modus() is True
    handy.laptop_benutzt()
    assert handy.handy_modus() is False


def test_ohne_handy_nutzung_kein_handy_modus(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    assert handy.handy_modus() is False


def test_ohne_server_kein_handy_modus(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    handy.LETZTE_NUTZUNG[0] = time.time()
    monkeypatch.setattr(handy, "_server", None)
    assert handy.handy_modus() is False


class _Anfrage:
    """Nur das, was _angemeldet() braucht."""
    def __init__(self, methode, cookie):
        self.command = methode
        self.headers = {"Cookie": cookie}


def _angemeldet(methode, monkeypatch):
    monkeypatch.setitem(handy.SITZUNGEN, handy._h("abc"), time.time() + 3600)
    return handy.Handler._angemeldet(_Anfrage(methode, "watson_sitzung=abc"))


def test_abfrage_im_hintergrund_zaehlt_nicht(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    assert _angemeldet("GET", monkeypatch) is True
    assert handy.handy_modus() is False          # offene Handy-Seite fragt nur nach -> Laptop darf reden


def test_echte_handlung_am_handy_zaehlt(monkeypatch, tmp_path):
    _setup(monkeypatch, tmp_path)
    assert _angemeldet("POST", monkeypatch) is True
    assert handy.handy_modus() is True

"""Watson zeigt in der Taskleiste immer sein eigenes Logo, nie das von Python (logo.py)."""
import ctypes, re, sys
from pathlib import Path
import pytest

HIER = Path(__file__).resolve().parent.parent
pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="nur Windows")


@pytest.fixture
def fenster():
    u = ctypes.windll.user32
    u.CreateWindowExW.restype = ctypes.c_void_p
    h = u.CreateWindowExW(0, "Static", "Probe", 0, 0, 0, 10, 10, None, None, None, None)
    assert h
    yield h
    u.DestroyWindow(ctypes.c_void_p(h))


def test_fenster_bekommt_logo_und_eigene_kennung(fenster):
    import logo
    assert logo.anwenden(fenster, "Wanda")
    assert logo.lesen(fenster, logo.KENNUNG_FELD) == logo.KENNUNG
    assert logo.lesen(fenster, logo.BILD_FELD).lower() == f"{logo.ICO},0".lower()
    assert logo.lesen(fenster, logo.NAME_FELD) == "Wanda"
    assert "watson_studio.py" in logo.lesen(fenster, logo.START_FELD)
    u = ctypes.windll.user32
    u.SendMessageW.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_void_p]
    u.SendMessageW.restype = ctypes.c_void_p
    assert u.SendMessageW(fenster, 0x7F, 1, None) and u.SendMessageW(fenster, 0x7F, 0, None)


def test_logo_datei_ist_da_und_hat_alle_groessen():
    import logo
    roh = Path(logo.ICO).read_bytes()
    groessen = {roh[6 + 16 * i] or 256 for i in range(int.from_bytes(roh[4:6], "little"))}
    assert {16, 32, 48, 256} <= groessen


def test_falsches_fenster_stoert_nicht():
    import logo
    assert logo.anwenden(0, "W") is False


def test_jedes_fenster_startet_mit_dem_logo():
    text = (HIER / "watson_studio.py").read_text(encoding="utf-8")
    assert re.search(r"webview\.start\([^\n]*icon=logo\.ICO", text)      # gilt ab dem ersten Augenblick, für alle Fenster
    assert "logo.wache(" in text and "def _set_icon" not in text

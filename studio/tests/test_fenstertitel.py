"""Fenstertitel = Name der Assistentin (Wunsch JMX, 16.12.2026)."""
import watson_studio as ws


def test_titel_ist_name():
    assert ws.fenstertitel({"charakter": {"name": "Wanda"}}) == "Wanda"


def test_titel_ohne_name_ist_w():
    assert ws.fenstertitel({}) == "W"
    assert ws.fenstertitel({"charakter": {"name": "   "}}) == "W"


def test_titel_wird_gekuerzt():
    assert len(ws.fenstertitel({"charakter": {"name": "x" * 200}})) == 40


def test_titel_aendert_sich_mit_dem_namen(monkeypatch):
    class Fenster:
        titel = None
        def set_title(self, t):
            self.titel = t
    f = Fenster()
    monkeypatch.setattr(ws, "WINDOW", f)
    ws.fenstertitel_setzen("Wendy")
    assert f.titel == "Wendy"

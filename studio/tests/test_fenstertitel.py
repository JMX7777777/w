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


def test_gewaehlter_name_steht_ueberall():
    """26.12.2026, Wunsch des Nutzers: überall nur der gewählte Name, nicht „W“ oder die Adresse."""
    from pathlib import Path
    ordner = Path(ws.__file__).parent
    s, h, seite = ((ordner / d).read_text(encoding="utf-8") for d in ("watson_studio.py", "handy.py", "handy.html"))
    assert 'create_window("' not in s and 'CreateToastNotifier("' not in s
    assert 'rp_name=H["name"]()' in h and "Watson – dein Code" not in h
    assert seite.index("if (ALS_APP) return;") < seite.index("requestFullscreen({navigationUI")


def test_rand_am_handy_nicht_blau():
    """26.12.2026, Wunsch des Nutzers: Leisten oben und unten schwarz im Dunkelmodus."""
    from pathlib import Path
    ordner = Path(ws.__file__).parent
    for d in ("handy.html", "handy.py"):
        assert "#185FA5" not in (ordner / d).read_text(encoding="utf-8")

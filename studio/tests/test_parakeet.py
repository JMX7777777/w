"""Parakeet: genaue Spracherkennung auf dem eigenen Laptop (01.01.2027)."""
import io
import json
import pathlib
import shutil
import subprocess
import threading
import wave

import numpy as np
import pytest

import parakeet

HIER = pathlib.Path(__file__).parent


@pytest.fixture(autouse=True)
def eigener_ordner(tmp_path, monkeypatch):
    monkeypatch.setattr(parakeet, "ORDNER", tmp_path / "pk")
    monkeypatch.setattr(parakeet, "WOERTER", tmp_path / "diktat_woerter.json")
    monkeypatch.setattr(parakeet, "_modell", None)
    yield
    parakeet.entladen()


class Falsch:
    def __init__(self, text):
        self.text = text

    def recognize(self, a, sample_rate):
        assert sample_rate == 16000
        return self.text


LAUT = np.full(16000, 0.1, dtype=np.float32)


def test_ohne_dateien_nicht_bereit_und_halbe_dateien_auch_nicht():
    assert not parakeet.bereit()
    parakeet.ORDNER.mkdir()
    for n, (groesse, _) in parakeet.DATEIEN.items():
        (parakeet.ORDNER / n).write_bytes(b"x")
    assert not parakeet.bereit()


def test_laden_prueft_pruefsumme(monkeypatch):
    import hashlib
    gut = b"abc"
    monkeypatch.setattr(parakeet, "DATEIEN", {"a.bin": (3, hashlib.sha256(gut).hexdigest())})
    monkeypatch.setattr(parakeet, "_holen", lambda url: io.BytesIO(b"abd"))
    with pytest.raises(ValueError):
        parakeet.herunterladen()
    assert not (parakeet.ORDNER / "a.bin").exists() and not parakeet.bereit()
    monkeypatch.setattr(parakeet, "_holen", lambda url: io.BytesIO(gut))
    parakeet.herunterladen()
    assert (parakeet.ORDNER / "a.bin").read_bytes() == gut


def test_fuellwoerter_weg_und_stille_bleibt_leer(monkeypatch):
    monkeypatch.setattr(parakeet, "_modell", Falsch("Ähm, ich komme äh morgen."))
    assert parakeet.text(LAUT) == "Ich komme morgen."
    assert parakeet.text(LAUT * 0.001) == ""
    monkeypatch.setattr(parakeet, "_modell", Falsch("Mm."))
    assert parakeet.text(LAUT) == ""


def test_lernt_ein_wort_erst_nach_zwei_verbesserungen(monkeypatch):
    monkeypatch.setattr(parakeet, "_modell", Falsch("Frag mal Wotsen nach Brot."))
    parakeet.lernen("Frag mal Wotsen nach Brot.", "Frag mal Watson nach Brot.")
    assert "Wotsen" in parakeet.text(LAUT)
    parakeet.lernen("Hallo Wotsen", "Hallo Watson")
    assert parakeet.text(LAUT) == "Frag mal Watson nach Brot."
    assert parakeet.woerter() == [{"falsch": "wotsen", "richtig": "Watson"}]
    parakeet.vergessen("wotsen")
    assert "Wotsen" in parakeet.text(LAUT)


def test_lernt_nichts_aus_umgeschriebenem_text_und_kurzen_woertern():
    for _ in range(3):
        parakeet.lernen("ich gehe zu der Arbeit", "ich gehe zu den Arbeit")       # kleines Wort: nie überall ersetzen
        parakeet.lernen("Kauf bitte zwei Brote", "Ruf morgen früh beim Zahnarzt an")
        parakeet.lernen("Treffen um 11 Uhr", "Treffen um 12 Uhr")
    assert parakeet.woerter() == []


def test_zurueckverbessert_wird_vergessen():
    for _ in range(2):
        parakeet.lernen("Wotsen ist da", "Watson ist da")
    parakeet.lernen("Watson ist da", "Wotsen ist da")
    assert parakeet.woerter() == []


def test_kaputte_woerterdatei_stoert_nicht(monkeypatch):
    parakeet.WOERTER.write_text("{kaputt", encoding="utf-8")
    monkeypatch.setattr(parakeet, "_modell", Falsch("Guten Tag."))
    assert parakeet.text(LAUT) == "Guten Tag."


def test_zwischentext_wartet_nicht_wenn_gerade_gerechnet_wird(monkeypatch):
    monkeypatch.setattr(parakeet, "_modell", Falsch("Hallo."))
    with parakeet._sperre:
        erg = []
        t = threading.Thread(target=lambda: erg.append(parakeet.text(LAUT, live=True)))
        t.start()
        t.join(3)
    assert erg == [None]


def test_einstellung(monkeypatch):
    monkeypatch.setattr(parakeet, "bereit", lambda: True)
    assert parakeet.an({}) and parakeet.an({"spracherkennung_handy": "laptop"})
    assert not parakeet.an({"spracherkennung_handy": "handy"})
    assert not parakeet.an({"charakter": {"sprache": "ja"}})            # Sprache, die Parakeet nicht kann
    monkeypatch.setattr(parakeet, "bereit", lambda: False)
    assert not parakeet.an({})


def _anfrage(monkeypatch, pfad, cfg, ohren=None):
    import handy
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000)
        w.writeframes((LAUT * 32767).astype(np.int16).tobytes())
    h = object.__new__(next(k for k in vars(handy).values() if isinstance(k, type) and hasattr(k, "_hoeren")))
    h.headers = {"Content-Length": str(len(b.getvalue()))}
    h.rfile, h.path, erg = io.BytesIO(b.getvalue()), pfad, []
    h._angemeldet = lambda: True
    h._antwort = lambda code, d, *a: erg.append((code, d))
    monkeypatch.setattr(handy, "H", {"ohren": ohren, "config_laden": lambda: cfg})
    h._hoeren()
    return erg[0]


def test_handy_hoeren_nutzt_parakeet_und_faellt_auf_whisper_zurueck(monkeypatch):
    class Ohren:
        def transcribe(self, a, sicher=False):
            return "von Whisper"
    monkeypatch.setattr(parakeet, "bereit", lambda: True)
    monkeypatch.setattr(parakeet, "_modell", Falsch("Von Parakeet."))
    code, d = _anfrage(monkeypatch, "/api/hoeren", {}, Ohren())
    assert code == 200 and d["text"] == "Von Parakeet."
    monkeypatch.setattr(parakeet, "text", lambda *a, **k: 1 / 0)
    assert _anfrage(monkeypatch, "/api/hoeren", {}, Ohren())[1]["text"] == "von Whisper"
    assert _anfrage(monkeypatch, "/api/hoeren?live=1", {}, Ohren())[1].get("text") is None     # Zwischentext nie über Whisper


@pytest.mark.skipif(not shutil.which("node"), reason="Node.js nicht installiert")
def test_diktat_ueber_den_laptop_nachgespielt():
    r = subprocess.run(["node", str(HIER / "js" / "handy_diktat_laptop.js"), str(HIER.parent / "handy.html")],
                       capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0 and r.stdout.strip().endswith("ok"), r.stdout + r.stderr


@pytest.mark.parametrize("gesagt,text", [
    ("Ich ich ich wollte morgen kommen.", "Ich wollte morgen kommen."),
    ("Das, das, das ist gut.", "Das ist gut."),
    ("Und ich wollte ich wollte ich wollte fragen.", "Und ich wollte fragen."),
    ("Heilig, heilig, heilig ist der Herr.", "Heilig, heilig, heilig ist der Herr."),
    ("Das ist sehr, sehr, sehr gut.", "Das ist sehr, sehr, sehr gut."),
    ("Die Nummer ist eins eins eins zwei.", "Die Nummer ist eins eins eins zwei."),
    ("Die Leute, die die Technik machen.", "Die Leute, die die Technik machen."),          # zweimal kann richtig sein
    ("Ich weiß, dass das das ist.", "Ich weiß, dass das das ist.")])
def test_stolpern_wird_geglaettet(monkeypatch, gesagt, text):
    monkeypatch.setattr(parakeet, "_modell", Falsch(gesagt))
    assert parakeet.text(LAUT) == text

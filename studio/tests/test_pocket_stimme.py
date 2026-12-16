"""Stimmen Jürgen und Anna (Pocket TTS): Laden bei Bedarf, Sprechen, Rückfall auf Martin."""
import subprocess
import sys
import types

import numpy as np
import pytest

import pocket_stimme
import stimme


@pytest.fixture(autouse=True)
def frisch(monkeypatch):
    monkeypatch.setattr(pocket_stimme, "_modell", None)
    monkeypatch.setattr(pocket_stimme, "_zustaende", {})
    monkeypatch.setattr(pocket_stimme, "_status", {"laeuft": False, "fertig": False, "fehler": ""})


def fake_pocket(monkeypatch, ladungen):
    class Modell:
        sample_rate = 24000

        @classmethod
        def load_model(cls, language=None):
            ladungen.append(language)
            return cls()

        def get_state_for_audio_prompt(self, name):
            ladungen.append("stimme:" + name)
            return {"stimme": name}

        def generate_audio(self, zustand, text):
            return np.full(2400, 0.5, dtype=np.float32)
    monkeypatch.setitem(sys.modules, "pocket_tts", types.SimpleNamespace(TTSModel=Modell))
    monkeypatch.setattr(pocket_stimme, "installiert", lambda: True)


def test_synth_laedt_modell_einmal_und_merkt_stimmen(monkeypatch):
    ladungen = []
    fake_pocket(monkeypatch, ladungen)
    a, rate = pocket_stimme.synth("Hallo Jim.", "juergen")
    pocket_stimme.synth("Noch ein Satz.", "juergen")
    pocket_stimme.synth("Hallo.", "anna")
    assert rate == 24000 and a.dtype == np.float32 and len(a) == 2400
    assert ladungen == ["german", "stimme:juergen", "stimme:anna"]


def test_unbekannte_stimme_nimmt_juergen(monkeypatch):
    ladungen = []
    fake_pocket(monkeypatch, ladungen)
    pocket_stimme.synth("Hallo.", "../../boese")
    assert "stimme:juergen" in ladungen


def test_nicht_installiert_meldet_das(monkeypatch):
    monkeypatch.setattr(pocket_stimme, "installiert", lambda: False)
    with pytest.raises(pocket_stimme.NichtInstalliert):
        pocket_stimme.synth("Hallo.", "anna")


def test_installieren_ruft_uv_mit_fester_liste(monkeypatch, tmp_path):
    aufrufe = []
    monkeypatch.setattr(pocket_stimme, "installiert", lambda: False)
    monkeypatch.setattr(pocket_stimme, "_uv", lambda: "C:/Watson/uv.exe")

    def starten(args, **kw):
        aufrufe.append((args, kw))
        return subprocess.CompletedProcess(args, 0, "", "")
    pocket_stimme.installieren_starten(starten=starten, im_hintergrund=False)
    [(args, kw)] = aufrufe
    assert args[:3] == ["C:/Watson/uv.exe", "pip", "install"]
    assert args[args.index("-r") + 1].endswith("requirements-pocket.txt")
    assert args[args.index("--python") + 1].lower().endswith("python.exe")
    assert "UV_CACHE_DIR" in kw["env"]
    assert pocket_stimme.status()["fertig"] and not pocket_stimme.status()["laeuft"]


def test_installieren_fehler_wird_gemerkt(monkeypatch):
    monkeypatch.setattr(pocket_stimme, "installiert", lambda: False)
    monkeypatch.setattr(pocket_stimme, "_uv", lambda: "C:/Watson/uv.exe")
    pocket_stimme.installieren_starten(starten=lambda a, **k: subprocess.CompletedProcess(a, 1, "", "kaputt"),
                                       im_hintergrund=False)
    s = pocket_stimme.status()
    assert not s["fertig"] and "kaputt" in s["fehler"]


def test_installieren_nicht_doppelt(monkeypatch):
    monkeypatch.setattr(pocket_stimme, "installiert", lambda: False)
    monkeypatch.setattr(pocket_stimme, "_uv", lambda: "C:/Watson/uv.exe")
    pocket_stimme._status["laeuft"] = True
    aufrufe = []
    pocket_stimme.installieren_starten(starten=lambda a, **k: aufrufe.append(a), im_hintergrund=False)
    assert aufrufe == []


def test_mund_spricht_mit_pocket(monkeypatch):
    monkeypatch.setattr(pocket_stimme, "synth", lambda text, s: (np.zeros(10, dtype=np.float32) + 0.1, 24000))
    mund = object.__new__(stimme.Mund)
    a, rate = mund._synth("Hallo Jim.", "pocket:juergen")
    assert rate == 24000 and len(a) == 10


def test_mund_ohne_pocket_laedt_nach_und_nimmt_martin(monkeypatch):
    gestartet, martin = [], []

    def fehlt(text, s):
        raise pocket_stimme.NichtInstalliert()
    monkeypatch.setattr(pocket_stimme, "synth", fehlt)
    monkeypatch.setattr(pocket_stimme, "installieren_starten", lambda: gestartet.append(True))
    monkeypatch.setattr(stimme.Mund, "_synth_kokoro", classmethod(lambda cls, t, s: (martin.append(s), (np.zeros(5), 24000))[1]))
    mund = object.__new__(stimme.Mund)
    a, rate = mund._synth("Hallo Jim.", "pocket:anna")
    assert gestartet == [True] and martin == ["martin"] and rate == 24000


def test_vorladen_laedt_modell_und_stimme(monkeypatch):
    ladungen = []
    fake_pocket(monkeypatch, ladungen)
    pocket_stimme.vorladen("anna", im_hintergrund=False)
    assert ladungen == ["german", "stimme:anna"]


def test_vorladen_ohne_pocket_tut_nichts(monkeypatch):
    monkeypatch.setattr(pocket_stimme, "installiert", lambda: False)
    pocket_stimme.vorladen("anna", im_hintergrund=False)      # kein Fehler, kein Nachladen
    assert not pocket_stimme.status()["laeuft"]

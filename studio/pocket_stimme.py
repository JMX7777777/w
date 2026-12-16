"""Stimmen Jürgen und Anna: Pocket TTS von Kyutai (deutsches Modell, Lizenz CC-BY-4.0), läuft komplett auf dem PC.

Pocket TTS braucht PyTorch (~1 GB). Darum lädt Watson es erst, wenn jemand Jürgen oder Anna wählt
(requirements-pocket.txt, feste Versionen). Bis es fertig ist, spricht Martin. Das Sprachmodell selbst (~220 MB)
holt Pocket TTS beim ersten Satz einmal von Hugging Face.
"""
import importlib.util
import os
import shutil
import subprocess
import sys
import threading
from pathlib import Path

import numpy as np

import pfade

STIMMEN = {"juergen": "Jürgen", "anna": "Anna"}
STANDARD = "juergen"
SPRACHE = "german"
LISTE = pfade.PROGRAMM / "requirements-pocket.txt"

_modell = None
_zustaende = {}
_lock = threading.Lock()
_status = {"laeuft": False, "fertig": False, "fehler": ""}


class NichtInstalliert(RuntimeError):
    pass


def installiert():
    return importlib.util.find_spec("pocket_tts") is not None


def status():
    return dict(_status, installiert=installiert())


def _uv():
    p = pfade.PROGRAMM / "uv.exe"
    return str(p) if p.exists() else shutil.which("uv")


def _installieren(starten):
    try:
        uv = _uv()
        if not uv:
            raise RuntimeError("uv nicht gefunden")
        python = str(Path(sys.executable).with_name("python.exe"))
        env = dict(os.environ, UV_CACHE_DIR=str(pfade.DATEN / "uv-cache"), UV_LINK_MODE="copy")
        r = starten([uv, "pip", "install", "--python", python, "-r", str(LISTE)], capture_output=True, text=True,
                    encoding="utf-8", errors="replace", env=env, timeout=3600,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if r.returncode != 0:
            raise RuntimeError((r.stderr or r.stdout or "").strip()[-300:] or f"Fehler {r.returncode}")
        importlib.invalidate_caches()
        _status.update(fertig=True, fehler="")
    except Exception as e:
        _status.update(fertig=False, fehler=str(e)[:300])
    finally:
        _status["laeuft"] = False


def installieren_starten(starten=subprocess.run, im_hintergrund=True):
    """Pocket TTS nachladen (einmalig). Läuft im Hintergrund; ein zweiter Aufruf währenddessen tut nichts."""
    if installiert() or _status["laeuft"]:
        return
    _status.update(laeuft=True, fehler="")
    if im_hintergrund:
        threading.Thread(target=_installieren, args=(starten,), daemon=True).start()
    else:
        _installieren(starten)


def synth(text, stimme=STANDARD):
    """Text -> (Audio float32, Abtastrate). Modell und Stimmen werden einmal geladen und dann behalten."""
    global _modell
    if not installiert():
        raise NichtInstalliert()
    stimme = stimme if stimme in STIMMEN else STANDARD
    with _lock:                                   # ein Modell, nacheinander benutzt (Laptop + Handy)
        if _modell is None:
            from pocket_tts import TTSModel
            _modell = TTSModel.load_model(language=SPRACHE)
        if stimme not in _zustaende:
            _zustaende[stimme] = _modell.get_state_for_audio_prompt(stimme)
        a = _modell.generate_audio(_zustaende[stimme], text)
    a = a.numpy() if hasattr(a, "numpy") else np.asarray(a)
    return np.asarray(a, dtype=np.float32).reshape(-1), _modell.sample_rate


def vorladen(stimme=STANDARD, im_hintergrund=True):
    """Beim Start von Watson: Modell und Stimme schon laden, damit der erste Satz nicht ~10 s wartet."""
    if not installiert():
        return

    def los():
        try:
            synth("Hallo.", stimme)
        except Exception:
            pass
    threading.Thread(target=los, daemon=True).start() if im_hintergrund else los()

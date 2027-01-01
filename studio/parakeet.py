"""Parakeet v3 von NVIDIA (CC-BY-4.0): genaue Spracherkennung auf dem eigenen Laptop. Der Ton verlässt den Laptop nicht.

Gemessen am 01.01.2027 mit vorgelesenen deutschen Sätzen (FLEURS): 4 bis 6 % falsche Wörter, Whisper „small“ 9,7 %.
15 Sekunden Sprache brauchen etwa 4 Sekunden. Im Speicher rund 1,5 GB, darum wird es nach einer Pause wieder entladen.
Verbessert der Nutzer ein Wort zweimal gleich, schreibt Watson es danach von selbst richtig (WOERTER, nur auf dem Laptop).
"""
import difflib
import hashlib
import importlib.util
import json
import os
import re
import threading
import urllib.request
from pathlib import Path

import numpy as np

import pfade

ORDNER = Path(os.environ.get("LOCALAPPDATA", ".")) / "Watson-Gehirn" / "parakeet"
WOERTER = pfade.DATEN / "diktat_woerter.json"
QUELLE = "https://huggingface.co/istupakov/parakeet-tdt-0.6b-v3-onnx/resolve/14bad591109f9512ad41f964d38c55b3c5d4a67e/"
DATEIEN = {
    "config.json": (221, "eaab520009b972fb278a2ecdadb80661031aac7d14cda8b23b6a89eefe1ddd1c"),
    "vocab.txt": (93939, "d58544679ea4bc6ac563d1f545eb7d474bd6cfa467f0a6e2c1dc1c7d37e3c35d"),
    "nemo128.onnx": (138778, "52a876971ab68a567d3654ae5790234601146ca2808381204e00fdc5b99a3c07"),
    "decoder_joint-model.int8.onnx": (23543873, "4a4a463225c6fb65618ce2d26b4a38e825a372a170b7dcbc1cd23a3e6d6dc5b0"),
    "encoder-model.int8.onnx": (636386400, "9aae7296cc0207f48dab8f983a8a359ec21cf7bdc224d0e70af1a817681cc441"),
}
SPRACHEN = set("bg hr cs da nl en et fi fr de el hu it lv lt mt pl pt ro sk sl es sv ru uk".split())
LEISE = 0.003                 # wie LEISE_GRENZE in stimme.py: darunter spricht niemand
RUHE = 10 * 60                # danach wird der Speicher wieder frei
AB_WANN = 2                   # so oft muss der Nutzer dasselbe Wort verbessert haben

_modell = None
_sperre = threading.Lock()
_woerter_sperre = threading.Lock()
_uhr = None
_FUELL = re.compile(r"(?i)(?<!\w)(?:ä+h+m*|ö+h+m*|e+hm+|hm+|mm+|mhm)(?!\w)[,.…]*\s*")

# Stolpern: ein kleines Wort (oder ein kurzer Anfang damit) dreimal oder öfter hintereinander. Zweimal kann richtig sein („die, die die“).
_KLEIN = ("ich|du|er|sie|es|wir|ihr|man|das|der|die|den|dem|des|ein|eine|einen|einem|einer|und|oder|aber|dass|weil|wenn|ob|also|so|dann|da|"
          "in|im|an|am|auf|für|mit|von|vom|zu|zum|zur|bei|ist|war|hat|habe|haben|kann|will|muss|wie|was|wo|wer|nicht|mein|meine|dein|deine")
_STOLPERN = re.compile(rf"(?i)(?<!\w)((?:{_KLEIN})(?: \w+){{0,2}}?)(?:[,.…]* \1){{2,}}(?!\w)")


def bereit():
    try:
        return all((ORDNER / n).stat().st_size == g for n, (g, _) in DATEIEN.items()) and \
            importlib.util.find_spec("onnx_asr") is not None
    except OSError:
        return False


def an(cfg):
    """Soll das Handy-Mikrofon über den Laptop laufen? Standard ja, sobald die Dateien da sind."""
    sprache = ((cfg.get("charakter") or {}).get("sprache") or "de").lower()
    return cfg.get("spracherkennung_handy", "laptop") != "handy" and sprache in SPRACHEN and bereit()


# ---------- Herunterladen (einmal, etwa 660 MB) ----------
def _holen(url):
    return urllib.request.urlopen(url, timeout=60)


def herunterladen():
    ORDNER.mkdir(parents=True, exist_ok=True)
    for name, (groesse, summe) in DATEIEN.items():
        ziel, teil = ORDNER / name, ORDNER / (name + ".teil")
        if ziel.exists() and ziel.stat().st_size == groesse:
            continue
        h = hashlib.sha256()
        with _holen(QUELLE + name) as quelle, open(teil, "wb") as f:
            while stueck := quelle.read(1 << 20):
                h.update(stueck)
                f.write(stueck)
        if h.hexdigest() != summe:
            teil.unlink()
            raise ValueError(f"{name} ist beschädigt angekommen.")
        os.replace(teil, ziel)


# ---------- Erkennen ----------
def _laden():
    global _modell
    if _modell is None:
        import onnx_asr
        import onnxruntime
        so = onnxruntime.SessionOptions()
        so.intra_op_num_threads = max(2, min(6, (os.cpu_count() or 4) - 2))
        _modell = onnx_asr.load_model("nemo-parakeet-tdt-0.6b-v3", ORDNER, quantization="int8", sess_options=so,
                                      providers=["CPUExecutionProvider"])
    return _modell


def entladen():
    global _modell, _uhr
    with _sperre:
        _modell = None
        if _uhr:
            _uhr.cancel()
            _uhr = None


def _ruhe_uhr():
    global _uhr
    if _uhr:
        _uhr.cancel()
    _uhr = threading.Timer(RUHE, entladen)
    _uhr.daemon = True
    _uhr.start()


def vorwaermen():
    """Beim Tippen aufs Mikrofon: schon laden, während der Nutzer noch spricht."""
    def los():
        with _sperre:
            _laden()
            _ruhe_uhr()
    threading.Thread(target=los, daemon=True).start()


def text(audio, live=False):
    """Ton (16 kHz, mono) -> Text. live=True: nur ein Zwischentext, None wenn gerade schon gerechnet wird."""
    a = np.asarray(audio, dtype=np.float32)
    if not len(a) or float(np.sqrt(np.mean(a ** 2))) < LEISE:
        return ""
    if not _sperre.acquire(blocking=not live):
        return None
    try:
        roh = _laden().recognize(a, sample_rate=16000)
        _ruhe_uhr()
    finally:
        _sperre.release()
    return _verbessern(_sauber(roh))


def _sauber(t):
    neu = re.sub(r"\s+", " ", _FUELL.sub("", str(t or ""))).strip(" ,")
    neu = _STOLPERN.sub(r"\1", neu)
    return neu[:1].upper() + neu[1:] if neu != str(t).strip() else neu


# ---------- Aus Verbesserungen lernen ----------
def _lesen():
    try:
        d = json.loads(WOERTER.read_text(encoding="utf-8"))
        return {k: v for k, v in d.items() if isinstance(v, dict) and isinstance(v.get("richtig"), str)}
    except (OSError, ValueError, AttributeError):
        return {}


def _schreiben(d):
    pfade.sicher_schreiben(WOERTER, json.dumps(d, ensure_ascii=False, indent=1))


def woerter():
    return [{"falsch": k, "richtig": v["richtig"]} for k, v in _lesen().items() if v.get("mal", 0) >= AB_WANN]


def vergessen(falsch):
    with _woerter_sperre:
        d = _lesen()
        if d.pop(str(falsch).lower(), None):
            _schreiben(d)


def _verbessern(t):
    for w in woerter():
        t = re.sub(r"(?i)(?<!\w)" + re.escape(w["falsch"]) + r"(?!\w)", lambda _: w["richtig"], t)
    return t


def lernen(roh, gesendet):
    """Vergleicht den erkannten mit dem abgeschickten Text. Gemerkt werden nur ähnlich klingende Namen und Hauptwörter."""
    zeichen = ".,!?;:„“\"()…"
    a, b = ([w.strip(zeichen) for w in str(t or "")[:5000].split()] for t in (roh, gesendet))
    sm = difflib.SequenceMatcher(None, [w.lower() for w in a], [w.lower() for w in b], autojunk=False)
    if not a or not b or sm.ratio() < 0.5:             # ganz umgeschrieben: daraus lernt man kein einzelnes Wort
        return
    with _woerter_sperre:
        d, neu = _lesen(), False
        for art, i1, i2, j1, j2 in sm.get_opcodes():
            if art != "replace" or i2 - i1 > 3 or j2 - j1 > 3:
                continue
            falsch, richtig = " ".join(a[i1:i2]), " ".join(b[j1:j2])
            if d.pop(richtig.lower(), None):           # zurückverbessert: das Gemerkte war falsch
                neu = True
                continue
            if len(falsch) < 4 or not re.search(r"[A-ZÄÖÜ]", richtig) or re.search(r"\d", falsch + richtig) or \
                    difflib.SequenceMatcher(None, falsch.lower(), richtig.lower()).ratio() < 0.5:
                continue
            alt = d.get(falsch.lower(), {})
            d[falsch.lower()] = {"richtig": richtig, "mal": alt.get("mal", 0) + 1 if alt.get("richtig") == richtig else 1}
            neu = True
        if neu:
            _schreiben(dict(list(d.items())[-300:]))

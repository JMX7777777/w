"""Spracherkennung von Windows (Online-Diktat von Microsoft) für den Laptop (Wunsch JMX, 18.12.2026).

Whisper „small“ war auf diesem Laptop zu ungenau (etwa jedes 4. Wort falsch) und zu langsam. Windows hört selbst am
Mikrofon zu und liefert den Text. Voraussetzung: In Windows ist „Online-Spracherkennung“ eingeschaltet
(Einstellungen → Datenschutz und Sicherheit → Spracherkennung). Geht etwas nicht, meldet erkennen() einen Fehler,
und Walter hört wieder mit Whisper zu. Das Aktivierungswort („Hey Walter“) bleibt bei Whisper – sonst ginge alles,
was im Raum gesprochen wird, ständig an Microsoft."""
import asyncio
import datetime
import threading

DATENSCHUTZ_HRESULT = -2147199735          # 0x80045509: Online-Spracherkennung in Windows ist aus
_TAGS = {"de": "de-DE", "en": "en-US", "nl": "nl-NL", "fr": "fr-FR", "es": "es-ES", "it": "it-IT", "pl": "pl-PL",
         "tr": "tr-TR", "pt": "pt-PT"}
_zustand = {"erkenner": None, "tag": None}
_sperre = threading.Lock()


class Fehler(Exception):
    def __init__(self, art, text):
        super().__init__(text)
        self.art = art


def sprach_tag(code):
    return _TAGS.get((code or "de").lower(), "de-DE")


def fehler_art(e):
    code = getattr(e, "winerror", None)
    if code is None and e.args and isinstance(e.args[0], int):
        code = e.args[0]
    if code is not None and (code == DATENSCHUTZ_HRESULT or code & 0xFFFFFFFF == DATENSCHUTZ_HRESULT & 0xFFFFFFFF):
        return "datenschutz"
    return "sonst"


def _meldung(art):
    if art == "datenschutz":
        return ("Die Online-Spracherkennung von Windows ist aus – ich höre wieder mit Whisper zu. Einschalten: "
                "Einstellungen → Datenschutz und Sicherheit → Spracherkennung.")
    return "Die Windows-Spracherkennung geht gerade nicht – ich höre wieder mit Whisper zu."


def verfuegbar(sprache="de"):
    try:
        from winrt.windows.media.speechrecognition import SpeechRecognizer
        return sprach_tag(sprache) in [l.language_tag for l in SpeechRecognizer.supported_topic_languages]
    except Exception:
        return False


async def _erkenner(tag):
    from winrt.windows.globalization import Language
    from winrt.windows.media.speechrecognition import (SpeechRecognizer, SpeechRecognitionScenario,
                                                       SpeechRecognitionTopicConstraint)
    if _zustand["erkenner"] is not None and _zustand["tag"] == tag:
        return _zustand["erkenner"]
    r = SpeechRecognizer(Language(tag))
    r.constraints.append(SpeechRecognitionTopicConstraint(SpeechRecognitionScenario.DICTATION, "diktat"))
    await r.compile_constraints_async()
    r.timeouts.end_silence_timeout = datetime.timedelta(seconds=1.2)     # kurze Denkpause schneidet nicht ab
    r.timeouts.babble_timeout = datetime.timedelta(seconds=0)
    _zustand.update(erkenner=r, tag=tag)
    return r


async def _einmal(stop_flag, live, erstes_warten, tag):
    r = await _erkenner(tag)
    r.timeouts.initial_silence_timeout = datetime.timedelta(seconds=erstes_warten or 60)
    zuletzt = {"text": ""}

    def vermutung(_s, args):
        try:
            zuletzt["text"] = args.hypothesis.text
            if live:
                live(zuletzt["text"])
        except Exception:
            pass
    marke = r.add_hypothesis_generated(vermutung)
    try:
        op = r.recognize_async()
        aufgabe = asyncio.ensure_future(op)
        while not aufgabe.done():
            if stop_flag():
                try:
                    op.cancel()
                except Exception:
                    pass
                try:
                    await aufgabe
                except BaseException:
                    pass
                return zuletzt["text"].strip(), True
            await asyncio.sleep(0.05)
        ergebnis = aufgabe.result()
    finally:
        try:
            r.remove_hypothesis_generated(marke)
        except Exception:
            pass
    # status 0 = erkannt; confidence 3 = abgelehnt (Geräusch statt Sprache)
    if int(ergebnis.status) != 0 or int(ergebnis.confidence) == 3:
        return "", False
    return (ergebnis.text or "").strip(), False


_arbeiter = {"loop": None}


def _schleife():
    """Eigener Faden für Windows: WinRT (COM) und asyncio bleiben dort und berühren den Gesprächs-Faden nicht,
    der danach die Oberfläche aufruft (Fund 18.12.2026: Walter reagierte nach der Erkennung nicht mehr)."""
    with _sperre:
        if _arbeiter["loop"] is None:
            loop = asyncio.new_event_loop()
            fertig = threading.Event()

            def laufen():
                asyncio.set_event_loop(loop)
                fertig.set()
                loop.run_forever()
            threading.Thread(target=laufen, name="windows-hoeren", daemon=True).start()
            fertig.wait(5)
            _arbeiter["loop"] = loop
        return _arbeiter["loop"]


def erkennen(stop_flag=lambda: False, live=None, erstes_warten=None, sprache="de", behalten=False):
    """Hört einmal zu, bis eine Pause kommt, und gibt den Text zurück ('' = nichts gesagt).
    stop_flag() True -> abbrechen; behalten=True gibt dann das bisher Verstandene zurück (Mikrofon-Knopf).
    Wirft Fehler(art, text), wenn Windows nicht erkennen kann (z. B. Online-Spracherkennung aus)."""
    loop = _schleife()
    with _sperre:
        try:
            zukunft = asyncio.run_coroutine_threadsafe(
                _einmal(stop_flag, live, erstes_warten, sprach_tag(sprache)), loop)
            text, abgebrochen = zukunft.result(timeout=max(90, (erstes_warten or 0) + 60))
        except Exception as e:
            _zustand.update(erkenner=None, tag=None)
            art = fehler_art(e)
            raise Fehler(art, _meldung(art)) from e
    if abgebrochen and not behalten:
        return ""
    return text

"""YouTube-Videos verstehen (22.11.2026): Watson liest den Untertitel-Text eines Videos.

Seit 19.12.2026 (Wunsch des Nutzers „komplett lesen“): Lange Videos werden nicht mehr abgeschnitten, sondern kommen in
Teilen (Teil 1 von 3 …). Walter holt die weiteren Teile mit teil=2, 3 … und antwortet erst, wenn er alle kennt.

Vorher sagte Watson bei Video-Links: „Ich kann keine Videos ansehen.“ Fast jedes YouTube-Video hat aber Untertitel
(vom Ersteller oder automatisch erzeugt). Die liest Watson jetzt – kostenlos, ohne Konto, ohne Zusatzpaket.
Nur lesen -> ohne Nachfrage erlaubt, steht im Protokoll (Tat-Prüfung erkennt „ich habe das Video gelesen“).
"""
import html
import json
import re
import urllib.request
import xml.etree.ElementTree as ET

TOOL = {"type": "function", "function": {
    "name": "watson__youtube_lesen",
    "description": "Liest den gesprochenen Text (Untertitel) eines YouTube-Videos samt Titel und Kanal. Benutze das, "
                   "wenn der Nutzer einen YouTube-Link schickt oder etwas über ein Video wissen will (zusammenfassen, "
                   "prüfen, Fragen dazu). Bilder siehst du dabei nicht, nur was gesagt wird.",
    "parameters": {"type": "object", "properties": {
        "adresse": {"type": "string", "description": "YouTube-Link oder Video-Kennung (11 Zeichen)"},
        "sprache": {"type": "string", "description": "Gewünschte Sprache, z. B. de oder en (Standard: de, sonst en, "
                                                     "sonst die Originalsprache)"},
        "teil": {"type": "integer", "description": "Welcher Teil bei langen Videos (Standard 1). Die Antwort sagt, "
                                                   "wie viele Teile es gibt – hol dann teil=2, 3 … bis zum letzten."}},
        "required": ["adresse"]}}}
NAME = TOOL["function"]["name"]

HINWEIS = ("\n\nYOUTUBE: Schickt der Nutzer einen YouTube-Link, lies das Video mit watson__youtube_lesen (Untertitel), "
           "statt zu sagen, dass du keine Videos ansehen kannst. Lange Videos kommen in Teilen: lies immer alle Teile "
           "(teil=2, 3 …), bevor du zusammenfasst oder antwortest – nie nur den Anfang. Sag dazu ehrlich, dass du nur "
           "den gesprochenen Text kennst, nicht die Bilder.")

# 27.12.2026 (Wunsch des Nutzers): aus dem rohen Untertitel-Text die Botschaft holen und in gutem Deutsch wiedergeben
BOTSCHAFT = ("SO GIBST DU EINEN GESPROCHENEN TEXT WIEDER: Untertitel sind roh – ohne Satzzeichen, mit Hörfehlern, Wiederholungen und "
             "Füllwörtern. Gib nie den Rohtext aus. Lies alle Teile und schreib die Botschaft in gutem, einfachem und lebendigem Deutsch "
             "(oder in der Sprache des Nutzers): zuerst der Kern in ein bis zwei Sätzen, dann die Gedanken in der Reihenfolge des "
             "Sprechers mit seinen Beispielen, dann die Bibelstellen, die er nennt. Offensichtliche Hörfehler verbesserst du still, vor "
             "allem Namen und Bibelstellen; ist eine Stelle unklar, sag das. Füge keine eigenen Gedanken hinzu und schwäche nichts ab. "
             "Wörtliche Zitate nur, wenn sie so im Text stehen, und als „übersetzt“ gekennzeichnet. Will der Nutzer den ganzen Text, "
             "gib ihn Abschnitt für Abschnitt sinngetreu und geglättet wieder. Am Ende: Titel, Sprecher und Link.")

MUSTER = re.compile(r"(?:v=|youtu\.be/|/shorts/|/embed/|/live/)([A-Za-z0-9_-]{11})")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"
# Der Android-Zugang von YouTube liefert Untertitel-Adressen, die ohne Anmeldung funktionieren
TEIL_ZEICHEN = 40000          # so viel Text pro Teil (~10.000 Tokens); 3-Stunden-Podcast = 5 Teile
KENNZEICHEN = "[YouTube-Text] "   # daran erkennt werkzeug_auswahl.kuerzen Video-Texte und kürzt sie nicht
_ZWISCHENSPEICHER = {}        # (Kennung, Sprache) -> fertiger Kopf und Text, damit Teil 2, 3 … nicht neu laden
ANDROID = {"clientName": "ANDROID", "clientVersion": "20.10.38", "androidSdkVersion": 30,
           "userAgent": "com.google.android.youtube/20.10.38 (Linux; U; Android 11) gzip", "hl": "de"}


def kennung(adresse):
    adresse = (adresse or "").strip()
    if re.fullmatch(r"[A-Za-z0-9_-]{11}", adresse):
        return adresse
    m = MUSTER.search(adresse)
    return m.group(1) if m else None


def ist_youtube(text):
    return bool(re.search(r"youtube\.com/|youtu\.be/", text or "", re.I))


def _holen(url, daten=None, kopf=None, timeout=20):
    req = urllib.request.Request(url, data=daten, headers={"User-Agent": UA, "Accept-Language": "de,en;q=0.8",
                                                            **(kopf or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read().decode("utf-8", "replace")


def _player(vid):
    body = json.dumps({"context": {"client": ANDROID}, "videoId": vid}).encode()
    return json.loads(_holen("https://www.youtube.com/youtubei/v1/player?prettyPrint=false", body,
                             {"Content-Type": "application/json", "User-Agent": ANDROID["userAgent"]}))


def _original(liste):
    """Sprache der echten Tonspur, wenn YouTube das Video künstlich in andere Sprachen übersetzt hat (Kennung „en-US.4“ =
    Original, „de-DE.10“ = künstliche Stimme). Sonst ""."""
    spuren = [str(a.get("audioTrackId") or "") for a in liste.get("audioTracks") or []]
    echt = [s for s in spuren if s.endswith(".4")]
    return echt[0].split(".")[0].split("-")[0] if len(spuren) > 1 and len(echt) == 1 else ""


def _spur_waehlen(spuren, sprache, original=""):
    if original:                          # nie die Untertitel einer künstlichen Übersetzung lesen, wenn es das Original gibt
        spuren = [s for s in spuren if s.get("kind") != "asr" or s.get("languageCode", "").split("-")[0] == original] or spuren
        sprache = sprache if any(s.get("languageCode", "").split("-")[0] == sprache for s in spuren) else original
    wunsch = [s for s in (sprache, "de", "en") if s]
    for eigen in (True, False):          # erst echte Untertitel, dann automatische
        for code in wunsch:
            for s in spuren:
                if s.get("languageCode", "").split("-")[0] == code and (s.get("kind") != "asr") == eigen:
                    return s
    return spuren[0] if spuren else None


def _text_aus_xml(xml):
    wurzel = ET.fromstring(xml)
    teile = []
    for el in wurzel.iter():
        if el.tag in ("text", "p"):
            t = "".join(el.itertext()).strip()
            if t:
                teile.append(html.unescape(t).replace("\n", " "))
    return re.sub(r"\s+", " ", " ".join(teile)).strip()


def _teilen(text, groesse):
    """Schneidet den Text in Stücke von höchstens `groesse` Zeichen – möglichst am Satzende, sonst am Leerzeichen."""
    teile = []
    while len(text) > groesse:
        stueck = text[:groesse]
        schnitt = max(stueck.rfind(". "), stueck.rfind("? "), stueck.rfind("! "))
        if schnitt < groesse // 2:
            schnitt = stueck.rfind(" ")
        schnitt = schnitt + 1 if schnitt > 0 else groesse
        teile.append(text[:schnitt].strip())
        text = text[schnitt:].lstrip()
    if text:
        teile.append(text)
    return teile


def _laden(vid, sprache):
    """Holt Titel und ganzen Untertitel-Text. Gibt (kopf, text, None) oder (kopf, None, Meldung) zurück."""
    try:
        p = _player(vid)
    except Exception as e:
        return "", None, f"Fehler: YouTube hat nicht geantwortet ({e})."
    info = p.get("videoDetails") or {}
    titel, kanal = info.get("title", "?"), info.get("author", "?")
    status = (p.get("playabilityStatus") or {}).get("status")
    if status and status != "OK" and not info:
        return "", None, f"Fehler: Video nicht verfügbar ({(p.get('playabilityStatus') or {}).get('reason') or status})."
    liste = (p.get("captions") or {}).get("playerCaptionsTracklistRenderer") or {}
    spuren = liste.get("captionTracks") or []
    kopf = KENNZEICHEN + f"Video: {titel}\nKanal: {kanal}\nAdresse: https://www.youtube.com/watch?v={vid}\n"
    if not spuren:
        beschr = (info.get("shortDescription") or "").strip()
        return kopf, None, (kopf + "Dieses Video hat keine Untertitel – den gesprochenen Text kann ich nicht lesen."
                            + (f"\nBeschreibung des Erstellers:\n{beschr[:3000]}" if beschr else ""))
    spur = _spur_waehlen(spuren, sprache, _original(liste))
    try:
        text = _text_aus_xml(_holen(re.sub(r"&fmt=[^&]*", "", spur["baseUrl"])))
    except Exception as e:
        return kopf, None, kopf + f"Fehler beim Lesen der Untertitel ({e})."
    if not text:
        return kopf, None, kopf + "Die Untertitel waren leer."
    art = "automatisch erzeugt" if spur.get("kind") == "asr" else "vom Ersteller"
    kopf += f"Untertitel: {spur.get('languageCode')} ({art}). Nur der gesprochene Text, keine Bilder.\n{BOTSCHAFT}"
    return kopf, text, None


def fehlt(text):
    """Ist das nur eine Meldung statt des gesprochenen Textes?"""
    return bool(re.search(r"^Fehler|keine Untertitel|Untertitel waren leer", (text or "")[:900], re.M))


def lesen(adresse, sprache="", teil=1, max_zeichen=TEIL_ZEICHEN):
    vid = kennung(adresse)
    if not vid:
        return "Fehler: Das ist kein YouTube-Link, den ich erkenne."
    sprache = (sprache or "").lower()[:2]
    try:
        teil = max(1, int(teil or 1))
    except (TypeError, ValueError):
        teil = 1
    schluessel = (vid, sprache)
    if teil == 1 or schluessel not in _ZWISCHENSPEICHER:
        kopf, text, meldung = _laden(vid, sprache)
        if meldung:
            return meldung
        if len(_ZWISCHENSPEICHER) > 20:
            _ZWISCHENSPEICHER.clear()
        _ZWISCHENSPEICHER[schluessel] = (kopf, text, max_zeichen)
    kopf, text, max_zeichen = _ZWISCHENSPEICHER[schluessel]      # alle Teile gleich groß, sonst fehlt in der Mitte ein Stück
    teile = _teilen(text, max_zeichen)
    if len(teile) == 1:
        return kopf + "\n\n" + text
    if teil > len(teile):
        return f"Fehler: Dieses Video hat nur {len(teile)} Teile – Teil {teil} gibt es nicht."
    if teil < len(teile):
        rest = len(teile) - teil
        weiter = (f"Es folgen noch {rest} {'Teil' if rest == 1 else 'Teile'}. Hol den nächsten mit watson__youtube_lesen und "
                  f"teil={teil + 1}, bevor du antwortest – du kennst sonst nur einen Ausschnitt.")
    else:
        weiter = "Das war der letzte Teil – du kennst jetzt das ganze Video."
    return (kopf + f"\nTeil {teil} von {len(teile)} (Video hat insgesamt {len(text)} Zeichen gesprochenen Text)."
            + "\n\n" + teile[teil - 1] + "\n\n" + weiter)

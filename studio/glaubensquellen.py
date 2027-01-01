"""Christliche Quellen zuerst (27.12.2026, Wunsch des Nutzers): Bei Glaubensfragen sucht Watson auf christlichen Seiten statt in
Lexika wie Wikipedia. Welche Lehrer und Seiten der Nutzer schätzt, steht nur auf dem eigenen Computer in der Notiz
„ueber-glaube.md“ (im Gedächtnis-Ordner). Zeilen dort: „- Name: seite1.de, seite2.org“ oder nur „- Name“.
Bei einem dieser Namen sucht Watson auch auf YouTube und liest den gesprochenen Text der Predigt.
Die Bibel bleibt der Maßstab: Prediger sind Lehrer, keine Belege.
"""
import json
import re
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

NOTIZ = None                        # setzt watson_studio beim Start
AKTIV = lambda: False               # noqa: E731 – nur bei christlicher Grundhaltung oder eigener Notiz
SEITEN = ("bibleserver.com", "die-bibel.de", "ccel.org", "blueletterbible.org", "erf.de", "biblearchaeologyreport.com",
          "christiananswers.net")
_WIKI = ("wikipedia", "wikimedia", "wikiwand", "wikidata", "wikibrief", "dewiki.de", "linkfang", "dbpedia", "alchetron", "de-academic")
_WORTE = re.compile(
    r"\b(bibel|bibl(?!io)|jesus|christus|christ\b|christen|christlich|gott|heiliger? geist|heiligen geist|evangeli|(?<!ich )glaube|gebet|beten|predig|"
    r"taufe|gemeinde jesu|kirche|gnade|sünde|erlös|errett|psalm|apostel|prophet|jünger|zungenrede|sprachengebet|geistesgab|"
    r"gaben des geistes|theolog|bijbel|heilige geest|geloof|genade|bible|gospel|holy spirit|scripture|sermon|prayer|salvation)", re.I)


def ist_wiki(url):
    host = urllib.parse.urlparse(str(url or "")).netloc.lower()
    return any(w in host for w in _WIKI)


def _notiz():
    try:
        return Path(NOTIZ).read_text(encoding="utf-8")
    except (OSError, TypeError, ValueError):
        return ""


def lehrer():
    """-> {Name: [Seiten]} aus der eigenen Notiz."""
    out = {}
    for z in _notiz().splitlines():
        m = re.match(r"^\s*-\s+([^\W\d_][^:()]{2,40}?)\s*(?::\s*(.*))?$", z)
        if m:
            out[m.group(1)] = re.findall(r"\b(?:[a-z0-9-]+\.)+[a-z]{2,}\b", (m.group(2) or "").lower())
    return out


def genannt(frage):
    """Welche Lehrer aus der Notiz stehen in der Frage? (ganzer Name)"""
    f = " ".join(str(frage).lower().split())
    return [n for n in lehrer() if re.search(rf"(?<!\w){re.escape(n.lower())}s?(?!\w)", f)]


_FUELL = re.compile(r"\b(was|wie|wo|warum|sagt|sagte|lehrt|lehrte|predigt|predigte|meint|denkt|über|zu|zum|zur|von|vom|die|der|das|den|dem|ein|eine|einer|"
                    r"mir|bitte|gib|zeig|such|suche|finde|hol|botschaft|aus|auf|deutsch|und|ist|es|hat|in)\b", re.I)


def stichworte(frage):
    """„Was sagt Dan Mohler über die Liebe?“ -> „Dan Mohler Liebe“"""
    kurz = " ".join(re.sub(r"[?!.,;:„“\"]", " ", _FUELL.sub(" ", str(frage))).split())
    return kurz or str(frage)


def ist_glaube(frage):
    return bool((AKTIV() or _notiz()) and (_WORTE.search(str(frage)) or genannt(frage)))


def _passt(url, seiten):
    host = urllib.parse.urlparse(url).netloc.lower()
    return any(host == s or host.endswith("." + s) for s in (x.removeprefix("www.") for x in seiten))


def _auf_seiten(frage, seiten, anzahl):
    """Nur auf diesen Seiten suchen. Was die Suchmaschine sonst liefert, fliegt raus."""
    import wachstum
    q = f"{frage} ({' OR '.join('site:' + s for s in seiten)})"
    for maschine in (wachstum._ddg, wachstum._ddg_lite):
        try:
            gut = [t for t in maschine(q, 20) if _passt(t[1], seiten)]
        except Exception:                                # noqa: BLE001 – nächste Suchmaschine
            gut = []
        if gut:
            return gut[:anzahl]
    return []


def youtube_suchen(frage, name="", anzahl=2):
    """Predigten auf YouTube -> [(Titel, Adresse)]. Der Name muss in Titel oder Kanal stehen; der offizielle Kanal kommt zuerst."""
    import youtube
    try:
        h = youtube._holen("https://www.youtube.com/results?" + urllib.parse.urlencode({"search_query": frage}), kopf={"Cookie": "SOCS=CAI"})
        daten = json.loads(re.search(r"var ytInitialData = (\{.*?\});</script>", h, re.S).group(1))
    except Exception:                                    # noqa: BLE001 – ohne YouTube geht es auch
        return []

    def videos(o):
        if isinstance(o, dict):
            if "videoRenderer" in o:
                yield o["videoRenderer"]
            for v in o.values():
                yield from videos(v)
        elif isinstance(o, list):
            for v in o:
                yield from videos(v)
    out = []
    for v in videos(daten):
        try:
            titel, kanal, vid = v["title"]["runs"][0]["text"], v["ownerText"]["runs"][0]["text"], v["videoId"]
        except (KeyError, IndexError, TypeError):
            continue
        if name.lower() in f"{titel} {kanal}".lower():
            out.append((name.lower() not in kanal.lower(), f"{titel} (YouTube, Kanal: {kanal})"[:150], f"https://www.youtube.com/watch?v={vid}"))
    return [(t, u) for _, t, u in sorted(out, key=lambda x: x[0])[:anzahl]]       # sorted ist stabil: sonst YouTubes Reihenfolge


def treffer(frage, anzahl=8):
    """Christliche Seiten zuerst, dann der Rest des Internets. -> [(Titel, Adresse)]"""
    import wachstum
    alle, namen = lehrer(), genannt(frage)
    eigene = [s for n in namen for s in alle[n]]
    uebrig = [s for s in dict.fromkeys([s for ss in alle.values() for s in ss] + list(SEITEN)) if s not in eigene]
    # Wer genannt ist, steht auf dessen Seite selten noch einmal als Suchwort -> dort nur nach dem Thema suchen
    thema = frage
    for n in namen:
        thema = re.sub(re.escape(n), " ", thema, flags=re.I)
    thema = " ".join(thema.split()) or frage
    with ThreadPoolExecutor(4) as pool:
        yt = pool.submit(youtube_suchen, frage, namen[0]) if namen else None
        a = pool.submit(_auf_seiten, thema, eigene, 3) if eigene else None
        b = pool.submit(_auf_seiten, frage, uebrig[:14], 5)
        listen = [x.result() if x else [] for x in (yt, a, b)]
    out = []
    for t, u in [x for liste in listen for x in liste]:
        if u not in [y for _, y in out]:
            out.append((t, u))
    if not namen and len(out) < 3:                       # Suchmaschine bremst: Predigten der ersten Lehrer aus der Notiz
        with ThreadPoolExecutor(4) as pool:
            for liste in pool.map(lambda n: youtube_suchen(f"{frage} {n}", n, 1), list(alle)[:4]):
                out += [x for x in liste if x not in out]
    if len(out) < anzahl:
        for t, u in wachstum.internet_suchen(frage, anzahl):
            if u not in [y for _, y in out]:
                out.append((t, u))
    return [x for x in out if not ist_wiki(x[1])][:anzahl]


HINWEIS = ("GLAUBENSFRAGE: Zuerst zählt, was in der Bibel steht – nenne die Stellen. Danach helfen christliche Quellen. Sag dazu, "
           "wer etwas lehrt („Derek Prince lehrt …“), und stelle es nie als Bibeltext hin. Lege niemandem Worte in den Mund, die du nicht "
           "gelesen hast. Widerspricht eine Lehre der Bibel, sag das freundlich (Apg 17,11). Wikipedia ist keine Quelle. "
           "Von einer Predigt hast du hier nur den ersten Teil: Will der Nutzer ihre Botschaft, lies sie ganz mit watson__youtube_lesen. "
           "Geht es um Krankheit: Rate nie davon ab, zum Arzt zu gehen oder Medikamente zu nehmen.")

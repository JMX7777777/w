"""
Seite „Verbinden“ (31.12.2026, Wunsch des Nutzers: „mit jedem Programm verbinden können“).

Ein Klick auf „Verbinden“ öffnet die Anmeldeseite des Anbieters im Browser. Nach dem Ja des Nutzers bekommt Watson
einen Zugang (OAuth mit PKCE) und kann die Werkzeuge des Dienstes benutzen (mcp_hub).

Sicherheit:
- Das Passwort sieht nur der Anbieter, nie Watson.
- Zugänge liegen verschlüsselt im Windows-Tresor, nie in mcp.json. Ihre Fächer beginnen mit „verb_“; Platzhalter in
  mcp.json dürfen nur „mcp_…“ lesen – ein fremdes Werkzeug kommt so nicht an die Anmeldungen.
- Ein Browserfenster öffnet sich NUR nach einem Klick des Nutzers, nie von selbst (z. B. beim Start).
- Nur lesende Werkzeuge der Dienste aus DIENSTE laufen ohne Nachfrage; alles andere fragt wie gewohnt.
"""
import asyncio

import ipaddress
import json
import re
import secrets
import socket
import threading
import time
import webbrowser
from urllib.parse import parse_qs, urlencode, urlsplit

import httpx2
import keyring
from mcp.client.auth import AuthorizationCodeResult, OAuthClientProvider, PKCEParameters
from mcp.shared.auth import (OAuthClientInformationFull, OAuthClientMetadata, OAuthMetadata, OAuthToken,
                             ProtectedResourceMetadata)

SERVICE, FACH, STUECK = "Watson", "verb_", 1000        # der Windows-Tresor fasst je Fach nur ~1.200 Zeichen
PORTS = range(47931, 47941)
FRIST = 300                                             # so lange wartet Watson auf die Anmeldung im Browser
FRIST_HANDY = 900                                       # am Handy dauert es länger: Adresse kopieren und einfügen
GOOGLE_LOGIN = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN = "https://oauth2.googleapis.com/token"
GOOGLE_WIDERRUF = "https://oauth2.googleapis.com/revoke"
GOOGLE_EINRICHTEN = ("https://console.cloud.google.com/auth/overview/personal?apis=ws,wsmcp,tasksmcp"
                     "&clientType=desktop&isAgent=true")
_G = "https://www.googleapis.com/auth/"

# Nur Dienste, die Watson wirklich bis zur Anmeldeseite lassen (am 31.12.2026 einzeln geprüft; Figma lehnt ab). „worte“: Wann die Werkzeuge
# mitgeschickt werden (werkzeug_auswahl.py) – sonst kostet jeder verbundene Dienst bei jeder Frage Platz.
DIENSTE = [
    {"id": "google-kalender", "name": "Google Kalender", "gruppe": "Google", "kurz": "Termine eintragen, ansehen und ändern",
     "url": "https://calendarmcp.googleapis.com/mcp/v1", "google": [_G + "calendar.events", _G + "calendar.calendarlist.readonly"],
     "worte": r"kalender|termin|calendar|verabred|treffen|wann (habe|bin|ist)|frei(e|er)? (zeit|tag)"},
    {"id": "gmail", "name": "Gmail", "gruppe": "Google", "kurz": "E-Mails lesen, suchen und Entwürfe schreiben",
     "url": "https://gmailmcp.googleapis.com/mcp/v1", "google": [_G + "gmail.modify"],
     "worte": r"\bmails?\b|e-?mail|gmail|postfach|posteingang|newsletter"},
    {"id": "google-drive", "name": "Google Drive", "gruppe": "Google", "kurz": "Dateien finden, lesen und ablegen",
     "url": "https://drivemcp.googleapis.com/mcp/v1", "google": [_G + "drive.readonly", _G + "drive.file"],
     "worte": r"\bdrive\b|google.?doc|google.?tabelle|cloud"},
    {"id": "notion", "name": "Notion", "gruppe": "Notizen & Aufgaben", "kurz": "Seiten und Datenbanken",
     "url": "https://mcp.notion.com/mcp", "worte": r"notion"},
    {"id": "todoist", "name": "Todoist", "gruppe": "Notizen & Aufgaben", "kurz": "Aufgaben und Listen",
     "url": "https://ai.todoist.net/mcp", "worte": r"todoist|to-?do|aufgabe"},
    {"id": "canva", "name": "Canva", "gruppe": "Gestalten", "kurz": "Designs suchen, erstellen und exportieren",
     "url": "https://mcp.canva.com/mcp", "worte": r"canva|design|flyer|plakat"},
    {"id": "miro", "name": "Miro", "gruppe": "Gestalten", "kurz": "Tafeln für gemeinsame Ideen",
     "url": "https://mcp.miro.com/", "worte": r"\bmiro\b"},
    {"id": "wix", "name": "Wix", "gruppe": "Gestalten", "kurz": "Eigene Webseite verwalten",
     "url": "https://mcp.wix.com/mcp", "worte": r"\bwix\b"},
    {"id": "dropbox", "name": "Dropbox", "gruppe": "Dateien & Zeit", "kurz": "Dateien finden und teilen",
     "url": "https://mcp.dropbox.com/mcp", "worte": r"dropbox"},
    {"id": "cal-com", "name": "Cal.com", "gruppe": "Dateien & Zeit", "kurz": "Termine zum Buchen anbieten",
     "url": "https://mcp.cal.com/mcp", "worte": r"cal\.com|buchung"},
    {"id": "airtable", "name": "Airtable", "gruppe": "Arbeit", "kurz": "Tabellen und Datenbanken",
     "url": "https://mcp.airtable.com/mcp", "worte": r"airtable"},
    {"id": "clickup", "name": "ClickUp", "gruppe": "Arbeit", "kurz": "Projekte und Aufgaben",
     "url": "https://mcp.clickup.com/mcp", "worte": r"click ?up"},
    {"id": "monday", "name": "monday.com", "gruppe": "Arbeit", "kurz": "Projekte im Team",
     "url": "https://mcp.monday.com/mcp", "worte": r"monday"},
    {"id": "atlassian", "name": "Jira & Confluence", "gruppe": "Arbeit", "kurz": "Vorgänge und Wissen im Team",
     "url": "https://mcp.atlassian.com/v1/mcp", "worte": r"jira|confluence|atlassian"},
    {"id": "linear", "name": "Linear", "gruppe": "Arbeit", "kurz": "Aufgaben für Software-Projekte",
     "url": "https://mcp.linear.app/mcp", "worte": r"\blinear\b"},
    {"id": "vercel", "name": "Vercel", "gruppe": "Arbeit", "kurz": "Eigene Webseiten veröffentlichen",
     "url": "https://mcp.vercel.com", "worte": r"vercel"},
    {"id": "zapier", "name": "Zapier", "gruppe": "Brücke zu vielen Programmen", "kurz": "Verbindet Tausende weitere Programme",
     "url": "https://mcp.zapier.com/api/mcp/mcp", "worte": r"zapier|\bzap\b"},
    {"id": "make", "name": "Make", "gruppe": "Brücke zu vielen Programmen", "kurz": "Eigene Abläufe zwischen Programmen",
     "url": "https://mcp.make.com", "worte": r"make\.com|szenario"},
]

WEGE = {}                   # Kennung -> Rueckweg der laufenden Anmeldung (für die Adresse vom Handy)
LAUF = {}                   # Kennung -> {"zustand": "laeuft"/"fehler", "fehler", "url"}
_datei = threading.Lock()


class NeuAnmelden(Exception):
    """Der gespeicherte Zugang gilt nicht mehr; ohne Klick des Nutzers wird kein Fenster geöffnet."""


class Erneuern(Exception):
    """Der Dienst lehnt den Zugang vorzeitig ab; er lässt sich ohne den Nutzer erneuern."""


class Verstaendlich(Exception):
    """Fehler, dessen Text der Nutzer so lesen darf."""


def dienst(kid):
    return next((d for d in DIENSTE if d["id"] == kid), None)


def adresse_ok(url):
    """Nur https und nur echte Internet-Adressen (nicht das eigene Netz)."""
    try:
        u = urlsplit(str(url))
        host = u.hostname or ""
        u.port
    except ValueError:
        return False
    if u.scheme != "https" or not host or u.username or u.password or host == "localhost" or "." not in host or "{" in url:
        return False
    try:
        return ipaddress.ip_address(host).is_global
    except ValueError:
        return not host.endswith((".local", ".internal", ".lan", ".home"))


def browser(url):
    webbrowser.open(url)


# ---------------- Tresor (große Zugänge auf mehrere Fächer verteilt) ----------------
def _hole(kid):
    try:
        n = int(keyring.get_password(SERVICE, FACH + kid) or 0)
        return json.loads("".join(keyring.get_password(SERVICE, f"{FACH}{kid}_{i}") or "" for i in range(n))) if n else {}
    except Exception:
        return {}


def _lege(kid, daten):
    alt = _anzahl(kid)
    text = json.dumps(daten)
    teile = [text[i:i + STUECK] for i in range(0, len(text), STUECK)]
    for i, t in enumerate(teile):
        keyring.set_password(SERVICE, f"{FACH}{kid}_{i}", t)
    keyring.set_password(SERVICE, FACH + kid, str(len(teile)))
    for i in range(len(teile), alt):
        _weg(f"{FACH}{kid}_{i}")


def _anzahl(kid):
    try:
        return int(keyring.get_password(SERVICE, FACH + kid) or 0)
    except Exception:
        return 0


def _weg(fach):
    try:
        keyring.delete_password(SERVICE, fach)
    except Exception:
        pass


def _loesche(kid):
    for i in range(_anzahl(kid)):
        _weg(f"{FACH}{kid}_{i}")
    _weg(FACH + kid)


# ---------------- Rückweg aus dem Browser ----------------
SEITE = ("<!doctype html><html lang=de><meta charset=utf-8><meta name=viewport content='width=device-width'><title>Watson</title>"
         "<body style='font-family:system-ui;display:grid;place-items:center;height:90vh;margin:0;background:#0f172a;color:#fff'>"
         "<div style='text-align:center'><h1>%s</h1><p style='font-size:1.1em'>%s</p></div>")


class Rueckweg:
    """Kleiner Empfänger nur auf diesem Computer (127.0.0.1), nur während einer Anmeldung."""
    def __init__(self, kid):
        self.kid, self.sock = kid, None
        self.frist = FRIST_HANDY if (LAUF.get(kid) or {}).get("handy") else FRIST
        for p in PORTS:
            s = socket.socket()
            try:
                if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):        # Windows: niemand darf sich dazusetzen
                    s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
                s.bind(("127.0.0.1", p))
                self.sock = s
                break
            except OSError:
                s.close()
        if not self.sock:
            raise Verstaendlich("Es laufen schon zu viele Anmeldungen. Bitte kurz warten und nochmal versuchen.")
        self.adresse = f"http://127.0.0.1:{self.sock.getsockname()[1]}/callback"
        self.state, self.server, self.antwort, self.vorbei = None, None, None, False

    async def start(self, state):
        self.loop = asyncio.get_running_loop()
        self.state, self.antwort = state, self.loop.create_future()
        WEGE[self.kid] = self
        self.server = await asyncio.start_server(self._gast, sock=self.sock)

    def _lies(self, adresse):
        """Antwort des Dienstes aus der Adresse – oder None, wenn sie nicht zu dieser Anmeldung gehört."""
        try:
            u = urlsplit(adresse)
            q = {k: v[0] for k, v in parse_qs(u.query).items()}
        except ValueError:
            return None
        passt = u.path == "/callback" and secrets.compare_digest(q.get("state", "").encode(), str(self.state).encode())
        return q if passt and ("code" in q or "error" in q) else None

    def _melde(self, q):
        if not self.antwort.done():
            self.antwort.set_result(q)

    async def _gast(self, r, w):
        try:
            zeile = (await asyncio.wait_for(r.readline(), 10)).decode("latin-1").split(" ")
            while (await asyncio.wait_for(r.readline(), 10)) not in (b"\r\n", b"\n", b""):
                pass
            q = self._lies(zeile[1] if len(zeile) > 1 else "") if zeile[0] == "GET" else None
            if q is None:                       # Fremdes (z. B. favicon) einfach übergehen
                w.write(b"HTTP/1.1 404 Not Found\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
            else:
                ok = "code" in q and "error" not in q
                b = (SEITE % (("Fertig ✓", "Watson ist verbunden. Du kannst dieses Fenster schließen.") if ok else
                              ("Nicht verbunden", "Die Anmeldung wurde abgebrochen. Du kannst es in Watson nochmal versuchen."))).encode()
                w.write(b"HTTP/1.1 200 OK\r\nContent-Type: text/html; charset=utf-8\r\nReferrer-Policy: no-referrer\r\n"
                        b"Connection: close\r\nContent-Length: %d\r\n\r\n" % len(b) + b)
                self._melde(q)
            await w.drain()
        except Exception:
            pass
        finally:
            w.close()

    async def warte(self):
        try:
            q = await asyncio.wait_for(asyncio.shield(self.antwort), self.frist)
        except asyncio.TimeoutError:
            raise Verstaendlich("Die Anmeldung im Browser hat zu lange gedauert. Bitte nochmal auf „Verbinden“ klicken.") from None
        finally:
            self.zu()
        if q.get("error") or not q.get("code"):
            raise Verstaendlich("Die Anmeldung wurde im Browser abgebrochen.")
        return q

    def zu(self):
        if WEGE.get(self.kid) is self:
            WEGE.pop(self.kid, None)
        self.vorbei = True                      # ab jetzt öffnet diese Verbindung nie wieder ein Fenster
        if self.server:
            self.server.close()
        elif self.sock:
            self.sock.close()


async def _zeige(kid, url):
    l = LAUF.setdefault(kid, {"zustand": "laeuft"})
    l["url"] = url
    if not l.get("handy"):
        browser(url)


def adresse_zurueck(kid, text):
    """Anmeldung am Handy: Der Browser dort landet auf 127.0.0.1 (nicht erreichbar), der Nutzer fügt die Adresse hier ein."""
    weg, text = WEGE.get(kid), str(text or "").strip()[:8000]
    if not weg:
        return {"error": "Diese Anmeldung läuft nicht mehr. Bitte nochmal auf das Programm tippen."}
    q = weg._lies(text if "://" in text else "http://" + text)
    if not q:
        return {"error": "Das ist noch nicht die richtige Adresse. Sie beginnt mit „127.0.0.1“ oder „http://127.0.0.1“ und steht nach der Anmeldung oben im Browser."}
    WEGE.pop(kid, None)                         # gilt nur einmal
    weg.loop.call_soon_threadsafe(weg._melde, q)
    return {"ok": True}


# ---------------- Dienste mit offener Anmeldung ----------------
class _Ablage:
    def __init__(self, kid, server, weg):
        self.kid, self.server, self.weg, self.wer = kid, server, weg, None

    def _daten(self):
        d = _hole(self.kid)
        return d if d.get("server") == self.server else {}

    async def get_tokens(self):
        t = self._daten().get("zugang")
        return OAuthToken.model_validate(t) if t else None

    async def set_tokens(self, tokens):
        c, d = self.wer.context, self._daten()
        d.update(server=self.server, zugang=tokens.model_dump(mode="json", exclude_none=True), bis=c.token_expiry_time)
        for feld, wert in (("anbieter", c.oauth_metadata), ("quelle", c.protected_resource_metadata)):
            if wert:                # sonst weiß Watson nach einem Neustart nicht, wo er den Zugang erneuert
                d[feld] = wert.model_dump(mode="json", exclude_none=True)
        _lege(self.kid, d)

    async def get_client_info(self):
        k = self._daten().get("kunde")
        if not k:
            return None
        k = OAuthClientInformationFull.model_validate(k)
        if self.weg and self.weg.adresse not in [str(x) for x in k.redirect_uris or []]:
            return None             # anderer Rückweg als beim ersten Mal -> neu vorstellen
        return k

    async def set_client_info(self, info):
        d = self._daten()
        d.update(server=self.server, kunde=info.model_dump(mode="json", exclude_none=True))
        _lege(self.kid, d)


class _Anmeldung(OAuthClientProvider):
    async def _initialize(self):
        await super()._initialize()
        d = self.context.storage._daten()
        self.context.token_expiry_time = d.get("bis")
        if d.get("anbieter") and not self.context.oauth_metadata:
            self.context.oauth_metadata = OAuthMetadata.model_validate(d["anbieter"])
        if d.get("quelle") and not self.context.protected_resource_metadata:
            self.context.protected_resource_metadata = ProtectedResourceMetadata.model_validate(d["quelle"])


def _offen(kid, url, weg):
    async def zeigen(adresse):
        if not weg or weg.vorbei:
            d = ablage._daten()
            if (d.get("zugang") or {}).get("refresh_token") and not (d.get("bis") and d["bis"] <= time.time()):
                d["bis"] = 1                    # als abgelaufen merken -> beim nächsten Verbinden wird erneuert
                _lege(kid, d)
                raise Erneuern()
            raise NeuAnmelden()
        await weg.start(parse_qs(urlsplit(adresse).query).get("state", [""])[0])
        await _zeige(kid, adresse)

    async def warten():
        q = await weg.warte()
        return AuthorizationCodeResult(code=q["code"], state=q.get("state"), iss=q.get("iss"))
    ablage = _Ablage(kid, url, weg)
    a = _Anmeldung(url, OAuthClientMetadata(
        client_name="Watson", redirect_uris=[weg.adresse if weg else f"http://127.0.0.1:{PORTS[0]}/callback"],
        grant_types=["authorization_code", "refresh_token"], response_types=["code"], token_endpoint_auth_method="none"),
        ablage, redirect_handler=zeigen, callback_handler=warten)
    ablage.wer = a
    return a


# ---------------- Google (eigener, kostenloser Zugang des Nutzers) ----------------
FALSCH = ("Google sagt: Der Clientschlüssel stimmt nicht. Kopiere ihn bitte nochmal ganz (nicht abtippen) oder lege auf der "
          "Google-Seite einen neuen an.")


def google_bereit():
    g = _hole("google")
    return bool(g.get("id") and g.get("geheim"))


def google_id():
    return _hole("google").get("id", "")        # nicht geheim; steht auch in jeder Anmeldeadresse


def _kunde_falsch(r):
    try:
        return r.status_code in (400, 401) and r.json().get("error") == "invalid_client"
    except (ValueError, AttributeError):
        return False


def _schluessel_stimmt(kid, geheim):
    """Bei Google nachfragen: Ein erfundener Zugang wird immer abgelehnt, ein falscher Schlüssel aber mit eigenem Grund."""
    try:
        return not _kunde_falsch(httpx2.post(GOOGLE_TOKEN, timeout=15, data={
            "grant_type": "refresh_token", "refresh_token": "probe", "client_id": kid, "client_secret": geheim}))
    except httpx2.HTTPError:
        return True                             # kein Netz: zeigt sich dann beim Anmelden


def google_zugang(text, geheim=""):
    """Client-ID und Schlüssel aus der Google-Seite merken – einzeln oder als heruntergeladene Datei."""
    kid, geheim = str(text or "").strip(), str(geheim or "").strip()
    if kid.startswith("{"):
        try:
            d = json.loads(kid)
            d = d.get("installed") or d.get("web") or d
            kid, geheim = str(d.get("client_id") or ""), str(d.get("client_secret") or "")
        except (ValueError, AttributeError):
            kid = ""
    if not re.fullmatch(r"[\w.-]{5,200}\.apps\.googleusercontent\.com", kid):
        return {"error": "Das ist keine Client-ID von Google. Sie endet auf „.apps.googleusercontent.com“."}
    if not re.fullmatch(r"[\w-]{8,200}", geheim):
        return {"error": "Der Clientschlüssel fehlt noch. Er beginnt meist mit „GOCSPX-“."}
    if not _schluessel_stimmt(kid, geheim):
        _lege("google", {"id": kid})
        return {"error": FALSCH}
    _lege("google", {"id": kid, "geheim": geheim})
    return {"ok": True}


def _google_url(kunde, rueckweg, scopes, state, pruef):
    return GOOGLE_LOGIN + "?" + urlencode({
        "response_type": "code", "client_id": kunde, "redirect_uri": rueckweg, "scope": " ".join(scopes), "state": state,
        "code_challenge": pruef, "code_challenge_method": "S256", "access_type": "offline", "prompt": "consent"})


async def _google_anmelden(kid, scopes):
    g, weg = _hole("google"), Rueckweg(kid)
    try:
        p, state = PKCEParameters.generate(), secrets.token_urlsafe(32)
        await weg.start(state)
        await _zeige(kid, _google_url(g["id"], weg.adresse, scopes, state, p.code_challenge))
        q = await weg.warte()
    finally:
        weg.zu()
    async with httpx2.AsyncClient(timeout=30) as c:
        r = await c.post(GOOGLE_TOKEN, data={"grant_type": "authorization_code", "code": q["code"], "client_id": g["id"],
                                             "client_secret": g["geheim"], "redirect_uri": weg.adresse,
                                             "code_verifier": p.code_verifier})
    if _kunde_falsch(r):
        _lege("google", {"id": g["id"]})         # Schlüssel verwerfen -> Watson fragt beim nächsten Antippen danach
        raise Verstaendlich(FALSCH)
    d = r.json() if r.status_code == 200 else {}
    if not d.get("access_token") or not d.get("refresh_token"):
        raise Verstaendlich("Google hat die Anmeldung nicht angenommen. Bitte nochmal auf das Programm tippen und neu anmelden.")
    if set(scopes) - set(str(d.get("scope") or "").split()):
        raise Verstaendlich("Es fehlt noch ein Häkchen: Bitte nochmal verbinden und auf der Google-Seite alle Kästchen ankreuzen.")
    _lege(kid, {"zugang": d["access_token"], "erneuern": d["refresh_token"], "bis": time.time() + int(d.get("expires_in") or 3600)})


class _Google(httpx2.Auth):
    """Hängt den Zugang an und erneuert ihn rechtzeitig."""
    def __init__(self, kid):
        self.kid, self.d, self.lock = kid, _hole(kid), asyncio.Lock()

    async def async_auth_flow(self, request):
        async with self.lock:
            if time.time() > self.d.get("bis", 0) - 60:
                self._neu(await self._antwort((yield self._bitte())))
        zugang = self.d["zugang"]
        request.headers["Authorization"] = "Bearer " + zugang
        antwort = yield request
        if antwort.status_code == 401:
            async with self.lock:
                if self.d["zugang"] == zugang:
                    self._neu(await self._antwort((yield self._bitte())))
            request.headers["Authorization"] = "Bearer " + self.d["zugang"]
            yield request

    def _bitte(self):
        g = _hole("google")
        return httpx2.Request("POST", GOOGLE_TOKEN, data={"grant_type": "refresh_token", "refresh_token": self.d.get("erneuern", ""),
                                                          "client_id": g.get("id", ""), "client_secret": g.get("geheim", "")})

    @staticmethod
    async def _antwort(r):
        await r.aread()
        if r.status_code in (400, 401):
            raise NeuAnmelden()
        r.raise_for_status()
        return r.json()

    def _neu(self, d):
        self.d = {"zugang": d["access_token"], "erneuern": d.get("refresh_token") or self.d["erneuern"],
                  "bis": time.time() + int(d.get("expires_in") or 3600)}
        _lege(self.kid, self.d)


# ---------------- Anschluss an mcp_hub ----------------
async def zugang(name, spec, weg=None):
    """Anmeldung für einen Eintrag aus mcp.json (oder None, wenn er keine braucht). `weg` nur nach Klick des Nutzers."""
    art = spec.get("anmeldung")
    if not art:
        return None
    if not adresse_ok(spec.get("url")):
        raise ValueError("Online-Werkzeuge nur über https")
    if art == "google":
        if not _hole(name).get("erneuern"):
            raise NeuAnmelden()
        return _Google(name)
    if not weg and not _hole(name).get("zugang"):
        raise NeuAnmelden()
    return _offen(name, str(spec["url"]), weg)


def _drin(e, art):
    """Steckt der Fehler `art` irgendwo in diesem (oft verschachtelten) Fehler?"""
    gesehen, offen = set(), [e]
    while offen:
        x = offen.pop()
        if x is None or id(x) in gesehen:
            continue
        gesehen.add(id(x))
        if isinstance(x, art):
            return x
        offen += [x.__cause__, x.__context__, *getattr(x, "exceptions", ())]
    return None


def braucht_anmeldung(e):
    if _drin(e, NeuAnmelden):
        return True
    x = _drin(e, httpx2.HTTPStatusError)
    return bool(x and x.response.status_code == 401)


def _schreibe(hub, aendern):
    with _datei:
        d = json.loads(hub.config_file.read_text(encoding="utf-8")) if hub.config_file.exists() else {}
        aendern(d.setdefault("mcpServers", {}))
        neu = hub.config_file.with_suffix(".neu")
        neu.write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
        neu.replace(hub.config_file)


async def _verbinde(hub, name, spec, d):
    weg = None
    try:
        if spec["anmeldung"] == "google":
            await _google_anmelden(name, d["google"])
        else:
            weg = Rueckweg(name)
        e = await hub._connect_one(name, spec, weg)
    finally:
        if weg:
            weg.zu()
    if not e["session"]:
        raise Verstaendlich(e["error"] or "Der Dienst hat nicht geantwortet.")
    alt = hub.servers.get(name)
    hub.servers[name] = e
    if alt:
        try:
            await alt["stack"].aclose()
        except BaseException:
            pass


def anmelden(hub, kid, handy=False):
    """Nach einem Klick des Nutzers: Browser öffnen (am Handy macht das die Handyseite) und im Hintergrund auf die Anmeldung warten."""
    d, vorhanden = dienst(kid), hub.read_config().get(kid) or {}
    url = (d or {}).get("url") or vorhanden.get("url")
    if not url or not adresse_ok(url):
        return {"error": "Diesen Dienst kennt Watson nicht."}
    if LAUF.get(kid, {}).get("zustand") == "laeuft":
        return {"ok": True}
    google = bool(d and d.get("google"))
    if google and not google_bereit():
        return {"error": "Google braucht einmal eine kurze Einrichtung.", "einrichten": True}
    spec = {**vorhanden, "url": url, "anmeldung": "google" if google else "offen", "disabled": False}
    if not d:
        spec["trusted"] = False
    LAUF[kid] = {"zustand": "laeuft", "handy": bool(handy)}

    def lauf():
        try:
            hub._run(_verbinde(hub, kid, spec, d), timeout=(FRIST_HANDY if handy else FRIST) + 90)
            _schreibe(hub, lambda s: s.__setitem__(kid, spec))
            LAUF.pop(kid, None)
        except Exception as e:
            x = _drin(e, Verstaendlich)
            LAUF[kid] = {"zustand": "fehler", "fehler": str(x) if x else f"Das hat nicht geklappt ({type(e).__name__}). Bitte später nochmal versuchen."}
            if kid not in hub.read_config():
                _loesche(kid)
    threading.Thread(target=lauf, daemon=True).start()
    return {"ok": True}


def eigener(hub, name, url):
    """Ein Dienst, der nicht in der Liste steht: Name und Adresse (vom Anbieter) genügen."""
    url = str(url or "").strip()
    if not adresse_ok(url):
        return {"error": "Die Adresse muss mit https:// beginnen und zu einem Dienst im Internet gehören."}
    kid = re.sub(r"[^a-z0-9]+", "-", str(name or "").lower()).strip("-")[:30]
    if not kid:
        return {"error": "Bitte gib dem Dienst einen Namen."}
    if dienst(kid) or kid in hub.read_config() or kid == "google":
        return {"error": "Diesen Namen gibt es schon. Bitte nimm einen anderen."}
    _schreibe(hub, lambda s: s.__setitem__(kid, {"url": url, "anmeldung": "offen", "trusted": False, "titel": str(name)[:60], "eigener": True}))
    r = anmelden(hub, kid)
    return {**r, "id": kid}


def trennen(hub, kid):
    if kid not in hub.read_config():
        return {"error": "Dieser Dienst ist nicht verbunden."}
    d, alt = dienst(kid), _hole(kid)
    if d and d.get("google") and alt.get("erneuern"):
        try:                        # Google Bescheid geben, damit der Zugang auch dort erlischt
            httpx2.post(GOOGLE_WIDERRUF, data={"token": alt["erneuern"]}, timeout=10)
        except Exception:
            pass
    _loesche(kid)
    LAUF.pop(kid, None)
    _schreibe(hub, lambda s: s.pop(kid, None))
    e = hub.servers.pop(kid, None)
    if e and e.get("stack"):
        async def zu():
            try:
                await e["stack"].aclose()
            except BaseException:
                pass
        try:
            hub._run(zu(), timeout=10)
        except Exception:
            pass
    return {"ok": True}


def liste(hub):
    """Alles für die Seite „Verbinden“ – ohne Geheimnisse."""
    try:
        conf = hub.read_config()
    except ValueError:
        conf = {}
    alle = list(DIENSTE) + [{"id": k, "name": s.get("titel") or k, "gruppe": "Eigene Dienste", "kurz": urlsplit(s["url"]).hostname or "",
                             "eigener": True} for k, s in conf.items() if s.get("url") and not dienst(k)]
    out = []
    for d in alle:
        kid = d["id"]
        e, l = hub.servers.get(kid), LAUF.get(kid) or {}
        z, fehler = "aus", l.get("fehler", "")
        if l.get("zustand") == "laeuft":
            z = "laeuft"
        elif e and e.get("session"):
            z = "verbunden"
        elif e and e.get("anmelden"):
            z = "neu_anmelden"
        elif kid in conf and e:
            z, fehler = "fehler", fehler or e.get("error", "")
        elif kid in conf:
            z = "neu_anmelden" if d.get("eigener") else "startet"
        out.append({"id": kid, "name": d["name"], "gruppe": d["gruppe"], "kurz": d["kurz"], "zustand": z, "fehler": fehler,
                    "google": bool(d.get("google")), "eigener": bool(d.get("eigener")), "url": l.get("url", "") if z == "laeuft" else "",
                    "werkzeuge": len(e["tools"]) if e else 0})
    return out


def hinweis(hub):
    """Damit Watson weiß, was verbunden ist und wo der Nutzer Neues verbindet."""
    da = [d["name"] for d in liste(hub) if d["zustand"] == "verbunden"]
    return ("\n\nVerbindungen: " + (", ".join(da) if da else "noch keine") + ". Fehlt dir der Zugang zu einem Programm des Nutzers "
            "(z. B. Google Kalender, Gmail, Notion, Canva), sag ihm: Menü → „Verbinden“ öffnen, das Programm antippen und sich "
            "anmelden. Frag nie nach Passwörtern.")

"""Seite „Verbinden“ (31.12.2026): Anmeldung im Browser, Schlüssel im Tresor, Erneuern nach Neustart."""
import base64
import hashlib
import json
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlencode, urlsplit

import pytest

import mcp_hub
import verbinden


class Dienst:
    """Nachgebauter Online-Dienst: verlangt Anmeldung (OAuth mit PKCE) und spricht dann MCP."""
    def __init__(self):
        self.gueltig, self.codes, self.zaehler = set(), {}, {"register": 0, "erneuert": 0, "login": 0, "widerruf": 0}
        self.kunde_falsch, self.neu, self.angelegt, self.antworten = False, False, 0, []
        self.vergessen, self.anrufe, self.erneuerbar = 0, 0, True
        self.ablehnen, self.dauer, self.nr, self.gesehen = False, 3600, 0, {}
        self.frage = {"type": "object", "required": ["wahl"], "properties": {"wahl": {"type": "string",
                      "enum": ["ALLOW_ONCE", "ALLOW_TOOL_ALWAYS", "DENY_ONCE"], "enumNames": ["Allow once", "Always", "Don't allow"]}}}
        d = self

        class H(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *a):
                pass

            def _raus(self, code, daten=None, **kopf):
                b = json.dumps(daten).encode() if daten is not None else b""
                self.send_response(code)
                for k, v in kopf.items():
                    self.send_header(k.replace("_", "-"), v)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)

            def do_GET(self):
                u = urlsplit(self.path)
                if u.path.startswith("/.well-known/oauth-protected-resource"):
                    return self._raus(200, {"resource": d.url + "/mcp", "authorization_servers": [d.url]})
                if u.path.startswith("/.well-known/oauth-authorization-server"):
                    return self._raus(200, {"issuer": d.url, "authorization_endpoint": d.url + "/login",
                                            "token_endpoint": d.url + "/geheim/token", "registration_endpoint": d.url + "/register",
                                            "response_types_supported": ["code"], "code_challenge_methods_supported": ["S256"],
                                            "grant_types_supported": ["authorization_code", "refresh_token"],
                                            "token_endpoint_auth_methods_supported": ["none"]})
                if u.path == "/login":
                    q = {k: v[0] for k, v in parse_qs(u.query).items()}
                    d.zaehler["login"] += 1
                    d.gesehen = q
                    ziel = {"state": q["state"]}
                    if d.ablehnen:
                        ziel["error"] = "access_denied"
                    else:
                        d.codes["c1"] = q["code_challenge"]
                        ziel["code"] = "c1"
                    return self._raus(302, None, Location=q["redirect_uri"] + "?" + urlencode(ziel))
                self._raus(405)

            def do_DELETE(self):
                self._raus(200)

            def do_POST(self):
                roh = self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode()
                p = urlsplit(self.path).path
                if p == "/register":
                    d.zaehler["register"] += 1
                    return self._raus(201, {**json.loads(roh), "client_id": "kunde-1"})
                if p == "/widerruf":
                    d.zaehler["widerruf"] += 1
                    return self._raus(200, {})
                if p == "/geheim/token":
                    q = {k: v[0] for k, v in parse_qs(roh).items()}
                    if d.kunde_falsch:
                        return self._raus(401, {"error": "invalid_client"})
                    if q["grant_type"] == "refresh_token":
                        if q["refresh_token"] != "erneuern-1" or not d.erneuerbar:
                            return self._raus(400, {"error": "invalid_grant"})
                        d.zaehler["erneuert"] += 1
                    else:
                        probe = base64.urlsafe_b64encode(hashlib.sha256(q["code_verifier"].encode()).digest()).rstrip(b"=").decode()
                        assert d.codes.pop(q["code"]) == probe
                    d.nr += 1
                    t = f"zugang-{d.nr}-" + "x" * 3000            # länger als EIN Platz im Windows-Tresor
                    d.gueltig = {t}
                    r = {"access_token": t, "token_type": "Bearer", "expires_in": d.dauer, "scope": d.gesehen.get("scope", "")}
                    if q["grant_type"] != "refresh_token":
                        r["refresh_token"] = "erneuern-1"
                    return self._raus(200, r)
                if (self.headers.get("Authorization") or "")[7:] not in d.gueltig:
                    return self._raus(401, {"error": "x"}, WWW_Authenticate='Bearer resource_metadata="%s/.well-known/oauth-protected-resource/mcp"' % d.url)
                m = json.loads(roh)
                if m["method"] == "tools/call":
                    d.anrufe += 1
                    if d.vergessen:                      # Dienst neu gestartet: kennt die alte Sitzung nicht mehr
                        d.vergessen -= 1
                        return self._raus(404, {})
                if "id" not in m:
                    return self._raus(202)
                if d.neu and m["method"] == "server/discover":
                    return self._raus(200, {"jsonrpc": "2.0", "id": m["id"], "result": {
                        "resultType": "complete", "supportedVersions": ["2026-07-28"], "capabilities": {"tools": {}},
                        "ttlMs": 0, "cacheScope": "private"}})
                if d.neu and m["method"] == "tools/call" and m["params"]["name"] == "anlegen":      # Google fragt selbst nach
                    p = m["params"]
                    assert "form" in p["_meta"]["io.modelcontextprotocol/clientCapabilities"]["elicitation"]
                    if not p.get("inputResponses"):
                        return self._raus(200, {"jsonrpc": "2.0", "id": m["id"], "result": {
                            "resultType": "input_required", "requestState": "z1", "inputRequests": {"wahl": {
                                "method": "elicitation/create", "params": {"mode": "form",
                                    "message": "**Zahnarzt**  \nFri, 8 Jan 🟡 You have a conflict", "requestedSchema": d.frage}}}}})
                    assert p["requestState"] == "z1"
                    w = p["inputResponses"]["wahl"]
                    d.antworten.append(w)
                    ja = w["action"] == "accept" and w["content"].get("wahl") == "ALLOW_ONCE"
                    d.angelegt += ja
                    return self._raus(200, {"jsonrpc": "2.0", "id": m["id"], "result": {"resultType": "complete", "isError": not ja,
                        "content": [{"type": "text", "text": "angelegt" if ja else "Action canceled."}]}})
                erg = {"initialize": {"protocolVersion": "2025-06-18", "capabilities": {"tools": {}}, "serverInfo": {"name": "t", "version": "1"}},
                       "tools/list": {"tools": [{"name": "lesen", "inputSchema": {"type": "object"}, "annotations": {"readOnlyHint": True}},
                                                {"name": "anlegen", "inputSchema": {"type": "object"}}]},
                       "tools/call": {"content": [{"type": "text", "text": "erledigt"}]}}.get(m["method"])
                if erg is None:
                    return self._raus(200, {"jsonrpc": "2.0", "id": m["id"], "error": {"code": -32601, "message": "unbekannt"}})
                if d.neu:
                    erg = {**erg, "resultType": "complete", "ttlMs": 0, "cacheScope": "private"}
                self._raus(200, {"jsonrpc": "2.0", "id": m["id"], "result": erg},
                           **({"Mcp_Session_Id": "s1"} if m["method"] == "initialize" else {}))

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()


@pytest.fixture
def welt(tmp_path, monkeypatch):
    fach = {}

    def setze(s, k, v):
        assert len(v) <= 1200, "passt nicht in den Windows-Tresor"
        fach[k] = v
    monkeypatch.setattr(verbinden.keyring, "get_password", lambda s, k: fach.get(k))
    monkeypatch.setattr(verbinden.keyring, "set_password", setze)
    monkeypatch.setattr(verbinden.keyring, "delete_password", lambda s, k: fach.pop(k))
    monkeypatch.setattr(verbinden, "adresse_ok", lambda u: True)
    monkeypatch.setattr(mcp_hub, "nur_https", lambda u: True)
    monkeypatch.setattr(verbinden, "browser", lambda u: threading.Thread(
        target=lambda: urllib.request.urlopen(u, timeout=10).read(), daemon=True).start())
    d = Dienst()
    monkeypatch.setattr(verbinden, "DIENSTE", [
        {"id": "test", "name": "Test", "gruppe": "Arbeit", "kurz": "k", "url": d.url + "/mcp", "worte": "testdienst"},
        {"id": "google-kalender", "name": "Google Kalender", "gruppe": "Google", "kurz": "k", "url": d.url + "/mcp",
         "google": ["https://www.googleapis.com/auth/calendar.events"], "worte": "kalender"}])
    monkeypatch.setattr(verbinden, "GOOGLE_LOGIN", d.url + "/login")
    monkeypatch.setattr(verbinden, "GOOGLE_TOKEN", d.url + "/geheim/token")
    monkeypatch.setattr(verbinden, "GOOGLE_WIDERRUF", d.url + "/widerruf")
    verbinden.LAUF.clear()
    pfad = tmp_path / "mcp.json"
    pfad.write_text('{"mcpServers": {}}', encoding="utf-8")
    hub = mcp_hub.McpHub(pfad)
    yield d, hub, pfad, fach
    d.server.shutdown()


def fertig(hub, kid, sek=20):
    ende = time.time() + sek
    while time.time() < ende:
        z = next(x for x in verbinden.liste(hub) if x["id"] == kid)
        if z["zustand"] != "laeuft":
            return z
        time.sleep(0.05)
    raise AssertionError("hängt")


def test_anmelden_benutzen_und_nichts_geheimes_in_der_datei(welt):
    d, hub, pfad, fach = welt
    assert verbinden.liste(hub)[0]["zustand"] == "aus"
    assert verbinden.anmelden(hub, "test") == {"ok": True}
    z = fertig(hub, "test")
    assert z["zustand"] == "verbunden", z
    assert z["werkzeuge"] == 2 and hub.call("test__anlegen", {}) == "erledigt"
    assert hub.servers["test"]["safe_tools"] == {"lesen"}        # nur Lesen ohne Nachfrage
    assert "zugang" not in pfad.read_text() and "erneuern" not in pfad.read_text()


def test_nach_neustart_wird_still_erneuert(welt):
    d, hub, pfad, fach = welt
    d.dauer = 1
    verbinden.anmelden(hub, "test"); assert fertig(hub, "test")["zustand"] == "verbunden"
    time.sleep(1.2); d.gueltig = set(); d.dauer = 3600
    neu = mcp_hub.McpHub(pfad); neu.reload()
    assert neu.call("test__lesen", {}) == "erledigt"
    assert d.zaehler["erneuert"] >= 1 and d.zaehler["login"] == 1     # kein zweites Browserfenster


def test_abgelaufen_oeffnet_nie_von_selbst_ein_fenster(welt):
    d, hub, pfad, fach = welt
    verbinden.anmelden(hub, "test"); fertig(hub, "test")
    d.gueltig = set()
    for k in list(fach):
        fach[k] = fach[k].replace("erneuern-1", "ungueltig1")
    neu = mcp_hub.McpHub(pfad); neu.reload()
    z = next(x for x in verbinden.liste(neu) if x["id"] == "test")
    assert z["zustand"] == "neu_anmelden" and d.zaehler["login"] == 1


def test_abgelehnt_wird_verstaendlich_gemeldet(welt):
    d, hub, pfad, fach = welt
    d.ablehnen = True
    verbinden.anmelden(hub, "test")
    z = fertig(hub, "test")
    assert z["zustand"] == "aus" and "abgebrochen" in z["fehler"]
    assert "test" not in json.loads(pfad.read_text())["mcpServers"]


def test_google_braucht_einmal_die_einrichtung_dann_klappt_es(welt):
    d, hub, pfad, fach = welt
    assert verbinden.anmelden(hub, "google-kalender").get("einrichten")
    assert verbinden.google_zugang("quatsch", "")["error"]
    datei = json.dumps({"installed": {"client_id": "123-abc.apps.googleusercontent.com", "client_secret": "GOCSPX-geheim"}})
    assert verbinden.google_zugang(datei, "") == {"ok": True}
    verbinden.anmelden(hub, "google-kalender")
    z = fertig(hub, "google-kalender")
    assert z["zustand"] == "verbunden", z
    assert d.gesehen["access_type"] == "offline" and d.gesehen["prompt"] == "consent"
    assert d.gesehen["scope"] == "https://www.googleapis.com/auth/calendar.events"
    assert "GOCSPX" not in pfad.read_text()
    d.gueltig = set()                                             # Zugang verfällt mitten im Betrieb
    assert hub.call("google-kalender__lesen", {}) == "erledigt" and d.zaehler["login"] == 1


def test_google_ohne_haekchen_wird_erklaert(welt, monkeypatch):
    d, hub, pfad, fach = welt
    verbinden.google_zugang("123-abc.apps.googleusercontent.com", "GOCSPX-geheim")
    echt = verbinden._google_url
    monkeypatch.setattr(verbinden, "_google_url", lambda *a: echt(*a).replace("calendar.events", "anderes"))
    verbinden.anmelden(hub, "google-kalender")
    z = fertig(hub, "google-kalender")
    assert z["zustand"] == "aus" and "Häkchen" in z["fehler"]


def test_trennen_loescht_schluessel_und_eintrag(welt):
    d, hub, pfad, fach = welt
    verbinden.anmelden(hub, "test"); fertig(hub, "test")
    assert any("zugang" in v for v in fach.values())
    assert verbinden.trennen(hub, "test") == {"ok": True}
    assert not fach and "test" not in hub.servers and "test" not in json.loads(pfad.read_text())["mcpServers"]


def test_eigene_adresse(welt, monkeypatch):
    d, hub, pfad, fach = welt
    r = verbinden.eigener(hub, "Mein Dienst!", d.url + "/mcp")
    assert r["ok"] and fertig(hub, r["id"])["zustand"] == "verbunden"
    monkeypatch.undo()
    assert verbinden.eigener(hub, "x", "http://boese.example/mcp")["error"]
    assert not verbinden.adresse_ok("https://127.0.0.1/mcp") and verbinden.adresse_ok("https://mcp.notion.com/mcp")


def test_andere_eintraege_kommen_nicht_an_die_anmeldung(welt):
    """Ein eingestecktes fremdes Werkzeug darf sich keine gespeicherte Anmeldung über Platzhalter holen."""
    assert not verbinden.FACH.startswith("mcp_")


def test_zugang_endgueltig_weg_mitten_im_betrieb(welt):
    d, hub, pfad, fach = welt
    verbinden.anmelden(hub, "test"); fertig(hub, "test")
    d.gueltig, d.erneuerbar = set(), False
    t0 = time.time()
    try:
        r = hub.call("test__lesen", {})
    except Exception as e:
        r = f"FEHLER {e}"
    assert "erledigt" not in r and time.time() - t0 < 15           # hängt nicht
    assert d.zaehler["login"] == 1                                  # und öffnet kein Fenster
    assert next(x for x in verbinden.liste(hub) if x["id"] == "test")["zustand"] == "neu_anmelden"


def test_zugang_vorzeitig_ungueltig_wird_still_erneuert(welt):
    d, hub, pfad, fach = welt
    verbinden.anmelden(hub, "test"); fertig(hub, "test")
    d.gueltig = set()                                   # laut Uhr noch gültig, der Dienst lehnt ihn aber ab
    assert hub.call("test__anlegen", {}) == "erledigt"
    assert d.zaehler["login"] == 1 and d.zaehler["erneuert"] == 1 and d.anrufe == 1


def test_programm_werkzeuge_mit_umgebung_verbinden_weiter(tmp_path):
    """Werkzeuge, die als Programm auf dem Computer laufen, gehen wie bisher (auch mit env)."""
    import sys
    p = tmp_path / "mcp.json"
    p.write_text(json.dumps({"mcpServers": {"uhr": {"command": sys.executable, "args": ["-m", "mcp_server_time"],
                                                     "env": {"PROBE": "1"}}}}), encoding="utf-8")
    hub = mcp_hub.McpHub(p)
    assert hub.reload() == {"ok": True} and hub.servers["uhr"]["session"], hub.servers["uhr"]["error"]
    assert "Europe/Berlin" in hub.call("uhr__get_current_time", {"timezone": "Europe/Berlin"})
    assert hub.reload() == {"ok": True} and hub.servers["uhr"]["session"]
    hub._run(hub.servers["uhr"]["stack"].aclose(), 15)


def test_dienst_hat_die_sitzung_vergessen(welt):
    d, hub, pfad, fach = welt
    verbinden.anmelden(hub, "test"); fertig(hub, "test")
    d.vergessen = 1
    assert hub.call("test__anlegen", {}) == "erledigt" and d.anrufe == 2


def test_nach_funkloch_geht_es_weiter(welt, monkeypatch):
    d, hub, pfad, fach = welt
    verbinden.anmelden(hub, "test"); fertig(hub, "test")
    hub.servers["test"]["session"] = None; hub.servers["test"]["error"] = "weg"
    assert hub.call("test__lesen", {}) == "erledigt"


# ---------------- Anmelden nur mit dem Handy: die Adresse wird von Hand zurückgebracht ----------------
def handy_login(kid):
    """Wie auf dem Handy: Anmeldeseite öffnen, am Ende steht im Browser eine Adresse, die dort nicht erreichbar ist."""
    class Halt(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a):
            return None
    ende = time.time() + 15
    while not (verbinden.LAUF.get(kid) or {}).get("url"):
        assert time.time() < ende, verbinden.LAUF
        time.sleep(0.05)
    try:
        urllib.request.build_opener(Halt).open(verbinden.LAUF[kid]["url"], timeout=10)
    except urllib.error.HTTPError as e:
        return e.headers["Location"]


@pytest.mark.parametrize("kid", ["test", "google-kalender"])
def test_nur_mit_dem_handy(welt, monkeypatch, kid):
    d, hub, pfad, fach = welt
    monkeypatch.setattr(verbinden, "browser", lambda u: pytest.fail("am Laptop darf nichts aufgehen"))
    verbinden.google_zugang("123-abc.apps.googleusercontent.com", "GOCSPX-geheim")
    assert verbinden.anmelden(hub, kid, handy=True) == {"ok": True}
    adresse = handy_login(kid)
    assert adresse.startswith("http://127.0.0.1:")
    assert verbinden.adresse_zurueck(kid, "  " + adresse + "\n") == {"ok": True}
    z = fertig(hub, kid)
    assert z["zustand"] == "verbunden", z
    assert hub.call(kid + "__lesen", {}) == "erledigt"


def test_browser_laesst_http_weg(welt):
    d, hub, pfad, fach = welt
    verbinden.anmelden(hub, "test", handy=True)
    assert verbinden.adresse_zurueck("test", handy_login("test").replace("http://", "")) == {"ok": True}
    assert fertig(hub, "test")["zustand"] == "verbunden"


def test_falsche_adresse_bricht_die_anmeldung_nicht_ab(welt):
    d, hub, pfad, fach = welt
    assert "error" in verbinden.adresse_zurueck("test", "http://127.0.0.1:47931/callback?code=x&state=y")     # läuft nichts
    verbinden.anmelden(hub, "test", handy=True)
    gut = handy_login("test")
    for falsch in ("", "hallo", None, "http://[", "https://accounts.google.com/", gut.replace("state=", "state=x"), "http://127.0.0.1/callback?code=c1"):
        r = verbinden.adresse_zurueck("test", falsch)
        assert r.get("error"), falsch
    assert verbinden.liste(hub)[0]["zustand"] == "laeuft"
    assert verbinden.adresse_zurueck("test", gut) == {"ok": True}
    assert fertig(hub, "test")["zustand"] == "verbunden"
    assert "error" in verbinden.adresse_zurueck("test", gut)                    # gilt nur einmal


def test_abgelehnt_am_handy(welt):
    d, hub, pfad, fach = welt
    d.ablehnen = True
    verbinden.anmelden(hub, "test", handy=True)
    assert verbinden.adresse_zurueck("test", handy_login("test")) == {"ok": True}
    assert "abgebrochen" in fertig(hub, "test")["fehler"]


# ---------------- Falscher Clientschlüssel (31.12.2026, beim Nutzer passiert) ----------------
ID = "123-abc.apps.googleusercontent.com"


def test_falscher_schluessel_faellt_sofort_auf(welt):
    d, hub, pfad, fach = welt
    d.kunde_falsch = True
    assert "Clientschlüssel" in verbinden.google_zugang(ID, "GOCSPX-falsch")["error"]
    assert not verbinden.google_bereit() and verbinden.anmelden(hub, "google-kalender").get("einrichten")
    assert verbinden.google_id() == ID                       # die richtige ID muss niemand nochmal kopieren
    d.kunde_falsch = False
    assert verbinden.google_zugang(ID, "GOCSPX-richtig") == {"ok": True} and verbinden.google_bereit()


def test_schluessel_spaeter_ungueltig_fragt_neu(welt):
    d, hub, pfad, fach = welt
    verbinden.google_zugang(ID, "GOCSPX-geheim")
    d.kunde_falsch = True
    verbinden.anmelden(hub, "google-kalender")
    assert "Clientschlüssel" in fertig(hub, "google-kalender")["fehler"]
    assert not verbinden.google_bereit() and verbinden.google_id() == ID


def test_ohne_netz_wird_der_schluessel_trotzdem_gemerkt(welt, monkeypatch):
    monkeypatch.setattr(verbinden, "GOOGLE_TOKEN", "http://127.0.0.1:1/token")
    assert verbinden.google_zugang(ID, "GOCSPX-geheim") == {"ok": True} and verbinden.google_bereit()


# ---------------- Google will vor jeder Änderung das Ja des Nutzers (31.12.2026) ----------------
@pytest.fixture
def google(welt):
    d, hub, pfad, fach = welt
    d.neu = True
    verbinden.google_zugang(ID, "GOCSPX-geheim")
    verbinden.anmelden(hub, "google-kalender")
    z = fertig(hub, "google-kalender")
    assert z["zustand"] == "verbunden", z
    return d, hub


def test_frage_von_google_kommt_beim_nutzer_an(google):
    d, hub = google
    gefragt = []
    r = hub.call("google-kalender__anlegen", {}, frage=lambda titel, text: gefragt.append((titel, text)) or True)
    assert r == "angelegt" and d.angelegt == 1 and len(gefragt) == 1
    assert "Zahnarzt" in gefragt[0][1] and "**" not in gefragt[0][1] and "schon etwas" in gefragt[0][1]
    assert d.antworten == [{"action": "accept", "content": {"wahl": "ALLOW_ONCE"}}]        # nie „immer erlauben“


def test_nein_bleibt_nein(google):
    d, hub = google
    r = hub.call("google-kalender__anlegen", {}, frage=lambda *a: False)
    assert r.startswith("FEHLER") and "Nein" in r and d.angelegt == 0 and d.antworten[0]["action"] == "decline"


def test_ohne_nutzer_wird_nie_zugestimmt(google):
    d, hub = google
    assert hub.call("google-kalender__anlegen", {}).startswith("FEHLER") and d.angelegt == 0


def test_unbekannte_frage_wird_abgelehnt(google):
    d, hub = google
    d.frage = {"type": "object", "properties": {"passwort": {"type": "string"}}, "required": ["passwort"]}
    r = hub.call("google-kalender__anlegen", {}, frage=lambda *a: pytest.fail("so eine Frage zeigt Watson nicht"))
    assert r.startswith("FEHLER") and d.angelegt == 0


def test_lesen_fragt_nicht(google):
    d, hub = google
    assert hub.call("google-kalender__lesen", {}, frage=lambda *a: pytest.fail("Lesen fragt nicht")) == "erledigt"


def test_nachdenken_darf_dauern(google, monkeypatch):
    d, hub = google
    monkeypatch.setattr(mcp_hub, "ANTWORT_FRIST", 1)
    assert hub.call("google-kalender__anlegen", {}, frage=lambda *a: time.sleep(2) or True) == "angelegt"


def test_termin_mit_vorigem_ja_fragt_nicht_doppelt(google, monkeypatch):
    import termine
    d, hub = google
    echt = hub.call
    monkeypatch.setattr(hub, "call", lambda n, a, **k: echt(n.replace("create_event", "anlegen"), a, **k))
    a = {"titel": "Zahnarzt", "start": "2099-01-08T10:00"}
    assert termine.eintragen(a, hub, bestaetigt=True)["eingetragen"] and d.angelegt == 1
    gefragt = []
    assert termine.eintragen(a, hub, frage=lambda t, x: gefragt.append(x) or True)["eingetragen"] and len(gefragt) == 1
    r = termine.eintragen(a, hub, frage=lambda *x: False)
    assert not r["eingetragen"] and "link" not in r and "Nein" in r["text"] and d.angelegt == 2

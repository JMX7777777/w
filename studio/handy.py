"""
Watson auf dem Handy – über einen privaten, verschlüsselten Tunnel (Tailscale).

Sicherheit in Schichten:
  1. Der Handy-Server hört NUR auf 127.0.0.1 (diesen Computer). Aus dem Internet oder WLAN ist er nicht erreichbar.
  2. Nur über „tailscale serve“ (nicht „funnel“!) wird er für die EIGENEN Geräte des Nutzers freigegeben –
     Ende-zu-Ende verschlüsselt mit WireGuard, mit HTTPS-Zertifikat.
  3. Zusätzlich PIN-Anmeldung (gespeichert nur als gesalzener Hash im Windows-Tresor), Sperre nach 5 Fehlversuchen,
     Sitzungen laufen nach 30 Tagen ab.
"""
import hashlib
import hmac
import json
import os
import re
import secrets
import shutil
import subprocess
import threading
import time
import wave
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO
from pathlib import Path

import numpy as np

import pfade
import steuermappe
import tresor
import zweistufe

PORT = 8765
HIER = Path(__file__).resolve().parent
JESUS_BUECHER = {"MAT", "MAR", "LUK", "JOH", "ACT", "1CO", "2CO", "REV"}   # Bücher mit Worten Jesu
SW_JS = """// Walter: Seite auch ohne Verbindung öffnen (nur die Seite selbst, nie /api)
const C = "walter-v1";
self.addEventListener("install", e => self.skipWaiting());
self.addEventListener("activate", e => e.waitUntil(self.clients.claim()));
self.addEventListener("fetch", e => {
  const u = new URL(e.request.url);
  if (e.request.method !== "GET" || u.origin !== location.origin || u.pathname.startsWith("/api")) return;
  if (!["/", "/index.html", "/markdown.js", "/i18n.js", "/finanzen.js", "/pruefen.js", "/notaus.js", "/logo.png", "/manifest.json"].includes(u.pathname)) return;
  e.respondWith(fetch(e.request).then(r => { if (r.ok) { const k = r.clone(); caches.open(C).then(c => c.put(e.request, k)); } return r; })
    .catch(() => caches.match(e.request)));
});
"""
SITZUNGEN = {}                    # sha256(token) -> ablauf (nur Hashes werden gespeichert)
LAPTOP_SITZUNGEN = set()          # Sitzungen des Bibel-Fensters am Laptop (zählen nicht als Handy-Nutzung)
EINTRITTE = {}                    # sha256(einmal-schlüssel) -> ablauf, für das Bibel-Fenster am Laptop (23.12.2026)
SITZUNGS_DATEI = pfade.DATEN / "handy_sitzungen.json"


def _h(token):
    return hashlib.sha256(token.encode()).hexdigest()


def _sitzungen_laden():
    try:
        SITZUNGEN.update({k: v for k, v in json.loads(SITZUNGS_DATEI.read_text(encoding="utf-8")).items() if v > time.time()})
    except Exception:
        pass


def _sitzungen_speichern():
    try:
        with DATEN_SPERRE:
            daten = {k: v for k, v in list(SITZUNGEN.items()) if v > time.time()}
        pfade.sicher_schreiben(SITZUNGS_DATEI, json.dumps(daten))
    except (OSError, RuntimeError):
        pass
FEHLVERSUCHE = {"anzahl": 0, "gesperrt_bis": 0, "sperren": 0}
ANMELDE_SPERRE = threading.Lock()
VORLOGIN = {}                       # Vorgang nach richtigem Passwort -> {bis, versuche, mail_hash} (zweiter Schritt offen)
EINRICHTEN_2FA = {}                 # Sitzung -> {geheimnis | mail_hash, bis} während die zweite Stufe eingerichtet wird   # Passwort-Prüfungen nacheinander (keine tausend Versuche gleichzeitig)
DATEN_SPERRE = threading.Lock()     # Sitzungen / Herausforderungen nicht gleichzeitig ändern
ERHOEHT = {}                      # sha256(sitzung) -> bis wann die Fingerabdruck-Bestätigung gilt
ERHOEHT_SEKUNDEN = 300            # 5 Minuten


def _fehlversuch():
    """Nach 5 Fehlern sperren: 15 Minuten, dann 30, 60 … bis höchstens 24 Stunden."""
    FEHLVERSUCHE["anzahl"] += 1
    if FEHLVERSUCHE["anzahl"] >= 5:
        dauer = min(900 * 2 ** FEHLVERSUCHE["sperren"], 86400)
        FEHLVERSUCHE.update(anzahl=0, gesperrt_bis=time.time() + dauer, sperren=FEHLVERSUCHE["sperren"] + 1)
        sicherheit_log(f"Gesperrt für {dauer // 60} Minuten nach 5 falschen Anmeldeversuchen")


def _mail_adresse():
    try:
        return str((H["config_laden"]().get("mail") or {}).get("adresse") or "")
    except Exception:
        return ""


def _mail_code_senden(code, wofuer):
    """Schickt den Code an Watsons eigene Mail-Adresse. Gibt {'an': maskiert} oder {'error': …} zurück."""
    adresse = _mail_adresse()
    if not adresse:
        return {"error": "Keine E-Mail-Adresse eingerichtet."}
    try:
        r = H["api"].mail_schicken(adresse, f"{H['name']()} – dein Code: {code}",
                                   f"Dein Code für {H['name']()} auf dem Handy ({wofuer}): {code}\n\n"
                                   "Er gilt 10 Minuten. Wenn du dich gerade NICHT anmeldest, kennt jemand dein Passwort – "
                                   "ändere es bitte sofort am Laptop.\n\nGib diesen Code niemandem weiter.")
    except Exception as e:
        r = {"error": str(e)}
    return {"error": r["error"]} if r.get("error") else {"an": zweistufe.mail_maskiert(adresse)}


def sicherheit_log(text):
    """Heikle Vorgänge vom Handy protokollieren (lesbar im Handy-Menü und in der Datei am Laptop)."""
    try:
        with open(pfade.DATEN / "handy_sicherheit.log", "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%d.%m.%Y %H:%M:%S')}  {text}\n")
    except OSError:
        pass
    try:
        if "protokoll" in H:
            H["protokoll"]("watson__handy_sicherheit", {}, text)
    except Exception:
        pass


def sicherheit_log_lesen(n=30):
    try:
        return (pfade.DATEN / "handy_sicherheit.log").read_text(encoding="utf-8").splitlines()[-n:][::-1]
    except OSError:
        return []
H = {}                            # api (Api-Instanz), mund, stimme() -> auswahl, name() -> Watsons Name
_server = None
TAILSCALE = r"C:\Program Files\Tailscale\tailscale.exe"


MELDUNGEN = []                    # Watson meldet sich von selbst (z. B. Hintergrund-Auftrag fertig) – das Handy holt sie ab


def melden(daten):
    MELDUNGEN.append({**daten, "zeit": time.time()})
    del MELDUNGEN[:-20]


def init(**helfer):
    H.update(helfer)


HOEREN = {"laedt": False, "fehler": ""}        # Herunterladen der genauen Spracherkennung
_hoeren_sperre = threading.Lock()


def _hoeren_laden():
    def los():
        import parakeet
        try:
            parakeet.herunterladen()
        except Exception as e:
            HOEREN["fehler"] = f"Herunterladen hat nicht geklappt: {e}"
        finally:
            HOEREN["laedt"] = False
    with _hoeren_sperre:
        if HOEREN["laedt"]:
            return
        HOEREN.update(laedt=True, fehler="")
    threading.Thread(target=los, daemon=True).start()


def _parakeet_an():
    import parakeet
    try:
        return parakeet.an(H["config_laden"]() if "config_laden" in H else {})
    except Exception:
        return False


# ---------------- PIN ----------------
def passwort_pruefen_staerke(pw):
    """Ein starkes Passwort: mindestens 12 Zeichen, mit Buchstaben UND Ziffern oder Sonderzeichen."""
    pw = str(pw or "")
    if len(pw) < 12:
        return "Das Passwort braucht mindestens 12 Zeichen."
    if len(pw) > 128:
        return "Das Passwort ist zu lang (höchstens 128 Zeichen)."
    if not any(c.isalpha() for c in pw) or all(c.isalpha() for c in pw):
        return "Bitte Buchstaben UND Ziffern oder Sonderzeichen mischen."
    if len(set(pw)) < 6:
        return "Das Passwort ist zu einfach (zu viele gleiche Zeichen)."
    return None


def pin_setzen(pin):
    """Setzt das Handy-Passwort (früher PIN). Nur noch starke Passwörter werden angenommen."""
    pin = str(pin or "")
    fehler = passwort_pruefen_staerke(pin)
    if fehler:
        raise ValueError(fehler)
    salz = secrets.token_hex(16)
    h = hashlib.pbkdf2_hmac("sha256", pin.encode(), bytes.fromhex(salz), 200_000).hex()
    tresor.speichern("handy_pin", f"{salz}:{h}")
    tresor.speichern("handy_pin_art", "passwort")
    SITZUNGEN.clear()             # neues Passwort -> alle alten Anmeldungen ungültig
    ERHOEHT.clear()
    _sitzungen_speichern()


def ist_passwort():
    """True, wenn schon ein starkes Passwort gesetzt ist (nicht mehr die alte Ziffern-PIN)."""
    return tresor.lesen("handy_pin_art") == "passwort"


def pin_gesetzt():
    return bool(tresor.lesen("handy_pin"))


ERST_PIN_SPERRE = threading.Lock()


def seitenstand():
    """Kennung der ausgelieferten Handy-Seite; ändert sich bei jeder neuen Fassung."""
    return str(max((HIER / f).stat().st_mtime_ns for f in ("handy.html", "i18n.js", "markdown.js", "finanzen.js", "pruefen.js", "notaus.js")))


def _ueber_tunnel(host):
    """True, wenn die Anfrage über die private Tailscale-Adresse (…ts.net) kommt."""
    return (host or "").split(":")[0].lower().endswith(".ts.net")


def erst_pin_setzen(pin, host):
    """Erste PIN direkt vom Handy – NUR solange noch keine PIN existiert und NUR über den Tailscale-Tunnel
    (den nur die eigenen Geräte erreichen). Danach ist dieser Weg sofort zu: Ändern geht nur am Laptop."""
    if not _ueber_tunnel(host):
        raise PermissionError("Die erste PIN kann nur über die sichere Tunnel-Adresse (…ts.net) festgelegt werden.")
    with ERST_PIN_SPERRE:     # zwei gleichzeitige Versuche: nur der erste gewinnt
        if pin_gesetzt():
            raise PermissionError("Es gibt schon eine PIN. Ändern geht nur in Watson am Laptop (Einstellungen).")
        pin_setzen(pin)


def _pin_pruefen(pin):
    gespeichert = tresor.lesen("handy_pin") or ""
    if ":" not in gespeichert:
        return False
    salz, h = gespeichert.split(":", 1)
    versuch = hashlib.pbkdf2_hmac("sha256", str(pin).encode(), bytes.fromhex(salz), 200_000).hex()
    return hmac.compare_digest(versuch, h)


# ---------------- Fingerabdruck (Passkeys / WebAuthn) ----------------
# Der Fingerabdruck verlässt nie das Handy. Das Handy erzeugt ein Schlüsselpaar; Watson speichert nur den
# ÖFFENTLICHEN Schlüssel und prüft damit die Unterschrift des Handys bei jeder Anmeldung.
PASSKEYS = pfade.DATEN / "handy_passkeys.json"
HERAUSFORDERUNGEN = {}            # schlüssel -> (challenge, ablauf)


def _passkeys():
    try:
        return json.loads(PASSKEYS.read_text(encoding="utf-8"))
    except Exception:
        return []


def _passkeys_speichern(liste):
    pfade.sicher_schreiben(PASSKEYS, json.dumps(liste, ensure_ascii=False, indent=1))


def passkeys_liste():
    return [{k: p[k] for k in ("id", "name", "datum", "zuletzt", "rp_id")} for p in _passkeys()]


def passkey_loeschen(pid):
    _passkeys_speichern([p for p in _passkeys() if p["id"] != pid])


def _rp(host):
    """Name und Adresse, für die der Fingerabdruck gilt. Nur die Tailscale-Adresse (…ts.net) oder localhost (Test)."""
    host = (host or "").split(":")[0].lower()
    if host.endswith(".ts.net") or host == "localhost":
        return host
    return None


def _herausforderung(schluessel, challenge=None):
    jetzt = time.time()
    with DATEN_SPERRE:
        for k in [k for k, (_, t) in list(HERAUSFORDERUNGEN.items()) if t < jetzt]:
            HERAUSFORDERUNGEN.pop(k, None)
        if challenge is not None:
            HERAUSFORDERUNGEN[schluessel] = (challenge, jetzt + 300)
            return challenge
        c = HERAUSFORDERUNGEN.pop(schluessel, None)
    return c[0] if c else None


# ---------------- Tailscale ----------------
def tailscale_status():
    exe = TAILSCALE if os.path.exists(TAILSCALE) else shutil.which("tailscale")
    if not exe:
        return {"installiert": False}
    try:
        r = subprocess.run([exe, "status", "--json"], capture_output=True, text=True, timeout=20, creationflags=0x08000000)
        j = json.loads(r.stdout or "{}")
        selbst = j.get("Self") or {}
        dns = (selbst.get("DNSName") or "").rstrip(".")
        s = subprocess.run([exe, "serve", "status"], capture_output=True, text=True, timeout=20, creationflags=0x08000000)
        return {"installiert": True, "angemeldet": j.get("BackendState") == "Running", "adresse": dns,
                "tunnel_an": f"127.0.0.1:{PORT}" in (s.stdout or ""), "zustand": j.get("BackendState")}
    except Exception as e:
        return {"installiert": True, "fehler": str(e)[:200]}


def tunnel(an):
    exe = TAILSCALE if os.path.exists(TAILSCALE) else shutil.which("tailscale")
    if not exe:
        return {"error": "Tailscale ist noch nicht installiert."}
    # „serve“ = nur für die eigenen Geräte im privaten Netz. NIE „funnel“ (das wäre öffentlich).
    if not an:
        r = subprocess.run([exe, "serve", "--https=443", "off"], capture_output=True, text=True, timeout=60,
                           creationflags=0x08000000)
        if r.returncode != 0:
            return {"error": (r.stderr or r.stdout or "unbekannter Fehler").strip()[-400:]}
        return {"ok": True, **tailscale_status()}
    # Beim allerersten Mal ist „Serve“ im Tailscale-Konto noch nicht freigegeben. Dann nennt Tailscale einen Link und
    # WARTET, bis der Nutzer dort „Enable“ klickt. Wir zeigen den Link an und lassen den Befehl im Hintergrund weiter
    # warten – sobald freigegeben ist, geht der Tunnel von selbst an.
    p = subprocess.Popen([exe, "serve", "--bg", "--https=443", f"http://127.0.0.1:{PORT}"], stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, text=True, creationflags=0x08000000)
    ausgabe, link, fertig = [], [None], threading.Event()

    def lesen():
        for zeile in p.stdout:
            ausgabe.append(zeile)
            if "login.tailscale.com" in zeile and not link[0]:
                link[0] = zeile.strip().split()[-1]
                fertig.set()
        fertig.set()
    threading.Thread(target=lesen, daemon=True).start()
    fertig.wait(timeout=45)
    if link[0] and p.poll() is None:
        uhr = threading.Timer(1800, lambda: p.poll() is None and p.kill())   # nach 30 Min. aufgeben
        uhr.daemon = True                                                      # hält Watson beim Beenden nicht auf
        uhr.start()
        return {"freigabe_link": link[0],
                "error": "Einmalig nötig: „Serve“ ist in deinem Tailscale-Konto noch nicht freigegeben. "
                         "Öffne den Link, melde dich an und klicke auf „Enable“ – danach geht der Tunnel von selbst an."}
    try:
        p.wait(timeout=15)
    except subprocess.TimeoutExpired:
        return {"error": "Tailscale antwortet nicht. Ist Tailscale gestartet und angemeldet?"}
    if p.returncode != 0:
        return {"error": "".join(ausgabe).strip()[-400:] or "unbekannter Fehler"}
    return {"ok": True, **tailscale_status()}


# ---------------- Server ----------------
def _wav(audio, rate):
    buf = BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
        w.writeframes((np.clip(audio, -1, 1) * 32767).astype(np.int16).tobytes())
    return buf.getvalue()


class Handler(BaseHTTPRequestHandler):
    server_version = "Watson"

    def log_message(self, *a):          # keine Konsolen-Ausgabe
        pass

    def _antwort(self, code, daten, art="application/json; charset=utf-8", kopf=None):
        body = daten if isinstance(daten, bytes) else json.dumps(daten, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", art)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        for k, v in (kopf or {}).items():
            self.send_header(k, v)
        self.end_headers()
        try:
            self.wfile.write(body)
        except (ConnectionAbortedError, ConnectionResetError, BrokenPipeError):
            pass        # Handy hat die Seite geschlossen oder das Netz gewechselt – normal, kein Fehler

    def _angemeldet(self):
        for teil in (self.headers.get("Cookie") or "").split(";"):
            k, _, v = teil.strip().partition("=")
            if k == "watson_sitzung" and v and SITZUNGEN.get(_h(v), 0) > time.time():
                if self.command == "POST" and _h(v) not in LAPTOP_SITZUNGEN:   # echte Handlung am Handy -> Laptop still
                    _benutzt()                       # (Nachfragen einer offenen Seite im Hintergrund zählen nicht)
                return True
        return False

    def _sitzung_hash(self):
        for teil in (self.headers.get("Cookie") or "").split(";"):
            k, _, v = teil.strip().partition("=")
            if k == "watson_sitzung" and v:
                return _h(v)
        return None

    def _rp_origin(self):
        host = self.headers.get("X-Forwarded-Host") or self.headers.get("Host") or ""
        rp = _rp(host)
        if not rp:
            return None, None
        origin = f"http://{host}" if rp == "localhost" else f"https://{rp}"
        return rp, origin

    def _laptop_eintritt(self):
        """Nur direkt auf diesem Computer (nicht über den Tunnel), Schlüssel gilt einmal und 60 Sekunden."""
        from urllib.parse import parse_qs, urlparse
        t = (parse_qs(urlparse(self.path).query).get("t") or [""])[0]
        host = self.headers.get("Host") or ""
        direkt = not self.headers.get("X-Forwarded-Host") and not self.headers.get("X-Forwarded-For") \
            and host.split(":")[0] in ("127.0.0.1", "localhost")
        with DATEN_SPERRE:
            ablauf = EINTRITTE.pop(_h(t), 0) if t else 0
        if not direkt or ablauf < time.time():
            return self._antwort(403, {"error": "Dieser Link gilt nur einmal, direkt am Laptop."})
        token = secrets.token_urlsafe(32)
        SITZUNGEN[_h(token)] = time.time() + 12 * 3600
        LAPTOP_SITZUNGEN.add(_h(token))
        return self._antwort(302, b"", "text/plain", {"Location": "/?bibel=1",
            "Set-Cookie": f"watson_sitzung={token}; Path=/; Max-Age={12 * 3600}; HttpOnly; Secure; SameSite=Strict"})

    def _neue_sitzung(self):
        token = secrets.token_urlsafe(32)
        SITZUNGEN[_h(token)] = time.time() + 30 * 86400
        _sitzungen_speichern()
        return {"Set-Cookie": f"watson_sitzung={token}; Path=/; Max-Age={30 * 86400}; HttpOnly; Secure; SameSite=Strict"}

    def _passkey(self, pfad, d):
        """Fingerabdruck: einrichten (nur angemeldet) und anmelden."""
        import webauthn
        from webauthn.helpers import base64url_to_bytes, bytes_to_base64url
        from webauthn.helpers.structs import (AuthenticatorSelectionCriteria, PublicKeyCredentialDescriptor,
                                              ResidentKeyRequirement, UserVerificationRequirement)
        rp, origin = self._rp_origin()
        if not rp:
            return self._antwort(400, {"error": "Fingerabdruck geht nur über die sichere Tunnel-Adresse (…ts.net)."})
        eigene = [p for p in _passkeys() if p.get("rp_id") == rp]
        if pfad == "/api/passkey/login_start":
            if not eigene:
                return self._antwort(404, {"error": "Auf diesem Handy ist noch kein Fingerabdruck eingerichtet."})
            opt = webauthn.generate_authentication_options(
                rp_id=rp, user_verification=UserVerificationRequirement.REQUIRED,
                allow_credentials=[PublicKeyCredentialDescriptor(id=base64url_to_bytes(p["id"])) for p in eigene])
            vorgang = secrets.token_urlsafe(16)
            _herausforderung("login:" + vorgang, opt.challenge)
            return self._antwort(200, {"vorgang": vorgang, "optionen": json.loads(webauthn.options_to_json(opt))})
        if pfad == "/api/passkey/login":
            challenge = _herausforderung("login:" + str(d.get("vorgang", "")))
            cred = d.get("credential") or {}
            p = next((x for x in eigene if x["id"] == cred.get("id")), None)
            if not challenge or not p:
                return self._antwort(401, {"error": "Anmeldung abgelaufen oder unbekanntes Handy. Bitte nochmal."})
            try:
                v = webauthn.verify_authentication_response(
                    credential=cred, expected_challenge=challenge, expected_rp_id=rp, expected_origin=origin,
                    credential_public_key=base64url_to_bytes(p["schluessel"]),
                    credential_current_sign_count=p.get("zaehler", 0), require_user_verification=True)
            except Exception as e:
                _fehlversuch()
                return self._antwort(401, {"error": f"Fingerabdruck-Anmeldung abgelehnt ({str(e)[:80]})."})
            alle = _passkeys()
            for x in alle:
                if x["id"] == p["id"]:
                    x["zaehler"], x["zuletzt"] = v.new_sign_count, time.strftime("%d.%m.%Y %H:%M")
            _passkeys_speichern(alle)
            FEHLVERSUCHE.update(anzahl=0, sperren=0)
            return self._antwort(200, {"ok": True}, kopf=self._neue_sitzung())
        # --- ab hier nur für angemeldete Nutzer (Einrichten eines neuen Fingerabdrucks) ---
        if not self._angemeldet():
            return self._antwort(401, {"error": "Bitte zuerst mit deiner PIN anmelden."})
        if pfad == "/api/passkey/bestaetigen_start":
            if not eigene:
                return self._antwort(404, {"error": "Auf diesem Handy ist noch kein Fingerabdruck eingerichtet. Richte ihn zuerst unter Sicherheit ein."})
            opt = webauthn.generate_authentication_options(
                rp_id=rp, user_verification=UserVerificationRequirement.REQUIRED,
                allow_credentials=[PublicKeyCredentialDescriptor(id=base64url_to_bytes(p["id"])) for p in eigene])
            _herausforderung("best:" + (self._sitzung_hash() or ""), opt.challenge)
            return self._antwort(200, {"optionen": json.loads(webauthn.options_to_json(opt))})
        if pfad == "/api/passkey/bestaetigen":
            sh = self._sitzung_hash() or ""
            challenge = _herausforderung("best:" + sh)
            cred = d.get("credential") or {}
            p = next((x for x in eigene if x["id"] == cred.get("id")), None)
            if not challenge or not p:
                return self._antwort(401, {"error": "Bestätigung abgelaufen. Bitte nochmal."})
            try:
                v = webauthn.verify_authentication_response(
                    credential=cred, expected_challenge=challenge, expected_rp_id=rp, expected_origin=origin,
                    credential_public_key=base64url_to_bytes(p["schluessel"]),
                    credential_current_sign_count=p.get("zaehler", 0), require_user_verification=True)
            except Exception as e:
                _fehlversuch()
                return self._antwort(401, {"error": f"Bestätigung abgelehnt ({str(e)[:80]})."})
            alle = _passkeys()
            for x in alle:
                if x["id"] == p["id"]:
                    x["zaehler"], x["zuletzt"] = v.new_sign_count, time.strftime("%d.%m.%Y %H:%M")
            _passkeys_speichern(alle)
            ERHOEHT[sh] = time.time() + ERHOEHT_SEKUNDEN
            return self._antwort(200, {"ok": True, "sekunden": ERHOEHT_SEKUNDEN})
        if pfad in ("/api/passkey/einrichten_start", "/api/passkey/einrichten") and eigene and not self._erhoeht():
            return self._antwort(403, {"error": "Ein weiteres Gerät darf nur hinzufügen, wer sich vorher mit einem schon "
                                                "eingerichteten Fingerabdruck bestätigt hat.", "bestaetigen": True})
        if pfad == "/api/passkey/einrichten_start":
            opt = webauthn.generate_registration_options(
                rp_id=rp, rp_name=H["name"](), user_name=H["name"]() + "-Nutzer", user_id=b"watson-nutzer-1",
                user_display_name=H["name"]() + " auf dem Handy",
                authenticator_selection=AuthenticatorSelectionCriteria(
                    user_verification=UserVerificationRequirement.REQUIRED,
                    resident_key=ResidentKeyRequirement.PREFERRED),
                exclude_credentials=[PublicKeyCredentialDescriptor(id=base64url_to_bytes(p["id"])) for p in eigene])
            _herausforderung("reg:" + (self._sitzung_hash() or ""), opt.challenge)
            return self._antwort(200, {"optionen": json.loads(webauthn.options_to_json(opt))})
        if pfad == "/api/passkey/einrichten":
            challenge = _herausforderung("reg:" + (self._sitzung_hash() or ""))
            if not challenge:
                return self._antwort(400, {"error": "Einrichtung abgelaufen. Bitte nochmal starten."})
            try:
                v = webauthn.verify_registration_response(
                    credential=d.get("credential") or {}, expected_challenge=challenge, expected_rp_id=rp,
                    expected_origin=origin, require_user_verification=True)
            except Exception as e:
                return self._antwort(400, {"error": f"Einrichtung fehlgeschlagen ({str(e)[:100]})."})
            alle = _passkeys()
            alle.append({"id": bytes_to_base64url(v.credential_id), "schluessel": bytes_to_base64url(v.credential_public_key),
                         "zaehler": v.sign_count, "name": str(d.get("name") or "Mein Handy")[:40],
                         "datum": time.strftime("%d.%m.%Y %H:%M"), "zuletzt": "", "rp_id": rp})
            _passkeys_speichern(alle)
            sicherheit_log(f"Neuer Fingerabdruck eingerichtet ({str(d.get('name') or 'Mein Handy')[:40]})")
            return self._antwort(200, {"ok": True})
        return self._antwort(404, {"error": "Nicht gefunden"})

    def _json(self):
        n = min(int(self.headers.get("Content-Length") or 0), 200_000)
        if "json" not in (self.headers.get("Content-Type") or "").lower():   # nur echte JSON-Anfragen (Schutz gegen Formulare fremder Seiten)
            self.rfile.read(n)
            return {}
        try:
            return json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            return {}

    def do_GET(self):
        pfad = self.path.split("?")[0]
        if pfad in ("/", "/index.html"):
            return self._antwort(200, (HIER / "handy.html").read_bytes().replace(b"__SEITENSTAND__", seitenstand().encode()),
                                 "text/html; charset=utf-8")
        if pfad == "/manifest.json":
            return self._antwort(200, {"name": H["name"](), "short_name": H["name"](), "start_url": "/",
                                       "display": "standalone", "background_color": "#000000", "theme_color": "#000000",
                                       "icons": [{"src": "/logo.png", "sizes": "512x512", "type": "image/png"}]},
                                 "application/manifest+json")
        if pfad == "/sw.js":                        # Offline-Lesen (22.12.2026): Seite aus dem Speicher, wenn der Laptop aus ist
            return self._antwort(200, SW_JS.encode("utf-8"), "text/javascript; charset=utf-8", {"Cache-Control": "no-cache"})
        if pfad == "/markdown.js":
            return self._antwort(200, (HIER / "markdown.js").read_bytes(), "text/javascript; charset=utf-8")
        if pfad in ("/finanzen.js", "/pruefen.js", "/notaus.js"):
            return self._antwort(200, (HIER / pfad[1:]).read_bytes(), "text/javascript; charset=utf-8")
        if pfad == "/i18n.js":
            return self._antwort(200, (HIER / "i18n.js").read_bytes(), "text/javascript; charset=utf-8")
        if pfad == "/logo.png":
            return self._antwort(200, (HIER / "assets" / "watson-logo.png").read_bytes(), "image/png",
                                 {"Cache-Control": "max-age=86400"})
        if pfad == "/laptop":                       # Bibel-Fenster am Laptop: einmaliger Schlüssel statt PIN
            return self._laptop_eintritt()
        if pfad == "/api/status":
            rp, _ = self._rp_origin()
            return self._antwort(200, {"angemeldet": self._angemeldet(), "pin_gesetzt": pin_gesetzt(), "passwort": ist_passwort(),
                                       "name": H["name"](), "fingerabdruck_moeglich": bool(rp), "hoeren_laptop": _parakeet_an(),
                                       "ui_sprache": (H["config_laden"]().get("ui_sprache") if "config_laden" in H else None) or "de",
                                       "erst_pin_moeglich": (not pin_gesetzt()) and _ueber_tunnel(
                                           self.headers.get("X-Forwarded-Host") or self.headers.get("Host")),
                                       "fingerabdruck_eingerichtet": any(p.get("rp_id") == rp for p in _passkeys())})
        if not self._angemeldet():
            return self._antwort(401, {"error": "Bitte zuerst mit deiner PIN anmelden."})
        if pfad == "/api/video/datei":
            return self._video_datei()
        if pfad == "/api/pp/datei":
            return self._pp_datei()
        if pfad == "/api/handy/steuer":
            return self._steuer_holen()
        if pfad == "/api/fragen":
            return self._antwort(200, {"fragen": H["offene_fragen"]()})
        if pfad == "/api/lebenszeichen":               # was Walter gerade wirklich tut (lebenszeichen.py)
            z = H["api"].lebenszeichen()
            z["notaus"] = H["api"].notaus_stand()
            z["fragen"] = len(H["offene_fragen"]())
            z["seite"] = seitenstand()                  # neuer als die offene Seite? -> sie erneuert sich selbst
            return self._antwort(200, z)
        if pfad == "/api/saetze":                      # Satz für Satz: nur die Sätze der eigenen Handy-Frage
            from urllib.parse import parse_qs, urlparse
            q = parse_qs(urlparse(self.path).query)
            try:
                ab = int(q.get("ab", ["0"])[0])
            except ValueError:
                ab = 0
            return self._antwort(200, H["api"].saetze_holen("handy-" + q.get("id", [""])[0][:80], ab))
        if pfad == "/api/meldungen":
            from urllib.parse import parse_qs, urlparse
            try:
                seit = float(parse_qs(urlparse(self.path).query).get("seit", ["0"])[0])
            except ValueError:
                seit = 0.0
            return self._antwort(200, {"meldungen": [m for m in MELDUNGEN if m["zeit"] > seit], "jetzt": time.time()})
        if pfad.startswith("/api/stimme/"):
            import stimmtraining
            if pfad == "/api/stimme/status":
                return self._antwort(200, stimmtraining.status())
            if pfad == "/api/stimme/satz":
                return self._antwort(200, stimmtraining.satz(self._nr()))
            if pfad == "/api/stimme/audio":
                daten = stimmtraining.audio(self._nr())
                if daten is None:
                    return self._antwort(404, {"error": "Noch keine Aufnahme."})
                return self._antwort(200, daten, "audio/wav")
        return self._antwort(404, {"error": "Nicht gefunden"})

    # Was das Handy darf (bewusst begrenzt: keine Schlüssel, kein Tresor, keine Vertrauensstufe)
    HANDY_EINSTELLUNGEN = ("model", "piper_voice", "tts_engine", "voice", "rangliste", "spracherkennung_handy", "notaus_knopf")

    def _handy_aktion(self, aktion, d):
        api = H["api"]
        if aktion == "einstellungen":
            cfg = api.get_config()
            return {**{k: cfg.get(k) for k in self.HANDY_EINSTELLUNGEN},
                    "assistent": (cfg.get("charakter") or {}).get("name") or "Watson"}
        if aktion == "notaus":                          # alles anhalten / weiterarbeiten (notaus.py)
            return api.notaus_ziehen("Handy") if d.get("an") else api.notaus_weiter("Handy")
        if aktion == "name_setzen":                     # Name des Assistenten (25.12.2026, Wunsch des Nutzers)
            roh = str(d.get("name") or "").strip(" ")
            neu = re.sub(r" +", " ", roh)
            if not re.fullmatch(r"[^\W\d_][\w .'’-]{0,29}", neu) or re.search(r"[\r\n\t]", neu):
                return {"error": "Bitte einen Namen mit höchstens 30 Zeichen eingeben, der mit einem Buchstaben beginnt."}
            api.save_config({"charakter": {"name": neu}})
            return {"ok": True, "name": neu}
        if aktion == "einstellungen_setzen":
            teil = {k: d[k] for k in self.HANDY_EINSTELLUNGEN if k in d}
            if "notaus_knopf" in teil:
                teil["notaus_knopf"] = bool(teil["notaus_knopf"])
            if "voice" in teil:
                teil["voice"] = bool(teil["voice"])
            if "spracherkennung_handy" in teil:
                teil["spracherkennung_handy"] = "handy" if teil["spracherkennung_handy"] == "handy" else "laptop"
            if "rangliste" in teil:                     # Ersatz-Rangliste vom Handy (Wunsch des Nutzers, 22.12.2026)
                rl = teil["rangliste"] if isinstance(teil["rangliste"], list) else []
                teil["rangliste"] = [{"rang": i + 1, "model": str(r.get("model") or "")[:120]}
                                     for i, r in enumerate(rl[:20]) if isinstance(r, dict) and r.get("model")]
            api.save_config(teil)
            return {"ok": True}
        if aktion.startswith("hoeren_"):                # Spracherkennung auf dem Laptop (parakeet.py)
            import parakeet
            if aktion == "hoeren_bereit":
                if _parakeet_an():
                    parakeet.vorwaermen()
                return {"ok": True}
            if aktion == "hoeren_lernen":
                parakeet.lernen(d.get("roh"), d.get("gesendet"))
                return {"ok": True}
            if aktion == "hoeren_vergessen":
                parakeet.vergessen(d.get("falsch"))
            if aktion == "hoeren_laden":
                _hoeren_laden()
            return {"bereit": parakeet.bereit(), "an": _parakeet_an(), "woerter": parakeet.woerter(), **HOEREN}
        if aktion == "sicherung_status":                # tägliche Sicherung nach OneDrive (sicherung.py)
            return api.backup_status()
        if aktion == "sicherung_jetzt":
            return api.backup_now()
        if aktion == "lokal_status":                    # eigenes Gehirn: wie gut gemessen, geladen, zuerst an/aus
            return api.lokal_status()
        if aktion == "lokal_zuerst":
            api.save_config({"lokal_zuerst": bool(d.get("an"))})
            return {"ok": True}
        if aktion == "lokal_messen":
            return api.lokal_messen()
        if aktion == "gehirne":
            m = api.get_models()
            if isinstance(m, dict):
                return m
            return {"gehirne": [{"id": x.get("id"), "name": x.get("name"), "free": x.get("free")} for x in m]}
        if aktion.startswith("pp_"):            # PowerPoint (praesentation.py)
            import praesentation
            if aktion == "pp_liste":
                return praesentation.uebersicht(bool(d.get("frisch")))
            if aktion == "pp_neu":
                return praesentation.starten(str(d.get("inhalt") or "")[:200000], str(d.get("vorlage") or ""), str(d.get("wunsch") or ""),
                                             str(d.get("lektion") or ""), quelle=str(d.get("quelle") or ""), lebendig=d.get("lebendig") is not False)
            if aktion == "pp_loeschen":
                return praesentation.loeschen(str(d.get("datei") or ""))
        if aktion.startswith("schule_"):
            import schule
            if aktion == "schule_lektionen":
                return schule.lektionen()
            if aktion == "schule_neu":
                return schule.lektion_starten(str(d.get("eingabe") or ""), str(d.get("zielgruppe") or "Erwachsene in der Bibelschule"),
                                              int(d.get("dauer") or 60))
            if aktion == "schule_datei":
                return schule.datei(str(d.get("id") or ""), str(d.get("art") or ""))
            if aktion == "schule_omega":
                import omega
                return omega.liste(str(d.get("stand") or "offen"))
            if aktion == "schule_omega_entscheiden":
                import omega
                return omega.entscheiden(str(d.get("schluessel") or ""), bool(d.get("annehmen")), d.get("text"))
            if aktion == "schule_nacht":
                try:
                    st = json.loads((Path(os.environ.get("LOCALAPPDATA", ".")) / "Watson" / "nacht_uebersetzen.json").read_text(encoding="utf-8"))
                except Exception:
                    st = {}
                st.pop("omega_fertig", None)
                return st
            if aktion == "schule_laden":
                return schule.lektion_laden(str(d.get("id") or ""))
            if aktion == "schule_speichern":
                return schule.lektion_speichern(str(d.get("id") or ""), d.get("lektion"))
            if aktion == "schule_aendern":
                return schule.aendern_starten(str(d.get("id") or ""), str(d.get("wunsch") or ""))
            if aktion == "schule_loeschen":
                return schule.lektion_loeschen(str(d.get("id") or ""))
            if aktion == "schule_plaene":
                return {"plaene": schule.plaene()}
            if aktion == "schule_plan_start":
                return schule.plan_starten(str(d.get("plan") or ""))
            if aktion == "schule_plan_ende":
                return schule.plan_beenden(str(d.get("plan") or ""))
            if aktion == "schule_plan_haken":
                return schule.plan_haken(str(d.get("plan") or ""), int(d.get("tag") or 0), bool(d.get("fertig")))
            if aktion == "schule_plan_druck":
                return schule.plan_html(str(d.get("plan") or ""))
            return {"error": "Unbekannte Aktion."}
        if aktion.startswith("bibel_"):                 # Bibel-Leser (Wählregister Buch -> Kapitel -> Vers)
            import bibel
            hat_walter = bibel.WALTER_ORDNER.is_dir() and any(bibel.WALTER_ORDNER.glob("*.txt"))
            ue = d.get("uebersetzung") if d.get("uebersetzung") in bibel.TITEL else ("walter" if hat_walter else bibel.STANDARD)
            if ue == "walter" and not hat_walter:
                ue = bibel.STANDARD
            if aktion == "bibel_offline":             # ganze Bibel fürs Handy (Lesen ohne Laptop)
                return {"uebersetzung": ue, "titel": bibel.TITEL.get(ue, ue), "buecher": bibel.inhalt(ue),
                        "verse": [[v["buch"], v["kapitel"], v["vers"], v["text"]] for v in bibel.laden(uebersetzung=ue)],
                        "jesus": {f"{b['code']} {k + 1}": bibel.jesusworte(b["code"], k + 1, ue)
                                  for b in bibel.inhalt(ue) if b["code"] in JESUS_BUECHER for k in range(len(b["verse"]))}}
            if aktion == "bibel_inhalt":
                return {"buecher": bibel.inhalt(ue), "uebersetzung": ue,
                        "fassungen": [[k, v] for k, v in bibel.TITEL.items()
                                      if k != "walter" or hat_walter]}
            if aktion == "bibel_kapitel":
                code = str(d.get("code") or "")
                if code not in bibel.BUCHNAME:
                    return {"error": "Unbekanntes Buch."}
                return {"code": code, "name": bibel.BUCHNAME[code], "kapitel": int(d.get("kapitel") or 1),
                        "verse": bibel.kapitel(code, int(d.get("kapitel") or 1), ue), "uebersetzung": ue,
                        "markierungen": bibel.markierungen(code, int(d.get("kapitel") or 1), ue=ue),
                        "notizen": bibel.notizen(code, int(d.get("kapitel") or 1), ue=ue),
                        "jesus": bibel.jesusworte(code, int(d.get("kapitel") or 1), ue)}
            if aktion == "bibel_querverweise":
                return {"verweise": bibel.querverweise(str(d.get("code") or ""), int(d.get("kapitel") or 1),
                                                       int(d.get("vers") or 1), ue)}
            if aktion == "bibel_parallel":
                return bibel.parallel(str(d.get("code") or ""), int(d.get("kapitel") or 1), ue,
                                      [u for u in ("walter", "menge", "luther") if u != "walter" or hat_walter])
            if aktion == "bibel_grundtext":
                return bibel.grundtext(str(d.get("code") or ""), int(d.get("kapitel") or 1), int(d.get("vers") or 1), ue)
            if aktion == "bibel_lexikon":
                return bibel.lexikon(str(d.get("strong") or ""), ue, int(d.get("anzahl") or 60))
            if aktion in ("bibel_hintergrund", "bibel_warum", "bibel_eintrag", "bibel_lexsuche", "bibel_zeitleiste", "bibel_karte"):
                import bibliothek
                if aktion == "bibel_zeitleiste":
                    return {"ereignisse": bibliothek.zeitleiste(ue)}
                if aktion == "bibel_karte":
                    return bibliothek.karte()
                if aktion in ("bibel_hintergrund", "bibel_warum"):
                    import bibel_warum
                    c, k, v = str(d.get("code") or ""), int(d.get("kapitel") or 1), int(d.get("vers") or 1)
                    if aktion == "bibel_warum":
                        return bibel_warum.starten(c, k, v, ue) if d.get("starten") else bibel_warum.stand(c, k, v, ue)
                    return {**bibliothek.hintergrund(c, k, v, ue), "warum": bibel_warum.stand(c, k, v, ue)}
                if aktion == "bibel_eintrag":
                    return bibliothek.eintrag(str(d.get("art") or ""), str(d.get("id") or ""), ue)
                return {"treffer": bibliothek.suche(str(d.get("text") or ""))}
            if aktion == "bibel_notiz":
                try:
                    return {"notizen": bibel.notiz_setzen(str(d.get("code") or ""), int(d.get("kapitel") or 1),
                                                          int(d.get("vers") or 1), str(d.get("text") or ""), ue=ue)}
                except (ValueError, TypeError) as e:
                    return {"error": str(e)}
            if aktion == "bibel_register":
                return {"markierungen": bibel.register(ue)}
            if aktion == "bibel_markieren":
                try:
                    w = d.get("w")
                    return {"markierungen": bibel.markieren(str(d.get("code") or ""), d.get("kapitel") or 1,
                                                            d.get("vers") or 1, d.get("farbe") or None,
                                                            w=w if isinstance(w, list) and len(w) == 2 else None, ue=ue)}
                except (ValueError, TypeError) as e:
                    return {"error": str(e)}
            if aktion == "bibel_volltext":
                return bibel.volltext(str(d.get("text") or ""), ue, str(d.get("bereich") or ""))
            if aktion == "bibel_themen":
                return {"themen": bibel.themen_suche(str(d.get("text") or ""))}
            if aktion == "bibel_thema":
                return bibel.thema(str(d.get("id") or ""), ue)
            if aktion == "bibel_springen":
                return bibel.springen(str(d.get("text") or "")) or {"error": "Diese Stelle kenne ich nicht."}
        if aktion == "gespraeche":
            return {"gespraeche": api.list_chats()}
        if aktion == "gespraech":
            return {"nachrichten": [x for x in api.load_chat(int(d.get("id", 0))) if x.get("role") in ("user", "assistant")]}
        if aktion == "gespraech_kuerzen":      # eigene Nachricht bearbeiten: sie und alles danach löschen
            return api.chat_kuerzen(d.get("chat_id"), d.get("msg_id") or None, str(d.get("text", ""))[:8000])
        if aktion == "gespraech_loeschen":
            return api.delete_chat(int(d.get("id", 0)))
        if aktion == "ablaeufe":
            return api.n8n_status()
        if aktion == "ablauf_starten":
            pfade_ok = [a.get("pfad") for a in (api.n8n_status().get("ablaeufe") or [])]
            if d.get("pfad") not in pfade_ok:
                return {"error": "Diesen Ablauf gibt es nicht."}
            return api.n8n_test(d["pfad"])
        if aktion == "termine":
            return api.kalender_termine(int(d.get("tage", 7)))
        if aktion == "merkzettel":
            return api.facts()
        if aktion == "merkzettel_neu":
            t = str(d.get("text", "")).strip()[:500]
            return api.add_fact(t) if t else {"error": "Leerer Eintrag."}
        if aktion == "merkzettel_loeschen":
            return api.delete_fact(int(d.get("id", 0)))
        if aktion == "rezepte":
            return api.rezepte_liste()
        if aktion == "wissen":
            r = api.wissen_liste()
            try:
                import wachstum
                r["interessen"] = wachstum.interessen()
            except Exception:
                r["interessen"] = []
            return r
        if aktion == "selbst_liste":                    # Selbst-Verbesserung: was Walter nachts geändert hat
            return api.selbst_liste()
        if aktion == "selbst_rueckgaengig":
            sicherheit_log(f"Verbesserung {int(d.get('nr', 0))}: rückgängig (vom Handy)")
            return api.selbst_rueckgaengig(int(d.get("nr", 0)))
        if aktion in ("selbst_erlauben", "selbst_ablehnen"):
            if aktion == "selbst_erlauben" and not self._erhoeht():
                return {"error": "Diese Verbesserung berührt deinen Schutz – bitte mit Fingerabdruck bestätigen.",
                        "bestaetigen": True}
            sicherheit_log(f"Verbesserung {int(d.get('nr', 0))}: {'Ja' if aktion == 'selbst_erlauben' else 'Nein'} (vom Handy)")
            return (api.selbst_erlauben if aktion == "selbst_erlauben" else api.selbst_ablehnen)(int(d.get("nr", 0)))
        if aktion == "auftrag_abbrechen":
            api.auftrag_abbrechen(str(d.get("id", ""))[:20])
            return {"ok": True}
        if aktion == "werkzeuge":
            st = api.mcp_status()
            return {"anzahl": st.get("count", 0), "server": [{"name": x["name"], "ok": x["ok"], "fehler": x.get("error"),
                                                             "werkzeuge": len(x.get("tools") or [])} for x in st.get("servers", [])]}
        if aktion == "pruefen":
            return api.pruefen(str(d.get("was") or "")[:20], d)
        if aktion == "finanzen":
            return api.finanzen(str(d.get("was") or "")[:20], d)
        if aktion == "verbinden_liste":
            return api.verbinden_liste()
        if aktion == "verbinden_anmelden":      # hier=True: Anmeldung am Handy, sonst geht das Fenster am Laptop auf
            return api.verbinden_anmelden(str(d.get("id") or "")[:40], d.get("hier") is True)
        if aktion == "verbinden_adresse":
            return api.verbinden_adresse(str(d.get("id") or "")[:40], str(d.get("adresse") or "")[:8000])
        if aktion == "verbinden_google":
            return api.verbinden_google(str(d.get("kennung") or "")[:4000], str(d.get("schluessel") or "")[:300])
        if aktion == "verbinden_trennen":
            return api.verbinden_trennen(str(d.get("id") or "")[:40])
        if aktion == "werkzeug_suchen":
            begriff = str(d.get("begriff", "")).strip()[:100]
            if not begriff:
                return {"error": "Gib ein Wort ein, was Watson können soll."}
            return api.mcp_suchen(begriff, d.get("weiter") or None)
        if aktion.startswith("video_"):
            return self._video_aktion(aktion, d)
        if aktion == "innen":            # Bereich „Wachstum“: alles, was in Watson passiert (ohne Geheimnisse)
            import herzschlag, wartung
            hs = herzschlag.status()
            cg = api.chatgpt_status()
            rep = [{"id": v["id"], "datum": v["datum"], "datei": v["datei"], "fehler": v["fehler"][:300],
                    "erklaerung": v.get("erklaerung", "")[:400], "ja": wartung.zustimmung(v)[0], "von": wartung.zustimmung(v)[1],
                    "herkunft": v.get("herkunft", "Fehler-Sammler"),
                    "ober": {k: (v.get("oberpruefung") or {}).get(k) for k in ("wer", "urteil")}} for v in wartung._laden()["vorschlaege"]
                   if v["status"] == "vorgeschlagen"][-10:]
            return {"herz": {"an": hs["an"], "minuten": hs["minuten"], "letzter": hs["letzter"], "updates": hs.get("updates"),
                             "nachts": hs.get("nachts_gesammelt")},
                    "chatgpt": {k: cg.get(k) for k in ("angemeldet", "an", "modell", "zustand", "pause_bis", "email")},
                    "meinungen": api.meinungen_liste(), "fehler": api.fehler_liste(), "reparaturen": rep,
                    "wachstum": api.wachstum_status() if hasattr(api, "wachstum_status") else {},
                    "ideen": api.ideen_liste()}
        if aktion.startswith("kg_"):     # Kundengespräche (kundengespraech.py)
            import kundengespraech as kg
            kid = str(d.get("id") or "")
            try:
                if aktion == "kg_liste":
                    return kg.liste()
                if aktion == "kg_neu":
                    return kg.neu(d.get("titel"), d.get("art"), d.get("einverstanden"), kid or None)
                if aktion == "kg_fertig":
                    return kg.fertig(kid, d.get("stuecke"))
                if aktion == "kg_zeigen":
                    return kg.zeigen(kid)
                if aktion == "kg_nochmal":
                    return kg.nochmal(kid)
                if aktion == "kg_loeschen":
                    return kg.loeschen(kid)
            except ValueError as e:
                return {"error": str(e)}
        if aktion.startswith("cw_"):     # Code-Werkstatt: Projekte und n8n-Abläufe (codewerkstatt.py)
            import codewerkstatt as cw
            if aktion == "cw_uebersicht":
                return {**cw.uebersicht(), "ablaeufe": H["config_laden"]().get("ablaeufe") or []}
            nr = int(d.get("nr") or 0)
            if aktion == "cw_aufgabe":
                return cw.aufgabe(nr)
            if aktion == "cw_unterschied":
                return cw.unterschied(nr, str(d.get("datei", ""))[:400])
            if aktion == "cw_vorschau":
                return cw.vorschau(nr, str(d.get("datei", ""))[:400])
            if aktion == "cw_projekt_zeigen":
                return cw.projekt_zeigen(str(d.get("projekt", ""))[:100], bool(d.get("an")))
            if aktion == "cw_anhalten":
                return cw.anhalten(nr)
            # Ab hier arbeitet eine KI am Laptop oder ein Projekt ändert sich -> frischer Fingerabdruck (gilt 5 Minuten)
            if not self._erhoeht():
                return {"error": "Bitte mit Fingerabdruck bestätigen.", "bestaetigen": True}
            if aktion == "cw_starten":
                return cw.starten(str(d.get("projekt", ""))[:100], d.get("text"), str(d.get("ki", ""))[:40], d.get("name"))
            if aktion == "cw_schreiben":
                return cw.schreiben(nr, d.get("text"), str(d.get("ki") or "")[:40])
            if aktion == "cw_projekt_loeschen":
                sicherheit_log("Code-Werkstatt: Projekt in den Papierkorb (vom Handy)")
                return cw.projekt_loeschen(str(d.get("projekt", ""))[:100])
            if aktion == "cw_projekt_zurueck":
                return cw.projekt_zurueck(str(d.get("id", ""))[:140])
            if aktion in ("cw_uebernehmen", "cw_rueckgaengig", "cw_loeschen"):
                sicherheit_log(f"Code-Werkstatt: {aktion[3:]} Aufgabe {nr} (vom Handy)")
                return cw.uebernehmen(nr, bool(d.get("trotzdem"))) if aktion == "cw_uebernehmen" else \
                    cw.rueckgaengig(nr) if aktion == "cw_rueckgaengig" else cw.loeschen(nr)
        if aktion.startswith("wacht_"):  # Gehirn-Wacht: lokales Gehirn für diesen Laptop (gehirn_wacht.py)
            import gehirn_wacht
            if aktion == "wacht_jetzt" and gehirn_wacht.passt() and not gehirn_wacht.stand()["laeuft"]:
                threading.Thread(target=gehirn_wacht.runde, daemon=True).start()
                return {"ok": True}
            return gehirn_wacht.stand()
        if aktion.startswith("ki_"):     # KI-Test: Ranglisten der kostenlosen KIs (ki_test.py)
            import ki_test
            if aktion == "ki_stand":
                return ki_test.stand()
            if aktion == "ki_fest":
                return ki_test.fest_setzen(str(d.get("liste", "")), str(d.get("modell") or "")[:120] or None)
            if aktion == "ki_sperren":
                return ki_test.sperren(str(d.get("modell", ""))[:120], bool(d.get("an")))
            if aktion == "ki_jetzt":
                if not ki_test.stand()["laeuft"]:
                    threading.Thread(target=ki_test.runde, daemon=True).start()
                return {"ok": True}
        if aktion == "idee_bewerten":   # Urteil zu einer Idee (Werkstatt-Wunsch = nur aufschreiben, baut nichts ein)
            return api.idee_bewerten(int(d.get("id", 0)), str(d.get("urteil", "")), str(d.get("notiz", ""))[:400])
        if aktion == "wachstum_loeschen":
            nr = d.get("nr")
            return api.wachstum_loeschen(str(d.get("buch", ""))[:20], None if nr is None else int(nr))
        if aktion == "herz_jetzt":
            return api.herzschlag_jetzt()
        if aktion == "updates_jetzt":
            return api.updates_jetzt()
        if aktion == "chatgpt_an":
            return api.chatgpt_setzen(bool(d.get("an")))
        if aktion == "fehler_erklaeren":
            return api.fehler_erklaeren(int(d.get("id", 0)), str(d.get("text", ""))[:800])
        if aktion == "reparatur":
            ja = bool(d.get("ja"))
            if ja and not self._erhoeht():
                return {"error": "Eine Reparatur ändert Watsons Programm. Bitte zuerst unter Menü → Sicherheit mit "
                                 "Fingerabdruck bestätigen, dann noch einmal Ja drücken.", "bestaetigen": True}
            sicherheit_log(f"Reparatur {int(d.get('id', 0))}: {'Ja' if ja else 'Nein'} (vom Handy)")
            return api.reparatur_anwenden(int(d.get("id", 0))) if ja else api.reparatur_ablehnen(int(d.get("id", 0)))
        if aktion == "werkzeug_wuensche":
            return api.werkzeug_wuensche()
        if aktion == "werkzeug_antwort":
            ja = bool(d.get("ja"))
            if ja and not self._erhoeht():
                return {"error": "Ein neues Werkzeug startet fremde Programme auf deinem Laptop. Bitte zuerst unter "
                                 "Menü → Sicherheit mit Fingerabdruck bestätigen, dann noch einmal Ja drücken.",
                        "bestaetigen": True}
            sicherheit_log(f"Werkzeug-Wunsch {int(d.get('id', 0))}: {'Ja' if ja else 'Nein'} (vom Handy)")
            return api.werkzeug_antwort(int(d.get("id", 0)), ja)
        if aktion == "werkzeug_einstecken":
            if not self._erhoeht():
                return {"error": "Ein neues Werkzeug startet fremde Programme auf deinem Laptop. Bitte zuerst unter "
                                 "Menü → Sicherheit mit Fingerabdruck bestätigen, dann noch einmal einstecken.",
                        "bestaetigen": True}
            sicherheit_log(f"Werkzeug eingesteckt: {str(d.get('id', ''))[:120]} (vom Handy)")
            return api.mcp_einstecken(str(d.get("id", ""))[:200])
        return {"error": "Unbekannte Aktion."}

    def _erhoeht(self):
        sh = self._sitzung_hash()
        return bool(sh) and ERHOEHT.get(sh, 0) > time.time()

    def _heikel(self, aktion, d):
        """Schlüssel, Tresor, Vertrauensstufe, Passwort: nur mit frischer Fingerabdruck-Bestätigung."""
        api = H["api"]
        if aktion == "sicherheit":      # Übersicht darf jeder Angemeldete sehen (ohne Geheimnisse)
            sh = self._sitzung_hash()
            rp, _ = self._rp_origin()
            return {"bestaetigt_bis": max(0, int(ERHOEHT.get(sh, 0) - time.time())), "passwort": ist_passwort(),
                    "fingerabdruecke": [p.get("name") for p in _passkeys() if p.get("rp_id") == rp],
                    "fingerabdruck_moeglich": bool(rp), "protokoll": sicherheit_log_lesen(),
                    "use_system": bool(H["config_laden"]().get("use_system")),
                    "waechter": bool(H["config_laden"]().get("waechter", True)),
                    "datenschutz": H["config_laden"]().get("datenschutz", True) is not False,
                    "zweistufe": zweistufe.art(), "ersatz_uebrig": zweistufe.ersatz_uebrig(),
                    "mail_adresse": zweistufe.mail_maskiert(_mail_adresse())}
        if not self._erhoeht():
            return {"error": "Bitte zuerst mit Fingerabdruck oder Gesicht bestätigen.", "bestaetigen": True}
        if aktion == "schluessel":
            return {"schluessel": api.keys_list()}
        if aktion == "schluessel_setzen":
            cfg = H["config_laden"]()
            kennung = re.sub(r"[^a-z0-9_]", "", str(d.get("id") or "").lower())[:64]
            name = str(d.get("name") or "").strip()[:60]
            wert = str(d.get("wert") or "").strip()
            if not wert:
                return {"error": "Bitte einen Schlüssel eingeben."}
            if len(wert) > 4000:
                return {"error": "Der Schlüssel ist zu lang."}
            if not kennung:
                kennung = ("eigen_" + re.sub(r"[^a-z0-9]", "", name.lower())[:20]) if name else f"eigen_{int(time.time())}"
            if kennung.startswith(("handy_", "verb_")):
                return {"error": "Diesen Eintrag kann man hier nicht ändern."}
            neu = not tresor.vorhanden(kennung)
            tresor.speichern(kennung, wert)
            liste = [x for x in cfg.get("schluessel", []) if x.get("id") != kennung]
            liste.append({"id": kennung, "name": (name or tresor.BEKANNT.get(kennung, kennung))[:60],
                          "geaendert": time.strftime("%d.%m.%Y")})
            cfg["schluessel"] = liste
            H["config_speichern"](cfg)
            sicherheit_log(f"Schlüssel „{kennung}“ {'eingetragen' if neu else 'geändert'} (vom Handy)")
            return {"ok": True}
        if aktion == "schluessel_loeschen":
            kennung = str(d.get("id") or "")
            cfg = H["config_laden"]()
            if kennung not in H["schluessel_ids"](cfg):
                return {"error": "Unbekannter Schlüssel."}
            tresor.loeschen(kennung)
            if kennung not in tresor.BEKANNT:
                cfg["schluessel"] = [x for x in cfg.get("schluessel", []) if x.get("id") != kennung]
                H["config_speichern"](cfg)
            sicherheit_log(f"Schlüssel „{kennung}“ gelöscht (vom Handy)")
            return {"ok": True}
        if aktion == "system_setzen":
            an = bool(d.get("an"))
            api.save_config({"use_system": an})
            sicherheit_log(f"System-Werkzeuge (Auskunft + PowerShell) {'ERLAUBT' if an else 'ausgeschaltet'} (vom Handy)")
            return {"ok": True, "an": an}
        if aktion == "schutz_setzen":               # Wächter / Datenschutz (25.12.2026, Wunsch des Nutzers)
            namen = {"waechter": "Wächter (eigenes Claude/ChatGPT)", "datenschutz": "Datenschutz (alle Gehirne und Dokumente)"}
            was, an = d.get("was"), bool(d.get("an"))
            if was not in namen:
                return {"error": "Diesen Schalter gibt es nicht."}
            api.save_config({was: an})
            sicherheit_log(f"{namen[was]} {'eingeschaltet' if an else 'AUSGESCHALTET'} (vom Handy)")
            return {"ok": True, "an": an}
        if aktion == "vertrauen":
            v = api.vertrauen_status()
            return {"stufe": v.get("stufe"), "stufen": v.get("stufen"), "grenzen": v.get("grenzen")}
        if aktion == "vertrauen_setzen":
            r = api.vertrauen_setzen(int(d.get("stufe", 0)))
            if r.get("ok"):
                sicherheit_log(f"Vertrauensstufe auf {r['stufe']} gesetzt (vom Handy)")
            return r
        if aktion.startswith("zweistufe_"):
            return self._zweistufe_einrichten(aktion, d)
        if aktion == "neustart_status":
            import neustart
            return neustart.status()
        if aktion == "laptop_neustart":             # 25.12.2026: Neustart vom Handy, Windows meldet selbst an und sperrt
            import neustart
            try:
                r = neustart.neustarten()
            except (OSError, subprocess.SubprocessError) as e:
                return {"error": f"Neustart ging nicht: {e}"}
            sicherheit_log("Laptop vom Handy neu gestartet (automatische Anmeldung, Bildschirm gesperrt)")
            return r
        if aktion == "passwort_setzen":
            neu, wdh = str(d.get("neu") or ""), str(d.get("wiederholung") or "")
            if neu != wdh:
                return {"error": "Die beiden Passwörter sind nicht gleich."}
            try:
                pin_setzen(neu)
            except ValueError as e:
                return {"error": str(e)}
            sicherheit_log("Passwort geändert (vom Handy) – alle anderen Anmeldungen wurden abgemeldet")
            return {"ok": True, "_neue_sitzung": True}
        return {"error": "Unbekannte Aktion."}

    def _zweistufe_einrichten(self, aktion, d):
        """Zwei-Schritt-Anmeldung ein-/ausschalten (nur im mit Fingerabdruck entsperrten Bereich)."""
        sh = self._sitzung_hash()
        jetzt = time.time()
        if aktion == "zweistufe_app_start":
            g = zweistufe.neues_geheimnis()
            EINRICHTEN_2FA[sh] = {"geheimnis": g, "bis": jetzt + 900}
            return {"geheimnis": " ".join(g[i:i + 4] for i in range(0, len(g), 4)), "link": zweistufe.app_link(g)}
        if aktion == "zweistufe_mail_start":
            if not _mail_adresse():
                return {"error": "Watson hat noch keine E-Mail-Adresse. Bitte zuerst am Laptop unter Einstellungen → "
                                 "E-Mail einrichten."}
            code, h = zweistufe.mail_code()
            r = _mail_code_senden(code, "Einrichtung")
            if r.get("error"):
                return {"error": "Die E-Mail konnte nicht gesendet werden: " + str(r["error"])[:160]}
            EINRICHTEN_2FA[sh] = {"mail_hash": h, "bis": jetzt + 600, "versuche": 0}
            return {"ok": True, "an": r["an"]}
        if aktion == "zweistufe_bestaetigen":
            e = EINRICHTEN_2FA.get(sh)
            if not e or e["bis"] < jetzt:
                return {"error": "Die Zeit ist abgelaufen. Bitte noch einmal beginnen."}
            e["versuche"] = e.get("versuche", 0) + 1
            if e["versuche"] > 5:
                EINRICHTEN_2FA.pop(sh, None)
                return {"error": "Zu viele falsche Codes. Bitte noch einmal beginnen."}
            if e.get("geheimnis"):
                if zweistufe.totp_pruefen(e["geheimnis"], d.get("code", "")) is None:
                    return {"error": "Der Code stimmt nicht. Prüfe, ob die Uhrzeit am Handy stimmt, und nimm den aktuellen Code."}
                codes = zweistufe.app_einschalten(e["geheimnis"])
                art = "Authenticator-App"
            else:
                if not zweistufe.mail_code_passt(d.get("code", ""), e.get("mail_hash")):
                    return {"error": "Der Code stimmt nicht."}
                codes = zweistufe.email_einschalten()
                art = "E-Mail-Code"
            EINRICHTEN_2FA.pop(sh, None)
            sicherheit_log(f"Zwei-Schritt-Anmeldung eingeschaltet ({art}, vom Handy)")
            return {"ok": True, "ersatz": codes}
        if aktion == "zweistufe_ersatz_neu":
            if not zweistufe.aktiv():
                return {"error": "Die Zwei-Schritt-Anmeldung ist nicht eingeschaltet."}
            sicherheit_log("Neue Ersatz-Codes erzeugt – die alten gelten nicht mehr (vom Handy)")
            return {"ok": True, "ersatz": zweistufe.ersatz_neu()}
        if aktion == "zweistufe_aus":
            zweistufe.ausschalten()
            sicherheit_log("Zwei-Schritt-Anmeldung ausgeschaltet (vom Handy)")
            return {"ok": True}
        return {"error": "Unbekannte Aktion."}

    # ---------------- Video-Studio vom Handy ----------------
    VIDEO_EINGANG = pfade.DATEN / "video_eingang"
    VIDEO_MAX = 2 * 1024 ** 3                       # höchstens 2 GB pro Video

    def _video_hochladen(self):
        """Video vom Handy annehmen – in Stücken direkt auf die Platte (nicht in den Speicher)."""
        from urllib.parse import parse_qs, urlparse, unquote
        import uuid, shutil as _sh
        n = int(self.headers.get("Content-Length") or 0)
        if not self._angemeldet():
            return self._antwort(401, {"error": "Bitte zuerst anmelden."})
        if n <= 0 or n > self.VIDEO_MAX:
            return self._antwort(400, {"error": "Das Video ist leer oder größer als 2 GB."})
        self.VIDEO_EINGANG.mkdir(parents=True, exist_ok=True)
        if _sh.disk_usage(str(self.VIDEO_EINGANG)).free < n * 4 + 2 * 1024 ** 3:
            return self._antwort(507, {"error": "Auf dem Laptop ist nicht genug Platz für dieses Video."})
        name = unquote(parse_qs(urlparse(self.path).query).get("name", ["video.mp4"])[0])
        name = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "_", name).strip(". ")[:80] or "video.mp4"
        ziel = self.VIDEO_EINGANG / f"{uuid.uuid4().hex[:8]}_{name}"
        rest = n
        try:
            with open(ziel, "wb") as f:
                while rest > 0:
                    stueck = self.rfile.read(min(rest, 1 << 20))
                    if not stueck:
                        break
                    f.write(stueck); rest -= len(stueck)
        except Exception:
            rest = rest or 1
        if rest:
            ziel.unlink(missing_ok=True)
            return self._antwort(400, {"error": "Die Übertragung wurde unterbrochen."})
        import video_studio
        try:
            info = video_studio.info(ziel) if video_studio.ffmpeg_pfad() else {"name": name}
        except Exception as e:
            info = {"name": name, "fehler": str(e)[:200]}
        self._video_eingang_aufraeumen()
        return self._antwort(200, dict(info, id=ziel.name))

    def _video_eingang_aufraeumen(self):
        """Vom Handy geschickte Videos nach 3 Tagen wieder löschen (Platz sparen)."""
        grenze = time.time() - 3 * 86400
        for x in self.VIDEO_EINGANG.glob("*"):
            try:
                if x.is_file() and x.stat().st_mtime < grenze:
                    x.unlink()
            except Exception:
                pass

    def _video_eingang_pfad(self, vid):
        p = (self.VIDEO_EINGANG / Path(str(vid)).name).resolve()
        if p.parent != self.VIDEO_EINGANG.resolve() or not p.is_file():
            raise ValueError("Video nicht gefunden.")
        return p

    def _video_aktion(self, aktion, d):
        import video_studio
        if aktion == "video_kanaele":
            return {"kanaele": [{k: x.get(k) for k in ("id", "name", "format", "aktiv", "url", "max_sek", "eigener")}
                                for x in video_studio.kanaele()], "ffmpeg": video_studio.ffmpeg_status(),
                    "formate": list(video_studio.FORMATE) + ["original"], "untertitel_moeglich": bool(H.get("ohren"))}
        if aktion == "video_plattformen":
            return video_studio.plattformen()
        if aktion == "video_kanal":
            erlaubt = {k: d[k] for k in ("id", "aktiv", "format") if k in d}
            return video_studio.kanal_speichern(erlaubt)
        if aktion == "video_ffmpeg_holen":
            try:
                return video_studio.ffmpeg_holen()
            except Exception as e:
                return {"error": f"Laden hat nicht geklappt: {e}"}
        if aktion == "video_starten":
            clips = []
            for c in d.get("clips") or []:
                try:
                    clips.append({"datei": str(self._video_eingang_pfad(c.get("id"))), "von": float(c.get("von") or 0),
                                  "bis": float(c.get("bis") or 0)})
                except (ValueError, TypeError):
                    return {"error": "Ein Video wurde auf dem Laptop nicht gefunden – bitte neu schicken."}
            auftrag = {k: d.get(k) for k in ("kanaele", "zuschnitt", "untertitel", "untertitel_pruefen",
                                             "lautstaerke_angleichen", "thema", "name", "text")}
            auftrag["clips"] = clips
            return video_studio.starten(auftrag)
        if aktion == "video_status":
            s = dict(video_studio.status(str(d.get("id", ""))))
            # keine Laptop-Pfade ans Handy (Kopien – die echten Auftragsdaten bleiben unverändert)
            s["ergebnisse"] = [{k: v for k, v in e.items() if k != "datei"} for e in s.get("ergebnisse", [])]
            s.pop("ordner", None)
            return s
        if aktion == "video_untertitel_ok":
            return video_studio.untertitel_bestaetigen(str(d.get("id", "")), d.get("text"))
        if aktion == "video_abbrechen":
            return video_studio.abbrechen(str(d.get("id", "")))
        return {"error": "Unbekannte Aktion."}

    def _pp_datei(self):
        """Eine fertige PowerPoint herunterladen: /api/pp/datei?name=…"""
        from urllib.parse import parse_qs, quote, urlparse
        import praesentation
        p = praesentation.datei_pfad(parse_qs(urlparse(self.path).query).get("name", [""])[0])
        if not p:
            return self._antwort(404, {"error": "Diese PowerPoint gibt es nicht mehr."})
        daten = p.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", "application/vnd.openxmlformats-officedocument.presentationml.presentation")
        self.send_header("Content-Length", str(len(daten)))
        self.send_header("Content-Disposition", "attachment; filename*=UTF-8''" + quote(p.name))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(daten)

    def _video_datei(self):
        """Fertiges Video eines Auftrags ans Handy schicken (zum Teilen, Speichern, Ansehen)."""
        from urllib.parse import parse_qs, urlparse
        import video_studio
        if not self._angemeldet():
            return self._antwort(401, {"error": "Bitte zuerst anmelden."})
        q = parse_qs(urlparse(self.path).query)
        job = video_studio.JOBS.get(q.get("job", [""])[0])
        kanal = q.get("kanal", [""])[0]
        e = next((x for x in (job or {}).get("ergebnisse", []) if x.get("kanal") == kanal), None)
        if not e or not Path(e["datei"]).is_file():
            return self._antwort(404, {"error": "Video nicht gefunden."})
        datei = Path(e["datei"])
        groesse = datei.stat().st_size
        anfang, ende = 0, groesse - 1
        m = re.match(r"bytes=(\d*)-(\d*)", self.headers.get("Range") or "")
        if m and (m.group(1) or m.group(2)):
            anfang = int(m.group(1)) if m.group(1) else max(0, groesse - int(m.group(2)))
            ende = min(int(m.group(2)), groesse - 1) if m.group(1) and m.group(2) else groesse - 1
        if anfang < 0 or anfang >= max(groesse, 1) or ende < anfang:
            self.send_response(416)
            self.send_header("Content-Range", f"bytes */{groesse}")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        laenge = ende - anfang + 1
        self.send_response(206 if m else 200)
        self.send_header("Content-Type", "video/mp4")
        self.send_header("Content-Length", str(laenge))
        self.send_header("Accept-Ranges", "bytes")
        if m:
            self.send_header("Content-Range", f"bytes {anfang}-{ende}/{groesse}")
        self.send_header("Content-Disposition", f'inline; filename="{kanal}.mp4"')
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        with open(datei, "rb") as f:
            f.seek(anfang)
            rest = laenge
            while rest > 0:
                stueck = f.read(min(rest, 1 << 20))
                if not stueck:
                    break
                try:
                    self.wfile.write(stueck)
                except (BrokenPipeError, ConnectionResetError):
                    break
                rest -= len(stueck)

    def _steuer_datei(self):
        """Ein Papier für den Steuer-Tresor: nur in den Arbeitsspeicher, auf der Platte liegt es verschlüsselt."""
        from urllib.parse import parse_qs, urlparse
        n = int(self.headers.get("Content-Length") or 0)
        if not self._angemeldet():
            self.close_connection = True
            return self._antwort(401, {"error": "Bitte zuerst mit deiner PIN anmelden."})
        if n <= 0 or n > steuermappe.GROESSTE:
            self.close_connection = True
            return self._antwort(400, {"error": "Die Datei ist leer oder größer als 25 MB."})
        q = {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}
        return self._antwort(200, H["api"].steuer_datei(q.get("name", "")[:120], self.rfile.read(n), q.get("jahr", ""), q.get("thema", "")))

    def _steuer_holen(self):
        """Ein Papier (id) ansehen oder die ganze Mappe (jahr) herunterladen."""
        from urllib.parse import parse_qs, quote, urlparse
        q = {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}
        try:
            r = steuermappe.holen(q["id"]) if q.get("id") else steuermappe.mappe(q.get("jahr", ""))
        except (ValueError, OSError):
            return self._antwort(404, {"error": "Das gibt es nicht mehr."})
        zeigen = r["typ"] in ("application/pdf", "image/jpeg", "image/png")
        return self._antwort(200, r["inhalt"], r["typ"], {"Content-Disposition": f"{'inline' if zeigen else 'attachment'}; filename*=UTF-8''" + quote(r["name"])})

    def _finanzen_datei(self):
        """Umsatz-Datei der Bank: nur in den Arbeitsspeicher, nie in die Ablage und nie an ein Gehirn."""
        from urllib.parse import parse_qs, urlparse
        n = int(self.headers.get("Content-Length") or 0)
        if not self._angemeldet():
            self.rfile.read(min(n, 5_000_000))
            return self._antwort(401, {"error": "Bitte zuerst mit deiner PIN anmelden."})
        if n <= 0 or n > 5_000_000:
            return self._antwort(400, {"error": "Die Datei ist leer oder größer als 5 MB."})
        name = parse_qs(urlparse(self.path).query).get("name", ["umsaetze.csv"])[0][:120]
        return self._antwort(200, H["api"].finanzen_datei(name, self.rfile.read(n)))

    def _handy_datei(self):
        """Datei vom Handy annehmen, in der Ablage speichern und den Text herauslesen."""
        from urllib.parse import parse_qs, urlparse, unquote
        n = int(self.headers.get("Content-Length") or 0)
        if not self._angemeldet():
            self.rfile.read(min(n, 20_000_000))
            return self._antwort(401, {"error": "Bitte zuerst mit deiner PIN anmelden."})
        if n <= 0 or n > 20_000_000:
            return self._antwort(400, {"error": "Die Datei ist leer oder größer als 20 MB."})
        daten = self.rfile.read(n)
        name = unquote(parse_qs(urlparse(self.path).query).get("name", ["datei"])[0])
        name = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "_", name).strip(". ")[:120] or "datei"
        ziel = pfade.ABLAGE / "vom-handy"
        ziel.mkdir(parents=True, exist_ok=True)
        pfad = ziel / name
        if pfad.exists():
            pfad = ziel / f"{pfad.stem}-{int(time.time())}{pfad.suffix}"
        pfad.write_bytes(daten)
        r = H["api"].dokument_lesen(str(pfad))
        if r.get("bank"):                      # gar nicht erst in der Ablage liegen lassen, das Original bleibt auf dem Handy
            pfad.unlink(missing_ok=True)
            return self._antwort(200, r)
        r["gespeichert"] = str(pfad)
        try:                                   # 🛡️ Datenschutz-Wächter: Vorschau, was davon rausginge
            if r.get("text") and H["config_laden"]().get("datenschutz", True) is not False:   # nur Hauptschalter schaltet das ab
                r["vorschau"] = H["api"].waechter_vorschau(r["text"])
        except Exception:
            pass
        return self._antwort(200, r)

    def _nr(self):
        from urllib.parse import parse_qs, urlparse
        try:
            return int(parse_qs(urlparse(self.path).query).get("nr", ["0"])[0])
        except ValueError:
            return 0

    def _stimme_aufnahme(self):
        """Eine Aufnahme fürs Stimm-Training (WAV vom Handy) entgegennehmen."""
        n = int(self.headers.get("Content-Length") or 0)
        if not self._angemeldet():
            self.rfile.read(min(n, 5_000_000))
            return self._antwort(401, {"error": "Bitte zuerst mit deiner PIN anmelden."})
        if n <= 0 or n > 5_000_000:
            return self._antwort(400, {"error": "Die Aufnahme ist leer oder zu groß."})
        daten = self.rfile.read(n)
        try:
            import stimmtraining
            return self._antwort(200, stimmtraining.speichern(self._nr(), daten))
        except Exception as e:
            if "fehler_melden" in H:
                H["fehler_melden"]("Handy/Stimm-Training", e)
            return self._antwort(500, {"error": f"Fehler beim Speichern: {e}"})

    def _hoeren(self):
        """Gesprächsmodus am Handy: Aufnahme (WAV 16 kHz mono) -> Text mit Whisper auf dem Laptop."""
        n = int(self.headers.get("Content-Length") or 0)
        if not self._angemeldet():
            self.rfile.read(min(n, 4_000_000))
            return self._antwort(401, {"error": "Bitte zuerst mit deiner PIN anmelden."})
        if n <= 44 or n > 4_000_000:
            self.rfile.read(min(n, 4_000_000))
            return self._antwort(400, {"error": "Die Aufnahme ist leer oder zu lang."})
        ohren = H.get("ohren")
        genau, live = _parakeet_an(), "live=1" in self.path.partition("?")[2].split("&")
        if not ohren and not genau:
            self.rfile.read(n)
            return self._antwort(503, {"error": "Spracherkennung ist auf dem Laptop nicht verfügbar."})
        daten = self.rfile.read(n)
        try:
            with wave.open(BytesIO(daten)) as w:
                if w.getsampwidth() != 2 or w.getnchannels() != 1:
                    return self._antwort(400, {"error": "Falsches Tonformat."})
                rate = w.getframerate()
                pcm = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768.0
            if not 8000 <= rate <= 96000:
                return self._antwort(400, {"error": "Ungültige Aufnahme (Abtastrate)."})
            if rate != 16000 and len(pcm):            # zur Sicherheit auf 16 kHz bringen
                m = int(len(pcm) * 16000 / rate)
                pcm = np.interp(np.linspace(0, len(pcm) - 1, m), np.arange(len(pcm)), pcm).astype(np.float32)
            if len(pcm) < 16000 * 0.3:
                return self._antwort(200, {"text": ""})
            import stimme
            t0 = time.time()
            text = None
            if genau:
                import parakeet
                try:
                    text = parakeet.text(pcm, live=live)
                except Exception as e:
                    if live or not ohren:
                        raise
                    if "fehler_melden" in H:
                        H["fehler_melden"]("Handy/Parakeet", e)
            if live:                                   # Zwischentext: lieber keiner als ein langsamer
                return self._antwort(200, {"text": text})
            if text is None:
                text = ohren.transcribe(pcm, sicher=True)
            ende = bool(text) and bool(stimme.GESPRAECH_ENDE_RE.match(text))
            return self._antwort(200, {"text": text, "ende": ende, "sekunden": round(time.time() - t0, 1)})
        except Exception as e:
            if live:
                return self._antwort(200, {"text": None})
            if "fehler_melden" in H:
                H["fehler_melden"]("Handy/Hören", e)
            return self._antwort(500, {"error": f"Spracherkennung: {e}"})

    def _kunde_ton(self):
        """Ein Tonstück eines Kundengesprächs: /api/kunde/ton?id=…&nr=… (kundengespraech.py)."""
        from urllib.parse import parse_qs, urlparse
        import kundengespraech as kg
        n = int(self.headers.get("Content-Length") or 0)
        if not self._angemeldet() or not 0 < n <= kg.MAX_STUECK:
            self.rfile.read(min(max(n, 0), kg.MAX_STUECK))
            return self._antwort(400 if self._angemeldet() else 401, {"error": "Bitte zuerst anmelden." if not self._angemeldet() else "Das Tonstück ist leer oder zu groß."})
        daten, q = self.rfile.read(n), parse_qs(urlparse(self.path).query)
        try:
            return self._antwort(200, kg.stueck(q.get("id", [""])[0], int(q.get("nr", ["-1"])[0]), daten))
        except ValueError as e:
            return self._antwort(404, {"error": str(e)})

    def _sitzung_antwort(self):
        token = secrets.token_urlsafe(32)
        with DATEN_SPERRE:
            SITZUNGEN[_h(token)] = time.time() + 30 * 86400
        _sitzungen_speichern()
        return self._antwort(200, {"ok": True}, kopf={
            "Set-Cookie": f"watson_sitzung={token}; Path=/; Max-Age={30 * 86400}; HttpOnly; Secure; SameSite=Strict"})

    def _zweiter_schritt_starten(self):
        jetzt = time.time()
        for k in [k for k, x in list(VORLOGIN.items()) if x["bis"] < jetzt]:
            VORLOGIN.pop(k, None)
        vorgang = secrets.token_urlsafe(24)
        eintrag = {"bis": jetzt + 600, "versuche": 0, "mail_hash": None}
        art = zweistufe.art()
        antwort = {"zweistufe": art, "vorgang": vorgang}
        if art == "app":
            antwort["hinweis"] = "Gib den 6-stelligen Code aus deiner Authenticator-App ein."
        else:
            code, eintrag["mail_hash"] = zweistufe.mail_code()
            fehler = _mail_code_senden(code, "Anmeldung")
            antwort["hinweis"] = (f"Wir haben dir einen Code an {fehler['an']} geschickt (10 Minuten gültig)."
                                  if not fehler.get("error") else
                                  "Die E-Mail konnte nicht gesendet werden. Du kannst einen Ersatz-Code nehmen.")
        VORLOGIN[vorgang] = eintrag
        return antwort

    def _fremde_herkunft(self):
        """True, wenn eine fremde Webseite im Browser diese Anfrage geschickt hat (Origin passt nicht zur Adresse)."""
        herkunft = self.headers.get("Origin")
        if not herkunft:
            return False
        host = (self.headers.get("X-Forwarded-Host") or self.headers.get("Host") or "").lower()
        return herkunft.lower().split("://", 1)[-1].rstrip("/") != host

    def do_POST(self):
        pfad = self.path.split("?")[0]
        if self._fremde_herkunft():
            n = int(self.headers.get("Content-Length") or 0)
            self.rfile.read(min(n, 1_000_000))
            return self._antwort(403, {"error": "Anfrage von einer fremden Seite abgelehnt."})
        if pfad == "/api/stimme/aufnahme":
            return self._stimme_aufnahme()
        if pfad == "/api/video/hochladen":
            return self._video_hochladen()
        if pfad == "/api/hoeren":
            return self._hoeren()
        if pfad == "/api/kunde/ton":
            return self._kunde_ton()
        if pfad == "/api/handy/finanzen_datei":
            return self._finanzen_datei()
        if pfad == "/api/handy/steuer_datei":
            return self._steuer_datei()
        if pfad == "/api/handy/datei":
            try:
                return self._handy_datei()
            except Exception as e:
                if "fehler_melden" in H:
                    H["fehler_melden"]("Handy/Datei", e)
                return self._antwort(500, {"error": f"Fehler: {e}"})
        d = self._json()
        if pfad.startswith("/api/passkey/"):
            try:
                return self._passkey(pfad, d)
            except Exception as e:
                if "fehler_melden" in H:
                    H["fehler_melden"]("Handy/Fingerabdruck", e)
                return self._antwort(500, {"error": f"Fehler: {e}"})
        if pfad == "/api/pin_erstmals":
            pin, wdh = str(d.get("pin", "")).strip(), str(d.get("wiederholung", "")).strip()
            if pin != wdh:
                return self._antwort(400, {"error": "Die beiden PINs sind nicht gleich."})
            try:
                erst_pin_setzen(pin, self.headers.get("X-Forwarded-Host") or self.headers.get("Host"))
            except PermissionError as e:
                return self._antwort(403, {"error": str(e)})
            except ValueError as e:
                return self._antwort(400, {"error": str(e)})
            return self._antwort(200, {"ok": True}, kopf=self._neue_sitzung())
        if pfad == "/api/login":
            with ANMELDE_SPERRE:                   # ein Versuch nach dem anderen – Sperre wird vor JEDEM geprüft
                if FEHLVERSUCHE["gesperrt_bis"] > time.time():
                    return self._antwort(429, {"error": "Zu viele falsche Versuche. Bitte in ein paar Minuten noch "
                                                        "einmal – oder mit Fingerabdruck anmelden."})
                if not pin_gesetzt():
                    return self._antwort(403, {"error": "Es ist noch kein Passwort festgelegt (in Watson unter Einstellungen)."})
                if not ist_passwort():
                    return self._antwort(403, {"error": "Die alte Ziffern-PIN gilt nicht mehr. Bitte am Laptop in Watson "
                                                        "(Einstellungen → Watson auf dem Handy) ein starkes Passwort festlegen."})
                if not _pin_pruefen(d.get("pin", "")):
                    _fehlversuch()
                    time.sleep(1)
                    return self._antwort(401, {"error": "Das Passwort stimmt nicht."})
                if not zweistufe.aktiv():
                    FEHLVERSUCHE.update(anzahl=0, sperren=0)
            if zweistufe.aktiv():
                # Zähler NICHT zurücksetzen: sonst könnte, wer das Passwort kennt, endlos Codes raten
                return self._antwort(200, self._zweiter_schritt_starten())
            return self._sitzung_antwort()
        if pfad == "/api/login_code":
            with ANMELDE_SPERRE:
                if FEHLVERSUCHE["gesperrt_bis"] > time.time():
                    return self._antwort(429, {"error": "Zu viele falsche Versuche. Bitte in ein paar Minuten noch "
                                                        "einmal – oder mit Fingerabdruck anmelden."})
                v = VORLOGIN.get(str(d.get("vorgang", "")))
                if not v or v["bis"] < time.time():
                    VORLOGIN.pop(str(d.get("vorgang", "")), None)
                    return self._antwort(401, {"error": "Die Zeit ist abgelaufen. Bitte noch einmal mit dem Passwort anmelden.",
                                               "neu_anmelden": True})
                weg = zweistufe.pruefen(d.get("code", ""), v.get("mail_hash"))
                if not weg:
                    _fehlversuch()
                    v["versuche"] += 1
                    if v["versuche"] >= 5:
                        VORLOGIN.pop(str(d.get("vorgang", "")), None)
                    time.sleep(1)
                    return self._antwort(401, {"error": "Der Code stimmt nicht.", "neu_anmelden": v["versuche"] >= 5})
                VORLOGIN.pop(str(d.get("vorgang", "")), None)
                FEHLVERSUCHE.update(anzahl=0, sperren=0)
            if weg == "ersatz":
                sicherheit_log(f"Anmeldung mit Ersatz-Code (noch {zweistufe.ersatz_uebrig()} übrig)")
            return self._sitzung_antwort()
        if not self._angemeldet():
            return self._antwort(401, {"error": "Bitte zuerst mit deiner PIN anmelden."})
        api = H["api"]
        try:
            if pfad == "/api/chat":
                text = str(d.get("text", "")).strip()[:8000]
                if not text:
                    return self._antwort(400, {"error": "Leere Nachricht"})
                kennung = str(d.get("strom_id") or "")[:80]
                r = api.chat({"text": text, "chat_id": d.get("chat_id"), "von_handy": True,
                              "strom_id": ("handy-" + kennung) if kennung else None})
                return self._antwort(200, {k: r.get(k) for k in ("text", "model", "chat_id", "tools", "lern_id",
                                                                 "lehrer", "error", "user_id", "strom")})
            if pfad == "/api/antwort":
                return self._antwort(200, api.frage_antwort(str(d.get("id", "")), bool(d.get("ok"))))
            if pfad == "/api/bewerten":
                if not d.get("lern_id"):
                    return self._antwort(400, {"error": "Zu dieser Antwort gibt es nichts zu bewerten."})
                return self._antwort(200, api.bewerten(int(d["lern_id"]), int(d.get("wert", 0))))
            if pfad == "/api/stopp":
                return self._antwort(200, api.stop())
            if pfad.startswith("/api/sicher/"):
                r = self._heikel(pfad[len("/api/sicher/"):], d)
                if r.pop("_neue_sitzung", False):
                    return self._antwort(200, r, kopf=self._neue_sitzung())
                return self._antwort(403 if r.get("bestaetigen") else 200, r)
            if pfad.startswith("/api/handy/"):
                return self._antwort(200, self._handy_aktion(pfad[len("/api/handy/"):], d))
            if pfad == "/api/stimme/loeschen":
                import stimmtraining
                return self._antwort(200, stimmtraining.loeschen(int(d.get("nr", 0))))
            if pfad == "/api/sprich":
                text = str(d.get("text", "")).strip()[:1500]
                text = H["mund"]._clean(text).strip() or "…"     # Formatierungszeichen, Links, Emojis nicht vorlesen
                audio, rate = H["mund"].synth_ganz(text, H["stimme"]())   # Stück für Stück wie am Laptop, mit Atempausen
                return self._antwort(200, _wav(audio, rate), "audio/wav")
            if pfad == "/api/abmelden":
                for teil in (self.headers.get("Cookie") or "").split(";"):
                    k, _, v = teil.strip().partition("=")
                    if k == "watson_sitzung" and v:
                        SITZUNGEN.pop(_h(v), None)
                _sitzungen_speichern()
                return self._antwort(200, {"ok": True}, kopf={
                    "Set-Cookie": "watson_sitzung=; Path=/; Max-Age=0; HttpOnly; Secure; SameSite=Strict"})
        except Exception as e:
            if "fehler_melden" in H:
                H["fehler_melden"]("Handy", e)
            return self._antwort(500, {"error": f"Fehler: {e}"})
        return self._antwort(404, {"error": "Nicht gefunden"})


LETZTE_NUTZUNG = [0.0]            # wann das Handy zuletzt benutzt wurde (0 = Nutzer ist am Laptop)


def handy_modus():
    """True, seit der Nutzer zuletzt etwas am Handy getan hat – bis er wieder wirklich am Laptop ist
    (klickt, tippt, spricht). Kein Ablauf nach Zeit: der Laptop steht nachts neben dem schlafenden Kind.
    Solange bleibt der Laptop still: kein Ton, kein Fenster, keine Fragen auf dem Laptop-Bildschirm."""
    return bool(_server) and LETZTE_NUTZUNG[0] > 0


ZULETZT_DATEI = pfade.DATEN / "handy_zuletzt.txt"   # damit Watson auch nach einem Neustart weiß: Nutzer ist am Handy


def _zuletzt_merken():
    try:
        ZULETZT_DATEI.write_text(str(LETZTE_NUTZUNG[0]), encoding="utf-8")
    except Exception:
        pass


def _benutzt():
    alt = LETZTE_NUTZUNG[0]
    LETZTE_NUTZUNG[0] = time.time()
    if LETZTE_NUTZUNG[0] - alt > 60:      # höchstens einmal pro Minute auf die Platte schreiben
        _zuletzt_merken()


def laptop_eintritt():
    """Einmal-Adresse für das Bibel-Fenster am Laptop (gilt 60 Sekunden, nur von diesem Computer aus)."""
    t = secrets.token_urlsafe(32)
    with DATEN_SPERRE:
        for k in [k for k, v in list(EINTRITTE.items()) if v < time.time()]:
            EINTRITTE.pop(k, None)
        EINTRITTE[_h(t)] = time.time() + 60
    return f"http://127.0.0.1:{PORT}/laptop?t={t}"


def laptop_benutzt():
    """Nutzer arbeitet am Laptop -> Handy-Modus sofort beenden."""
    if LETZTE_NUTZUNG[0]:
        LETZTE_NUTZUNG[0] = 0.0
        _zuletzt_merken()


def aktiv():
    """Ist gerade jemand auf dem Handy angemeldet (gültige Sitzung)?"""
    jetzt = time.time()
    return bool(_server) and any(t > jetzt for t in SITZUNGEN.values())


def starten():
    """Startet den Handy-Server (nur 127.0.0.1). Gibt False zurück, wenn der Port belegt ist."""
    global _server
    if _server:
        return True
    _sitzungen_laden()
    try:
        _server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    except OSError:
        return False
    threading.Thread(target=_server.serve_forever, daemon=True).start()
    try:                                  # weiß noch von vor dem Neustart, ob der Nutzer am Handy war
        LETZTE_NUTZUNG[0] = float(ZULETZT_DATEI.read_text(encoding="utf-8").strip() or 0)
    except Exception:
        pass
    return True

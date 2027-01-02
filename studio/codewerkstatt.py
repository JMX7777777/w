"""Code-Werkstatt (25.12.2026, Wunsch des Nutzers: „wie T3 Code, aber in Walter“): Projekte und n8n-Abläufe an einem Ort.

Eine Aufgabe = ein Gespräch mit einer Programmier-KI über ein Projekt.
  - Die KI arbeitet in einer KOPIE (nur Dateien, die Git kennt oder kennen würde; nie .env & Co.). Die Kopie hat ihr eigenes
    kleines Git, das Git des Projekts wird nie angefasst.
  - Erst „Übernehmen“ schreibt ins Projekt: drei Prüfer (programmierer.PRUEFER) müssen JA sagen oder der Nutzer entscheidet
    selbst. Vorher wird gesichert; hat sich eine Datei inzwischen geändert, wird nichts überschrieben.
  - n8n-Abläufe sind ein Projekt wie jedes andere: JSON-Dateien, die beim Übernehmen in n8n eingespielt werden.
  - Claude Code arbeitet mit dem Abo, Hermes (hermes_werkstatt.py) abgeschirmt mit den kostenlosen Gehirnen. Weitere KIs: kis().
"""
import json
import os
import re
import secrets
import shutil
import string
import subprocess
import tempfile
import threading
import time
import uuid
from pathlib import Path
import notaus

import claude_code
import gesundheit
import hermes_werkstatt
import n8n_wissen
import pfade
import programmierer

ORDNER = pfade.DATEN / "codewerkstatt"
DATEI = ORDNER / "aufgaben.json"
N8N = "n8n"
KIS = [{"id": "claude:sonnet", "name": "Claude Sonnet"}, {"id": "claude:opus", "name": "Claude Opus (stärker, verbraucht mehr)"},
       {"id": "claude:haiku", "name": "Claude Haiku (schnell, sparsam)"}]
NIE = re.compile(r"(^|/)(\.env(\..*)?|.*\.(pem|key|pfx|p12)|id_(rsa|ed25519).*|credentials.*\.json|mcp\.json)$", re.I)
WEG = {".git", "node_modules", ".venv", "venv", "__pycache__", ".pytest_cache", "dist", "build"}
AUS = ["--", ".", ":(exclude,glob)**/__pycache__/**", ":(exclude,glob)**/.pytest_cache/**", ":(exclude,glob)**/node_modules/**"]
HAEUFIG = ("webhook respondToWebhook set code if switch filter merge httpRequest scheduleTrigger manualTrigger errorTrigger wait splitOut "
           "aggregate limit sort dateTime html rssFeedRead emailSend gmail gmailTrigger googleCalendar googleSheets googleDrive telegram noOp").split()
MAX_KOPIE = 1500 * 2**20
FERTIG = ("uebernommen", "zurueckgenommen")
KORB_TAGE = 30
FUELL = set("baue bau erstelle mach mache schreib schreibe programmiere ich du mir bitte eine einen ein der die das kannst".split())
H = {}                    # projekte() -> Ordner mit den Projekten; massstab(); melden(dict); n8n (Modul); ablauf_merken(name, pfad);
                          # schluessel() und gratis() -> Zugang und Reihenfolge der kostenlosen Gehirne für Hermes
_lock = threading.RLock()
_arbeit = threading.Lock()     # eine KI zur Zeit (Abo-Grenze, Laptop)
_laeuft = {}                   # Aufgabe -> {"prozess", "stopp", "schritt"}


def init(**helfer):
    """Nach einem Neustart arbeitet niemand mehr an den Aufgaben -> ehrlich anzeigen."""
    H.update(helfer)
    def f(d):
        for a in d["aufgaben"]:
            if a["status"] in ("arbeitet", "prueft"):
                if a["ki"].startswith("hermes"):              # seine Kiste könnte noch weiterlaufen
                    threading.Thread(target=hermes_werkstatt.aufraeumen, daemon=True).start()
                a["status"] = "fehler"
                _sagen(a, "system", "Unterbrochen, weil neu gestartet wurde. Schreib einfach „mach weiter“.")
    if DATEI.exists():
        _aendern(f)


# ---------- Speicher ----------
def _laden():
    try:
        return json.loads(DATEI.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"naechste": 1, "aufgaben": []}


def _aendern(f):
    with _lock:
        d = _laden()
        r = f(d)
        ORDNER.mkdir(parents=True, exist_ok=True)
        pfade.sicher_schreiben(DATEI, json.dumps(d, ensure_ascii=False, indent=1))
        return r


def _finden(d, nr):
    return next((a for a in d["aufgaben"] if a["nr"] == nr), None)


def _setzen(nr, **felder):
    def f(d):
        a = _finden(d, nr)
        if a:
            a.update(felder, zeit=time.time())
        return a
    return _aendern(f)


def _sagen(a, rolle, text):
    a["verlauf"] = (a["verlauf"] + [{"rolle": rolle, "text": str(text)[:12000], "zeit": time.time()}])[-80:]


def _notiz(nr, rolle, text, **felder):
    def f(d):
        a = _finden(d, nr)
        if a:
            _sagen(a, rolle, text); a.update(felder, zeit=time.time())
    _aendern(f)


def _kopie(nr):
    return ORDNER / "arbeit" / str(int(nr))


# ---------- Projekte ----------
def projekte():
    wurzel = Path(H["projekte"]())
    out = [{"id": p.name, "name": p.name} for p in sorted(wurzel.iterdir()) if p.is_dir() and not p.name.startswith(".")] if wurzel.is_dir() else []
    return out + ([{"id": N8N, "name": "⚡ n8n-Abläufe"}] if H.get("n8n") and H["n8n"].installed() else [])


def _projekt(pid):
    """Pfad des Projekts – nur echte Unterordner des Projekte-Ordners, nie ein frei angegebener Pfad."""
    if pid == N8N:
        return ORDNER / "n8n-ablaeufe"
    if pid not in [p["id"] for p in projekte()]:
        raise ValueError("Dieses Projekt gibt es nicht.")
    return Path(H["projekte"]()) / pid


def neues_projekt(name):
    name = str(name or "").strip()
    if not re.fullmatch(r"[A-Za-z0-9ÄÖÜäöüß][\wÄÖÜäöüß -]{0,39}", name) or name.lower() == N8N or name.endswith(" "):
        return {"error": "Bitte einen einfachen Namen nehmen (Buchstaben, Zahlen, Leerzeichen, Bindestrich)."}
    p = Path(H["projekte"]()) / name
    if p.exists():
        return {"error": "Ein Projekt mit diesem Namen gibt es schon."}
    p.mkdir(parents=True)
    subprocess.run([_git_exe(), "init", "-q"], cwd=p, capture_output=True, creationflags=gesundheit.OHNE_FENSTER)
    return {"ok": True, "id": name}


def _name_aus(text):
    """Projektname aus dem Auftrag, wenn der Nutzer keinen angibt: „Baue eine kleine Seite mit einem Würfel“ -> „Seite Würfel“."""
    worte = [w for w in re.findall(r"[A-Za-zÄÖÜäöüß0-9]+", re.split(r"[.!?\n]", text)[0]) if w[0].isupper() and w.lower() not in FUELL][:3]
    name = " ".join(worte)[:34].strip() or "Projekt"
    da, n = {p["id"].lower() for p in projekte()}, 2
    basis = name
    while name.lower() in da or name.lower() == N8N:
        name = f"{basis} {n}"; n += 1
    return name


def _ist_walter(p):
    return (p / "studio" / "watson_studio.py").exists()


def _papierkorb():
    """[(Ordner, Name, Zeit)] – was älter als KORB_TAGE ist, verschwindet hier endgültig."""
    out, korb = [], ORDNER / "papierkorb"
    for p in korb.iterdir() if korb.is_dir() else []:
        zeit, _, name = p.name.partition("__")
        if not zeit.isdigit() or not name:
            continue
        if time.time() - int(zeit) > KORB_TAGE * 86400:
            shutil.rmtree(p, onexc=_frei)
        else:
            out.append((p, name, int(zeit)))
    return sorted(out, key=lambda x: -x[2])


def projekt_loeschen(pid):
    """In den eigenen Papierkorb schieben (30 Tage zurückholbar). Aufgaben zu diesem Projekt gehen mit weg."""
    try:
        p = _projekt(pid)
    except ValueError as e:
        return {"error": str(e)}
    if pid == N8N or _ist_walter(p):
        return {"error": "Das ist Watsons eigenes Programm. Du kannst es nur aus der Liste nehmen."}
    nummern = [a["nr"] for a in _laden()["aufgaben"] if a["projekt"] == pid]
    if any(nr in _laeuft for nr in nummern):
        return {"error": "In diesem Projekt arbeitet gerade eine KI. Halte sie zuerst an."}
    korb = ORDNER / "papierkorb"
    korb.mkdir(parents=True, exist_ok=True)
    try:
        os.rename(p, korb / f"{int(time.time())}__{pid}")            # ganz oder gar nicht
    except OSError:
        return {"error": "Das Projekt ließ sich nicht verschieben. Vielleicht ist noch eine Datei davon am Laptop offen. Nichts wurde gelöscht."}
    for nr in nummern:
        loeschen(nr)
    return {"ok": True}


def projekt_zurueck(ordner):
    for p, name, _ in _papierkorb():
        if p.name == ordner:
            ziel = Path(H["projekte"]()) / name
            if ziel.exists():
                return {"error": f"Es gibt schon ein Projekt „{name}“."}
            os.rename(p, ziel)
            return {"ok": True}
    return {"error": "Das liegt nicht mehr im Papierkorb."}


def projekt_zeigen(pid, an):
    """Nur die Liste: Der Ordner auf dem Laptop bleibt, wie er ist."""
    def f(d):
        weg = set(d.get("versteckt") or []) - {pid}
        d["versteckt"] = sorted(weg if an else weg | {pid})
    _aendern(f)
    return {"ok": True}


# ---------- Kopie mit eigenem Git ----------
def _frei(fn, p, _):                                       # Git-Dateien sind schreibgeschützt
    os.chmod(p, 0o700); fn(p)


def _git_exe():
    g = shutil.which("git")
    if not g:
        raise RuntimeError("Git fehlt auf dem Laptop.")
    return g


def _git(ordner, *args, roh=False, eingabe=None):
    r = subprocess.run([_git_exe(), "-c", "core.quotepath=off", "-c", "core.autocrlf=false", "-c", "core.longpaths=true", "-c", "user.name=Werkstatt",
                        "-c", "user.email=werkstatt@localhost", "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null", *args],
                       cwd=str(ordner), capture_output=True, input=eingabe, timeout=300, creationflags=gesundheit.OHNE_FENSTER)
    if r.returncode:
        raise RuntimeError("Git: " + r.stderr.decode("utf-8", "replace").strip()[:300])
    return r.stdout if roh else r.stdout.decode("utf-8", "replace")


def _dateien(projekt):
    if (projekt / ".git").exists():
        namen = _git(projekt, "ls-files", "-co", "--exclude-standard", "-z").split("\0")
    else:
        namen = []
        for wo, ordner, dateien in os.walk(projekt):
            ordner[:] = [o for o in ordner if o not in WEG]
            namen += [(Path(wo) / n).relative_to(projekt).as_posix() for n in dateien]
    return [n for n in dict.fromkeys(namen) if n and not NIE.search(n) and (projekt / n).is_file() and not (projekt / n).is_symlink()]


def _kopieren(projekt, ziel):
    namen = _dateien(projekt)
    if sum((projekt / n).stat().st_size for n in namen) > MAX_KOPIE:
        raise RuntimeError("Das Projekt ist zu groß für eine Kopie (über 1,5 GB).")
    ziel.mkdir(parents=True)
    for n in namen:
        (ziel / n).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(projekt / n, ziel / n)
    _git(ziel, "init", "-q")
    (ziel / ".git" / "info").mkdir(exist_ok=True)
    (ziel / ".git" / "info" / "attributes").write_text("* -text\n", encoding="ascii")       # Dateien Byte für Byte lassen
    _git(ziel, "add", "-A", "-f", *AUS)
    _git(ziel, "commit", "-q", "--allow-empty", "-m", "Ausgangsstand")
    _git(ziel, "tag", "anfang")


def aenderungen(nr):
    """-> (Kennung des Stands, [{"datei", "art", "plus", "minus"}])"""
    k = _kopie(nr)
    _git(k, "add", "-A", *AUS)
    baum = _git(k, "write-tree").strip()
    art = {"A": "neu", "D": "geloescht"}
    teile = _git(k, "diff", "--cached", "--no-renames", "--name-status", "-z", "anfang").split("\0")
    out = {teile[i + 1]: {"datei": teile[i + 1], "art": art.get(teile[i], "geaendert"), "plus": 0, "minus": 0} for i in range(0, len(teile) - 1, 2)}
    for z in _git(k, "diff", "--cached", "--no-renames", "--numstat", "-z", "anfang").split("\0"):
        t = z.split("\t")
        if len(t) == 3 and t[2] in out:
            out[t[2]].update(plus=int(t[0]) if t[0].isdigit() else 0, minus=int(t[1]) if t[1].isdigit() else 0)
    return baum, list(out.values())


def _patch(nr, datei=None):
    return _git(_kopie(nr), "diff", "--cached", "--no-renames", "anfang", "--", *([":(literal)" + datei] if datei else ["."]))


# ---------- Die KI ----------
def _prompt(text, n8n, erste):
    if not erste:
        return text
    regeln = ("Du baust n8n-Abläufe. Jede JSON-Datei hier ist ein Ablauf (Export von n8n, mit name, nodes, connections). Ändere vorhandene Dateien oder "
              "lege für einen neuen Ablauf eine neue Datei an. Soll man ihn auf Knopfdruck starten können, nimm einen Webhook-Start (POST, eigener "
              "Pfad) und „Respond to Webhook“ am Ende. Neueste typeVersion der Bausteine (n8n-nodes-base.…): " + _versionen() + ". Schreibe nie Passwörter oder Schlüssel hinein; Zugangsdaten richtet der Nutzer in n8n ein.\n" + n8n_wissen.WISSEN
              if n8n else
              "Lies zuerst README oder CLAUDE.md, falls vorhanden. Gibt es Tests, dann ergänze passende und lass sie laufen "
              "(python -m pytest). Halte dich an den Stil des Projekts und ändere nur, was die Aufgabe braucht. "
              "Eine Webseite muss am Handy gut aussehen und ohne Internet laufen; der Nutzer öffnet sie dort in Watson mit „Seite ansehen“.")
    return ("Du bist ein sehr guter Programmierer und hilfst jemandem, der selbst kein Programmierer ist. Du arbeitest in einer KOPIE des Projekts "
            f"(dieser Ordner); nur hier darfst du Dateien ändern.\n{regeln}\nVeröffentliche nichts, lösche keine Daten des Nutzers. Ist etwas "
            "Wichtiges unklar, frag nach, statt zu raten. Ist es nur eine Frage, beantworte sie, ohne etwas zu ändern.\nAntworte am Ende auf Deutsch, "
            "kurz und in einfachen Worten: was du geändert hast, was der Nutzer davon merkt und was du getestet oder nicht getestet hast.\n\n"
            f"AUFGABE:\n{text}")


def _versionen():
    b = bausteine()
    return ", ".join(f"{k} {b['n8n-nodes-base.' + k][-1]}" for k in HAEUFIG if b.get("n8n-nodes-base." + k))


def _schritt_text(b):
    ein = b.get("input") or {}
    name = Path(str(ein.get("file_path") or "")).name
    return {"Read": f"liest {name}", "Edit": f"ändert {name}", "Write": f"schreibt {name}", "Glob": "sucht Dateien", "Grep": "sucht im Code",
            "Bash": "testet"}.get(b.get("name"), "arbeitet")


def _claude(nr, modell, prompt, sitzung, neu, n8n, oeffnen=subprocess.Popen):
    """Ein Zug mit Claude Code. -> {"ok", "text"}"""
    exe = claude_code.finden()
    if not exe:
        return {"ok": False, "text": "Claude Code ist auf dem Laptop nicht installiert."}
    werkzeuge = ["Read", "Edit", "Write", "Glob", "Grep"] + ([] if n8n else ["Bash"])
    erlaubt = [w for w in werkzeuge if w != "Bash"] + ([] if n8n else ["Bash(python -m pytest:*)", "Bash(node --check:*)"])
    args = [exe, "-p", "--tools", ",".join(werkzeuge), "--allowedTools", *erlaubt, "--permission-mode", "acceptEdits", "--strict-mcp-config",
            "--setting-sources", "", "--model", modell, "--output-format", "stream-json", "--verbose", *(["--session-id", sitzung] if neu else ["--resume", sitzung])]
    env = {k: v for k, v in os.environ.items() if k not in claude_code.ENTFERNEN}
    env["PATH"] = str(Path(gesundheit._python()).parent) + os.pathsep + env.get("PATH", "")
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    ergebnis = None
    with tempfile.TemporaryDirectory(prefix="werkstatt-", ignore_cleanup_errors=True) as daten, tempfile.TemporaryFile() as fehler:
        p = oeffnen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=fehler, cwd=str(_kopie(nr)), env=gesundheit.testumgebung(daten, env),
                    creationflags=gesundheit.OHNE_FENSTER)
        l = _laeuft[nr]; l["prozess"] = p
        uhr = threading.Timer(1800, lambda: _beenden(nr, "zeit")); uhr.daemon = True; uhr.start()
        try:
            if l["stopp"]:
                _beenden(nr, l["stopp"])
            try:
                p.stdin.write(prompt.encode("utf-8")); p.stdin.close()
            except OSError:
                pass
            for zeile in p.stdout:
                try:
                    e = json.loads(zeile)
                except ValueError:
                    continue
                if e.get("type") == "assistant":
                    for b in (e.get("message") or {}).get("content") or []:
                        if b.get("type") == "tool_use":
                            l["schritt"] = _schritt_text(b)
                elif e.get("type") == "rate_limit_event":
                    claude_code.kontingent_merken(e.get("rate_limit_info") or e)
                elif e.get("type") == "result":
                    ergebnis = e
            p.wait(timeout=30)
        finally:
            uhr.cancel()
        fehler.seek(0)
        err = fehler.read().decode("utf-8", "replace")
    if l["stopp"]:
        return {"ok": False, "text": "Angehalten." if l["stopp"] == "nutzer" else "Nach 30 Minuten abgebrochen."}
    if not ergebnis or ergebnis.get("is_error") or ergebnis.get("subtype") not in (None, "success"):
        return {"ok": False, "text": programmierer._grund((ergebnis or {}).get("result") or err)}
    return {"ok": True, "text": str(ergebnis.get("result") or "")}


def _beenden(nr, grund):
    """Hält nur den eigenen KI-Prozess dieser Aufgabe an (mit seinen Kindern)."""
    l = _laeuft.get(nr)
    if not l:
        return False
    l["stopp"] = l["stopp"] or grund
    p = l["prozess"]
    if l.get("ende"):                  # Hermes läuft in einer Kiste im Linux, die muss eigens angehalten werden
        l["ende"]()
    if p and p.poll() is None:
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True, creationflags=gesundheit.OHNE_FENSTER)
    return True


# ---------- Ablauf einer Aufgabe ----------
def kis():
    return KIS + ([hermes_werkstatt.KI] if H.get("schluessel") and hermes_werkstatt.bereit() else [])


def _ki(kid):
    return kid if kid in [k["id"] for k in kis()] else None


def starten(projekt, text, ki, name=None):
    """projekt „+“ legt ein neues Projekt an (name leer -> aus dem Auftrag)."""
    text = str(text or "").strip()[:8000]
    if not text:
        return {"error": "Schreib kurz, was gebaut werden soll."}
    if not _ki(ki):
        return {"error": "Diese KI ist noch nicht eingerichtet."}
    if projekt == "+":
        r = neues_projekt(str(name or "").strip() or _name_aus(text))
        if r.get("error"):
            return r
        projekt = r["id"]
    try:
        _projekt(projekt)
    except ValueError as e:
        return {"error": str(e)}

    def f(d):
        nr = d["naechste"]; d["naechste"] += 1
        a = {"nr": nr, "projekt": projekt, "titel": " ".join(text.split())[:80], "ki": ki, "status": "arbeitet", "verlauf": [], "dateien": [],
             "stand": "", "geprueft": None, "sitzung": None, "angelegt": time.time(), "zeit": time.time()}
        _sagen(a, "nutzer", text)
        d["aufgaben"].append(a)
        return nr
    nr = _aendern(f)
    _los(nr, _zug, text)
    return {"ok": True, "nr": nr}


def schreiben(nr, text, ki=None):
    text = str(text or "").strip()[:8000]
    if not text:
        return {"error": "Schreib kurz, was geändert werden soll."}
    def f(d):
        a = _finden(d, nr)
        if not a:
            return {"error": "Diese Aufgabe gibt es nicht."}
        if a["status"] in ("arbeitet", "prueft"):
            return {"error": "Die KI arbeitet noch. Warte kurz oder halte sie an."}
        if a["status"] in FERTIG:
            return {"error": "Diese Aufgabe ist abgeschlossen. Starte für weitere Wünsche eine neue."}
        a.update(status="arbeitet", ki=_ki(ki) or a["ki"], geprueft=None, zeit=time.time()); _sagen(a, "nutzer", text)
        return {"ok": True, "nr": nr}
    r = _aendern(f)
    if r.get("ok"):
        _los(nr, _zug, text)
    return r


def _los(nr, was, *args):
    if notaus.an():
        _notiz(nr, "system", notaus.TEXT, status="fehler")
        return
    _laeuft[nr] = {"prozess": None, "stopp": None, "schritt": "wartet" if _arbeit.locked() else "bereitet vor"}

    def lauf():
        try:
            with _arbeit:
                was(nr, *args)
        except Exception as e:
            _notiz(nr, "system", f"Das hat nicht geklappt: {str(e)[:400]}", status="fehler")
        finally:
            _laeuft.pop(nr, None)
        a = _finden(_laden(), nr)
        if a and H.get("melden"):
            H["melden"]({"art": "werkstatt", "titel": "🛠 " + a["titel"][:60], "text": {"bereit": "Fertig – schau dir die Änderungen an.", "uebernommen":
                        "Geprüft und übernommen.", "antwort": "Die KI hat geantwortet."}.get(a["status"], "Bitte einmal nachsehen.")})
    threading.Thread(target=lauf, daemon=True, name=f"werkstatt-{nr}").start()


def _zug(nr, text):
    a = _finden(_laden(), nr)
    n8n = a["projekt"] == N8N
    if not (_kopie(nr) / ".git" / "refs" / "tags" / "anfang").exists():
        shutil.rmtree(_kopie(nr), ignore_errors=True)
        if n8n:
            _laeuft[nr]["schritt"] = "holt deine Abläufe aus n8n"
            _n8n_holen()
        _kopieren(_projekt(a["projekt"]), _kopie(nr))
    _laeuft[nr]["schritt"] = "denkt nach"
    art, modell = a["ki"].split(":")
    neu = not a["sitzung"] or a.get("sitzung_ki", "claude") != art            # Claude und Hermes kennen die Gespräche des anderen nicht
    sitzung = str(uuid.uuid4()) if neu else a["sitzung"]
    if neu:                            # noch keine Sitzung (auch nach einem Fehler): Regeln und alle bisherigen Wünsche mitgeben
        text = "\n\n".join(v["text"] for v in a["verlauf"] if v["rolle"] == "nutzer") or text
        if a["dateien"]:
            text += "\n\n(Ein Teil davon ist hier vielleicht schon erledigt, auch von einer anderen KI. Sieh dir zuerst den jetzigen Stand an.)"
    def fragen(prompt, neu):
        if art == "hermes":
            return hermes_werkstatt.zug(nr, _kopie(nr), prompt, sitzung, n8n, _laeuft[nr], _beenden, H["schluessel"](), H["gratis"]())
        return _claude(nr, modell, prompt, sitzung, neu, n8n)
    r = fragen(_prompt(text, n8n, neu), neu)
    for _ in range(2 if n8n else 0):           # Abläufe gleich prüfen: Fehler soll die KI selbst beheben, nicht der Nutzer
        fehler = _n8n_pruefen(nr) if r["ok"] else None
        if not fehler:
            break
        _laeuft[nr]["schritt"] = "verbessert den Ablauf"
        r = fragen(f"Dein Ablauf ist so nicht einspielbar: {fehler}\nBehebe das und prüfe auch die anderen Bausteine. Antworte danach noch einmal "
                   "vollständig auf den Wunsch des Nutzers (auf Deutsch, einfach und kurz).", False)
    stand, dateien = aenderungen(nr)
    felder = {"stand": stand, "dateien": dateien, "sitzung": sitzung if r["ok"] or not neu else None, "sitzung_ki": art}
    if not r["ok"]:
        return _notiz(nr, "system", r["text"], status="fehler", **felder)
    _notiz(nr, "ki", r["text"], status="bereit" if dateien else "antwort", **felder)


def anhalten(nr):
    return {"ok": True} if _beenden(nr, "nutzer") else {"error": "Gerade arbeitet niemand daran."}


# ---------- Übernehmen ----------
def uebernehmen(nr, trotzdem=False):
    a = _finden(_laden(), nr)
    if not a or a["status"] not in ("bereit", "fehler", "antwort") or not a["dateien"]:
        return {"error": "Hier gibt es gerade nichts zu übernehmen."}
    g = a.get("geprueft")
    fertig = g and g["stand"] == a["stand"] and (g["ok"] or trotzdem)
    if trotzdem and not fertig:
        return {"error": "Erst müssen die Prüfer hinsehen."}
    _setzen(nr, status="prueft")
    _los(nr, _einbauen if fertig else _pruefen)
    return {"ok": True}


def _pruefen(nr):
    _laeuft[nr]["schritt"] = "drei Prüfer sehen es sich an"
    a = _finden(_laden(), nr)
    fehler = _n8n_pruefen(nr) if a["projekt"] == N8N else None
    if fehler:
        return _notiz(nr, "system", "Der Ablauf ist noch nicht in Ordnung: " + fehler, status="bereit")
    stand, _ = aenderungen(nr)
    wunsch = " / ".join(v["text"] for v in a["verlauf"] if v["rolle"] == "nutzer")[-3000:]
    r = programmierer.ratgeber_urteil(_patch(nr), wunsch, H["massstab"](), programmierer.ratgeber_liste(_kopie(nr)),
                                      anlass=f"Eine KI hat im Auftrag des Nutzers das Projekt „{a['projekt']}“ geändert.")
    ok = r["ja"] == len(programmierer.PRUEFER) == len(r["urteile"])
    _setzen(nr, geprueft={"stand": stand, "ok": ok, "ja": r["ja"], "stumm": not ok and not any(u["urteil"] is False for u in r["urteile"]), "text": "" if ok else programmierer.einwaende(r["urteile"])}, stand=stand)
    if ok:
        return _einbauen(nr)
    _notiz(nr, "system", f"{r['ja']} von {len(programmierer.PRUEFER)} Prüfern sagen Ja. " + programmierer.einwaende(r["urteile"]), status="bereit")


def _ziel(projekt, rel):
    z = (projekt / rel).resolve()
    if projekt.resolve() not in z.parents or ".git" in Path(rel).parts or NIE.search(rel):
        raise RuntimeError(f"Diese Datei darf nicht geändert werden: {rel}")
    return z


def _schreiben(ziel, inhalt):
    ziel.parent.mkdir(parents=True, exist_ok=True)
    tmp = ziel.with_name(ziel.name + ".werkstatt-neu")
    tmp.write_bytes(inhalt)
    os.replace(tmp, ziel)


def _tauschen(projekt, plan):
    """plan: [(Datei, erwartet, neu)] mit Bytes oder None (= gibt es nicht). Erst alles prüfen, dann schreiben; klappt es nicht, zurück."""
    ziele = [(_ziel(projekt, rel), alt, neu, rel) for rel, alt, neu in plan]
    fremd = [rel for z, alt, _, rel in ziele if (z.read_bytes() if z.is_file() else None) != alt]
    if fremd:
        raise RuntimeError("Diese Dateien haben sich inzwischen geändert, darum wurde nichts angefasst: " + ", ".join(fremd[:5]))
    getan = []
    try:
        for z, alt, neu, _ in ziele:
            getan.append((z, alt))
            if neu is None:
                z.unlink()
            else:
                _schreiben(z, neu)
    except OSError:
        for z, alt in reversed(getan):
            if alt is None:
                z.unlink(missing_ok=True)
            else:
                _schreiben(z, alt)
        raise


def _plan(nr, dateien):
    k = _kopie(nr)
    if any(z.startswith(("120000", "160000")) for z in _git(k, "ls-files", "-s").splitlines()):
        raise RuntimeError("Die Änderung enthält Verknüpfungen, die nicht übernommen werden.")
    return [(x["datei"], None if x["art"] == "neu" else _git(k, "show", "anfang:" + x["datei"], roh=True),
             None if x["art"] == "geloescht" else _git(k, "show", ":" + x["datei"], roh=True)) for x in dateien]


def _einbauen(nr):
    _laeuft[nr]["schritt"] = "übernimmt die Änderungen"
    a = _finden(_laden(), nr)
    stand, dateien = aenderungen(nr)
    if stand != (a["geprueft"] or {}).get("stand"):
        raise RuntimeError("Der Stand hat sich seit der Prüfung geändert. Bitte noch einmal übernehmen.")
    plan, projekt = _plan(nr, dateien), _projekt(a["projekt"])
    if a["projekt"] == N8N and any(neu is None for _, _, neu in plan):
        raise RuntimeError("Abläufe löscht du bitte selbst in n8n, das macht die Werkstatt nicht.")
    sicher = ORDNER / "gesichert" / str(nr)
    shutil.rmtree(sicher, ignore_errors=True)
    for i, (rel, alt, neu) in enumerate(plan):              # beides sichern: für „Rückgängig“ und zum Nachsehen
        for teil, inhalt in (("vorher", alt), ("nachher", neu)):
            if inhalt is not None:
                _schreiben(sicher / teil / rel, inhalt)
    _tauschen(projekt, plan)
    extra = ""
    if a["projekt"] == N8N:
        try:
            extra = _n8n_einspielen(projekt, [rel for rel, _, _ in plan])
        except Exception:
            _tauschen(projekt, [(rel, neu, alt) for rel, alt, neu in plan])
            raise
    _notiz(nr, "system", f"✓ Übernommen ({len(plan)} {'Datei' if len(plan) == 1 else 'Dateien'})." + extra, status="uebernommen")


def rueckgaengig(nr):
    a = _finden(_laden(), nr)
    if not a or a["status"] != "uebernommen":
        return {"error": "Hier gibt es nichts zurückzunehmen."}
    sicher = ORDNER / "gesichert" / str(int(nr))
    lies = lambda teil, rel: (sicher / teil / rel).read_bytes() if (sicher / teil / rel).is_file() else None
    try:
        plan = [(x["datei"], lies("nachher", x["datei"]), lies("vorher", x["datei"])) for x in a["dateien"]]
        projekt = _projekt(a["projekt"])
        _tauschen(projekt, plan)
        hinweis = "↩ Zurückgenommen, dein Projekt ist wieder wie vorher."
        if a["projekt"] == N8N:
            alte = [rel for rel, _, alt in plan if alt is not None]
            if alte:
                _n8n_einspielen(projekt, alte)
            hinweis = "↩ Zurückgenommen. Ganz neue Abläufe stehen noch in n8n, die löschst du dort selbst."
    except Exception as e:
        return {"error": str(e)[:300]}
    _notiz(nr, "system", hinweis, status="zurueckgenommen")
    return {"ok": True}


def loeschen(nr):
    """Aufgabe und ihre Kopie entfernen. Was schon übernommen ist, bleibt im Projekt."""
    if nr in _laeuft:
        return {"error": "Halte die KI zuerst an."}
    def f(d):
        n = len(d["aufgaben"]); d["aufgaben"] = [a for a in d["aufgaben"] if a["nr"] != nr]
        return n != len(d["aufgaben"])
    if not _aendern(f):
        return {"error": "Diese Aufgabe gibt es nicht."}
    for teil in ("arbeit", "gesichert"):
        if (ORDNER / teil / str(int(nr))).exists():
            shutil.rmtree(ORDNER / teil / str(int(nr)), onexc=_frei)
    if hermes_werkstatt._da:
        threading.Thread(target=hermes_werkstatt.aufraeumen, args=(nr,), daemon=True).start()
    return {"ok": True}


# ---------- n8n ----------
def _n8n_holen():
    ziel = _projekt(N8N)
    ziel.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="n8n-", ignore_cleanup_errors=True) as t:
        H["n8n"].export_workflows(Path(t))
        neu = {p.name: p.read_bytes() for p in Path(t).glob("*.json")}
    for p in ziel.glob("*.json"):
        if p.name not in neu:
            p.unlink()
    for n, inhalt in neu.items():
        _schreiben(ziel / n, inhalt)


def bausteine():
    """Bausteine -> Versionen, die das n8n auf dem Laptop kennt (n8n_bausteine.json gehört zu N8N_VERSION in n8n_hub.py)."""
    try:
        return json.loads((Path(__file__).resolve().parent / "n8n_bausteine.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def ablauf_fehler(d):
    if not isinstance(d, dict) or not str(d.get("name") or "").strip():
        return "Der Name fehlt."
    knoten = d.get("nodes")
    if not isinstance(knoten, list) or not knoten or not all(isinstance(n, dict) and n.get("name") and n.get("type") and "parameters" in n for n in knoten):
        return "Die Bausteine sind unvollständig."
    namen = [n["name"] for n in knoten]
    if len(set(namen)) != len(namen):
        return "Zwei Bausteine heißen gleich."
    bekannt = bausteine()
    for n in knoten:
        if bekannt and n["type"].startswith(("n8n-nodes-base.", "@n8n/n8n-nodes-langchain.")):
            v = bekannt.get(n["type"])
            if not v:
                return f"Den Baustein {n['type']} („{n['name']}“) gibt es in diesem n8n nicht."
            if n.get("typeVersion", 1) not in v:
                return (f"Baustein „{n['name']}“ ({n['type']}): typeVersion {n.get('typeVersion', 1)} gibt es nicht, nur {', '.join(map(str, v))}. "
                        f"Nimm {v[-1]} und passe die parameters daran an.")
    if not isinstance(d.get("connections"), dict):
        return "Die Verbindungen fehlen."
    for von, arten in d["connections"].items():
        for ausgaenge in (arten or {}).values():
            for ziele in ausgaenge or []:
                for z in ziele or []:
                    if von not in namen or z.get("node") not in namen:
                        return f"Eine Verbindung führt ins Leere ({von} → {z.get('node')})."
    return n8n_wissen.fehler(d)


def _n8n_pruefen(nr):
    """Prüft die geänderten Abläufe und ergänzt, was n8n beim Einspielen braucht. -> Fehlertext oder None"""
    k, geaendert = _kopie(nr), False
    for x in aenderungen(nr)[1]:
        if x["art"] == "geloescht":
            return "Abläufe löscht du bitte selbst in n8n."
        if "/" in x["datei"] or not x["datei"].endswith(".json"):
            return f"„{x['datei']}“ ist kein Ablauf."
        try:
            d = json.loads((k / x["datei"]).read_text(encoding="utf-8"))
        except ValueError:
            return f"„{x['datei']}“ ist kein gültiges JSON."
        f = ablauf_fehler(d)
        if f:
            return f"{x['datei']}: {f}"
        if not d.get("id"):
            d["id"] = "".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(16))
            d.setdefault("settings", {}); d["active"] = False; geaendert = True
            (k / x["datei"]).write_text(json.dumps(d, ensure_ascii=False, indent=2), encoding="utf-8")
    if geaendert:
        stand, dateien = aenderungen(nr)
        _setzen(nr, stand=stand, dateien=dateien)
    return None


def _n8n_einspielen(projekt, namen):
    with tempfile.TemporaryDirectory(prefix="n8n-", ignore_cleanup_errors=True) as t:
        for n in namen:
            shutil.copyfile(projekt / n, Path(t) / n)
        ok, text = H["n8n"].import_workflows(Path(t))
    if not ok:
        raise RuntimeError("n8n hat den Ablauf nicht angenommen: " + text[-300:])
    for n in namen:
        d = json.loads((projekt / n).read_text(encoding="utf-8"))
        for k in d["nodes"]:
            pfad = str((k.get("parameters") or {}).get("path") or "")
            if k["type"].endswith(".webhook") and re.fullmatch(r"[\w/-]{1,80}", pfad) and H.get("ablauf_merken"):
                H["ablauf_merken"](d["name"], pfad)
                break
    return " Der Ablauf steht jetzt in n8n. Schalte ihn dort einmal auf „Aktiv“ und prüfe die Zugangsdaten."


# ---------- Anzeige ----------
def _kurz(a):
    l = _laeuft.get(a["nr"])
    return {k: a[k] for k in ("nr", "projekt", "titel", "ki", "status", "zeit")} | {"dateien": len(a["dateien"]), "schritt": l["schritt"] if l else ""}


def uebersicht():
    d = _laden()
    pro = projekte()
    weg, wurzel = d.get("versteckt") or [], Path(H["projekte"]())
    return {"projekte": [p | {"eigen": p["id"] == N8N or _ist_walter(wurzel / p["id"])} for p in pro if p["id"] not in weg],
            "versteckt": [p for p in pro if p["id"] in weg], "papierkorb": [{"id": p.name, "name": n, "zeit": z} for p, n, z in _papierkorb()], "korb_tage": KORB_TAGE, "n8n": any(p["id"] == N8N for p in pro), "kis": kis(), "claude": bool(claude_code.finden()), "ordner": str(H["projekte"]()),
            "aufgaben": [_kurz(a) for a in sorted(d["aufgaben"], key=lambda a: -a["zeit"])[:40]]}


def aufgabe(nr):
    a = _finden(_laden(), nr)
    return {**a, **_kurz(a), "dateien": a["dateien"]} if a else {"error": "Diese Aufgabe gibt es nicht."}


def vorschau(nr, datei):
    """Eine gebaute Webseite zum Ansehen am Handy: eine einzige HTML-Datei, eigene CSS- und JS-Dateien werden eingesetzt."""
    a = _finden(_laden(), nr)
    k = _kopie(nr)
    if not a or not str(datei).lower().endswith((".html", ".htm")) or datei not in [x["datei"] for x in a["dateien"]] or not (k / datei).is_file():
        return {"error": "Diese Seite gibt es hier nicht."}
    def lesen(ref):
        p = ((k / datei).parent / ref.split("?")[0]).resolve()
        return p.read_text(encoding="utf-8", errors="replace") if p.is_relative_to(k.resolve()) and p.is_file() and p.stat().st_size < 2**20 else None
    def js(m):
        t = lesen(m.group(2))
        return m.group() if t is None else "<script" + re.sub(r"""\ssrc=(["']).*?\1""", "", m.group(1)) + ">" + t.replace("</script", "<\\/script") + "</script>"
    def css(m):
        ref = re.search(r"""href=["']([^"']+)""", m.group())
        t = lesen(ref.group(1)) if ref and "stylesheet" in m.group() else None
        return m.group() if t is None else "<style>" + t.replace("</style", "") + "</style>"
    h = (k / datei).read_text(encoding="utf-8", errors="replace")[:2**20]
    h = re.sub(r"""<script((?:\s[^>]*)?\ssrc=["']([^"']+)["'][^>]*)>\s*</script>""", js, h, flags=re.I)
    return {"html": re.sub(r"<link\b[^>]*>", css, h, flags=re.I)}


def unterschied(nr, datei):
    a = _finden(_laden(), nr)
    if not a or datei not in [x["datei"] for x in a["dateien"]] or not _kopie(nr).exists():
        return {"error": "Diese Datei gibt es hier nicht."}
    t = _patch(nr, datei)
    return {"text": t[:60000], "gekuerzt": len(t) > 60000}

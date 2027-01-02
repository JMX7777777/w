"""Claude Code als Gehirn: Watson denkt mit dem Claude Code, das der Besitzer selbst installiert und mit seinem
eigenen Claude-Abo angemeldet hat (wie backtalk von jaredrhod). Watson startet dafür `claude -p` auf diesem PC.

Wichtig (16.12.2026):
  - Claude Code bekommt KEINE eigenen Werkzeuge (`--tools ""`): Es darf nichts am PC lesen, schreiben oder starten.
    Watsons Werkzeuge laufen wie immer über Watson selbst (Claude wünscht sie sich in <werkzeug>-Blöcken).
  - Ein API-Schlüssel in der Umgebung wird entfernt -> es wird nie still über die bezahlte Anthropic-API abgerechnet.
  - Läuft in einem eigenen, leeren Ordner, ohne Einstellungen/MCP-Server/gespeicherte Sitzungen.
  - Grenze des Abos erreicht oder nicht angemeldet -> Fehler „Claude Code: …“, Watson springt auf ein anderes Gehirn.
  - Ob Anthropic diese Nutzung erlaubt, regeln deren Nutzungsbedingungen; jeder braucht sein eigenes Claude Code + Abo.
"""
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
from pathlib import Path
import notaus

PREFIX = "claude-code/"                 # Gehirn-Kennung in Watson: claude-code/<modell>
MODELLE = ["sonnet", "opus", "haiku"]
STANDARD = "sonnet"
ENTFERNEN = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN")
H = {}                                  # Helfer aus watson_studio: load_config, save_config, daten (Ordner)

WERKZEUG_RE = re.compile(r"<werkzeug>\s*(.*?)\s*</werkzeug>", re.S)
FAST_LEER = 0.95                        # ab 95 % verbrauchtem Kontingent wird der Wächter wach (Wunsch JMX, 16.12.2026)
_kontingent = {}                        # zuletzt gemeldete Auslastung je Zeitfenster: {"five_hour": (0.74, resetsAt)}


class ClaudeFehler(RuntimeError):
    def __init__(self, art, text):
        super().__init__("Claude Code: " + text)
        self.art = art


def init(**helfer):
    H.update(helfer)


def _cfg():
    return H["load_config"]() if "load_config" in H else {}


def _cfg_setzen(**werte):
    cfg = _cfg()
    cfg.update(werte)
    if "save_config" in H:
        H["save_config"](cfg)


def finden():
    """Pfad zu `claude` oder None."""
    p = shutil.which("claude")
    if p:
        return p
    for k in (Path.home() / ".local" / "bin" / "claude.exe", Path.home() / ".local" / "bin" / "claude"):
        if k.exists():
            return str(k)
    return None


def ist_claude(model):
    return str(model or "").startswith(PREFIX)


def modell_id(cfg=None):
    cfg = cfg or _cfg()
    m = cfg.get("claude_code_modell") or STANDARD
    return PREFIX + (m if m in MODELLE else STANDARD)


def aktiv(cfg=None):
    """Soll Watson mit Claude Code denken? (eingeschaltet, installiert, nicht abgemeldet)"""
    cfg = cfg or _cfg()
    return bool(cfg.get("claude_code_an")) and cfg.get("claude_code_status") != "anmelden" and bool(finden())


def fuer_texte(cfg=None):
    """Für einzelne Schreibarbeiten (Predigt wiedergeben, 27.12.2026): das eigene Claude-Abo auch dann nehmen, wenn es im Gespräch
    nicht das Hauptgehirn ist – wie schon bei Kundengespräch und Bibel. Nicht abgemeldet, nicht in einer Pause."""
    cfg = cfg or _cfg()
    return cfg.get("claude_code_status") != "anmelden" and (cfg.get("claude_code_pause_bis") or 0) < time.time() and bool(finden())


def bereit(cfg=None):
    """Darf Watson jetzt Claude Code fragen? (aktiv und nicht in einer Pause wegen Grenze/Störung)"""
    cfg = cfg or _cfg()
    return aktiv(cfg) and (cfg.get("claude_code_pause_bis") or 0) < time.time()


def status():
    cfg = _cfg()
    pause = cfg.get("claude_code_pause_bis", 0) or 0
    return {"gefunden": bool(finden()), "an": bool(cfg.get("claude_code_an")),
            "modell": (modell_id(cfg)[len(PREFIX):]), "modelle": list(MODELLE),
            "zustand": cfg.get("claude_code_status", ""),
            "pause_bis": time.strftime("%H:%M", time.localtime(pause)) if pause > time.time() else ""}


# ---------------- Gespräch umwandeln ----------------
def _text(inhalt):
    if isinstance(inhalt, str):
        return inhalt
    if isinstance(inhalt, list):                 # Chat-Format mit Teilen -> nur Text (Bilder gehen hier nicht mit)
        return "\n".join(t.get("text", "") for t in inhalt if isinstance(t, dict) and t.get("type") == "text")
    return str(inhalt or "")


def _werkzeug_text(tools):
    zeilen = []
    for t in tools or []:
        f = t.get("function") or {}
        if t.get("type") != "function" or not f.get("name"):
            continue
        zeilen.append(f"- {f['name']}: {f.get('description', '')}\n  Parameter: "
                      + json.dumps(f.get("parameters") or {"type": "object", "properties": {}}, ensure_ascii=False))
    if not zeilen:
        return ""
    return ("WERKZEUGE: Du kannst Watsons Werkzeuge benutzen. Um eins zu benutzen, schreib einen Block\n"
            '<werkzeug>{"name": "…", "arguments": {…}}</werkzeug>\n'
            "(auch mehrere hintereinander) und sonst höchstens einen kurzen Satz. Watson führt sie aus und schickt dir "
            "die Ergebnisse. Erfinde keine Ergebnisse. Verfügbare Werkzeuge:\n" + "\n".join(zeilen))


def _aufruf_block(name, argumente):
    try:
        args = json.loads(argumente or "{}")
    except ValueError:
        args = {}
    return "<werkzeug>" + json.dumps({"name": name, "arguments": args}, ensure_ascii=False) + "</werkzeug>"


def umwandeln(messages, tools=None):
    """Watsons Gesprächsformat (wie OpenRouter/Chat-Completions) -> (Anweisungen, Gesprächstext für `claude -p`)."""
    anweisungen, teile, namen = [], [], {}
    for m in messages:
        rolle = m.get("role")
        if rolle == "system":
            anweisungen.append(_text(m.get("content")))
        elif rolle == "assistant":
            stueck = [_text(m.get("content")).strip()]
            for c in m.get("tool_calls") or []:
                f = c.get("function") or {}
                namen[c.get("id")] = f.get("name", "")
                stueck.append(_aufruf_block(f.get("name", ""), f.get("arguments")))
            teile.append("[Watson]\n" + "\n".join(s for s in stueck if s))
        elif rolle == "tool":
            teile.append(f"[Ergebnis {namen.get(m.get('tool_call_id'), 'Werkzeug')}]\n" + _text(m.get("content")))
        else:
            teile.append("[Nutzer]\n" + _text(m.get("content")))
    wz = _werkzeug_text(tools)
    system = "\n\n".join(a for a in anweisungen + [wz] if a)
    prompt = ("Bisheriges Gespräch:\n\n" + "\n\n".join(teile) +
              "\n\nAntworte jetzt als Watson auf die letzte Nachricht (ohne „[Watson]“ davor).")
    return system, prompt


def antwort_lesen(text):
    """Antwort von Claude -> Watsons Nachricht {"content", "tool_calls"} (Werkzeug-Blöcke werden zu Aufrufen)."""
    aufrufe, text = [], text or ""

    def ersetzen(mm):
        try:
            d = json.loads(mm.group(1))
            name = d["name"]
        except (ValueError, KeyError, TypeError):
            return mm.group(0)                   # kaputter Block bleibt als Text stehen
        aufrufe.append({"id": f"call_{len(aufrufe)}_{int(time.time() * 1000)}", "type": "function",
                        "function": {"name": name, "arguments": json.dumps(d.get("arguments") or {}, ensure_ascii=False)}})
        return ""
    rest = WERKZEUG_RE.sub(ersetzen, text)
    return {"role": "assistant", "content": rest.strip(), "tool_calls": aufrufe}


# ---------------- Claude Code fragen ----------------
def kontingent_merken(info):
    """Merkt sich, wie viel vom Claude-Abo verbraucht ist (aus dem rate_limit_event von `claude -p`)."""
    for name, w in ((info.get("unifiedWindows") or {}).items()):
        try:
            _kontingent[name] = (float(w.get("utilization")), float(w.get("resetsAt") or 0))
        except (TypeError, ValueError):
            pass


def auslastung():
    """Höchste noch gültige Auslastung (0..1) über alle Zeitfenster; abgelaufene Fenster zählen nicht."""
    jetzt = time.time()
    werte = [u for u, bis in _kontingent.values() if not bis or bis > jetzt]
    return max(werte, default=0.0)


def fast_leer():
    """True, wenn das Claude-Kontingent zu mindestens 95 % verbraucht ist -> der Wächter wird wach."""
    return auslastung() >= FAST_LEER


def fast_leer_hinweis():
    if not fast_leer():
        return ""
    return (f"🛡️ Dein Claude-Kontingent ist zu {int(auslastung() * 100)} % verbraucht – der Datenschutz-Wächter ist "
            "jetzt wach (ab 95 %), damit beim Umspringen auf ein anderes Gehirn nichts ungeschützt rausgeht.")


def _fehler_einordnen(text):
    t = (text or "").lower()
    if "limit" in t or "rate" in t or "usage" in t:
        _cfg_setzen(claude_code_pause_bis=time.time() + 30 * 60, claude_code_status="grenze")
        raise ClaudeFehler("grenze", "Grenze deines Claude-Abos erreicht – ich frage ein anderes Gehirn.")
    if "login" in t or "api key" in t or "authenticat" in t or "oauth" in t:
        _cfg_setzen(claude_code_status="anmelden")
        raise ClaudeFehler("anmelden", "Claude Code ist nicht angemeldet. Öffne einmal Claude Code und melde dich an.")
    _cfg_setzen(claude_code_pause_bis=time.time() + 5 * 60)
    raise ClaudeFehler("fehler", (text or "unbekannter Fehler")[:200])


def _mitlesen(args, prompt, timeout, satz_cb, oeffnen, **kw):
    """Wie subprocess.run, aber jede Zeile sofort lesen: fertige Sätze gehen gleich an satz_cb (Satz für Satz
    sprechen, während Claude noch schreibt). Gibt ein CompletedProcess mit allen Zeilen zurück."""
    import satzstrom
    p = oeffnen(args + ["--include-partial-messages"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", **kw)
    zu_lange = []

    def abbrechen():
        zu_lange.append(1)
        try:
            p.kill()
        except Exception:
            pass
    uhr = threading.Timer(timeout, abbrechen)
    uhr.daemon = True
    uhr.start()
    zeilen, saetzer = [], satzstrom.Saetzer()
    try:
        try:
            p.stdin.write(prompt)
            p.stdin.close()
        except OSError:
            pass
        for zeile in p.stdout:
            zeilen.append(zeile)
            try:
                e = json.loads(zeile)
                d = (e.get("event") or {}) if e.get("type") == "stream_event" else {}
                stueck = (d.get("delta") or {}).get("text") if d.get("type") == "content_block_delta" else None
            except (ValueError, AttributeError):
                continue
            if stueck:
                for satz in saetzer.futter(stueck):
                    try:
                        satz_cb(satz)
                    except Exception:
                        pass
        p.wait()
    finally:
        uhr.cancel()
    notaus.sperre()
    if zu_lange:
        raise subprocess.TimeoutExpired(args, timeout)
    return subprocess.CompletedProcess(args, p.returncode, "".join(zeilen), "")


def nachricht(model, messages, tools=None, timeout=180, starten=notaus.run, satz_cb=None,
              oeffnen=notaus.popen):
    """Wie brain_message: -> ({"content": text, "tool_calls": [...]}, benutztes_modell).
    satz_cb: bekommt jeden fertigen Satz, sobald Claude ihn geschrieben hat (nie Werkzeug-Blöcke)."""
    notaus.sperre()
    exe = finden()
    if not exe:
        raise ClaudeFehler("fehlt", "nicht gefunden. Installiere Claude Code und melde dich mit deinem Claude-Abo an.")
    modell = str(model)[len(PREFIX):] if ist_claude(model) else STANDARD
    if modell not in MODELLE:
        modell = STANDARD
    system, prompt = umwandeln(messages, tools)
    ordner = Path(H.get("daten") or tempfile.gettempdir()) / "claude-code"
    ordner.mkdir(parents=True, exist_ok=True)
    fd, sys_datei = tempfile.mkstemp(prefix="anweisungen-", suffix=".txt", dir=str(ordner))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(system or "Du bist Watson, ein hilfsbereiter Assistent.")
        args = [exe, "-p", "--tools", "", "--strict-mcp-config", "--setting-sources", "",
                "--no-session-persistence", "--model", modell, "--system-prompt-file", sys_datei,
                "--output-format", "stream-json", "--verbose"]   # stream-json meldet auch die Auslastung des Abos
        env = {k: v for k, v in os.environ.items() if k not in ENTFERNEN}
        try:
            if satz_cb:
                r = _mitlesen(args, prompt, timeout, satz_cb, oeffnen, cwd=str(ordner), env=env,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            else:
                r = starten(args, input=prompt, capture_output=True, text=True, encoding="utf-8", errors="replace",
                            timeout=timeout, cwd=str(ordner), env=env,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except subprocess.TimeoutExpired:
            raise ClaudeFehler("timeout", f"Timeout – keine Antwort nach {timeout} s.")
        except OSError as e:
            raise ClaudeFehler("fehlt", f"konnte nicht gestartet werden ({e}).")
    finally:
        try:
            os.remove(sys_datei)
        except OSError:
            pass
    d = None
    for zeile in (r.stdout or "").strip().splitlines():
        try:
            e = json.loads(zeile)
        except ValueError:
            continue
        if isinstance(e, dict) and e.get("type") == "rate_limit_event":
            kontingent_merken(e.get("rate_limit_info") or {})
        elif isinstance(e, dict) and (e.get("type") == "result" or "result" in e):
            d = e
    if d is None:
        _fehler_einordnen((r.stderr or r.stdout or "").strip())
    if d.get("is_error") or d.get("subtype") not in (None, "success"):
        _fehler_einordnen(str(d.get("result") or d.get("subtype") or r.stderr))
    if _cfg().get("claude_code_status") not in (None, "", "ok"):
        _cfg_setzen(claude_code_status="ok")
    return antwort_lesen(str(d.get("result") or "")), PREFIX + modell

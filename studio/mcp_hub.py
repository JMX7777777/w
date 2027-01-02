"""
Watsons MCP-Steckdose.

MCP (Model Context Protocol) ist ein Standard, mit dem KI-Programme fertige Werkzeuge
"einstecken" können: Webseiten lesen, Dateien, Mail, Kalender, Browser, n8n …
Die Werkzeuge stehen in mcp.json - im selben Format wie bei Claude Desktop,
damit man Beispiele aus GitHub-Anleitungen direkt übernehmen kann.
"""
import asyncio
import json
import os
import re
import threading
from contextlib import AsyncExitStack
from pathlib import Path
import notaus

from mcp import ClientSession, StdioServerParameters, types
from mcp.client.stdio import stdio_client
from mcp.shared.exceptions import MCPError
from mcp_types.jsonrpc import HEADER_MISMATCH

ANTWORT_FRIST = 120           # so lange darf ein Dienst für EINE Antwort brauchen
NUTZER_FRIST = 900            # so lange darf der Nutzer über eine Rückfrage nachdenken
ABGELEHNT = "FEHLER: Der Nutzer hat Nein gesagt. Es wurde nichts geändert."


async def _nie_selbst(kontext, frage):
    """Watson beantwortet Rückfragen eines Dienstes nie selbst; der Weg zum Nutzer ist McpHub._rueckfrage."""
    return types.ElicitResult(action="decline")


def _ja_antwort(schema):
    """Antwort für „einmal erlauben“ – oder None, wenn der Dienst etwas anderes wissen will als Ja oder Nein."""
    felder = (schema or {}).get("properties") or {}
    if not felder:
        return {}
    if len(felder) != 1:
        return None
    name, f = next(iter(felder.items()))
    if "ALLOW_ONCE" in (f.get("enum") or []):
        return {name: "ALLOW_ONCE"}
    return {name: True} if f.get("type") == "boolean" else None


def _safe(name):
    return re.sub(r"[^A-Za-z0-9_-]", "_", name)[:30]


# Große Server als Nachschlagewerk (19.12.2026): REA hat 288 Werkzeuge (~500.000 Zeichen Beschreibung). Alle
# mitzuschicken legt jedes Gehirn lahm (viele nehmen höchstens 128 Werkzeuge). Ab KATALOG_AB Werkzeugen bekommt
# das Gehirn nur „suchen“ und „benutzen“ – und kommt so trotzdem an ALLE heran. mcp.json: "katalog": true/false.
KATALOG_AB = 40
SUCHEN, BENUTZEN = "katalog_suchen", "katalog_benutzen"


def nur_https(url):
    return url.startswith("https://")


def _woerter(text):
    return set(re.findall(r"[a-z0-9]{3,}", str(text or "").lower().replace("_", " ")))


class _Verwalter:
    """Hält eine Verbindung offen, bis sie geschlossen wird."""
    def __init__(self):
        self.bereit, self.stopp, self.task = asyncio.Event(), asyncio.Event(), None

    async def aclose(self):
        self.stopp.set()
        if self.task and not self.task.done():
            await asyncio.wait({self.task}, timeout=8)
            if not self.task.done():
                self.task.cancel()


class McpHub:
    def __init__(self, config_file: Path):
        self.config_file = config_file
        self.loop = asyncio.new_event_loop()
        threading.Thread(target=self.loop.run_forever, daemon=True).start()
        self.servers = {}      # name -> {"session", "tools", "error", "trusted", "stack"}
        self.lock = threading.Lock()

    # ---------- Konfiguration ----------
    def read_config(self):
        if not self.config_file.exists():
            return {}
        data = json.loads(self.config_file.read_text(encoding="utf-8"))
        return data.get("mcpServers", {})

    def _run(self, coro, timeout=60):
        return asyncio.run_coroutine_threadsafe(coro, self.loop).result(timeout)

    # ---------- Verbinden ----------
    async def _connect_one(self, name, spec, anmelde_weg=None, nochmal=False):
        """Verbindet ein Werkzeug. Jede Verbindung gehört einem eigenen Verwalter (_Verwalter): Er öffnet und schließt
        sie selbst – so reißt eine abgebrochene Verbindung nichts anderes mit (31.12.2026)."""
        entry = {"session": None, "tools": [], "error": "", "trusted": bool(spec.get("trusted")),
                 "safe_tools": set(spec.get("safe_tools", [])),
                 "stack": None, "disabled": bool(spec.get("disabled")),
                 "katalog": spec.get("katalog"), "beschreibung": str(spec.get("beschreibung") or "")[:400]}
        if entry["disabled"]:
            entry["error"] = "ausgeschaltet"
            return entry
        entry["stack"] = verwalter = _Verwalter()
        verwalter.task = asyncio.ensure_future(self._verwalte(name, spec, anmelde_weg, entry, verwalter))
        await verwalter.bereit.wait()
        if entry.get("erneuern") and not nochmal:      # Zugang war vorzeitig ungültig: einmal still erneuern
            return await self._connect_one(name, spec, anmelde_weg, nochmal=True)
        return entry

    async def _verwalte(self, name, spec, anmelde_weg, entry, verwalter):
        try:
            async with AsyncExitStack() as stack:
                # Node.js/npm immer im Suchpfad, auch wenn Windows den neuen PATH noch nicht kennt
                env = dict(os.environ)
                extra = [r"C:\Program Files\nodejs", os.path.expandvars(r"%APPDATA%\npm")]
                env["PATH"] = os.pathsep.join(extra + [env.get("PATH", "")])
                # Platzhalter wie ${WATSON:n8n_api_key} aus Watsons Einstellungen füllen (Schlüssel stehen nicht in mcp.json)
                try:
                    settings = json.loads((self.config_file.parent / "einstellungen.json").read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    settings = {}
                def _wert(name):
                    try:                      # Schlüssel kommen aus dem verschlüsselten Tresor
                        import tresor
                        v = tresor.lesen(name)
                        if v:
                            return v
                    except Exception:
                        pass
                    return str(settings.get(name, ""))
                # Nur erlaubte Schlüssel einsetzen: n8n und die eigens für Werkzeuge angelegten (mcp_…) –
                # nie den OpenRouter-Schlüssel, das Handy-Passwort oder Kanal-Zugänge
                def _erlaubt(name):
                    return name == "n8n_api_key" or name.startswith("mcp_")
                fuellen = lambda v: re.sub(r"\$\{WATSON:(\w+)\}", lambda m: _wert(m.group(1)) if _erlaubt(m.group(1)) else "", str(v))
                if spec.get("url"):
                    # Online-Dienst (läuft beim Anbieter) – nur über verschlüsseltes https
                    url = str(spec["url"])
                    if not nur_https(url):
                        raise ValueError("Online-Werkzeuge nur über https")
                    from mcp.client.streamable_http import create_mcp_http_client, streamable_http_client
                    kopf = {k: fuellen(v) for k, v in (spec.get("headers") or {}).items()}
                    import verbinden              # Anmeldung im Browser (Seite „Verbinden“)
                    auth = await verbinden.zugang(name, spec, anmelde_weg)
                    client = await stack.enter_async_context(create_mcp_http_client(headers=kopf or None, auth=auth))
                    streams = await stack.enter_async_context(streamable_http_client(url, http_client=client))
                    read, write = streams[0], streams[1]
                else:
                    for k, v in (spec.get("env") or {}).items():
                        env[k] = fuellen(v)
                    params = StdioServerParameters(command=spec["command"], args=spec.get("args", []),
                                                   env=env, cwd=spec.get("cwd"))
                    read, write = await stack.enter_async_context(stdio_client(params))
                neu = spec.get("anmeldung") == "google"      # Google ändert nur etwas, wenn der Nutzer Googles Rückfrage bejaht
                session = await stack.enter_async_context(ClientSession(read, write, **({
                    "elicitation_callback": _nie_selbst,
                    "elicitation_capabilities": types.ElicitationCapability(form=types.FormElicitationCapability())} if neu else {})))
                try:
                    if neu:                                  # dafür braucht es die neuere Fassung des Protokolls
                        await asyncio.wait_for(session.discover(), 30)
                except MCPError:
                    neu = False
                if not neu:
                    await asyncio.wait_for(session.initialize(), anmelde_weg.frist + 60 if anmelde_weg else 30)   # Zeit für die Anmeldung im Browser
                tools = (await asyncio.wait_for(session.list_tools(), 30)).tools
                entry.update(session=session, tools=tools)
                if spec.get("anmeldung"):         # bekannte Dienste: Lesen ohne Nachfrage, alles andere fragt
                    import verbinden
                    if (verbinden.dienst(name) or {}).get("url") == spec.get("url"):
                        entry["safe_tools"] |= {t.name for t in tools if getattr(t.annotations, "read_only_hint", None)
                                                or getattr(t.annotations, "readOnlyHint", None)}
                verwalter.bereit.set()
                await verwalter.stopp.wait()
            entry["session"] = None
        except BaseException as e:            # auch Abbrüche aus dem Inneren der Verbindung
            entry["session"] = None
            entry["error"] = f"{type(e).__name__}: {e}"[:300]
            import verbinden
            klar = verbinden._drin(e, verbinden.Verstaendlich)
            if klar:
                entry["error"] = str(klar)
            elif verbinden._drin(e, verbinden.Erneuern):
                entry["erneuern"] = True
            elif spec.get("url") and verbinden.braucht_anmeldung(e):
                entry["anmelden"] = True
                entry["error"] = "Bitte auf der Seite „Verbinden“ anmelden."
            elif spec.get("url") and "https" not in entry["error"]:
                entry["error"] = ("Der Online-Dienst hat abgelehnt – meist verlangt er eine Anmeldung oder einen Schlüssel "
                                  "beim Anbieter. (" + entry["error"][:160] + ")")
        finally:
            verwalter.bereit.set()

    async def _connect_all(self):
        for e in self.servers.values():
            try:
                if e["stack"]:
                    await e["stack"].aclose()
            except Exception:
                pass
        self.servers = {}
        for name, spec in self.read_config().items():
            self.servers[name] = await self._connect_one(name, spec)

    def reload(self):
        with self.lock:
            try:
                self._run(self._connect_all(), timeout=180)
            except json.JSONDecodeError as e:
                self.servers = {}
                return {"error": f"mcp.json hat einen Schreibfehler: {e}"}
        return {"ok": True}

    # ---------- Auskunft ----------
    def status(self):
        return [{"name": n, "ok": e["session"] is not None, "error": e["error"], "trusted": e["trusted"],
                 "anmelden": bool(e.get("anmelden")), "safe_count": len(e["safe_tools"]),
                 "tools": [{"name": t.name, "description": (t.description or "")[:200],
                            "asks": not (e["trusted"] or t.name in e["safe_tools"])} for t in e["tools"]]}
                for n, e in self.servers.items()]

    def _ist_katalog(self, e):
        return e["katalog"] if isinstance(e.get("katalog"), bool) else len(e["tools"]) >= KATALOG_AB

    def _katalog_tools(self, n, e):
        was = e.get("beschreibung") or f"Werkzeuge von „{n}“"
        return [
            {"type": "function", "function": {
                "name": f"{_safe(n)}__{SUCHEN}",
                "description": (f"{was}. Dieser Werkzeugkasten hat {len(e['tools'])} Werkzeuge – zu viele, um alle zu "
                                f"zeigen. Such hier zuerst mit englischen Stichworten das passende Werkzeug; du bekommst "
                                f"Name, Beschreibung und Bauplan der Argumente. Dann benutze es mit {_safe(n)}__{BENUTZEN}. "
                                "Suchen kostet nichts und startet nichts."),
                "parameters": {"type": "object", "properties": {
                    "stichworte": {"type": "string", "description": "Englische Stichworte, z. B. „electron app“, "
                                                                   "„windows exe imports“, „android apk“, „guidance“"},
                    "anzahl": {"type": "integer", "description": "Wie viele Treffer (Standard 6, höchstens 15)"}},
                    "required": ["stichworte"]}}},
            {"type": "function", "function": {
                "name": f"{_safe(n)}__{BENUTZEN}",
                "description": f"Benutzt ein Werkzeug aus „{n}“, das du vorher mit {_safe(n)}__{SUCHEN} gefunden hast. "
                               "Gib den genauen Namen und die Argumente nach seinem Bauplan an.",
                "parameters": {"type": "object", "properties": {
                    "werkzeug": {"type": "string", "description": "Genauer Name aus der Suche"},
                    "argumente": {"type": "object", "description": "Argumente nach dem Bauplan des Werkzeugs"}},
                    "required": ["werkzeug"]}}}]

    def openai_tools(self):
        """Werkzeuge im Format, das die Gehirne (über OpenRouter) verstehen."""
        out = []
        for n, e in self.servers.items():
            if self._ist_katalog(e):
                out.extend(self._katalog_tools(n, e))
                continue
            for t in e["tools"]:
                out.append({"type": "function", "function": {
                    "name": f"{_safe(n)}__{_safe(t.name)}"[:64],
                    "description": (t.description or t.name)[:1000],
                    "parameters": getattr(t, "input_schema", None) or getattr(t, "inputSchema", None)
                                  or {"type": "object", "properties": {}},
                }})
        return out

    def _katalog(self, fullname):
        """-> (server, entry, "suchen"/"benutzen") wenn fullname ein Nachschlagewerk-Werkzeug ist, sonst None."""
        for n, e in self.servers.items():
            if self._ist_katalog(e):
                if fullname == f"{_safe(n)}__{SUCHEN}":
                    return n, e, "suchen"
                if fullname == f"{_safe(n)}__{BENUTZEN}":
                    return n, e, "benutzen"
        return None

    def ist_katalog_suche(self, fullname):
        k = self._katalog(fullname)
        return bool(k and k[2] == "suchen")

    def find(self, fullname, args=None):
        k = self._katalog(fullname)
        if k:          # beim Benutzen zählt (auch für die Erlaubnis) das echte Werkzeug
            return k[0], (str((args or {}).get("werkzeug") or "") if k[2] == "benutzen" else SUCHEN), k[1]
        for n, e in self.servers.items():
            for t in e["tools"]:
                if f"{_safe(n)}__{_safe(t.name)}"[:64] == fullname:
                    return n, t.name, e
        return None, None, None

    def _suchen(self, n, e, args):
        frage = _woerter(args.get("stichworte"))
        try:
            anzahl = max(1, min(15, int(args.get("anzahl") or 6)))
        except (TypeError, ValueError):
            anzahl = 6
        wertung = []
        for t in e["tools"]:
            name_w, text_w = _woerter(t.name), _woerter(t.description)
            punkte = 3 * len(frage & name_w) + len(frage & text_w)
            if punkte:
                wertung.append((-punkte, t.name, t))
        wertung.sort(key=lambda x: (x[0], x[1]))
        if not wertung:
            return (f"Nichts gefunden für „{args.get('stichworte')}“. Versuch andere englische Stichworte "
                    "(z. B. inspect, analyze, strings, imports, android, javascript, web, guidance).")
        teile = []
        for _, name, t in wertung[:anzahl]:
            plan = json.dumps(getattr(t, "inputSchema", None) or getattr(t, "input_schema", None) or {}, ensure_ascii=False)
            teile.append(f"### {name}\n{(t.description or '')[:700]}\nBauplan der Argumente: {plan[:1500]}")
        return (f"{len(wertung)} passende von {len(e['tools'])} Werkzeugen, die besten {min(anzahl, len(wertung))}:\n\n"
                + "\n\n".join(teile) + f"\n\nBenutze eins mit {_safe(n)}__{BENUTZEN} (werkzeug = genauer Name).")

    # ---------- Benutzen ----------
    def _wieder_da(self, server, entry):
        """Online-Dienst nach Funkloch oder Standby neu verbinden (öffnet nie ein Anmeldefenster)."""
        if entry["session"] or entry.get("anmelden"):
            return entry
        spec = self.read_config().get(server) or {}
        if not spec.get("url"):
            return entry
        neu = self._run(self._connect_one(server, spec), timeout=80)
        if not neu["session"]:
            neu["tools"] = entry["tools"]      # Werkzeuge bleiben bekannt, der nächste Versuch darf es wieder probieren
        self.servers[server] = neu
        return neu

    async def _anruf(self, entry, tool, arguments, frage=None):
        """Ruft ein Werkzeug auf. Fragt der Dienst vorher nach, entscheidet der Nutzer (`frage(titel, text)` -> bool)."""
        weiter = {}
        for _ in range(4):
            try:
                r = await self._runde(entry, tool, arguments, weiter)
            except MCPError as e:
                if e.code != HEADER_MISMATCH:
                    raise
                await asyncio.wait_for(entry["session"].list_tools(), 30)      # Dienst hat sein Werkzeug geändert; nichts wurde ausgeführt
                r = await self._runde(entry, tool, arguments, weiter)
            if not isinstance(r, types.InputRequiredResult):
                return r
            antworten, nein = {}, False
            for k, bitte in (r.input_requests or {}).items():
                a = await self._rueckfrage(entry, bitte, frage)
                nein = nein or a.action != "accept"
                antworten[k] = a
            weiter = {"input_responses": antworten, "request_state": r.request_state}
            if nein:
                try:
                    await self._runde(entry, tool, arguments, weiter)           # dem Dienst das Nein mitteilen
                except Exception:
                    pass
                return types.CallToolResult(content=[types.TextContent(type="text", text=ABGELEHNT[8:])], is_error=True)
        raise RuntimeError("Der Dienst fragt immer wieder nach.")

    async def _rueckfrage(self, entry, bitte, frage):
        nein = types.ElicitResult(action="decline")
        p = getattr(bitte, "params", None)
        ja = _ja_antwort(getattr(p, "requested_schema", None)) if isinstance(p, types.ElicitRequestFormParams) else None
        if ja is None or not frage:
            return nein
        text = re.sub(r" *\n", "\n", p.message.replace("**", "")).replace("You have a conflict", "Zu dieser Zeit hast du schon etwas vor")
        try:
            ok = await asyncio.wait_for(asyncio.to_thread(frage, "✋ Darf Watson das für dich tun?", text), NUTZER_FRIST + 30)
        except asyncio.TimeoutError:
            ok = False
        return types.ElicitResult(action="accept", content=ja) if ok is True else nein

    async def _runde(self, entry, tool, arguments, weiter):
        """Eine Anfrage; merkt sofort, wenn die Verbindung währenddessen abreißt (statt lange zu warten)."""
        anruf = asyncio.ensure_future(entry["session"].call_tool(tool, arguments, allow_input_required=True, **weiter))
        verwalter = getattr(entry["stack"], "task", None)
        await asyncio.wait({anruf} | ({verwalter} if verwalter else set()), timeout=ANTWORT_FRIST, return_when=asyncio.FIRST_COMPLETED)
        if not anruf.done():
            anruf.cancel()
            raise RuntimeError(entry["error"] or "Der Dienst hat nicht rechtzeitig geantwortet.")
        if anruf.exception() and verwalter:            # kurz warten: Der Verwalter weiß, ob die Verbindung abgerissen ist
            await asyncio.wait({verwalter}, timeout=0.5)
        return anruf.result()

    def call(self, fullname, arguments, frage=None):
        notaus.sperre()
        k = self._katalog(fullname)
        if k and k[2] == "suchen":
            return self._suchen(k[0], k[1], arguments or {})
        if k:
            name = str((arguments or {}).get("werkzeug") or "")
            if not any(t.name == name for t in k[1]["tools"]):
                return (f"FEHLER: Das Werkzeug „{name}“ gibt es in „{k[0]}“ nicht. Such zuerst mit "
                        f"{_safe(k[0])}__{SUCHEN} und nimm den genauen Namen.")
            if not k[1]["session"]:
                return f"Werkzeug {name} ist nicht verfügbar."
            argumente = (arguments or {}).get("argumente") or {}
            if isinstance(argumente, str):
                try:
                    argumente = json.loads(argumente)
                except ValueError:
                    return "FEHLER: „argumente“ muss ein Objekt sein (z. B. {\"path\": \"C:\\\\datei.exe\"})."
            server, tool, entry = k[0], name, k[1]
            arguments = argumente
        else:
            server, tool, entry = self.find(fullname)
        if not entry:
            return f"Werkzeug {fullname} ist nicht verfügbar."
        entry = self._wieder_da(server, entry)
        if not entry["session"]:
            return f"FEHLER: Werkzeug {fullname} ist nicht verfügbar. {entry['error']}"
        try:
            result = self._run(self._anruf(entry, tool, arguments or {}, frage), timeout=2 * NUTZER_FRIST)
        except Exception as e:
            # Hat der Dienst nur die alte Sitzung vergessen, wurde nichts ausgeführt -> neu verbinden, einmal wiederholen
            # (dasselbe gilt, wenn er nur den Zugang abgelehnt hat und Watson ihn erneuern kann)
            if not entry.get("erneuern") and not re.search(r"session (terminated|not found|expired)", str(e), re.I):
                raise
            entry["session"] = None
            entry = self._wieder_da(server, entry)
            if not entry["session"]:
                return f"FEHLER: Werkzeug {fullname} ist nicht verfügbar. {entry['error']}"
            result = self._run(self._anruf(entry, tool, arguments or {}, frage), timeout=2 * NUTZER_FRIST)
        texts = []
        for c in result.content:
            if getattr(c, "type", "") == "text":
                texts.append(c.text)
            else:
                texts.append(f"[{getattr(c, 'type', 'Inhalt')}]")
        text = "\n".join(texts) or "(keine Ausgabe)"
        if getattr(result, "is_error", False) or getattr(result, "isError", False):
            text = "FEHLER: " + text
        return text[:12000]

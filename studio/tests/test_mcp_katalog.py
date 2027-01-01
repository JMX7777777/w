"""Große Werkzeug-Server als Nachschlagewerk (19.12.2026, Wunsch des Nutzers: „alles von REA in Walter“).

REA hat 288 Werkzeuge (~500.000 Zeichen Beschreibung). Alle mitzuschicken legt jedes Gehirn lahm (viele nehmen
höchstens 128 Werkzeuge). Darum bekommt Walter bei großen Servern zwei Werkzeuge: suchen und benutzen –
und kommt so an ALLE heran.
"""
import asyncio
import json
import types
from pathlib import Path

import mcp_hub


class FalscheSitzung:
    def __init__(self):
        self.aufrufe = []

    async def call_tool(self, name, args, **k):
        self.aufrufe.append((name, args))
        return types.SimpleNamespace(content=[types.SimpleNamespace(type="text", text=f"ok {name}")], isError=False)


def _werkzeug(name, beschreibung):
    return types.SimpleNamespace(name=name, description=beschreibung,
                                 inputSchema={"type": "object", "properties": {"path": {"type": "string"}}})


def _hub(anzahl, trusted=False, safe=()):
    hub = mcp_hub.McpHub(Path("gibt-es-nicht.json"))
    tools = [_werkzeug(f"inspect_thing_{i}", f"Inspect thing number {i} in a binary") for i in range(anzahl - 2)]
    tools += [_werkzeug("analyze_javascript_application", "Build a static application graph from an Electron ASAR app"),
              _werkzeug("inspect_pe_imports", "Inspect Windows PE imports (DLLs) without executing")]
    sitzung = FalscheSitzung()
    hub.servers["rea"] = {"session": sitzung, "tools": tools, "error": "", "trusted": trusted,
                          "safe_tools": set(safe), "stack": None, "disabled": False, "katalog": None,
                          "beschreibung": "Programme untersuchen"}
    return hub, sitzung


def test_kleiner_server_bleibt_wie_bisher():
    hub, _ = _hub(10)
    namen = [t["function"]["name"] for t in hub.openai_tools()]
    assert len(namen) == 10 and "rea__inspect_pe_imports" in namen


def test_grosser_server_wird_zum_nachschlagewerk():
    hub, _ = _hub(288)
    namen = [t["function"]["name"] for t in hub.openai_tools()]
    assert namen == ["rea__katalog_suchen", "rea__katalog_benutzen"]
    assert len(json.dumps(hub.openai_tools())) < 4000          # statt ~500.000 Zeichen


def test_suchen_findet_das_passende_werkzeug_mit_bauplan():
    hub, sitzung = _hub(288)
    r = hub.call("rea__katalog_suchen", {"stichworte": "electron app"})
    assert "analyze_javascript_application" in r and '"path"' in r
    assert sitzung.aufrufe == []                                 # suchen startet nichts bei REA


def test_benutzen_ruft_das_echte_werkzeug():
    hub, sitzung = _hub(288)
    r = hub.call("rea__katalog_benutzen", {"werkzeug": "inspect_pe_imports", "argumente": {"path": "C:\\a.exe"}})
    assert sitzung.aufrufe == [("inspect_pe_imports", {"path": "C:\\a.exe"})] and "ok inspect_pe_imports" in r


def test_unbekanntes_werkzeug_wird_nicht_aufgerufen():
    hub, sitzung = _hub(288)
    r = hub.call("rea__katalog_benutzen", {"werkzeug": "gibt_es_nicht", "argumente": {}})
    assert sitzung.aufrufe == [] and "katalog_suchen" in r


def test_erlaubnis_frage_nennt_das_echte_werkzeug():
    hub, _ = _hub(288)
    server, tool, entry = hub.find("rea__katalog_benutzen", {"werkzeug": "inspect_pe_imports"})
    assert (server, tool) == ("rea", "inspect_pe_imports") and entry is not None
    assert hub.ist_katalog_suche("rea__katalog_suchen") and not hub.ist_katalog_suche("rea__katalog_benutzen")


def test_auswahl_haelt_rea_zurueck_wenn_es_nicht_passt():
    import werkzeug_auswahl
    hub, _ = _hub(288)
    mit, weg = werkzeug_auswahl.auswaehlen(hub.openai_tools(), ["Wie wird das Wetter morgen?"])
    assert "rea" in weg
    mit, weg = werkzeug_auswahl.auswaehlen(hub.openai_tools(), ["Wie funktioniert diese App? Untersuch die exe"])
    assert "rea" not in weg

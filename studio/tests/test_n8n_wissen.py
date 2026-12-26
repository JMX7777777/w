"""Prüft n8n-Abläufe auf Fehler, mit denen sie sich zwar einspielen lassen, aber nicht laufen (25.12.2026)."""
import copy

import n8n_wissen as w

GUT = {"name": "W", "nodes": [
    {"name": "Rein", "type": "n8n-nodes-base.webhook", "parameters": {"path": "x", "responseMode": "responseNode"}},
    {"name": "Text", "type": "n8n-nodes-base.set", "parameters": {"wert": "={{ $('Rein').item.json.body.name }}"}},
    {"name": "Raus", "type": "n8n-nodes-base.respondToWebhook", "parameters": {}}],
    "connections": {"Rein": {"main": [[{"node": "Text", "type": "main", "index": 0}]]}, "Text": {"main": [[{"node": "Raus", "type": "main", "index": 0}]]}}}


def kaputt(f):
    d = copy.deepcopy(GUT)
    f(d)
    return w.fehler(d) or ""


def test_guter_ablauf():
    assert w.fehler(GUT) is None


def test_typische_fehler():
    assert "Auslöser" in kaputt(lambda d: d["nodes"][0].update(type="n8n-nodes-base.httpRequest"))
    assert "mit = beginnen" in kaputt(lambda d: d["nodes"][1]["parameters"].update(wert="Hallo {{ $json.name }}"))
    assert "den gibt es nicht" in kaputt(lambda d: d["nodes"][1]["parameters"].update(wert="={{ $('Weg').item.json.a }}"))
    assert "fehlt" in kaputt(lambda d: d["nodes"][2].update(type="n8n-nodes-base.set"))
    assert "responseNode" in kaputt(lambda d: d["nodes"][0]["parameters"].pop("responseMode"))
    assert "Fehler-Ausgang" in kaputt(lambda d: d["nodes"][1].update(onError="continueErrorOutput"))
    assert "nichts verbunden" in kaputt(lambda d: d["nodes"].append({"name": "Los", "type": "n8n-nodes-base.set", "parameters": {}}))
    assert "Schlüssel" in kaputt(lambda d: d["nodes"][1]["parameters"].update(k="sk-or-v1-" + "x" * 24))


def test_notizzettel_und_code_sind_erlaubt():
    assert not kaputt(lambda d: d["nodes"].append({"name": "Zettel", "type": "n8n-nodes-base.stickyNote", "parameters": {"content": "{{ $json.x }}"}}))
    assert not kaputt(lambda d: d["nodes"][1].update(type="n8n-nodes-base.code", parameters={"jsCode": "return [{json: {a: '{{ $x'}}]"}))

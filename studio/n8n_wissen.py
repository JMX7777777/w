"""Was eine KI wissen muss, damit ein n8n-Ablauf wirklich läuft (25.12.2026) – und die Prüfungen dazu.

Die typischen Fehler stammen aus der Praxis-Sammlung n8n-skills (MIT, siehe THIRD_PARTY.md), hier neu formuliert. Was sich prüfen lässt,
prüft das Programm selbst, statt sich darauf zu verlassen, dass die KI daran denkt."""
import json
import re

WISSEN = """Regeln, an denen Abläufe sonst scheitern:
- Ausdrücke beginnen mit = und stehen in doppelten Klammern: "={{ $json.name }}". Ohne = ist es nur Text.
- Daten eines Webhooks liegen unter $json.body (auch $json.query, $json.headers), nicht direkt in $json.
- Andere Bausteine sprichst du mit ihrem genauen Namen an: $('Name').item.json.feld.
- Code-Baustein: gib eine Liste zurück, [{ json: { … } }]; darin keine {{ }}. Nimm erst fertige Bausteine (Set, Filter, If, Merge), Code nur, wenn es keinen gibt.
- Ein Baustein läuft einmal je Eintrag. Für eine einzige Sammel-Nachricht vorher Aggregate benutzen.
- Webhook mit responseMode "responseNode" braucht auf JEDEM Weg ein „Respond to Webhook“, auch bei falscher Eingabe (Status 400).
- Bausteine, die ins Internet gehen: "retryOnFail": true, "maxTries": 3 – aber nicht, wenn ein zweiter Versuch doppelt senden oder buchen würde.
- "onError": "continueErrorOutput" wirkt nur, wenn auch der zweite Ausgang (main[1]) verbunden ist.
- Prüfe leere Eingaben und verhindere doppelte Verarbeitung (Remove Duplicates oder eine eindeutige Nummer).
- Zeitpläne in der Zeitzone Europe/Berlin (settings.timezone).
- Gib jedem Baustein einen verständlichen deutschen Namen."""

_START = re.compile(r"(trigger|\.webhook|\.start)$", re.I)
_BEZUG = re.compile(r"""\$\(\s*(['"])(.+?)\1\s*\)|\$node\[\s*(['"])(.+?)\3\s*\]""")
_GEHEIM = re.compile(r"\b(sk-[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9]{20,}|xox[baprs]-[A-Za-z0-9-]{10,}|AIza[0-9A-Za-z_-]{30,}|Bearer\s+[A-Za-z0-9._-]{20,})")


def _texte(x):
    if isinstance(x, str):
        yield x
    elif isinstance(x, dict):
        for v in x.values():
            yield from _texte(v)
    elif isinstance(x, list):
        for v in x:
            yield from _texte(v)


def fehler(d):
    """Zweite Prüfung nach dem Grundgerüst: Würde der Ablauf auch laufen? -> Fehlertext oder None"""
    knoten, verb = [n for n in d["nodes"] if not n["type"].endswith("stickyNote")], d["connections"]
    namen = {n["name"] for n in d["nodes"]}
    echt = [n for n in knoten if n["type"].startswith(("n8n-nodes-base.", "@n8n/"))]
    if echt and not any(_START.search(n["type"]) for n in knoten):
        return "Es fehlt ein Auslöser (z. B. Webhook, Zeitplan oder manueller Start)."
    if m := _GEHEIM.search(json.dumps(d, ensure_ascii=False)):
        return f"Im Ablauf steht ein Schlüssel ({m.group()[:6]}…). Zugangsdaten gehören in die Anmeldedaten von n8n."
    for n in knoten:
        code = n["type"].endswith((".code", ".function", ".functionItem"))
        for t in _texte(n["parameters"]):
            for m in _BEZUG.finditer(t):
                if (m.group(2) or m.group(4)) not in namen:
                    return f"Baustein „{n['name']}“ verweist auf „{m.group(2) or m.group(4)}“, den gibt es nicht."
            if not code and not t.startswith("=") and re.search(r"\{\{\s*\$", t):
                return f"Baustein „{n['name']}“: Der Ausdruck „{t[:60]}“ muss mit = beginnen, sonst ist er nur Text."
        aus = (verb.get(n["name"]) or {}).get("main") or []
        if n.get("onError") == "continueErrorOutput" and not (len(aus) > 1 and any(aus[1:])):
            return f"Baustein „{n['name']}“ hat einen Fehler-Ausgang, der nirgends hinführt."
    antwort = any(n["type"].endswith(".respondToWebhook") for n in knoten)
    wartet = [n for n in knoten if n["type"].endswith(".webhook") and n["parameters"].get("responseMode") == "responseNode"]
    if wartet and not antwort:
        return f"„{wartet[0]['name']}“ wartet auf „Respond to Webhook“, der fehlt."
    if antwort and not wartet and any(n["type"].endswith(".webhook") for n in knoten):
        return "Es gibt „Respond to Webhook“, aber der Webhook steht nicht auf responseMode \"responseNode\"."
    if len(echt) > 1:
        verbunden = {z["node"] for a in verb.values() for wege in (a or {}).values() for w in wege or [] for z in w or []} | \
                    {k for k, a in verb.items() if any(w for wege in (a or {}).values() for w in wege or [])}
        lose = [n["name"] for n in echt if n["name"] not in verbunden]
        if lose:
            return f"Baustein „{lose[0]}“ ist mit nichts verbunden."
    return None

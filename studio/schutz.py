"""Schutz-Einstufung (20.12.2026): Wann fragt Walter Ben, bevor er sich selbst ändert?

Bens Regel: Walter verbessert sich allein – gefragt wird nur bei
  1. SCHUTZ: PIN, Passwort, Fingerabdruck, Zwei-Schritt-Anmeldung, Datenschutz-Wächter, Tresor, Vertrauensstufen –
     und bei Walters eigenen Sicherheits-Werkzeugen (Selbst-Verbesserung, diese Regeln, Werkbank, Programmierer).
  2. NACH AUSSEN / DATEN: Geld, Veröffentlichen/Hochladen, Löschen von Nutzerdaten oder Programm-Dateien.
Die Ratgeber melden das zusätzlich (SCHUTZ/AUSSEN), die Regeln hier greifen aber auch, wenn sie es übersehen.
"""
import re

GESCHUETZT = {"tresor.py", "vertrauen.py", "pfade.py", "selbstverbesserung.py", "schutz.py", "werkbank.py",
              "programmierer.py", "gesundheit.py", "bedienprobe.py", "codepruefer.py", "einbau_retter.py", "claude_code.py", "tests/conftest.py", "alltag.py", "dauerarbeit.py", "qwen_lokal.py", "qwen_dienst.py", "notfall.py", "lernheft.py", "uebung.py", "tempo.py", "leerlauf.py", "notaus.py", "selbsttest.py", "code_kaefig.py", "codewerkstatt.py",
              "hermes_werkstatt.py", "hermes_tor.py", "zusatz_einrichten.py", "kundengespraech.py", "verbinden.py", "mcp_hub.py"}
# In JEDER Datei (+ und - Zeilen): Schutz des Nutzers und Walters eigene Prüf-Verdrahtung (darf sich nicht aufweichen)
SCHUTZ_WORTE = re.compile(r"passkey|webauthn|\bpin\b|passwort|totp|zwei.?schritt|_angemeldet|_heikel|erhoeht|"
                          r"bestaetigen|waechter|tresor|vertrauen|selbstverbesserung|programmierer|gesundheit|"
                          r"_probestart|schutz\.|werkbank|einbau_retter|ENTFERNEN|WATSON_DATEN", re.I)
HANDY_SCHUTZ = re.compile(r"sitzung", re.I)          # zusätzlich nur in handy.py
NACH_AUSSEN = re.compile(r"git push|[\"']push[\"']|\bgh |rmtree|unlink\(|\.unlink|os\.remove|requests\.(post|put)|"
                         r"upload|hochlad|zahlung|payment|stripe|paypal", re.I)


def _abschnitte(patch):
    """Patch -> {datei: [geänderte Zeilen mit +/-]}"""
    out, datei = {}, ""
    for z in (patch or "").splitlines():
        if z.startswith("+++ ") or z.startswith("--- "):
            name = z[4:].strip()
            if name != "/dev/null":
                datei = re.sub(r"^[ab]/", "", name)
            continue
        if z[:1] in "+-":
            out.setdefault(datei, []).append(z)
    return out


def einstufen(aenderungen, patch, urteile):
    """-> {"frag_nutzer": bool, "gruende": [str]} – Gründe in Bens Worten."""
    gruende = []
    for a in aenderungen:
        name = a["datei"].split("/")[-1]
        if a["datei"] in GESCHUETZT or name.startswith("waechter") or name == "conftest.py":
            gruende.append(f"ändert deinen Schutz bzw. Watsons Sicherheitsregeln ({a['datei']})")
        if a.get("art") == "geloescht":
            gruende.append(f"löscht eine Programm-Datei ({a['datei']})")
    teile = _abschnitte(patch)
    if any(HANDY_SCHUTZ.search(z) for z in teile.get("handy.py", [])):
        gruende.append("ändert deinen Schutz am Handy (PIN, Passwort, Fingerabdruck oder Anmeldung)")
    for datei, zeilen in teile.items():
        if any(SCHUTZ_WORTE.search(z) for z in zeilen):
            gruende.append(f"berührt deinen Schutz oder Watsons Prüfungen ({datei or 'Änderung'})")
    for datei, zeilen in teile.items():
        if any(z.startswith("+") and NACH_AUSSEN.search(z) for z in zeilen):
            gruende.append(f"würde etwas löschen, hochladen oder Geld betreffen ({datei or 'Änderung'})")
    if any(u.get("schutz") for u in urteile):
        gruende.append("ein Ratgeber sagt: berührt deinen Schutz")
    if any(u.get("aussen") for u in urteile):
        gruende.append("ein Ratgeber sagt: geht nach außen (Geld, Veröffentlichen oder Löschen)")
    gruende = list(dict.fromkeys(gruende))
    return {"frag_nutzer": bool(gruende), "gruende": gruende}

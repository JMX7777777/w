"""Schutz-Einstufung (20.12.2026): Wann fragt Walter Jim, bevor er sich selbst ändert?

Jims Regel: Walter verbessert sich allein – gefragt wird nur bei
  1. SCHUTZ: PIN, Passwort, Fingerabdruck, Zwei-Schritt-Anmeldung, Datenschutz-Wächter, Tresor, Vertrauensstufen –
     und bei Walters eigenen Sicherheits-Werkzeugen (Selbst-Verbesserung, diese Regeln, Werkbank, Programmierer).
  2. NACH AUSSEN / DATEN: Geld, Veröffentlichen/Hochladen, Löschen von Nutzerdaten oder Programm-Dateien.
Die Ratgeber melden das zusätzlich (SCHUTZ/AUSSEN), die Regeln hier greifen aber auch, wenn sie es übersehen.
"""
import re

GESCHUETZT = {"tresor.py", "vertrauen.py", "pfade.py", "selbstverbesserung.py", "schutz.py", "werkbank.py",
              "programmierer.py", "gesundheit.py", "tests/conftest.py"}   # Prüfung darf sich nicht selbst aufweichen
HANDY_SCHUTZ = re.compile(r"passkey|webauthn|\bpin\b|passwort|totp|zwei.?schritt|sitzung|_angemeldet|_heikel", re.I)
NACH_AUSSEN = re.compile(r"git push|\bgh |rmtree|unlink\(|\.unlink|os\.remove|zahlung|payment|stripe|paypal", re.I)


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
    """-> {"frag_jim": bool, "gruende": [str]} – Gründe in Jims Worten."""
    gruende = []
    for a in aenderungen:
        name = a["datei"].split("/")[-1]
        if a["datei"] in GESCHUETZT or name.startswith("waechter"):
            gruende.append(f"ändert deinen Schutz bzw. Walters Sicherheitsregeln ({a['datei']})")
        if a.get("art") == "geloescht":
            gruende.append(f"löscht eine Programm-Datei ({a['datei']})")
    teile = _abschnitte(patch)
    if any(HANDY_SCHUTZ.search(z) for z in teile.get("handy.py", [])):
        gruende.append("ändert deinen Schutz am Handy (PIN, Passwort, Fingerabdruck oder Anmeldung)")
    for datei, zeilen in teile.items():
        if any(z.startswith("+") and NACH_AUSSEN.search(z) for z in zeilen):
            gruende.append(f"würde etwas löschen, hochladen oder Geld betreffen ({datei or 'Änderung'})")
    if any(u.get("schutz") for u in urteile):
        gruende.append("ein Ratgeber sagt: berührt deinen Schutz")
    if any(u.get("aussen") for u in urteile):
        gruende.append("ein Ratgeber sagt: geht nach außen (Geld, Veröffentlichen oder Löschen)")
    gruende = list(dict.fromkeys(gruende))
    return {"frag_jim": bool(gruende), "gruende": gruende}

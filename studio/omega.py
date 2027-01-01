"""Omega-Bibel nachprüfen (22.12.2026, Wunsch des Nutzers): Walter liest nachts Kapitel für Kapitel Omega neben Luther 1912
und schlägt für holprige oder ungenaue Verse eine bessere Fassung vor (tools/nacht_uebersetzen.py omega).
Nichts wird von selbst geändert: Ben nimmt jeden Vorschlag an oder lehnt ihn ab.
Vorschläge: %LOCALAPPDATA%\\Watson\\omega_vorschlaege.json  {"JOH 3:5": {"alt", "neu", "grund", "stand", "zeit"}}
"""
import datetime as dt
import json
import os
import re
import threading
from pathlib import Path

import bibel

DATEI = Path(os.environ.get("LOCALAPPDATA", ".")) / "Watson" / "omega_vorschlaege.json"
_SPERRE = threading.Lock()


def _laden():
    try:
        return json.loads(DATEI.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _speichern(d):
    DATEI.parent.mkdir(parents=True, exist_ok=True)
    tmp = DATEI.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=0), encoding="utf-8")
    os.replace(tmp, DATEI)


def hinzufuegen(vorschlaege):
    """vorschlaege: {"JOH 3:5": {"alt", "neu", "grund"}} – schon entschiedene Verse werden nicht überschrieben."""
    with _SPERRE:
        d = _laden()
        for k, v in vorschlaege.items():
            if k in d and d[k].get("stand") != "offen":
                continue
            d[k] = dict(v, stand="offen", zeit=dt.datetime.now().isoformat(timespec="minutes"))
        _speichern(d)


def liste(stand="offen", anzahl=50):
    d = _laden()
    reihe = {c: i for i, (c, _) in enumerate(bibel.BUECHER)}

    def sortier(k):
        c, kv = k.split(" ")
        kap, v = kv.split(":")
        return reihe.get(c, 99), int(kap), int(v)
    keys = sorted((k for k, v in d.items() if v.get("stand") == stand), key=sortier)
    out = []
    for k in keys[:anzahl]:
        c, kv = k.split(" ")
        kap, v = map(int, kv.split(":"))
        luther = next((x["text"] for x in bibel.kapitel(c, kap, "luther") if x["vers"] == v), "")
        out.append(dict(d[k], schluessel=k, stelle=f"{bibel.BUCHNAME.get(c, c)} {kap},{v}", code=c, kap=kap, vers=v, luther=luther))
    zaehler = {}
    for v in d.values():
        zaehler[v.get("stand")] = zaehler.get(v.get("stand"), 0) + 1
    return {"vorschlaege": out, "offen": zaehler.get("offen", 0), "angenommen": zaehler.get("angenommen", 0),
            "abgelehnt": zaehler.get("abgelehnt", 0)}


def entscheiden(schluessel, annehmen, text=None):
    """Vorschlag annehmen (optional mit Bens eigener Fassung) oder ablehnen. Annehmen ändert die Omega-Datei."""
    with _SPERRE:
        d = _laden()
        v = d.get(schluessel)
        if not v:
            return {"error": "Diesen Vorschlag gibt es nicht."}
        if annehmen:
            # eine Zeile pro Vers: Zeilenumbrüche/Mehrfach-Leerzeichen zusammenfassen, Nicht-Text umwandeln (Fund 23.12.2026)
            neu = " ".join(str("" if text is None else text).split()) or " ".join(str(v["neu"]).split())  # leer -> Vorschlag
            if not neu:
                return {"error": "Der Vers wäre leer – bitte einen Text eingeben."}
            c = schluessel.split(" ")[0]
            pfad = bibel.WALTER_ORDNER / f"{c}.txt"
            zeilen = pfad.read_text(encoding="utf-8").splitlines()
            treffer = False
            for i, z in enumerate(zeilen):
                if z.startswith(schluessel + " "):
                    zeilen[i] = f"{schluessel} {neu}"
                    treffer = True
                    break
            if not treffer:
                return {"error": "Den Vers finde ich in der Omega-Bibel nicht."}
            tmp = pfad.with_suffix(".tmp")
            tmp.write_text("\n".join(zeilen) + "\n", encoding="utf-8")
            os.replace(tmp, pfad)
            v.update(stand="angenommen", neu=neu)
            try:
                import bibel_modern
                bibel_modern.lesefassung(c)          # Lese-Seite des Buches neu bauen
            except Exception:
                pass
        else:
            v["stand"] = "abgelehnt"
        v["entschieden"] = dt.datetime.now().isoformat(timespec="minutes")
        _speichern(d)
        return {"ok": True}


ANWEISUNG = """Du prüfst die „Omega-Bibel“: eine Übertragung der Lutherbibel 1912 in heutiges, würdiges Deutsch
(im Stil wortgetreuer Bibeln wie der Schlachter 2000, aber eigener Wortlaut; schön, wenn man sie laut liest).

Du bekommst Kapitel mit je Vers: „L k:v …“ = Luther 1912 und „O k:v …“ = Omega.
Melde NUR Verse, bei denen Omega deutlich verbessert werden sollte:
- holprig, ungrammatisch oder klingt laut gelesen unschön (Beispiel: „es war finster auf der Tiefe“ ->
  „Finsternis lag auf der Tiefe“),
- veraltete Wörter oder Formen stehen noch drin,
- etwas aus Luther fehlt oder der Sinn weicht ab.
Gute Verse NICHT melden. Lieber wenige, sichere Vorschläge. Nichts aus geschützten Übersetzungen übernehmen.

Antwort: je gemeldetem Vers genau eine Zeile:
k:v | verbesserter Omega-Vers (vollständig) | kurzer Grund
Wenn alles gut ist: nur „KEINE“."""


def pruef_posten(code, kap):
    luther = {v["vers"]: v["text"] for v in bibel.kapitel(code, kap, "luther")}
    omega = {v["vers"]: v["text"] for v in bibel.kapitel(code, kap, "walter")}
    zeilen = []
    for v in sorted(omega):
        zeilen.append(f"L {kap}:{v} {luther.get(v, '')}")
        zeilen.append(f"O {kap}:{v} {omega[v]}")
    return "\n".join(zeilen), omega


def antwort_lesen(code, text, omega_je_kap):
    out = {}
    for z in (text or "").splitlines():
        m = re.match(r"^\s*(\d+):(\d+)\s*\|\s*(.+?)\s*\|\s*(.+?)\s*$", z)
        if not m:
            continue
        k, v = int(m.group(1)), int(m.group(2))
        alt = (omega_je_kap.get(k) or {}).get(v)
        neu = m.group(3).strip().strip("„“\"")
        if alt and neu and neu != alt and 0.4 < len(neu) / max(1, len(alt)) < 2.2:
            out[f"{code} {k}:{v}"] = {"alt": alt, "neu": neu, "grund": m.group(4).strip()}
    return out

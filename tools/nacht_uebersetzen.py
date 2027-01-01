"""Nachts übersetzen (22.12.2026, Wunsch des Nutzers): die langen englischen Erklärungen auf Deutsch.

1. Grundtext-Lexikon (STEPBible TBESG/TBESH, CC BY 4.0): ausführliche Erklärungen, häufigste Wörter zuerst
   -> %LOCALAPPDATA%\\Watson\\bibel_lexikon_de.json  {"G0025": "…"}
2. Easton-Bibellexikon (gemeinfrei) zu Personen, Orten und Begriffen
   -> %LOCALAPPDATA%\\Watson\\bibliothek_de.json  {"p:<id>"|"o:<id>"|"l:<Begriff>": "…"} (dieselbe Datei wie „Auf Deutsch übersetzen“)

Claude Code (Sonnet) still im Hintergrund, 3 gleichzeitig, ca. 9.000 Zeichen je Aufruf. Kontingent-Wächter: ab
GRENZE (Standard 70 %) des 5-Stunden- oder Wochen-Fensters Pause bis zum Zurücksetzen. Abbrechen jederzeit möglich,
beim nächsten Start geht es dort weiter.
3. Omega-Bibel nachprüfen -> Vorschläge, die Ben annimmt oder ablehnt (studio/omega.py)
Aufruf: python tools/nacht_uebersetzen.py [lexikon|omega|easton|alles]
"""
import json
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

STUDIO = Path(__file__).resolve().parents[1] / "studio"
sys.path.insert(0, str(STUDIO))
import bibel          # noqa: E402
import bibel_modern   # noqa: E402

DATEN = Path(os.environ.get("LOCALAPPDATA", ".")) / "Watson"
LEX_DE = DATEN / "bibel_lexikon_de.json"
BIB_DE = DATEN / "bibliothek_de.json"
GRENZE = float(os.environ.get("NACHT_GRENZE") or 0.70)            # 5-Stunden-Fenster
GRENZE_WOCHE = float(os.environ.get("NACHT_GRENZE_WOCHE") or 0.50)  # Wochen-Fenster: genug übrig für Ben und Walter
STAND = DATEN / "nacht_uebersetzen.json"

ANWEISUNG = """Du übersetzt Einträge aus gemeinfreien bzw. frei lizenzierten Bibel-Lexika vom Englischen ins Deutsche,
für einen deutschen Bibelschullehrer.

Eingabe: mehrere Einträge, jeder beginnt mit einer Zeile „### <Kennung>“.
Ausgabe: GENAU dieselben Kennungen in derselben Form („### <Kennung>“), darunter die deutsche Übersetzung.

Regeln:
- Treu und vollständig übersetzen, verständliches heutiges Deutsch, Gliederung (1., (a), __1. usw.) und Zeilen beibehalten.
- Griechische und hebräische Wörter, Strong-Nummern und Abkürzungen von Wörterbüchern (LXX, MM, VGT, Cremer …) unverändert.
- Bibelstellen in deutscher Schreibweise: „Joh 3,16“, „1Mo 12,1“, „Röm 8,37“, „2Tim 4,8“.
- Bibelzitate nicht aus geschützten deutschen Übersetzungen nehmen; sinngemäß übertragen.
- Keine eigenen Erklärungen, nichts weglassen. Gib NUR die Einträge aus."""


def _json(p):
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _speichern(p, neu):
    d = _json(p)
    d.update(neu)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, p)


def posten_lexikon():
    g = bibel._gt_laden()
    fertig = _json(LEX_DE)
    n = {s: len(v) for s, v in g["index"].items()}
    out = [(s, v[4]) for s, v in g["lex"].items() if v[4].strip() and s not in fertig]
    out.sort(key=lambda x: -n.get(x[0], 0))
    return out


def posten_easton():
    import bibliothek
    po = bibliothek._json("personen_orte.json.gz")
    fertig = _json(BIB_DE)
    out = []
    for art, schl in (("p", "personen"), ("o", "orte")):
        eintraege = sorted(po.get(schl, {}).items(), key=lambda kv: -len(kv[1].get("verse", [])))
        out += [(f"{art}:{i}", e["text"]) for i, e in eintraege if e.get("text") and f"{art}:{i}" not in fertig]
    out += [(f"l:{k}", t) for k, t in po.get("lexikon", {}).items() if t and f"l:{k}" not in fertig]
    return out


def omega_stapel_pruefen(st):
    """Einen Stapel Kapitel prüfen lassen -> (vorschläge, info, als geprüft geltende Kapitel).
    Nur eine echte Antwort (Vorschlagszeilen „k:v | … | …“ oder „KEINE“) zählt – Fehlertexte wie
    „usage limit reached“ lassen die Kapitel offen (Fund 23.12.2026)."""
    import omega
    code = st[0][0]
    prompt = f"Buch: {bibel.BUCHNAME.get(code, code)}\n\n" + "\n\n".join(t for _, _, t, _ in st)
    text, info = bibel_modern._aufruf(prompt, "sonnet", timeout=1200, anweisung=omega.ANWEISUNG)
    echt = bool(text) and not info.get("fehler") and (
        re.search(r"^\s*\d+:\d+\s*\|", text, re.M) or re.fullmatch(r"\W*KEINE\W*", text.strip(), re.I))
    if not echt:
        return {}, info, []
    return omega.antwort_lesen(code, text, {k: om for _, k, _, om in st}), info, [f"{c} {k}" for c, k, _, _ in st]


def omega_lauf(protokoll=print, groesse=7000):
    """Omega-Bibel nachprüfen: Kapitel für Kapitel (NT zuerst), Vorschläge nach omega_vorschlaege.json."""
    import omega
    erledigt = set(_json(STAND).get("omega_fertig", []))
    buecher = [c for c, _ in bibel.BUECHER[39:]] + [c for c, _ in bibel.BUECHER[:39]]
    kapitel = [(c, k + 1) for c in buecher for b in bibel.inhalt("walter") if b["code"] == c
               for k in range(len(b["verse"])) if f"{c} {k + 1}" not in erledigt]
    protokoll(f"omega: {len(kapitel)} Kapitel offen")
    stapel, akt, n = [], [], 0
    for c, k in kapitel:
        text, om = omega.pruef_posten(c, k)
        if akt and (n + len(text) > groesse or akt[0][0] != c):
            stapel.append(akt)
            akt, n = [], 0
        akt.append((c, k, text, om))
        n += len(text)
    if akt:
        stapel.append(akt)

    for i in range(0, len(stapel), 3):
        with ThreadPoolExecutor(3) as pool:
            ergebnisse = list(pool.map(omega_stapel_pruefen, stapel[i:i + 3]))
        info, fertig = {}, []
        for vorschl, inf, kap in ergebnisse:
            omega.hinzufuegen(vorschl)
            fertig += kap
            info = inf if inf.get("kontingent") else info
        erledigt |= set(fertig)
        _speichern(STAND, {"omega_fertig": sorted(erledigt), "omega": {"fertig": len(erledigt), "zuletzt": time.strftime("%d.%m. %H:%M"),
                                                                         "kontingent": info.get("kontingent")}})
        protokoll(f"omega: {len(erledigt)} Kapitel geprüft, Kontingent {info.get('kontingent')}")
        _pause_falls_noetig(info, protokoll)
    protokoll("omega: FERTIG")


def stapel_bilden(posten, groesse=9000):
    teile, akt, n = [], [], 0
    for k, t in posten:
        if akt and n + len(t) > groesse:
            teile.append(akt)
            akt, n = [], 0
        akt.append((k, t))
        n += len(t)
    if akt:
        teile.append(akt)
    return teile


def uebersetze(stapel):
    prompt = "\n\n".join(f"### {k}\n{t}" for k, t in stapel)
    text, info = bibel_modern._aufruf(prompt, "sonnet", timeout=1200, anweisung=ANWEISUNG)
    aus = {}
    erlaubt = {k for k, _ in stapel}
    for block in re.split(r"(?m)^###\s+", text or ""):
        kopf, _, rest = block.partition("\n")
        k = kopf.strip()
        if k in erlaubt and rest.strip():
            aus[k] = rest.strip()
    return aus, info


def _pause_falls_noetig(info, protokoll):
    k = info.get("kontingent") or {}
    bis = 0
    for name, wert in k.items():
        if (wert or 0) >= (GRENZE_WOCHE if "seven" in name else GRENZE):
            bis = max(bis, float((info.get("frei_ab") or {}).get(name) or time.time() + 3600))
    if bis > time.time():
        protokoll(f"Kontingent {k} über der Grenze – Pause bis {time.strftime('%H:%M', time.localtime(bis))}")
        _speichern(STAND, {"pause_bis": bis})
        time.sleep(bis - time.time() + 120)
        _speichern(STAND, {"pause_bis": 0})


def lauf(art, protokoll=print):
    ziel = LEX_DE if art == "lexikon" else BIB_DE
    posten = posten_lexikon() if art == "lexikon" else posten_easton()
    teile = stapel_bilden(posten)
    protokoll(f"{art}: {len(posten)} Einträge offen, {len(teile)} Stapel")
    for i in range(0, len(teile), 3):
        with ThreadPoolExecutor(3) as pool:
            ergebnisse = list(pool.map(uebersetze, teile[i:i + 3]))
        info = {}
        for aus, inf in ergebnisse:
            _speichern(ziel, aus)
            info = inf if inf.get("kontingent") else info
        fertig = len(_json(ziel))
        _speichern(STAND, {art: {"fertig": fertig, "offen": len(posten), "zuletzt": time.strftime("%d.%m. %H:%M"),
                                 "kontingent": info.get("kontingent")}})
        protokoll(f"{art}: Stapel {min(i + 3, len(teile))}/{len(teile)}, gespeichert {fertig}, Kontingent {info.get('kontingent')}")
        _pause_falls_noetig(info, protokoll)
    protokoll(f"{art}: FERTIG")


if __name__ == "__main__":
    was = sys.argv[1] if len(sys.argv) > 1 else "alles"
    log = lambda t: print(time.strftime("%d.%m. %H:%M"), t, flush=True)
    for a in (["lexikon", "omega", "easton"] if was == "alles" else [was]):
        omega_lauf(log) if a == "omega" else lauf(a, protokoll=log)

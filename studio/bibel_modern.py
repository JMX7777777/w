"""Walter-Fassung (21.12.2026, Wunsch des Nutzers): die Lutherbibel 1912 in heutigem Deutsch, im Stil einer wortgetreuen,
würdigen Bibel (wie die Schlachter 2000) – aber NUR aus der gemeinfreien Luther 1912 gemacht, nie aus der Schlachter.

Kapitel für Kapitel schreibt Claude Code (Bens Abo) um; jeder Vers wird geprüft (alle Verse da? Länge plausibel?
Zahlen erhalten?). Fehlerhafte Kapitel werden einmal neu gemacht, sonst bleiben sie offen und kommen später dran.
Ergebnis: DATEN/bibel_modern/<BUCH>.txt im selben Zeilenformat wie die anderen Bibeln ("JOH 3:16 Text").
"""
import namen
import json
import os
import re
import subprocess
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import notaus

import bibel

ANWEISUNG = """Du überträgst die Lutherbibel von 1912 in heutiges Deutsch. Arbeite ausschließlich mit dem Text, den du bekommst.

Ziel: eine wortgetreue, würdige Bibel in heutigem Deutsch – feierlich, aber gut verständlich, wie eine moderne
konservative Bibelübersetzung. Nicht umgangssprachlich, keine Nacherzählung.

Regeln:
- Vers für Vers. Jeder Vers bleibt ein eigener Vers mit derselben Nummer. Nichts weglassen, nichts hinzufügen,
  nichts deuten, nichts erklären. Inhalt und Reihenfolge der Aussagen bleiben gleich.
- Halte die Versgrenzen der Vorlage GENAU ein, auch wenn sie dir ungewöhnlich vorkommen oder du sie anders kennst.
  Jeder Vers enthält nur den Inhalt seiner Vorlage – nichts aus dem Nachbarvers, nichts aus dem Gedächtnis ergänzen.
- Modernisiere nur Sprache: heutige Rechtschreibung (dass, muss), heutige Endungen (führt statt führet,
  dem Haus statt dem Hause wo es natürlicher ist), natürlicher Satzbau (dass du ein Lehrer bist statt daß du bist ein Lehrer),
  heute unverständliche Wörter durch heutige ersetzen (z. B. „ward“ -> „wurde“, „jeglicher“ -> „jeder“, „also“ im Sinn von „so“ -> „so“).
- Es soll schön und würdig klingen, wenn man es laut liest. Vermeide holprige Wort-für-Wort-Sätze; nimm dann das
  passende Hauptwort (z. B. „Finsternis lag auf der Tiefe“ statt „es war finster auf der Tiefe“) – der Inhalt bleibt gleich.
- Behalte bewährte biblische Wendungen: „Wahrlich, wahrlich, ich sage dir“, „der HERR“ (in Großbuchstaben, wo Luther es hat),
  „Reich Gottes“, „Gnade“, „Sünde“, „Fleisch“, „Geist“, „Herrlichkeit“.
- Namen in heutiger Form (Jesus statt Jesu als Nominativ, sonst Luthers Namensformen behalten).
- Übernimm keinen Wortlaut aus anderen geschützten Übersetzungen (z. B. Schlachter 2000, Elberfelder 2006, Luther 2017).
  Formuliere selbst, nah an Luther 1912.

Ausgabe: NUR die Verse, jeder in einer eigenen Zeile, im Format
<Versnummer>| <Text>
Keine Überschriften, keine Anmerkungen, kein weiterer Text."""

ZEILE = re.compile(r"^\s*(\d+)\s*\|\s*(.+?)\s*$")


def _claude():
    for k in (Path.home() / ".local" / "bin" / "claude.exe", Path.home() / ".local" / "bin" / "claude"):
        if k.exists():
            return str(k)
    return "claude"


def kapitel_luther(code, kap):
    """Verse der Vorlage; alte Zählmarken wie „[32:1]“ (andere Verszählung) fallen weg."""
    menge = {v["vers"]: len(v["text"]) for v in bibel.laden(uebersetzung="menge")
             if v["buch"] == code and v["kapitel"] == kap}
    return [{**v, "text": re.sub(r"\s*\[\d+:\d+\]\s*", " ", v["text"]).strip(), "menge_len": menge.get(v["vers"], 0)}
            for v in bibel.laden(uebersetzung="luther") if v["buch"] == code and v["kapitel"] == kap]


def kapitelzahl(code):
    return max(v["kapitel"] for v in bibel.laden(uebersetzung="luther") if v["buch"] == code)


def pruefen(original, neu):
    """-> Liste von Problemen (leer = gut). original: Verse aus laden(); neu: {versnummer: text}"""
    probleme = []
    soll = {v["vers"]: v["text"] for v in original}
    # Die Luther-Datei (eBible) ist an manchen Stellen lückenhaft (z. B. Josua 22,14): ist derselbe Vers in der
    # Menge-Bibel deutlich länger, darf die neue Fassung entsprechend länger sein.
    oben = {v["vers"]: max(1.6, 1.3 * (v.get("menge_len") or 0) / max(len(v["text"]), 1)) for v in original}
    if set(neu) != set(soll):
        fehlt, zuviel = sorted(set(soll) - set(neu)), sorted(set(neu) - set(soll))
        probleme.append(f"Verse fehlen {fehlt} / zu viel {zuviel}")
    for n, alt in soll.items():
        t = neu.get(n)
        if not t:
            continue
        r = len(t) / max(len(alt), 1)
        if (r < 0.6 or r > oben[n]) and len(alt) > 25:
            probleme.append(f"Vers {n}: Länge auffällig ({r:.2f})")
        # „518heeft“ (Richter 11,25) = Datenrest in der Luther-Datei, keine echte Zahl
        if sorted(re.findall(r"\d+", re.sub(r"\d+[a-zA-Z]+", "", alt))) != sorted(re.findall(r"\d+", t)):
            probleme.append(f"Vers {n}: Zahlen anders")
        if re.search(r"(?i)schlachter|anmerkung", t) or (re.search(r"(?i)übersetz", t) and "dolmetsch" not in alt):
            probleme.append(f"Vers {n}: fremder Text")
    return probleme


def _saetze(text):
    return [s for s in re.split(r"(?<=[.!?;:])\s+", text.strip()) if s]


def grenzen_reparieren(original, neu):
    """Die KI schiebt manchmal einen Satz über die Versgrenze, wie sie ihn aus anderen Bibeln kennt (z. B. 1. Mose
    31,53/54). Bei zu langen Versen den letzten (oder ersten) Satz zum Nachbarvers zurückschieben – übernommen wird
    das nur, wenn danach die ganze Prüfung besteht. -> reparierte Kopie oder None"""
    if not pruefen(original, neu) or set(neu) != {v["vers"] for v in original}:
        return None
    versuch = dict(neu)
    for v in sorted(versuch):
        alt = next(o["text"] for o in original if o["vers"] == v)
        if len(versuch[v]) / max(len(alt), 1) <= 1.6:
            continue
        s = _saetze(versuch[v])
        for nach, wohin in ((v + 1, "vorne"), (v - 1, "hinten")):
            if nach not in versuch or len(s) < 2:
                continue
            probe = dict(versuch)
            if wohin == "vorne":
                probe[v], probe[nach] = " ".join(s[:-1]), s[-1] + " " + probe[nach]
            else:
                probe[v], probe[nach] = " ".join(s[1:]), probe[nach] + " " + s[0]
            if not [p for p in pruefen(original, probe) if p.startswith((f"Vers {v}:", f"Vers {nach}:"))]:
                versuch = probe
                break
    return versuch if not pruefen(original, versuch) else None


def _aufruf(prompt, modell, timeout=600, anweisung=None):
    """Claude Code still im Hintergrund fragen -> (text, info) mit Dauer, Tokens, Kontingent."""
    ordner = Path(tempfile.gettempdir()) / "walter-bibel"
    ordner.mkdir(exist_ok=True)
    fd, sys_datei = tempfile.mkstemp(prefix="anweisung-", suffix=".txt", dir=str(ordner))
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(anweisung or ANWEISUNG)
    args = [_claude(), "-p", "--tools", "", "--strict-mcp-config", "--setting-sources", "", "--no-session-persistence",
            "--model", modell, "--system-prompt-file", sys_datei, "--output-format", "stream-json", "--verbose"]
    env = {k: v for k, v in os.environ.items() if k not in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN")}
    start = time.time()
    try:
        r = notaus.run(args, input=prompt, capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=timeout, cwd=str(ordner), env=env,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    finally:
        os.remove(sys_datei)
    info = {"sekunden": round(time.time() - start, 1), "kontingent": {}}
    text = ""
    for z in (r.stdout or "").splitlines():
        try:
            e = json.loads(z)
        except ValueError:
            continue
        if e.get("type") == "rate_limit_event":
            for name, w in ((e.get("rate_limit_info") or {}).get("unifiedWindows") or {}).items():
                info["kontingent"][name] = w.get("utilization")
                info.setdefault("frei_ab", {})[name] = w.get("resetsAt")
        if e.get("type") == "result":
            text = e.get("result") or ""
            u = e.get("usage") or {}
            info["tokens_rein"] = (u.get("input_tokens") or 0) + (u.get("cache_read_input_tokens") or 0) \
                + (u.get("cache_creation_input_tokens") or 0)
            info["tokens_raus"] = u.get("output_tokens") or 0
            info["fehler"] = e.get("is_error")
    if not text:
        info["fehler"] = (r.stdout or r.stderr or "")[-300:]
    return text, info


def kapitel(code, kap, modell="sonnet", versuche=2):
    """Ein Kapitel modernisieren und prüfen -> (verse {nr: text}, probleme, infos)"""
    original = kapitel_luther(code, kap)
    prompt = f"{bibel.BUCHNAME[code]} {kap} (Luther 1912):\n" + "\n".join(f"{v['vers']}| {v['text']}" for v in original)
    infos, neu, probleme = [], {}, ["nicht versucht"]
    for _ in range(versuche):
        text, info = _aufruf(prompt, modell)
        infos.append(info)
        neu = {int(m.group(1)): m.group(2) for m in map(ZEILE.match, text.splitlines()) if m}
        probleme = pruefen(original, neu)
        repariert = grenzen_reparieren(original, neu) if probleme else None
        if repariert:
            neu, probleme = repariert, []
        if not probleme:
            break
    return neu, probleme, infos


def ordner(daten=None):
    d = (Path(daten) if daten else Path(os.environ.get("LOCALAPPDATA", ".")) / "Watson") / "bibel_modern"
    d.mkdir(parents=True, exist_ok=True)
    return d


def buch(code, modell="sonnet", parallel=4, daten=None, protokoll=print):
    """Ein ganzes Buch, mehrere Kapitel gleichzeitig. Schreibt <BUCH>.txt (nur geprüfte Kapitel) und <BUCH>.json
    (Messwerte, offene Kapitel). -> Zusammenfassung dict"""
    n = kapitelzahl(code)
    d = ordner(daten)
    start = time.time()
    fertig = {}                     # schon geprüfte Kapitel bleiben (spart Kontingent), nur offene neu machen
    if (d / f"{code}.txt").exists():
        for z in (d / f"{code}.txt").read_text(encoding="utf-8").splitlines():
            mm = bibel.ZEILE.match(z.strip())
            if mm:
                fertig.setdefault(int(mm.group(2)), {})[int(mm.group(3))] = mm.group(4)
    todo = [k for k in range(1, n + 1) if k not in fertig]
    with ThreadPoolExecutor(parallel) as ex:
        ergebnisse = list(ex.map(lambda k: (k, *kapitel(code, k, modell)), todo))
    offen, alle_infos = {}, []
    for k, neu, probleme, infos in ergebnisse:
        alle_infos += infos
        if probleme:
            offen[k] = probleme
            protokoll(f"{code} {k}: offen – {probleme[:3]}")
            continue
        fertig[k] = neu
    zeilen = [f"{code} {k}:{v} {fertig[k][v]}" for k in sorted(fertig) for v in sorted(fertig[k])]
    (d / f"{code}.txt").write_text("\n".join(zeilen) + "\n", encoding="utf-8")
    zusammen = {"buch": code, "modell": modell, "kapitel": n, "fertig": n - len(offen), "offen": offen,
                "verse": len(zeilen), "sekunden": round(time.time() - start), "aufrufe": len(alle_infos),
                "tokens_rein": sum(i.get("tokens_rein", 0) for i in alle_infos),
                "tokens_raus": sum(i.get("tokens_raus", 0) for i in alle_infos),
                "kontingent_danach": max((i["kontingent"] for i in alle_infos if i["kontingent"]),
                                         key=lambda k: max((v or 0) for v in k.values()), default={}),
                "frei_ab": next((i["frei_ab"] for i in reversed(alle_infos) if i.get("frei_ab")), {})}
    (d / f"{code}.json").write_text(json.dumps(zusammen, ensure_ascii=False, indent=1), encoding="utf-8")
    return zusammen


REIHENFOLGE = ["JOH", "MAT", "MAR", "LUK", "ACT", "ROM", "1CO", "2CO", "GAL", "EPH", "PHI", "COL", "1TH", "2TH",
               "1TI", "2TI", "TIT", "PHM", "HEB", "JAM", "1PE", "2PE", "1JO", "2JO", "3JO", "JUD", "REV"] + \
              [c for c, _ in bibel.BUECHER[:39]]


def lesefassung(code, daten=None):
    """Das fertige Buch als Lese-Seite (HTML, fürs Handy): Fließtext ohne sichtbare Kapitel- und Versnummern (Kapitel bleiben als Sprungmarke #k3 erreichbar)."""
    import html as h
    d = ordner(daten)
    kapitel_text = {}
    for z in (d / f"{code}.txt").read_text(encoding="utf-8").splitlines():
        m = bibel.ZEILE.match(z.strip())
        if m:
            kapitel_text.setdefault(int(m.group(2)), []).append(m.group(4))
    name = bibel.BUCHNAME[code]
    teile = [f"<p id=\"k{k}\" title=\"Kapitel {k}\">{h.escape(' '.join(v))}</p>" for k, v in sorted(kapitel_text.items())]
    seite = f"""<!DOCTYPE html><html lang="de"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>{h.escape(name)} – Omega-Bibel</title>
<style>body{{font-family:Georgia,serif;max-width:40em;margin:auto;padding:1.2em;line-height:1.65;font-size:1.15em;
color:#222;background:#fdfbf6}}h1{{text-align:center;font-weight:normal}}h2{{font-size:1em;margin-top:2em;
color:#7a5c2e;text-transform:uppercase;letter-spacing:.08em}}p{{text-align:justify}}.hinweis{{font-size:.8em;color:#777;
text-align:center}}@media(prefers-color-scheme:dark){{body{{background:#1b1a18;color:#e8e4dc}}h2{{color:#d0a96a}}}}</style>
</head><body><h1>{h.escape(name)}</h1>
<p class="hinweis">Omega-Bibel – nach der Lutherbibel 1912 (gemeinfrei), in heutiges Deutsch übertragen.
Eine Lesehilfe – der Originaltext steht bei {h.escape(namen.name())} zum Vergleich bereit.</p>
{''.join(teile)}</body></html>"""
    ziel = d / f"{name}.html"
    ziel.write_text(seite, encoding="utf-8")
    return ziel


GRENZE = float(os.environ.get("BIBEL_GRENZE") or 0.70)   # ab hier kein neues Buch (eins braucht bis ~10 %); Ben darf höher stellen


def warten_falls_noetig(daten=None, protokoll=print, schlafen=time.sleep):
    """Liest die Messwerte der fertigen Bücher; ist ein Zeitfenster über GRENZE, schlafen bis es zurückgesetzt ist."""
    letzte = sorted(ordner(daten).glob("*.json"), key=lambda p: p.stat().st_mtime)
    if not letzte:
        return 0
    z = json.loads(letzte[-1].read_text(encoding="utf-8"))
    bis = 0
    for name, wert in (z.get("kontingent_danach") or {}).items():
        if (wert or 0) >= GRENZE:
            bis = max(bis, float((z.get("frei_ab") or {}).get(name) or time.time() + 3600))
    warte = max(0, bis - time.time()) + (60 if bis else 0)
    if warte:
        protokoll(f"Kontingent über {int(GRENZE * 100)} % – Pause {int(warte / 60)} Minuten")
        schlafen(warte)
    return warte


if __name__ == "__main__":
    import sys
    code = sys.argv[1]
    warten_falls_noetig(protokoll=lambda t: print(t, flush=True))
    z = buch(code, modell=(sys.argv[2] if len(sys.argv) > 2 else "sonnet"),
             protokoll=lambda t: print(t, flush=True))
    z["lesefassung"] = str(lesefassung(code))
    print(json.dumps(z, ensure_ascii=False, indent=1))
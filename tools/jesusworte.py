"""Worte Jesu hervorheben („Red-Letter“, Wunsch des Nutzers 22.12.2026).

Vorlage: King James Version von eBible.org (eng-kjv2006, gemeinfrei) – dort sind die Worte Jesu mit \\wj markiert.
1. python tools/jesusworte.py kjv <ordner-mit-usfm>   -> studio/bibel/jesus_kjv.json.gz  {"MAT 5:3": "… ⟦…⟧ …"}
2. python tools/jesusworte.py markieren               -> Walter (Claude Code, Sonnet) überträgt die Markierung
   auf Omega, Menge und Luther. Jede Antwort wird geprüft: ohne die Zeichen ⟪ ⟫ muss exakt der Originaltext bleiben.
   Ergebnis: Wort-Bereiche je Vers (1-basiert, Wörter = durch Leerraum getrennt)
     Menge/Luther -> studio/bibel/jesus_<ue>.json.gz   Omega -> %LOCALAPPDATA%\\Watson\\bibel_modern\\jesus.json
"""
import gzip
import hashlib
import json
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HIER = Path(__file__).resolve().parent
STUDIO = HIER.parent / "studio"
sys.path.insert(0, str(STUDIO))
sys.path.insert(0, str(HIER))
import bibel          # noqa: E402

KJV = STUDIO / "bibel" / "jesus_kjv.json.gz"


def kjv_lesen(ordner):
    from bibel_daten import VON_USFM
    out = {}
    for f in sorted(Path(ordner).glob("*.usfm")):
        roh = f.read_text(encoding="utf-8")
        m = re.search(r"^\\id (\w+)", roh, re.M)
        code = VON_USFM.get(m.group(1)) if m else None
        if not code:
            continue
        kap = 0
        for zeile in re.split(r"(?=\\c \d+)|(?=\\v \d+)", roh):
            mc = re.match(r"\\c (\d+)", zeile)
            if mc:
                kap = int(mc.group(1))
                continue
            mv = re.match(r"\\v (\d+)\s*(.*)", zeile, re.S)
            if not mv or "\\wj" not in zeile:
                continue
            t = mv.group(2)
            t = re.sub(r"\\f .*?\\f\*", "", t, flags=re.S)
            t = re.sub(r"\\\+?w ([^|\\]*)\|[^\\]*\\\+?w\*", r"\1", t)      # \w Wort|strong="…"\w*
            t = t.replace("\\wj*", "⟧").replace("\\wj ", "⟦")
            t = re.sub(r"\\[a-z0-9+]+\*?", " ", t)
            t = re.sub(r"\s+", " ", t.replace("¶", " ")).strip()
            t = re.sub(r"⟦\s+", "⟦", re.sub(r"\s+⟧", "⟧", t))
            out[f"{code} {kap}:{int(mv.group(1))}"] = t
    KJV.write_bytes(gzip.compress(json.dumps(out, ensure_ascii=False).encode("utf-8")))
    print(len(out), "Verse mit Worten Jesu")


ANWEISUNG = """Du markierst in deutschen Bibelversen die direkt gesprochenen Worte Jesu („Red-Letter-Bibel“).

Je Vers bekommst du:
EN: die King James Version, in der die Worte Jesu mit ⟦ ⟧ markiert sind (Vorlage),
O:, M:, L: drei deutsche Fassungen (Omega, Menge, Luther 1912).

Setze in O, M und L die Worte Jesu in ⟪ ⟫ – genau die Teile, die in EN in ⟦ ⟧ stehen. Einleitungen wie „Jesus
sprach:“ gehören NICHT dazu, Anführungszeichen dürfen mit hinein. Spricht Jesus im ganzen Vers, steht der ganze Vers in ⟪ ⟫.
Ändere sonst KEIN Zeichen: ohne ⟪ ⟫ muss jede Zeile exakt gleich bleiben. Fehlt eine Fassung, lass die Zeile weg.

Antwortformat, je Vers:
### <Kennung>
O: …
M: …
L: …"""


def _hash(t):
    return hashlib.md5(t.encode("utf-8")).hexdigest()[:8]


def bereiche(markiert, original):
    """'a ⟪b c⟫ d' -> [[2, 3]] (Wortnummern), None wenn der Text nicht exakt stimmt."""
    if markiert.replace("⟪", "").replace("⟫", "") != original:
        return None
    spannen, pos, start = [], 0, None
    for ch in markiert:                       # Zeichen-Bereiche im Originaltext
        if ch == "⟪":
            start = pos if start is None else start
        elif ch == "⟫":
            if start is not None and pos > start:
                spannen.append((start, pos))
            start = None
        else:
            pos += 1
    if start is not None and pos > start:
        spannen.append((start, pos))
    nummern = [i + 1 for i, m in enumerate(re.finditer(r"\S+", original))
               if any(m.start() < e and m.end() > a and original[max(m.start(), a):min(m.end(), e)].strip("„“\"'‚‘»«,.;:!? ")
                      for a, e in spannen)]
    out = []
    for n in nummern:
        if out and out[-1][1] == n - 1:
            out[-1][1] = n
        else:
            out.append([n, n])
    return out


def _texte(ue):
    return {f"{v['buch']} {v['kapitel']}:{v['vers']}": v["text"] for v in bibel.laden(uebersetzung=ue)}


def markieren(nur=None, protokoll=print):
    import bibel_modern
    kjv = json.loads(gzip.decompress(KJV.read_bytes()))
    texte = {u: _texte(u) for u in ("walter", "menge", "luther")}
    ziel = {"walter": Path(os.environ.get("LOCALAPPDATA", ".")) / "Watson" / "bibel_modern" / "jesus.json",
            "menge": STUDIO / "bibel" / "jesus_menge.json.gz", "luther": STUDIO / "bibel" / "jesus_luther.json.gz"}

    def laden(u):
        p = ziel[u]
        try:
            roh = gzip.decompress(p.read_bytes()) if p.suffix == ".gz" else p.read_bytes()
            return json.loads(roh)
        except Exception:
            return {}
    fertig = {u: laden(u) for u in ziel}
    posten = []
    for k, en in kjv.items():
        c, kv = k.split(" ")
        kap, v = map(int, kv.split(":"))
        menge = [f"{a} {b}:{d}" for a, b, d in bibel.von_luther("menge", c, kap, v)]
        z = {"O": ("walter", k), "M": ("menge", menge[0] if len(menge) == 1 else None), "L": ("luther", k)}
        offen = {kurz: (u, s) for kurz, (u, s) in z.items()
                 if s and s in texte[u] and s not in fertig[u] and (not nur or u in nur)}
        if offen:
            posten.append((k, en, offen))
    protokoll(f"{len(posten)} Verse offen")
    stapel = [posten[i:i + 35] for i in range(0, len(posten), 35)]

    def eins(st):
        teile = []
        for k, en, offen in st:
            teile.append(f"### {k}\nEN: {en}\n" + "\n".join(f"{kurz}: {texte[u][s]}" for kurz, (u, s) in offen.items()))
        text, info = bibel_modern._aufruf("\n\n".join(teile), "sonnet", timeout=1200, anweisung=ANWEISUNG)
        neu, fehl = {u: {} for u in ziel}, 0
        bloecke = {b.partition("\n")[0].strip(): b for b in re.split(r"(?m)^###\s+", text or "")}
        for k, en, offen in st:
            b = bloecke.get(k, "")
            for kurz, (u, s) in offen.items():
                m = re.search(rf"(?m)^{kurz}:\s?(.*)$", b)
                r = bereiche(m.group(1).rstrip(), texte[u][s]) if m else None
                if r is None:
                    fehl += 1
                    continue
                neu[u][s] = {"w": r, "t": _hash(texte[u][s])}
        return neu, info, fehl
    for i in range(0, len(stapel), 3):
        with ThreadPoolExecutor(3) as pool:
            erg = list(pool.map(eins, stapel[i:i + 3]))
        fehl, info = 0, {}
        for neu, inf, f in erg:
            fehl += f
            info = inf if inf.get("kontingent") else info
            for u, d in neu.items():
                fertig[u].update(d)
        for u, p in ziel.items():
            roh = json.dumps(fertig[u], ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            tmp = p.with_name(p.name + ".tmp")
            tmp.write_bytes(gzip.compress(roh) if p.suffix == ".gz" else roh)
            os.replace(tmp, p)
        protokoll(f"Stapel {min(i + 3, len(stapel))}/{len(stapel)}, nicht passend {fehl}, Kontingent {info.get('kontingent')}")
        import nacht_uebersetzen
        nacht_uebersetzen._pause_falls_noetig(info, protokoll)      # gleiche Kontingent-Bremse wie die Nachtarbeit
    protokoll("FERTIG")


if __name__ == "__main__":
    if sys.argv[1] == "kjv":
        kjv_lesen(sys.argv[2])
    else:
        markieren(sys.argv[2:] or None, protokoll=lambda t: print(time.strftime("%H:%M"), t, flush=True))

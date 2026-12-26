"""Stufe 3 (22.12.2026): Namen von Personen, Orten, Ereignissen und Begriffen (Theographic/Easton, englisch) auf Deutsch,
in der Schreibweise der Lutherbibel. Claude Code (Sonnet) still im Hintergrund, je 400, 4 gleichzeitig.
Ergebnis: studio/bibel/namen_de.json.gz = {"p:<id>"|"o:<id>"|"e:<id>"|"l:<Begriff>": deutscher Name}.
Aufruf: python tools/namen_deutsch.py
"""
import gzip
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

STUDIO = Path(__file__).resolve().parents[1] / "studio"
sys.path.insert(0, str(STUDIO))
import bibel_modern  # noqa: E402

ZIEL = STUDIO / "bibel" / "namen_de.json.gz"
ANWEISUNG = """Du überträgst englische Namen und Begriffe aus einem Bibellexikon ins Deutsche.
Jede Zeile: Nummer| Art | englischer Name   (Art: Person, Ort, Ereignis oder Begriff)
Antworte NUR mit Zeilen: Nummer| deutscher Name

Regeln:
- Personen und Orte in der Schreibweise der deutschen Lutherbibel (z. B. Isaiah -> Jesaja, Hezekiah -> Hiskia,
  Jacob -> Jakob, Jerusalem -> Jerusalem, Red Sea -> Rotes Meer, Nazareth -> Nazareth, Elijah -> Elia).
- Ereignisse kurz und sachlich auf Deutsch (z. B. "Creation of all things" -> "Erschaffung aller Dinge").
- Begriffe als deutsches Stichwort (z. B. "Atonement" -> "Versöhnung", "Ark" -> "Arche / Lade").
- Nichts erklären, nichts hinzufügen. Jede Nummer genau einmal."""


def stapel(posten):
    prompt = "\n".join(f"{i}| {art} | {name}" for i, (_, art, name) in enumerate(posten, 1))
    text, info = bibel_modern._aufruf(prompt, "sonnet", timeout=900)
    aus = {}
    for z in text.splitlines():
        m = re.match(r"^\s*(\d+)\s*\|\s*(.+?)\s*$", z)
        if m and 1 <= int(m.group(1)) <= len(posten):
            aus[posten[int(m.group(1)) - 1][0]] = m.group(2)
    return aus, info


def main():
    bibel_modern.ANWEISUNG = ANWEISUNG
    d = json.loads(gzip.decompress((STUDIO / "bibel" / "personen_orte.json.gz").read_bytes()))
    fertig = json.loads(gzip.decompress(ZIEL.read_bytes())) if ZIEL.exists() else {}
    posten = [(f"p:{k}", "Person", v["name"]) for k, v in d["personen"].items()] + \
             [(f"o:{k}", "Ort", v["name"]) for k, v in d["orte"].items()] + \
             [(f"e:{k}", "Ereignis", v["titel"]) for k, v in d["ereignisse"].items()] + \
             [(f"l:{k}", "Begriff", k) for k in d["lexikon"]]
    offen = [p for p in posten if p[0] not in fertig and p[2]]
    print(len(offen), "offen", flush=True)
    teile = [offen[i:i + 400] for i in range(0, len(offen), 400)]
    letzte = {}
    with ThreadPoolExecutor(4) as pool:
        for n, (aus, info) in enumerate(pool.map(stapel, teile), 1):
            fertig.update(aus)
            letzte = info.get("kontingent") or letzte
            ZIEL.write_bytes(gzip.compress(json.dumps(fertig, ensure_ascii=False).encode("utf-8")))
            print(f"Stapel {n}/{len(teile)}: {len(aus)}, Kontingent {letzte}", flush=True)
    print("FERTIG", len(fertig), "Kontingent", letzte, flush=True)


if __name__ == "__main__":
    main()

"""Stufe 2 (22.12.2026): die englischen Kurzbedeutungen des Grundtext-Lexikons (STEPBible, CC BY 4.0) ins Deutsche.

Claude Code (Sonnet, Jims Abo) übersetzt still im Hintergrund, je 400 Einträge, 4 gleichzeitig. Ergebnis:
studio/bibel/lexikon_de.json.gz = {Strong-Nummer: deutsche Kurzbedeutung}. Schon übersetzte bleiben erhalten,
ein zweiter Lauf macht nur den Rest.

Aufruf: python tools/lexikon_deutsch.py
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

ZIEL = STUDIO / "bibel" / "lexikon_de.json.gz"
ANWEISUNG = """Du übersetzt Kurzbedeutungen aus einem Wörterbuch zum hebräischen Alten und griechischen Neuen Testament
vom Englischen ins Deutsche.

Jede Zeile hat die Form: Nummer| Grundwort | englische Kurzbedeutung
Antworte NUR mit Zeilen der Form: Nummer| deutsche Kurzbedeutung

Regeln:
- Kurz wie in einem Wörterbuch (meist 1–4 Wörter). Verben im Infinitiv („to love“ -> „lieben“).
- Eigennamen in der Schreibweise der deutschen Lutherbibel (z. B. „Jacob“ -> „Jakob“, „Isaiah“ -> „Jesaja“,
  „Moses“ -> „Mose“, „Yahweh/LORD“ -> „HERR“).
- Zeichen wie „(-ly)“ oder „»“ sinnvoll übertragen oder weglassen; nichts erklären, nichts hinzufügen.
- Jede Nummer genau einmal, in derselben Reihenfolge."""


def stapel_uebersetzen(posten):
    prompt = "\n".join(f"{i}| {lemma} | {gl}" for i, (_, lemma, gl) in enumerate(posten, 1))
    text, info = bibel_modern._aufruf(prompt, "sonnet", timeout=900)
    aus = {}
    for z in text.splitlines():
        m = re.match(r"^\s*(\d+)\s*\|\s*(.+?)\s*$", z)
        if m and 1 <= int(m.group(1)) <= len(posten):
            aus[posten[int(m.group(1)) - 1][0]] = m.group(2)
    return aus, info


def main():
    bibel_modern.ANWEISUNG = ANWEISUNG
    lex = json.loads(gzip.decompress((STUDIO / "bibel" / "lexikon.json.gz").read_bytes()))
    fertig = json.loads(gzip.decompress(ZIEL.read_bytes())) if ZIEL.exists() else {}
    offen = [(k, v[0], v[3]) for k, v in lex.items() if k not in fertig and v[3]]
    print(len(offen), "offen von", len(lex), flush=True)
    stapel = [offen[i:i + 400] for i in range(0, len(offen), 400)]
    letzte = {}
    with ThreadPoolExecutor(4) as pool:
        for n, (aus, info) in enumerate(pool.map(stapel_uebersetzen, stapel), 1):
            fertig.update(aus)
            letzte = info.get("kontingent") or letzte
            ZIEL.write_bytes(gzip.compress(json.dumps(fertig, ensure_ascii=False).encode("utf-8")))
            print(f"Stapel {n}/{len(stapel)}: {len(aus)} übersetzt, Kontingent {letzte}", flush=True)
    print("FERTIG", len(fertig), "von", len(lex), "Kontingent", letzte, flush=True)


if __name__ == "__main__":
    main()

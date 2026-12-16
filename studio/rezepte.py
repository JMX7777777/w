"""
Watsons Fertigkeiten (intern: Rezepte) – erprobte Vorgehensweisen, damit Aufgaben beim nächsten Mal schneller und sicherer klappen.

Ein Rezept entsteht auf zwei Wegen:
  1. Watson hat eine Aufgabe am Computer erfolgreich erledigt -> er schlägt vor, sich das Vorgehen zu merken.
  2. Der Nutzer schreibt selbst ein Rezept (z. B. „So möchte ich meine Briefe haben“) -> so erweitert er Watson.
Passt eine neue Aufgabe zu einem Rezept, bekommt das Gehirn das Rezept als Anleitung mit.
"""
import json
import re
import shutil
import threading
import time

import pfade

# Skill-Gehirn (16.12.2026): jede Fertigkeit ist eine Notiz im Obsidian-Tresor des Nutzers, damit er sie lesen,
# ändern und selbst schreiben kann. Zähler und Merker liegen getrennt, damit sich die Notizen nicht ständig ändern.
ORDNER = pfade.WATSON_HOME / "06_Skills"
ARCHIV = ORDNER / "_Archiv"
NUTZUNG = pfade.DATEN / "skills.json"
DATEI = pfade.DATEN / "rezepte.json"                  # alter Speicher (bis 1.8) – wird einmal umgezogen
_lock = threading.RLock()
STOP = set("der die das ein eine einer eines und oder aber ich du er sie es wir mir mich dir dich ist sind war wie was "
           "wer wo wann warum mit von zu zum zur im in am an auf für bei über unter nach vor aus bitte kannst kann "
           "soll mein meine dein deine watson nicht noch auch nur schon sehr mal dann wenn als so ja nein".split())
_SCHRITT = re.compile(r"^\s*(?:\d+[.)]|[-*•])\s+(.*\S)\s*$")


def _woerter(t):
    return {w for w in re.findall(r"[a-zäöüß0-9]{3,}", (t or "").lower()) if w not in STOP}


def _dateiname(titel):
    n = re.sub(r'[<>:"/\\|?*\x00-\x1f#\[\]^]', "", titel)
    n = re.sub(r"\s+", " ", n).strip(" .")[:80]
    return n or "Fertigkeit"


def _nutzung():
    try:
        d = json.loads(NUTZUNG.read_text(encoding="utf-8"))
    except Exception:
        d = {}
    d.setdefault("benutzt", {})
    d.setdefault("geprueft", {})
    return d


def _nutzung_speichern(d):
    NUTZUNG.parent.mkdir(parents=True, exist_ok=True)
    tmp = NUTZUNG.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(NUTZUNG)


def _lesen(pfad):
    text = pfad.read_text(encoding="utf-8", errors="replace")
    meta = {}
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n?", text, re.S)
    if m:
        for z in m.group(1).splitlines():
            if ":" in z:
                k, v = z.split(":", 1)
                meta[k.strip().lower()] = v.strip()
        text = text[m.end():]
    titel, schritte, frei = "", [], []
    for z in text.splitlines():
        if not z.strip():
            continue
        h = re.match(r"^\s*#+\s+(.*\S)", z)
        if h:
            titel = titel or h.group(1)
            continue
        s = _SCHRITT.match(z)
        if s:
            schritte.append(s.group(1))
        else:
            frei.append(z.strip())
    return {"id": pfad.stem, "titel": titel or pfad.stem, "wann": meta.get("wann", ""),
            "schritte": schritte or frei, "quelle": meta.get("quelle", "Nutzer"),
            "erstellt": meta.get("erstellt", ""), "quellen": meta.get("quellen", "")}


def _schreiben(pfad, titel, wann, schritte, quelle, erstellt, quellen=""):
    kopf = ["---", f"wann: {wann}", f"quelle: {quelle}", f"erstellt: {erstellt}"]
    if quellen:
        kopf.append(f"quellen: {quellen}")
    kopf += ["---", "", f"# {titel}", ""]
    ORDNER.mkdir(parents=True, exist_ok=True)
    pfad.write_text("\n".join(kopf + [f"{i}. {s}" for i, s in enumerate(schritte, 1)]) + "\n", encoding="utf-8")


def liste():
    if not ORDNER.is_dir():
        return []
    zahl = _nutzung()["benutzt"]
    out = []
    for p in ORDNER.glob("*.md"):
        try:
            r = _lesen(p)
        except Exception:
            continue
        if r["schritte"]:
            r["benutzt"] = int(zahl.get(r["id"], 0))
            out.append(r)
    return sorted(out, key=lambda r: (-r["benutzt"], r["titel"].lower()))


def speichern(titel, wann, schritte, quelle="Nutzer", rid=None, quellen=None):
    titel = re.sub(r"\s+", " ", (titel or "")).strip()[:120]
    schritte = [re.sub(r"\s+", " ", s).strip() for s in (schritte or []) if s and s.strip()][:30]
    if not titel or not schritte:
        raise ValueError("Ein Rezept braucht einen Titel und mindestens einen Schritt.")
    wann = re.sub(r"\s+", " ", (wann or "")).strip()[:400]
    quellen = " ".join(quellen) if isinstance(quellen, (list, tuple)) else (quellen or "")
    with _lock:
        if rid and (ORDNER / f"{rid}.md").exists():
            p = ORDNER / f"{rid}.md"
            alt = _lesen(p)
            _schreiben(p, titel, wann, schritte, alt["quelle"] or quelle, alt["erstellt"] or time.strftime("%d.%m.%Y"),
                       quellen or alt["quellen"])
            return p.stem
        basis = _dateiname(titel)
        name, n = basis, 2
        while (ORDNER / f"{name}.md").exists():
            name = f"{basis} {n}"; n += 1
        _schreiben(ORDNER / f"{name}.md", titel, wann, schritte, quelle, time.strftime("%d.%m.%Y"), quellen)
        return name


def archivieren(rid):
    with _lock:
        p = ORDNER / f"{rid}.md"
        if not p.exists():
            return
        ARCHIV.mkdir(parents=True, exist_ok=True)
        ziel = ARCHIV / p.name
        n = 2
        while ziel.exists():
            ziel = ARCHIV / f"{p.stem} ({n}).md"; n += 1
        shutil.move(str(p), str(ziel))


def loeschen(rid):
    """Nichts geht verloren: „Löschen“ verschiebt ins Archiv."""
    archivieren(rid)


def umziehen():
    """Einmalig: alte Fertigkeiten aus rezepte.json werden Notizen in 06_Skills."""
    with _lock:
        if not DATEI.exists():
            return 0
        try:
            alt = json.loads(DATEI.read_text(encoding="utf-8")).get("rezepte", [])
        except Exception:
            return 0
        d = _nutzung()
        for r in alt:
            try:
                rid = speichern(r.get("titel"), r.get("wann", ""), r.get("schritte", []), quelle=r.get("quelle", "Nutzer"))
                d["benutzt"][rid] = int(r.get("benutzt", 0))
            except ValueError:
                pass
        _nutzung_speichern(d)
        DATEI.replace(DATEI.with_name(DATEI.name + ".umgezogen"))
        return len(alt)


def passend(aufgabe, anzahl=2):
    """Rezepte, die zur Aufgabe passen (Wortvergleich mit Titel und „Wann“)."""
    q = _woerter(aufgabe)
    if not q:
        return []
    treffer = []
    for r in liste():
        w = _woerter(r["titel"] + " " + r.get("wann", ""))
        gleich = q & w
        # Treffer: zwei gemeinsame Wörter – oder ein deutliches, längeres Wort (z. B. „bibelvers“, „bewerbung“)
        if len(gleich) >= 2 or any(len(x) >= 6 for x in gleich):
            treffer.append((len(gleich) + sum(len(x) >= 6 for x in gleich) * 0.5, r))
    treffer.sort(key=lambda x: x[0], reverse=True)
    return [r for _, r in treffer[:anzahl]]


def benutzt(rids):
    if not rids:
        return
    with _lock:
        d = _nutzung()
        for rid in rids:
            d["benutzt"][str(rid)] = int(d["benutzt"].get(str(rid), 0)) + 1
        _nutzung_speichern(d)


def _herkunft(q):
    return {"Watson": "selbst gelernt", "Internet": "selbst im Internet gelernt",
            "Zusammengeführt": "aus zwei Fertigkeiten zusammengeführt"}.get(q, "vom Nutzer geschrieben")


def als_text(rezepte_liste):
    return "\n".join(f"FERTIGKEIT „{r['titel']}“ ({_herkunft(r.get('quelle'))}):\n" +
                     "\n".join(f"  {i}. {s}" for i, s in enumerate(r["schritte"], 1)) for r in rezepte_liste)


# ---------------- Watson schreibt selbst Fertigkeiten (Skills) ----------------
# Grundsatz des Besitzers (19.11.2026): „Er darf selber Skills schreiben.“ Fertigkeiten sind reines Wissen
# (Anleitungen), kein fremder Programmcode – darum ohne Nachfrage, wenn die Einstellung „fertigkeiten_ohne_frage“ an ist.
TOOL = {"type": "function", "function": {
    "name": "watson__fertigkeit_schreiben",
    "description": "Schreibt eine eigene FERTIGKEIT (Skill): eine Schritt-für-Schritt-Anleitung, wie du eine Art von "
                   "Aufgabe gut erledigst – aus deiner Erfahrung oder weil du einen besseren Weg gefunden hast. Passt "
                   "später eine Aufgabe dazu, bekommst du sie automatisch mit. Gibt es schon eine Fertigkeit mit "
                   "gleichem Titel, wird sie verbessert.",
    "parameters": {"type": "object", "properties": {
        "titel": {"type": "string", "description": "Kurzer Name, z. B. „Bibelvers mit Übersetzung nennen“"},
        "wann": {"type": "string", "description": "Wofür sie gilt (Stichworte, damit sie später gefunden wird)"},
        "schritte": {"type": "array", "items": {"type": "string"}, "description": "2–10 klare Schritte"}},
        "required": ["titel", "wann", "schritte"]}}}
NAME = TOOL["function"]["name"]


def run(args):
    titel = str(args.get("titel") or "").strip()
    alt = next((r for r in liste() if r["titel"].strip().lower() == titel.lower()), None)
    schritte = args.get("schritte") or []
    if isinstance(schritte, str):
        schritte = [z for z in schritte.splitlines() if z.strip()]
    try:
        rid = speichern(titel, args.get("wann", ""), [str(s) for s in schritte], quelle="Watson",
                        rid=alt["id"] if alt else None)
    except ValueError as e:
        return f"Nicht gespeichert: {e}"
    return (f"Fertigkeit „{titel}“ {'verbessert' if alt else 'gespeichert'} (Nr. {rid}). Du benutzt sie ab jetzt, "
            "wenn eine passende Aufgabe kommt.")

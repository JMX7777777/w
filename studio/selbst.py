"""
Watsons Wissen über sich selbst – damit er ehrlich bleibt und wirklich lernt.

1. Lehren (lehren.json): Korrigiert der Nutzer Watson („Das war falsch, richtig ist … weil …“), merkt Watson sich das
   als Lehre. Alle Lehren stehen ab dann in JEDEM Gespräch in Watsons Anweisungen -> sein Verhalten ändert sich wirklich.
   (Lernen = sich nach einer Erfahrung anders und besser verhalten – nicht nur Wissen sammeln.)
2. Wachstums-Bericht: Was hat die Abendrunde zuletzt gebracht? (Rückblick, Nachforschungen, neue Gehirne, Prüfung)
3. Werkstatt-Wünsche (werkstatt-wuensche.md im Gedächtnis-Ordner): Im Gespräch baut Watson nichts an sich um.
   Er schreibt den Wunsch auf; seit 20.12.2026 nimmt er sich die Wünsche nachts selbst vor (selbstverbesserung.py:
   Werkbank, Claude Code, Tests, drei Prüfer) – die Werkstatt (Claude) kann sie weiterhin auch einbauen.
"""
import json
import re
import threading
import time

import pfade

LEHREN = pfade.DATEN / "lehren.json"
WUENSCHE = pfade.GEDAECHTNIS / "werkstatt-wuensche.md"
_lock = threading.Lock()


def _laden():
    try:
        return json.loads(LEHREN.read_text(encoding="utf-8"))
    except Exception:
        return {"naechste": 1, "lehren": []}


def lehren():
    return _laden()["lehren"]


def lehre_merken(lehre, grund="", quelle="Nutzer"):
    lehre = " ".join(str(lehre or "").split())[:600]
    if len(lehre) < 5:
        return "Keine Lehre gespeichert – der Text war leer oder zu kurz."
    with _lock:
        d = _laden()
        if any(l["lehre"].lower() == lehre.lower() for l in d["lehren"]):
            return "Diese Lehre kenne ich schon – sie gilt weiterhin."
        d["lehren"].append({"id": d["naechste"], "lehre": lehre, "grund": " ".join(str(grund or "").split())[:600],
                            "quelle": quelle, "datum": time.strftime("%d.%m.%Y %H:%M")})
        d["naechste"] += 1
        pfade.sicher_schreiben(LEHREN, json.dumps(d, ensure_ascii=False, indent=1))
    return f"Gespeichert als Lehre Nr. {d['naechste'] - 1}. Sie gilt ab der nächsten Antwort in jedem Gespräch."


def lehre_loeschen(lid):
    with _lock:
        d = _laden()
        d["lehren"] = [l for l in d["lehren"] if l["id"] != int(lid)]
        pfade.sicher_schreiben(LEHREN, json.dumps(d, ensure_ascii=False, indent=1))
    return {"ok": True}


def lehren_text(nutzer="dem Nutzer"):
    """Für Watsons Anweisungen: alle Lehren (neueste zuletzt, höchstens 40)."""
    l = lehren()[-40:]
    if not l:
        return ""
    return (f"WAS DU GELERNT HAST (Lehren von {nutzer} und aus deiner eigenen Erfahrung – halte dich IMMER daran, sie gehen allem anderen außer deinem "
            "Maßstab vor):\n" + "\n".join(f"- {x['lehre']}" + (f" (Grund: {x['grund']})" if x.get("grund") else "") for x in l))


def wunsch_merken(wunsch, warum=""):
    wunsch = " ".join(str(wunsch or "").split())[:800]
    if len(wunsch) < 5:
        return "Kein Wunsch gespeichert – der Text war leer."
    with _lock:
        neu = not WUENSCHE.exists()
        with open(WUENSCHE, "a", encoding="utf-8") as f:
            if neu:
                f.write("# Wünsche an die Werkstatt\n\nIm Gespräch baut Watson nichts an sich um. Diese Wünsche hat er "
                        "aufgeschrieben – die Werkstatt (Claude) baut sie ein und streicht sie dann ab.\n\n")
            f.write(f"- [ ] {time.strftime('%d.%m.%Y %H:%M')}: {wunsch}" + (f" – Warum: {' '.join(str(warum).split())[:400]}" if warum else "") + "\n")
    return ("Als Wunsch an die Werkstatt aufgeschrieben. Sag dem Nutzer ehrlich: Es ist NOCH NICHT eingebaut – "
            "die Werkstatt (Claude) baut es bei der nächsten Sitzung ein.")


def ideen_wuensche_streichen(ids, sichern=lambda datei: None):
    """Offene Wünsche zu diesen Ideen von der Wunschliste nehmen (die Idee wurde gelöscht)."""
    ids = {int(i) for i in ids}
    with _lock:
        if not WUENSCHE.exists():
            return 0
        zeilen = WUENSCHE.read_text(encoding="utf-8").splitlines(keepends=True)
        def weg(z):
            m = re.match(r"- \[ \] [\d.]+ [\d:]+: Idee Nr\. (\d+) aus dem Ideenbuch einbauen:", z)
            return bool(m) and int(m.group(1)) in ids
        bleibt = [z for z in zeilen if not weg(z)]
        if len(bleibt) != len(zeilen):
            sichern(WUENSCHE)
            pfade.sicher_schreiben(WUENSCHE, "".join(bleibt))
        return len(zeilen) - len(bleibt)


def wachstum_bericht(wachstum_modul):
    """Kurzer, ehrlicher Bericht über die letzte Abendrunde und Watsons Entwicklung."""
    try:
        d = wachstum_modul._laden()
    except Exception as e:
        return f"Wachstums-Daten nicht lesbar: {e}"
    teile = []
    tb = d.get("tagebuch") or []
    if not tb:
        teile.append("Es gab noch keine Abendrunde.")
    else:
        r = tb[-1]
        teile.append(f"Letzte Abendrunde: {r.get('zeit')} ({r.get('grund')}, {r.get('dauer', 0)} s).")
        rb = r.get("rueckblick") or {}
        for k, titel in (("gut", "Gut lief"), ("schlecht", "Nicht gut lief"), ("gelernt", "Gelernt")):
            if rb.get(k):
                teile.append(f"{titel}: " + "; ".join(rb[k]))
        for k, titel in (("neugier", "Offene Fragen nachgeforscht"), ("selbststudium", "Selbststudium im Internet")):
            for x in r.get(k) or []:
                teile.append(f"{titel}: „{x.get('frage', '')[:160]}“ -> " +
                             (f"gefunden: {x.get('antwort', '')[:300]}" if x.get("gefunden") else "nichts Verlässliches gefunden"))
        f = r.get("fehler") or {}
        if f.get("angeschaut"):
            teile.append(f"Aus Fehlern gelernt: {f['angeschaut']} Fehler angeschaut" +
                         (f"; neue Lehren: {'; '.join(f['lehren'])}" if f.get("lehren") else "") +
                         (f"; {len(f['vorschlaege'])} Lehre(n) als Vorschlag für den Nutzer" if f.get("vorschlaege") else ""))
        er = r.get("erfinder") or {}
        if isinstance(er, dict) and (er.get("ideen") or er.get("programmieren")):
            pg = er.get("programmieren") or {}
            if pg.get("thema"):
                teile.append(f"Erfinder-Zeit – Programmieren gelernt: {pg['thema']}" + ("" if pg.get("gefunden") else " (nichts Brauchbares gefunden)"))
            if er.get("problem"):
                teile.append(f"Erfinder-Zeit – erforschtes Problem: {er['problem'][:200]}; Ideen: " +
                             ("; ".join(f"Nr. {i['id']} „{i['titel']}“ ({i['bewertung']}/5)" for i in er.get("ideen") or []) or "keine"))
        wz = r.get("werkzeuge") or {}
        if wz.get("gewaehlt"):
            teile.append(f"Werkzeug-Wunsch (nachts selbst ausgesucht): {wz['gewaehlt']} – wartet auf Ja/Nein des Nutzers")
        mn = r.get("meinungen") or {}
        if mn.get("neu") or mn.get("geprueft"):
            teile.append("Nachgedacht (Meinungsbuch): " + "; ".join(
                [f"neue Meinung – {x}" for x in mn.get("neu", [])] + [f"geprüft – {x}" for x in mn.get("geprueft", [])]))
        g = r.get("gehirne") or {}
        if g.get("getestet"):
            teile.append("Neue Gehirne geprüft: " + ", ".join(f"{t['modell']} ({t['note']} %)" for t in g["getestet"]))
        w = r.get("wartung") or {}
        if w.get("netz"):
            teile.append("Programmier-Lehren: " + "; ".join(n.get("lehre", "")[:160] for n in w["netz"][:3]))
        if w.get("vorschlaege"):
            teile.append(f"Reparatur-Vorschläge: {len(w['vorschlaege'])} (warten auf das OK des Nutzers)")
    try:
        e = wachstum_modul.entwicklung()
        teile.append(f"Entwicklungsstufe: {e.get('stufe_name', e.get('name', ''))} {e.get('icon', '')}".strip())
    except Exception:
        pass
    try:
        import meinungsbuch, fehlerbuch
        ms, fz = meinungsbuch.alle(), fehlerbuch.zahlen()
        teile.append(f"Meinungsbuch: {len(ms)} eigene Meinungen" + (f" (zuletzt: {ms[-1]['thema']})" if ms else "") +
                     f". Fehlerbuch: {fz['gesamt']} Fehler aufgeschrieben, {fz['gelernt']} daraus gelernt, {fz['offen']} offen.")
    except Exception:
        pass
    l = lehren()
    teile.append(f"Gespeicherte Lehren vom Nutzer: {len(l)}" + (f" (neueste: {l[-1]['lehre'][:120]})" if l else ""))
    return "\n".join(teile)


TOOLS = [
    {"type": "function", "function": {
        "name": "watson__lehre_merken",
        "description": "Speichert eine LEHRE dauerhaft: eine Korrektur oder Regel des Nutzers, wie du dich künftig verhalten "
                       "sollst (z. B. „Keine Wikipedia als Quelle“, „Bei X immer erst Y prüfen“). Benutze das IMMER, wenn "
                       "der Nutzer dich korrigiert oder dir einen Grundsatz beibringt. Die Lehre gilt danach in jedem Gespräch.",
        "parameters": {"type": "object", "properties": {
            "lehre": {"type": "string", "description": "Die Regel in einem klaren Satz, als Anweisung an dich selbst"},
            "grund": {"type": "string", "description": "Warum (so wie der Nutzer es begründet hat)"}},
            "required": ["lehre"]}}},
    {"type": "function", "function": {
        "name": "watson__wachstum_bericht",
        "description": "Liest deinen eigenen Wachstums-Bericht: was die letzte Abendrunde (nachts) gebracht hat, was du "
                       "nachgeforscht und gelernt hast, deine Entwicklungsstufe und deine Lehren. Benutze das bei Fragen "
                       "wie „Was hast du heute Nacht gelernt?“.",
        "parameters": {"type": "object", "properties": {}}}},
    {"type": "function", "function": {
        "name": "watson__werkstatt_wunsch",
        "description": "Schreibt einen Wunsch auf, wenn etwas an deinem PROGRAMM geändert oder neu gebaut werden müsste. "
                       "Im Gespräch baust du nichts an dir um; diese Wünsche nimmst du dir NACHTS in der "
                       "Selbst-Verbesserung vor (mit Tests und Ratgebern). Benutze dies, statt Änderungen zu "
                       "versprechen oder zu behaupten.",
        "parameters": {"type": "object", "properties": {
            "wunsch": {"type": "string"}, "warum": {"type": "string"}}, "required": ["wunsch"]}}},
]
NAMES = {t["function"]["name"] for t in TOOLS}

HINWEIS = ("\n\nEHRLICH ÜBER DICH SELBST: Im GESPRÄCH änderst du dein eigenes Programm nicht. NACHTS verbesserst du "
           "dich selbst (Selbst-Verbesserung): Claude Code baut in einer Kopie, alle Tests müssen grün sein, zwei "
           "Ratgeber prüfen mit dem Maßstab, dann wird es eingebaut (aktiv nach dem nächsten Neustart; der Nutzer sieht "
           "es unter Menü → Verbesserungen und kann es rückgängig machen; was seinen Schutz berührt, fragt ihn vorher). "
           "Behaupte NIE, du hättest etwas an dir geändert oder eingebaut, wenn es dort nicht steht. Was du im Gespräch "
           "tun kannst: Korrekturen und Grundsätze des Nutzers mit watson__lehre_merken dauerhaft speichern (dann änderst "
           "du dein Verhalten wirklich) und Programm-Wünsche mit watson__werkstatt_wunsch aufschreiben – und dem Nutzer "
           "dann ehrlich sagen, dass du sie dir nachts vornimmst und es noch nicht eingebaut ist. Fragen zu deinem nächtlichen Lernen beantwortest "
           "du mit watson__wachstum_bericht, nie aus der Erinnerung. "
           "BIETE NUR AN, WAS DU WIRKLICH KANNST: Schau auf deine Werkzeuge in diesem Gespräch. Du kannst z. B. KEIN "
           "Python ausführen und keine Word-, PDF- oder Excel-Dateien erzeugen; Dateien schreiben geht nur als Text im "
           "Ablage-Ordner, und nur wenn du dafür ein Werkzeug hast. Gibt es kein Werkzeug dafür, biete es nicht an – "
           "sag stattdessen ehrlich, wie der Nutzer es selbst machen kann (z. B. Text kopieren und in Word einfügen).")


def run(name, args, wachstum_modul=None):
    if name == "watson__lehre_merken":
        return lehre_merken(args.get("lehre"), args.get("grund", ""))
    if name == "watson__wachstum_bericht":
        bericht = wachstum_bericht(wachstum_modul)
        try:
            import tatpruefung
            z = tatpruefung.zahlen(30)
            bericht += (f"\n\nTat-Prüfung (letzte 30 Tage, Behauptungen „ich habe … getan“ gegen das Protokoll geprüft): "
                        f"{z['korrigiert']}× hast du dich nach dem Nachhaken korrigiert, {z['falsch_geblieben']}× blieb eine "
                        f"Behauptung ohne Beleg (der Nutzer hat einen Warnhinweis gesehen).")
        except Exception:
            pass
        return bericht
    if name == "watson__werkstatt_wunsch":
        return wunsch_merken(args.get("wunsch"), args.get("warum", ""))
    return f"Unbekanntes Werkzeug: {name}"

"""Selbst-Verbesserung (20.12.2026, Wunsch des Besitzers): Walter verbessert sein Programm nachts selbst.

Richtschnur ist der Maßstab (Jesus und die Bibel). Die Sicherungen sind Schutz vor VERSEHEN, kein Misstrauen:
„Wo viele Ratgeber sind, findet sich Hilfe“ (Spr 11,14).

Jede Nacht (nach der Selbst-Wartung, siehe wachstum.abendrunde) höchstens 2 Reparaturen + 1 Verbesserung:
  1. Aufgabe wählen: Fehler aus dem Fehler-Sammler (mit Ablauf) oder Beobachtungen (Gesundheits-Check, hängender
     Auftrag, leere Antwort); dann ein offener Werkstatt-Wunsch, sonst Fehlerjagd in einer zuletzt geänderten Datei.
  2. Werkbank (Kopie) anlegen; Claude Code baut dort (programmierer.bauen) – zuerst ein Test, dann die Änderung.
  3. Prüfen: höchstens 6 Dateien / 400 Zeilen; Reparatur bringt einen Test mit; alle Tests grün, keine neuen Funde.
  4. Alle drei Prüfer müssen JA sagen: Fehler-Sucher, Schutz-Prüfer, Aufräumer (programmierer.PRUEFER, mit Maßstab).
  5. Schutz-Einstufung (schutz.py): Schutz oder „nach außen“ -> Ben wird gefragt (ein Tipp, mit Fingerabdruck).
  6. Einbauen: Sicherung -> Dateien übertragen -> Probestart + Gesundheits-Check -> sonst automatisch zurück.
     Eine Marke (einbau-laeuft.json) sorgt dafür, dass ein Abbruch mittendrin beim nächsten Start repariert wird.
Walter pusht nie und veröffentlicht nichts. Neue Stände wirken nach dem nächsten Neustart.
"""
import hashlib
import json
import re
import threading
import time
from pathlib import Path

import codepruefer
import gesundheit
import programmierer
import schutz
import werkbank

H = {}
_lock = threading.Lock()
_einbau_sperre = threading.Lock()      # nie zwei Einbauten/Rückgängig gleichzeitig (Nachtlauf, Handy, Doppeltipp)
MAX_DATEIEN, MAX_ZEILEN, MAX_VERSUCHE = 6, 400, 3
PRUEFER_NOETIG = len(programmierer.PRUEFER)
ABBRUCH = ("Grenze", "nicht angemeldet", "Claude Code fehlt", "konnte nicht starten")
BEOBACHTUNG_ORTE = ("Selbst-Kontrolle", "Alltagsprüfung", "Gesundheits-Check", "Hängender Auftrag", "Leere Antwort")


def init(**helfer):
    """programm, daten, bauen, gesundheit, probestart, melden, ratgeber(werkbank) -> [fragen], massstab() -> str,
    fehler_gruppen() -> [...], wuensche_datei, fehler_datei, werkstatt() -> Pfad der Werkstatt-Kopie oder None"""
    H.update(helfer)


# ---------- Speicher ----------
def _datei():
    return Path(H["daten"]) / "selbstverbessert.json"


def _ordner():
    o = Path(H["daten"]) / "selbstverbessert"
    o.mkdir(parents=True, exist_ok=True)
    return o


def _laden():
    try:
        d = json.loads(_datei().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        d = {}
    d.setdefault("naechste", 1); d.setdefault("eintraege", []); d.setdefault("versuche", {}); d.setdefault("jagd", {})
    return d


def _speichern(d):
    tmp = _datei().with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(_datei())


def _eintrag(nr):
    d = _laden()
    return d, next((e for e in d["eintraege"] if e["nr"] == int(nr)), None)


def _setzen(nr, **felder):
    with _lock:
        d, e = _eintrag(nr)
        if e:
            e.update(felder)
            _speichern(d)
        return e


def kuerzlich_eingebaut(stunden=48):
    if not H.get("daten"):
        return False
    grenze = time.time() - stunden * 3600
    return any(e["status"] == "eingebaut" and e.get("zeit", 0) >= grenze for e in _laden()["eintraege"])


def liste(tage=7):
    """Neueste zuerst; „nichts geändert“ (Fehlerjagd ohne Fund) wird nicht gezeigt."""
    grenze = time.time() - tage * 86400
    return [e for e in reversed(_laden()["eintraege"]) if e.get("zeit", 0) >= grenze
            and e["status"] != "nichts_geaendert"]


# ---------- Aufgaben ----------
def _beobachtungen(tage=3):
    """Fehler ohne Ablauf, die Walter selbst beobachtet hat (Gesundheits-Check, hängender Auftrag, leere Antwort)."""
    grenze = time.strftime("%Y-%m-%d", time.localtime(time.time() - tage * 86400))
    out = {}
    try:
        for z in Path(H["fehler_datei"]).read_text(encoding="utf-8").splitlines():
            e = json.loads(z)
            if e.get("zeit", "")[:10] >= grenze and e.get("ort") in BEOBACHTUNG_ORTE:
                out[e["ort"]] = e          # ein Eintrag pro Ort (sonst umgehen wechselnde Texte die Versuchsgrenze)
    except (OSError, ValueError, KeyError):
        pass
    return list(out.values())


def _offener_wunsch():
    try:
        for z in Path(H["wuensche_datei"]).read_text(encoding="utf-8").splitlines():
            if z.startswith("- [ ] "):
                return z
    except OSError:
        pass
    return None


def _jagd_datei(d):
    """Zuletzt geänderte, nicht geschützte Datei, die seit 14 Tagen nicht gejagt wurde."""
    grenze = time.time() - 14 * 86400
    kandidaten = sorted((p for p in Path(H["programm"]).glob("*.py") if p.name not in schutz.GESCHUETZT
                         and not p.name.startswith(("waechter", "test"))), key=lambda p: -p.stat().st_mtime)
    return next((p.name for p in kandidaten if d["jagd"].get(p.name, 0) < grenze), None)


def _aufgaben(d):
    aufgaben = []
    for g in (H["fehler_gruppen"]() or []):
        schluessel = f"{Path(g['datei']).name}:{g['fehler'].split(':')[0]}"
        aufgaben.append({"art": "reparatur", "schluessel": schluessel,
                         "titel": f"Fehler in {Path(g['datei']).name}: {g['fehler'][:80]}",
                         "auftrag": f"Dieser Fehler ist {g.get('anzahl', 1)}× aufgetreten:\n{g['fehler']}\n\n"
                                    f"Datei {Path(g['datei']).name}, Zeile {g.get('zeile')}.\nAblauf:\n{g.get('ablauf', '')[-2500:]}"})
    for b in _beobachtungen():
        aufgaben.append({"art": "reparatur", "schluessel": f"beobachtung:{b['ort']}",
                         "titel": f"{b['ort']}: {b.get('fehler', '')[:80]}",
                         "auftrag": f"Watson hat selbst bemerkt ({b['ort']}):\n{b.get('fehler', '')}\n\n"
                                    "Finde die Ursache im Programm und behebe sie."})
    aufgaben = [a for a in aufgaben if d["versuche"].get(a["schluessel"], 0) < MAX_VERSUCHE][:2]
    aufgaben += [a for a in codepruefer.auftraege(H["programm"]) if d["versuche"].get(a["schluessel"], 0) < MAX_VERSUCHE][:1]
    wunsch = _offener_wunsch()
    if wunsch and d["versuche"].get("wunsch:" + wunsch[:80], 0) < MAX_VERSUCHE:
        text = re.sub(r"^- \[ \] [\d.: ]+:\s*", "", wunsch)
        aufgaben.append({"art": "verbesserung", "schluessel": "wunsch:" + wunsch[:80], "zeile": wunsch,
                         "titel": text[:100], "auftrag": "Wunsch an die Werkstatt (vom Nutzer oder von Watson):\n" + text})
    else:
        datei = _jagd_datei(d)
        if datei:
            aufgaben.append({"art": "reparatur", "schluessel": "jagd:" + datei, "jagd": datei,
                             "titel": f"Fehlersuche in {datei}",
                             "auftrag": f"Lies {datei} ganz und die Stellen, die es benutzen. Suche ECHTE Fehler "
                                        "(Absturz, falsches Ergebnis, Datenverlust, Wettlauf zwischen Threads). Wenn du "
                                        "keinen echten Fehler mit konkretem Ablauf findest: ändere NICHTS. Stil zählt nicht."})
    return aufgaben


def _lehren(d, anzahl=8):
    """Was bei den letzten Versuchen gut ging und woran sie gescheitert sind – das liest Claude Code vor der nächsten Arbeit."""
    zeilen = []
    for e in [x for x in d["eintraege"] if x["status"] in ("eingebaut", "abgelehnt", "zurueckgenommen", "rueckgaengig")][-anzahl:]:
        wie = {"eingebaut": "angenommen", "abgelehnt": "abgelehnt", "zurueckgenommen": "zurückgenommen", "rueckgaengig": "zurückgenommen"}[e["status"]]
        zeilen.append(f"- {e['titel'][:90]} ({', '.join(e['dateien'][:4]) or 'keine Datei'}): {wie}" +
                      (f", weil: {e['grund'][:220]}" if e["status"] != "eingebaut" and e["grund"] else ""))
    return "\n\nAUS DEINEN LETZTEN VERSUCHEN (mach dieselben Fehler nicht noch einmal):\n" + "\n".join(zeilen) if zeilen else ""


def neu_seit():
    """Wann zuletzt etwas eingebaut oder zurückgenommen wurde (wirkt erst nach einem Neustart)."""
    return max((e.get("fertig", 0) for e in _laden()["eintraege"]), default=0) or None


def _hashes(ordner, dateien):
    """Fingerabdruck je Datei (None = gibt es nicht) – erkennt, ob sich das Programm inzwischen geändert hat."""
    out = {}
    for rel in dateien:
        p = Path(ordner) / rel
        out[rel] = hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else None
    return out


# ---------- Ablauf ----------
def _neu(aufgabe):
    with _lock:
        d = _laden()
        nr = d["naechste"]
        d["naechste"] += 1
        d["versuche"][aufgabe["schluessel"]] = d["versuche"].get(aufgabe["schluessel"], 0) + 1
        if aufgabe.get("jagd"):
            d["jagd"][aufgabe["jagd"]] = time.time()
        e = {"nr": nr, "zeit": time.time(), "datum": time.strftime("%d.%m.%Y %H:%M"), "art": aufgabe["art"],
             "titel": aufgabe["titel"], "schluessel": aufgabe["schluessel"], "wunsch_zeile": aufgabe.get("zeile"),
             "status": "laeuft", "grund": "", "erklaerung": "", "dateien": [], "gruende": [], "urteile": []}
        d["eintraege"].append(e)
        d["eintraege"] = d["eintraege"][-200:]
        _speichern(d)
    return nr


def _bearbeiten(aufgabe):
    """Eine Aufgabe von der Werkbank bis zum Einbau. -> Eintrag"""
    nr = _neu(aufgabe)
    programm = Path(H["programm"])
    vorher = H["gesundheit"](programm)
    lehren = _lehren(_laden())
    w = werkbank.anlegen(programm, _ordner() / "werkbaenke")
    _setzen(nr, werkbank=str(w))
    behalten = False
    try:
        auftrag = aufgabe["auftrag"] + lehren + "\n\nMASSSTAB (Richtschnur):\n" + H["massstab"]()
        r = (aufgabe.get("bauen") or H["bauen"])(w, auftrag, aufgabe["art"])
        if not r["ok"]:
            if any(a in r["grund"] for a in ABBRUCH):           # nicht der Fehler der Aufgabe -> kein Versuch verbraucht
                with _lock:
                    d = _laden()
                    d["versuche"][aufgabe["schluessel"]] = max(0, d["versuche"].get(aufgabe["schluessel"], 1) - 1)
                    _speichern(d)
            return _setzen(nr, status="fehlgeschlagen", grund=r["grund"])
        fremd = werkbank.unbekannte(w)
        if fremd:
            return _setzen(nr, status="abgelehnt", grund="Unbekannte Dateien in der Werkbank: " + ", ".join(fremd[:5]))
        aend = werkbank.aenderungen(programm, w)
        erkl = programmierer.erklaerung(r["text"])
        if not aend:
            return _setzen(nr, status="nichts_geaendert", erklaerung=erkl)
        dateien = [a["datei"] for a in aend]
        _setzen(nr, dateien=dateien, erklaerung=erkl, basis=_hashes(programm, dateien))
        if len(aend) > MAX_DATEIEN or sum(a["zeilen"] for a in aend) > MAX_ZEILEN:
            return _setzen(nr, status="abgelehnt", grund="Änderung zu groß für eine Nacht")
        if aufgabe["art"] == "reparatur" and not any(a["datei"].startswith("tests/") and a["art"] != "geloescht"
                                                    for a in aend):
            return _setzen(nr, status="abgelehnt", grund="Reparatur ohne Test, der den Fehler beweist")
        patch = werkbank.patch(programm, w)                      # zuerst sichern: auch abgelehnte Arbeit bleibt nachlesbar
        (_ordner() / f"{nr}.patch").write_text(patch, encoding="utf-8")
        nachher = H["gesundheit"](w)
        rot = gesundheit.neue_rote(vorher, nachher) + gesundheit.neue_funde(vorher, nachher)
        if rot or gesundheit.schlimme(nachher):
            return _setzen(nr, status="abgelehnt", grund="Tests oder Prüfprogramme in der Werkbank nicht grün: "
                                                         + "; ".join(rot or gesundheit.schlimme(nachher))[:300])
        _setzen(nr, rot_vorher=vorher["tests"].get("rot") or [])
        if nachher["tests"]["bestanden"] < vorher["tests"]["bestanden"]:
            return _setzen(nr, status="abgelehnt", grund="Weniger Tests als vorher – Tests dürfen nicht verschwinden")
        if "alltag" in H:                                         # was der Nutzer jeden Tag braucht, darf nie verloren gehen
            ging = {x["name"] for x in H["alltag"](programm) if x["ok"]}
            weg = sorted(ging - {x["name"] for x in H["alltag"](w) if x["ok"]})
            if weg:
                return _setzen(nr, status="abgelehnt", grund="Alltagsaufgaben gehen danach nicht mehr: " + ", ".join(weg)[:250])
        if nachher.get("js_geprueft") is False and any(x.endswith((".html", ".js")) for x in dateien):
            return _setzen(nr, status="abgelehnt", grund="JavaScript konnte nicht geprüft werden (node fehlt)")
        rat = programmierer.ratgeber_urteil(patch, f"{aufgabe['art']}: {aufgabe['titel']}", H["massstab"](),
                                            H["ratgeber"](w))
        _setzen(nr, urteile=[{k: u[k] for k in ("wer", "urteil", "grund")} for u in rat["urteile"]])
        if rat["ja"] < PRUEFER_NOETIG or len(rat["urteile"]) != rat["ja"]:
            return _setzen(nr, status="abgelehnt", grund=f"Prüfer nicht einig ({rat['ja']} von {PRUEFER_NOETIG} Ja). "
                                                         + programmierer.einwaende(rat["urteile"]))
        st = schutz.einstufen(aend, patch, rat["urteile"])
        if st["frag_nutzer"]:
            behalten = True
            e = _setzen(nr, status="wartet_auf_ja", gruende=st["gruende"])
            H["melden"]({"art": "frage", "nr": nr, "titel": aufgabe["titel"],
                         "text": "Ich möchte etwas verbessern, das " + "; ".join(st["gruende"]) + ". Einbauen?"})
            return e
        return einbauen(nr, _werkbank_behalten=True) and _eintrag(nr)[1]
    finally:
        if not behalten:
            werkbank.wegwerfen(w)


def einbauen(nr, _werkbank_behalten=False):
    if not _einbau_sperre.acquire(blocking=False):
        return {"error": "Ein Einbau läuft schon – bitte kurz warten."}
    try:
        return _einbauen(nr, _werkbank_behalten)
    finally:
        _einbau_sperre.release()


def _einbauen(nr, _werkbank_behalten):
    d, e = _eintrag(nr)
    if not e or not e.get("werkbank") or not Path(e["werkbank"]).exists():
        return {"error": "Diese Verbesserung gibt es nicht (mehr)."}
    programm, w = Path(H["programm"]), Path(e["werkbank"])
    dateien = e["dateien"]
    if e.get("basis") and _hashes(programm, dateien) != e["basis"]:
        werkbank.wegwerfen(w)
        _setzen(nr, status="abgelehnt", grund="Veraltet: das Programm hat sich inzwischen geändert.")
        return {"error": "Das Programm hat sich inzwischen geändert – diese Verbesserung ist veraltet. "
                         "Watson baut sie bei Bedarf neu."}
    sicherung = _ordner() / "sicherung" / str(nr)
    marke = Path(H["daten"]) / "einbau-laeuft.json"
    marke.write_text(json.dumps({"nr": nr, "dateien": dateien, "sicherung": str(sicherung)}), encoding="utf-8")
    try:
        ok, fehler = True, ""
        try:
            werkbank.uebertragen(w, programm, dateien, sicherung)
            py = [x for x in dateien if x.endswith(".py") and "/" not in x] or ["watson_studio.py"]
            for datei in py:
                ok, fehler = H["probestart"](datei)
                if not ok:
                    break
            if ok:
                jetzt = H["gesundheit"](programm)
                rot = gesundheit.neue_rote({"tests": {"rot": e.get("rot_vorher")}}, jetzt) + gesundheit.schlimme(jetzt)
                if rot:
                    ok, fehler = False, "Tests im echten Programm nicht grün: " + "; ".join(rot)[:150]
        except Exception as ex:                        # z. B. Probestart dauert zu lange -> wie „nicht bestanden“
            ok, fehler = False, f"{type(ex).__name__}: {ex}"
        if not ok:
            werkbank.zurueck(sicherung, programm, dateien)   # scheitert das, bleibt die Marke -> Retter beim Start
            marke.unlink(missing_ok=True)
            _setzen(nr, status="zurueckgenommen", grund="Probestart nicht bestanden – alter Stand zurück: " + fehler[-200:])
            return {"error": "Probestart nicht bestanden – ich habe den alten Stand zurückgeholt."}
        marke.unlink(missing_ok=True)                  # erst wenn alles fertig ist
        _setzen(nr, status="eingebaut", sicherung=str(sicherung), eingebaut=time.strftime("%d.%m.%Y %H:%M"), fertig=time.time(),
                eingebaut_hash=_hashes(programm, dateien))
        if e.get("wunsch_zeile"):
            _wunsch_abhaken(e["wunsch_zeile"], nr)
    finally:
        if not _werkbank_behalten:
            werkbank.wegwerfen(w)
    try:
        _setzen(nr, werkstatt=werkstatt_uebernehmen(nr))
    except Exception:
        _setzen(nr, werkstatt="liegt_bereit")
    return {"ok": True, "hinweis": "Eingebaut. Aktiv nach dem nächsten Neustart von Watson."}


def _wunsch_abhaken(zeile, nr):
    p = Path(H["wuensche_datei"])
    try:
        text = p.read_text(encoding="utf-8")
        p.write_text(text.replace(zeile, zeile.replace("- [ ] ", "- [x] ", 1) +
                                  f" (Watson hat es selbst eingebaut, Nr. {nr})", 1), encoding="utf-8")
    except OSError:
        pass


def _gleich(a, b):
    """Gleicher Inhalt, Zeilenenden egal (Git wandelt LF/CRLF um)."""
    lesen = lambda p: p.read_bytes().replace(b"\r\n", b"\n") if p.exists() else None
    return lesen(a) == lesen(b)


def _git(ordner, *args):
    import subprocess
    return subprocess.run(["git", *(H.get("git_name") or []), *args], cwd=str(ordner), capture_output=True,
                          text=True, encoding="utf-8", errors="replace", timeout=120,
                          creationflags=0x08000000 if __import__("sys").platform == "win32" else 0)


def werkstatt_uebernehmen(nr):
    """Änderung auch in die Werkstatt-Kopie (Git, nur LOKAL committen, nie pushen).
    Nur wenn die Werkstatt sauber auf main steht und ihre Dateien noch genau dem Stand VOR der Änderung entsprechen –
    sonst bleibt der Patch liegen und die Werkstatt (Claude) übernimmt ihn von Hand. -> uebernommen|liegt_bereit|keine_werkstatt"""
    ws = H.get("werkstatt") and H["werkstatt"]()
    if not ws or not (Path(ws) / ".git").exists():
        return "keine_werkstatt"
    d, e = _eintrag(nr)
    studio, sicherung, programm = Path(ws) / "studio", Path(e["sicherung"]), Path(H["programm"])
    try:
        sauber = _git(ws, "status", "--porcelain").stdout.strip() == "" and \
            _git(ws, "branch", "--show-current").stdout.strip() == "main"
    except Exception:
        sauber = False
    if not sauber:
        return "liegt_bereit"
    # Passt die Werkstatt noch zum Stand vor der Änderung? (neue Dateien dürfen dort noch nicht existieren)
    if not all(_gleich(studio / rel, sicherung / rel) for rel in e["dateien"]):
        return "liegt_bereit"
    import shutil
    for rel in e["dateien"]:
        if (programm / rel).exists():
            (studio / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(programm / rel, studio / rel)     # neuer Zeitstempel: sonst hält Git die Datei manchmal für unverändert
        elif (studio / rel).exists():
            (studio / rel).unlink()
    pfade = ["studio/" + rel for rel in e["dateien"]]
    if not H["gesundheit"](studio)["ok"]:
        for rel in e["dateien"]:               # NUR Walters eigene Dateien zurück – nie andere Arbeit anfassen
            if (sicherung / rel).exists():
                _git(ws, "checkout", "--", "studio/" + rel)
            elif (studio / rel).exists():
                (studio / rel).unlink()
        return "liegt_bereit"
    _git(ws, "add", "-A", "--", *pfade)
    r = _git(ws, "commit", "-q", "-m", f"Walter: {e['titel'][:70]}\n\n{e.get('erklaerung', '')}\n\nSelbst-Verbesserung: {nr}",
             "--", *pfade)
    if r.returncode != 0:
        return "liegt_bereit"
    _setzen(nr, werkstatt_commit=_git(ws, "rev-parse", "HEAD").stdout.strip())
    return "uebernommen"


def liegende_patches():
    """Für die Werkstatt: eingebaute Verbesserungen, die noch nicht in der Werkstatt-Kopie sind."""
    return [_ordner() / f"{e['nr']}.patch" for e in _laden()["eintraege"]
            if e["status"] == "eingebaut" and e.get("werkstatt") == "liegt_bereit"]


def erlauben(nr):
    """Bens Ja (mit Fingerabdruck) für eine Verbesserung, die seinen Schutz berührt."""
    d, e = _eintrag(nr)
    if not e or e["status"] != "wartet_auf_ja":
        return {"error": "Hier wartet nichts auf dein Ja."}
    return einbauen(nr)


def ablehnen(nr):
    d, e = _eintrag(nr)
    if not e or e["status"] != "wartet_auf_ja":
        return {"error": "Hier wartet nichts auf dein Ja."}
    if e.get("werkbank"):
        werkbank.wegwerfen(e["werkbank"])
    _setzen(nr, status="abgelehnt", grund="Du hast Nein gesagt.")
    return {"ok": True}


def rueckgaengig(nr):
    if not _einbau_sperre.acquire(blocking=False):
        return {"error": "Gerade läuft ein Einbau – bitte kurz warten."}
    try:
        d, e = _eintrag(nr)
        if not e or e["status"] != "eingebaut" or not e.get("sicherung"):
            return {"error": "Nur eingebaute Verbesserungen lassen sich zurücknehmen."}
        if e.get("eingebaut_hash") and _hashes(H["programm"], e["dateien"]) != e["eingebaut_hash"]:
            return {"error": "Diese Dateien wurden inzwischen weiter geändert – Rückgängig würde das überschreiben. "
                             "Bitte James (Claude) fragen."}
        werkbank.zurueck(e["sicherung"], H["programm"], e["dateien"])
        felder = {"status": "rueckgaengig", "fertig": time.time()}
        if e.get("werkstatt") == "uebernommen" and e.get("werkstatt_commit"):
            felder["werkstatt"] = _werkstatt_zuruecknehmen(e)
        _setzen(nr, **felder)
        return {"ok": True, "hinweis": "Alter Stand ist zurück. Aktiv nach dem nächsten Neustart von Watson."}
    finally:
        _einbau_sperre.release()


def _werkstatt_zuruecknehmen(e):
    """Auch in der Werkstatt-Kopie zurücknehmen (lokaler Revert-Commit), sonst käme es beim nächsten Update wieder."""
    ws = H.get("werkstatt") and H["werkstatt"]()
    try:
        if ws and _git(ws, "status", "--porcelain").stdout.strip() == "" and \
                _git(ws, "branch", "--show-current").stdout.strip() == "main":
            if _git(ws, "revert", "--no-edit", e["werkstatt_commit"]).returncode == 0:
                return "zurueckgenommen"
            _git(ws, "revert", "--abort")
    except Exception:
        pass
    return "rueckgaengig_offen"        # Werkstatt (Claude) muss es von Hand zurücknehmen


def aufraeumen_nach_start():
    """Wurde Walter mitten im Einbau beendet? Dann den alten Stand zurückholen."""
    marke = Path(H["daten"]) / "einbau-laeuft.json"
    if not marke.exists():
        return False
    try:
        m = json.loads(marke.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        marke.unlink(missing_ok=True)          # kaputte Marke: nichts zum Zurückholen
        return False
    werkbank.zurueck(m["sicherung"], H["programm"], m["dateien"])   # scheitert das, bleibt die Marke -> nächster Start versucht es neu
    marke.unlink(missing_ok=True)
    _setzen(m["nr"], status="zurueckgenommen", grund="Watson wurde während des Einbaus beendet – alter Stand zurück.")
    return True


def stillstand(anzahl=4):
    """Wurden die letzten Verbesserungen alle abgelehnt? Dann stimmt etwas nicht, und der Nutzer soll es erfahren (Herzschlag).
    Bis 01.01.2027 lief das tagelang so, ohne dass es jemand gemerkt hat. -> Eintrag oder None"""
    letzte = [e for e in _laden()["eintraege"] if e["status"] != "laeuft"][-anzahl:]
    if len(letzte) < anzahl or any(e["status"] != "abgelehnt" for e in letzte) or letzte[-1]["zeit"] < time.time() - 2 * 86400:
        return None
    return letzte[-1]


def nachtlauf(hoechstens=None):
    """hoechstens = so viele Aufgaben (Dauerarbeit: eine je Schritt). -> {"gemacht": [Einträge], "grund": str|None}"""
    with _lock:
        d = _laden()
        if time.time() - d.get("versuche_seit", 0) > 14 * 86400:      # sonst gäbe er ein Thema nach 3 Versuchen für immer auf
            d["versuche"], d["versuche_seit"] = {}, time.time()
            _speichern(d)
    gemacht, grund = [], None
    for aufgabe in _aufgaben(d)[:hoechstens]:
        try:
            e = _bearbeiten(aufgabe)
        except Exception as ex:
            e = None
            grund = f"Fehler bei „{aufgabe['titel']}“: {ex}"[:300]
        if e:
            gemacht.append(e)
            if aufgabe.get("fund") and e["status"] != "fehlgeschlagen":
                codepruefer.abhaken(aufgabe["fund"], "abgelehnt" if e["status"] == "nichts_geaendert" else e["status"], e["grund"] or e["erklaerung"])
            if e["status"] == "fehlgeschlagen" and any(a in e["grund"] for a in ABBRUCH):
                grund = e["grund"]
                break
    if grund and any(a in grund for a in ABBRUCH):
        H["melden"]({"art": "problem", "titel": "Heute Nacht konnte ich nicht an mir arbeiten", "text": grund})
    eingebaut = [e for e in gemacht if e["status"] == "eingebaut"]
    if eingebaut:
        H["melden"]({"art": "bericht", "titel": "Heute Nacht verbessert",
                     "text": "\n".join(f"• {e['titel']}: {e['erklaerung']}" for e in eingebaut) +
                             "\n\nAktiv nach dem nächsten Neustart von Watson. Rückgängig geht im Menü → Verbesserungen."})
    return {"gemacht": gemacht, "grund": grund}

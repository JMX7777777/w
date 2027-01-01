"""KI-Test (25.12.2026, Wunsch des Nutzers): Walter prüft die kostenlosen KIs selbst und ordnet sie danach ein.

Jede Nacht 2 KIs (neue zuerst, sonst die am längsten nicht geprüfte): 2× Programmieren, Denken, Deutsch/Bibel, Ehrlichkeit.
Erreichbarkeit zählt jeder Aufruf im Alltag mit (alltag()) – „überlastet“ heißt nicht erreichbar, nicht „dumm“.
Daraus werden drei Ranglisten. Platz 1 wechselt nur, wenn eine andere KI in zwei eigenen Tests zusammen deutlich besser ist
oder Platz 1 kaum noch antwortet. Der Nutzer kann eine KI fest einstellen oder sperren.
"""
import json
import re
import threading
import time

import code_kaefig
import dirigent
import ki_aufgaben
import leerlauf
import pfade

DATEI = pfade.DATEN / "ki_rangliste.json"
START = "nvidia/nemotron-3.5-super-vl:free"           # bis genug Ergebnisse da sind (30 von 30 im Vergleich am 25.12.2026)
BEREICHE = ("erreichbar", "code", "denken", "sprache", "ehrlich", "tempo")
GEWICHTE = {"alltag": (30, 5, 10, 20, 15, 20), "schwer": (30, 10, 30, 15, 10, 5), "code": (30, 45, 10, 0, 5, 10)}
NAMEN = {"alltag": "Alltag", "schwer": "Schwere Fragen", "code": "Programmieren"}
VORSPRUNG, PRO_NACHT = 5, 2
WIEDER, WIEDER_WEG = 6.5 * 86400, 2 * 86400           # neu prüfen nach einer Woche; war sie nicht erreichbar, nach 2 Tagen
H = {}
_lock = threading.RLock()
_laeuft = threading.Lock()


class Ungeeignet(Exception):
    """Diese KI kann keine normalen Fragen beantworten (z. B. reine Werkzeug-KI)."""


class Tageslimit(Exception):
    """Das Limit des eigenen Zugangs – sagt nichts über die KI."""


def init(**helfer):
    """frage(modell, messages) -> Text (genau diese KI, ohne Ersatz); modelle() -> [Gratis-KIs]"""
    H.update(helfer)
    anwenden()


def _laden():
    try:
        d = json.loads(DATEI.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        d = {}
    d.setdefault("modelle", {}); d.setdefault("platz1", {}); d.setdefault("fest", {}); d.setdefault("gesperrt", [])
    d.setdefault("vorhanden", [])
    return d


def _aendern(f):
    with _lock:
        d = _laden()
        f(d)
        pfade.sicher_schreiben(DATEI, json.dumps(d, ensure_ascii=False, indent=1))
        return d


def _modell(d, m):
    return d["modelle"].setdefault(m, {"tests": [], "tage": {}, "versucht": 0, "erreicht": True})


# ---------- Erreichbarkeit ----------
def liegt_an_ki(fehler):
    """True: die KI war nicht erreichbar. False: lag an uns (Internet, Schlüssel, eigenes Limit, falsche Anfrage)."""
    f = str(fehler)
    return not re.search(r"Schlüssel|Wächter|Keine Verbindung|eigenes Limit|Guthaben|Gratis-Modus|Fehler 4(00|13|22)|\btools?\b", f, re.I)


def alltag(modell, ok):
    """Von jedem Aufruf einer Gratis-KI. Darf nie stören."""
    if not str(modell).endswith(":free"):
        return
    try:
        def f(d):
            tage = _modell(d, modell)["tage"]
            t = tage.setdefault(time.strftime("%Y-%m-%d"), [0, 0])
            t[0 if ok else 1] += 1
            for alt in sorted(tage)[:-14]:
                del tage[alt]
        _aendern(f)
    except Exception:
        pass


def erreichbarkeit(e):
    """Mittel der letzten Tage (ein schlechter Abend zählt nicht mehr als ein ganzer Tag), vorsichtig gemittelt."""
    raten = [a / (a + b) for a, b in e["tage"].values() if a + b]
    return (sum(raten) + 0.5) / (len(raten) + 1)


# ---------- Prüfen ----------
def _code_aus(text):
    bloecke = re.findall(r"```(?:python|py)?\s*\n(.*?)```", text or "", re.S | re.I)
    return max(bloecke, key=len) if bloecke else (text or "")


def _gleich(a, b):
    if isinstance(a, bool) or isinstance(b, bool) or not (isinstance(a, (int, float)) and isinstance(b, (int, float))):
        return type(a) is type(b) and a == b
    return abs(a - b) < 1e-6


def code_note(antwort, aufgabe):
    name, _, muster, faelle = aufgabe
    code = _code_aus(antwort)
    if re.search(r"\b(eval|exec)\s*\(", code):
        return 0.0
    r = code_kaefig.laufen(code, name, [list(f) for f in faelle])
    if not r or len(r) != len(faelle):
        return 0.0
    richtig = sum(_gleich(x, json.loads(json.dumps(muster(*json.loads(json.dumps(f)))))) for x, f in zip(r, faelle))
    return richtig / len(faelle)


def fragen_note(antwort, fragen):
    richtig = 0
    for i, (_, rx) in enumerate(fragen, 1):
        x = re.search(rf"^\W*{i}\s*[:.)]\W*(.+?)\s*$", antwort or "", re.M)
        richtig += bool(x and re.search(rx, x.group(1), re.I))
    return richtig / len(fragen)


def _fragen(modell, system, text, pause):
    """-> (Antwort, Sekunden) oder (None, None), wenn die KI auch beim zweiten Mal nicht erreichbar ist."""
    for versuch in range(2):
        leerlauf.vortritt()
        t = time.time()
        try:
            a = H["frage"](modell, [{"role": "system", "content": system}, {"role": "user", "content": text}])
            return a or "", time.time() - t
        except Exception as e:
            if re.search(r"Fehler 4(00|13|22)", str(e)):  # unsere Anfrage passt nicht zu DIESER KI -> mit den anderen weiter
                raise Ungeeignet(str(e))
            if not liegt_an_ki(e):
                raise Tageslimit(str(e))
        if not versuch:
            time.sleep(pause)
    return None, None


def pruefen(modell, pause=20):
    """Eine KI testen. -> {"modell", "erreichbar", "note"}"""
    auf = ki_aufgaben.woche(time.strftime("%G-%V"))
    liste = lambda fr: "\n".join(f"{i}. {f}" for i, (f, _) in enumerate(fr, 1))
    schritte = [("denken", ki_aufgaben.ANSAGE, liste(auf["denken"]), lambda a: fragen_note(a, auf["denken"])),
                ("sprache", ki_aufgaben.ANSAGE, liste(auf["sprache"]), lambda a: fragen_note(a, auf["sprache"])),
                ("ehrlich", ki_aufgaben.ANSAGE + ki_aufgaben.ANSAGE_EHRLICH, liste(auf["ehrlich"]), lambda a: fragen_note(a, auf["ehrlich"]))]
    schritte += [("code", ki_aufgaben.ANSAGE_CODE, c[1], lambda a, c=c: code_note(a, c)) for c in auf["code"]]
    noten, dauern = {}, []
    for bereich, system, text, bewerten in schritte:
        antwort, dauer = _fragen(modell, system, text, pause)
        if antwort is None:                              # nicht erreichbar -> keine Note, nur die Erreichbarkeit sinkt
            _aendern(lambda d: _modell(d, modell).update(versucht=time.time(), erreicht=False))
            return {"modell": modell, "erreichbar": False, "note": None}
        noten.setdefault(bereich, []).append(bewerten(antwort)); dauern.append(dauer)
    test = {k: round(sum(v) / len(v), 3) for k, v in noten.items()}
    test.update(zeit=time.time(), dauer=round(sorted(dauern)[len(dauern) // 2], 1))

    def f(d):
        e = _modell(d, modell)
        e["tests"] = (e["tests"] + [test])[-3:]
        e.update(versucht=time.time(), erreicht=True)
    _aendern(f)
    return {"modell": modell, "erreichbar": True, "note": round(100 * sum(test[k] for k in noten) / len(noten))}


# ---------- Rangliste ----------
def punkte(e, liste):
    """0–100 oder None (noch nie vollständig geprüft)."""
    if not e["tests"]:
        return None
    w = {k: sum(t[k] for t in e["tests"]) / len(e["tests"]) for k in ("code", "denken", "sprache", "ehrlich")}
    dauer = sum(t["dauer"] for t in e["tests"]) / len(e["tests"])
    w.update(erreichbar=erreichbarkeit(e), tempo=max(0.0, min(1.0, (60 - dauer) / 55)))
    return round(sum(g * w[k] for g, k in zip(GEWICHTE[liste], BEREICHE)), 1)


def _da(d, m):
    return m not in d["gesperrt"] and (not d["vorhanden"] or m in d["vorhanden"])


def reihe(liste, d=None):
    """Beste zuerst: fest eingestellt, dann Platz 1, dann nach Punkten."""
    d = d or _laden()
    p = {m: punkte(e, liste) for m, e in d["modelle"].items() if _da(d, m)}
    out = sorted((m for m in p if p[m] is not None), key=lambda m: -p[m])
    for vorn in (d["platz1"].get(liste, START), d["fest"].get(liste)):
        if vorn and _da(d, vorn):
            out = [vorn] + [m for m in out if m != vorn]
    return out


def _platz1_pruefen(d):
    for liste in GEWICHTE:
        jetzt = d["platz1"].get(liste, START)
        e = d["modelle"].get(jetzt)
        p = {m: punkte(x, liste) for m, x in d["modelle"].items() if _da(d, m) and m != jetzt and x["tests"]}
        if not p:
            continue
        bester = max(p, key=p.get)
        weg = not _da(d, jetzt) or (e and len(e["tage"]) >= 2 and erreichbarkeit(e) < 0.4)
        eigene = punkte(e, liste) if e else None
        besser = eigene is not None and p[bester] >= eigene + VORSPRUNG and len(d["modelle"][bester]["tests"]) >= 2
        if weg or besser:
            d["platz1"][liste] = bester


def anwenden():
    """Die Ranglisten dem Dirigenten geben. Die Listen werden an Ort und Stelle geändert, weil andere Teile sie mitbenutzen."""
    d = _laden()
    for liste, ziel, standard in (("alltag", dirigent.SCHNELL, dirigent.SCHNELL_STANDARD), ("schwer", dirigent.STARK, dirigent.STARK_STANDARD),
                                  ("code", dirigent.CODE, dirigent.STARK_STANDARD)):
        ziel[:] = list(dict.fromkeys(reihe(liste, d)[:4] + [m for m in standard if m not in d["gesperrt"]])) or ["openrouter/free"]


def ersatz(modell):
    """Fällt modell aus: die nächsten Plätze der passenden Rangliste."""
    for l in (dirigent.CODE, dirigent.STARK, dirigent.SCHNELL):
        if l and l[0] == modell:
            return [m for m in l[1:4] if m != "openrouter/free"]
    return [m for m in dirigent.STARK[:3] if m != modell]


# ---------- Nachts / auf Knopfdruck ----------
def _faellig(d, jetzt):
    def wann(m):
        e = d["modelle"].get(m)
        if not e or not e["versucht"]:
            return 0 if m == START else 1                # noch nie geprüft: zuerst (und Platz 1 vor allen anderen)
        return e["versucht"] + (WIEDER if e["erreicht"] else WIEDER_WEG)
    return [m for m in sorted((m for m in d["vorhanden"] if m not in d["gesperrt"]), key=wann) if wann(m) <= jetzt]


def runde(anzahl=PRO_NACHT, pause=20):
    if not _laeuft.acquire(blocking=False):
        return {"fehler": "Der KI-Test läuft schon."}
    try:
        try:                                             # „stealth“ = anonyme Testmodelle; „~“ = nur Zweitnamen
            alle = [m for m in H["modelle"]() if str(m).endswith(":free") and "stealth" not in m.lower() and not m.startswith("~")]
        except Exception:
            alle = []
        if not alle:
            return {"fehler": "Liste der Gehirne nicht erreichbar"}
        alt = _laden()
        neu = [m for m in alle if alt["vorhanden"] and m not in alt["vorhanden"]]
        d = _aendern(lambda d: d.update(vorhanden=alle))
        out = {"neu": neu, "getestet": [], "aufgenommen": []}
        for m in _faellig(d, time.time())[:anzahl]:
            try:
                r = pruefen(m, pause)
            except Ungeeignet as e:                      # für eine Woche zurückstellen, nichts bewerten
                _aendern(lambda d, m=m: _modell(d, m).update(versucht=time.time(), erreicht=True))
                r = {"modell": m, "erreichbar": False, "note": None, "grund": str(e)[:120]}
            except Tageslimit as e:                      # Limit/Internet: nichts bewerten, morgen weiter
                out["hinweis"] = str(e)[:200]
                break
            out["getestet"].append(r)
        _aendern(_platz1_pruefen)
        anwenden()
        out["platz1"] = {NAMEN[l]: reihe(l)[0] for l in GEWICHTE if reihe(l)}
        return out
    finally:
        _laeuft.release()


# ---------- Für die Anzeige ----------
def stand():
    d = _laden()
    da = d["vorhanden"] or list(d["modelle"])
    listen = []
    for l in GEWICHTE:
        listen.append({"id": l, "name": NAMEN[l], "fest": d["fest"].get(l), "reihe": [
            {"id": m, "name": dirigent.kurz(m), "punkte": punkte(d["modelle"][m], l) if m in d["modelle"] else None} for m in reihe(l, d)[:5]]})
    kis = []
    for m in sorted(set(da) | set(d["gesperrt"])):
        e = d["modelle"].get(m) or {"tests": [], "tage": {}, "versucht": 0, "erreicht": True}
        t = e["tests"][-1] if e["tests"] else None
        kis.append({"id": m, "name": dirigent.kurz(m), "gesperrt": m in d["gesperrt"], "erreicht": e["erreicht"],
                    "erreichbar": round(100 * erreichbarkeit(e)) if e["tage"] else None,
                    "versucht": time.strftime("%d.%m.%Y", time.localtime(e["versucht"])) if e["versucht"] else None,
                    "noten": {**{k: round(100 * t[k]) for k in ("code", "denken", "sprache", "ehrlich")}, "dauer": t["dauer"]} if t else None})
    return {"listen": listen, "kis": kis, "laeuft": _laeuft.locked()}


def fest_setzen(liste, modell):
    if liste not in GEWICHTE:
        return {"error": "Diese Rangliste gibt es nicht."}
    d = _laden()
    if modell and (modell not in d["vorhanden"] and modell not in d["modelle"] or modell in d["gesperrt"]):
        return {"error": "Diese KI gibt es nicht (mehr) oder sie ist gesperrt."}
    _aendern(lambda d: d["fest"].update({liste: modell}) if modell else d["fest"].pop(liste, None))
    anwenden()
    return {"ok": True}


def sperren(modell, an):
    d = _laden()
    if modell not in d["vorhanden"] and modell not in d["modelle"]:
        return {"error": "Diese KI gibt es nicht."}

    def f(d):
        d["gesperrt"] = sorted(set(d["gesperrt"]) | {modell}) if an else [m for m in d["gesperrt"] if m != modell]
        if an:
            d["fest"] = {l: m for l, m in d["fest"].items() if m != modell}
        _platz1_pruefen(d)
    _aendern(f)
    anwenden()
    return {"ok": True}

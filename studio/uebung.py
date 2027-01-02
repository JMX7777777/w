"""Übung (02.01.2027, Wunsch des Nutzers): so wächst die Prüferin, und so sieht man, ob sie es wirklich tut.

  ÜBEN      In eine Kopie des Programms kommt ein kleiner Fehler, den die vorhandenen Tests sicher bemerken. Findet sie ihn nicht,
            schreibt sie die Lösung ins Lernheft.
  PRÜFUNG   Einmal in der Woche und bei jedem neuen Gehirn. Die Stellen dafür kommen beim Üben nie vor (ist_pruefung), sonst
            wäre die Note nur auswendig gelernt.
  REGELN    Aus verpassten Übungen leitet sie eine neue Regel ab. Sie bleibt nur, wenn sie in Proben mit ihr klar mehr findet
            als ohne sie. Fällt danach die Note, geht sie wieder.
Bewertet wird nie nach ihrer Meinung, sondern nur mit Tests: rot mit dem Fehler, grün ohne ihn.
"""
import ast
import copy
import hashlib
import random
import re
import tempfile
import time
from pathlib import Path

import codepruefer as c
import lernheft
import qwen_lokal
import schutz
import werkbank

FAELLE = 8                   # so viele Stellen hat eine Prüfung, jede einmal kaputt und einmal heil
PRUEFUNG_ALLE = 7 * 86400
PROBEN = 8                   # so oft wird eine neue Regel verglichen
MINDESTENS_BESSER = 2
VERPASST = 4                 # so viele verpasste Übungen, bevor sie über eine Regel nachdenkt
GEFALLEN = 20                # Punkte, um die eine Note fallen darf, bevor die letzte Regel geht


def ist_pruefung(datei, funktion):
    return int(hashlib.sha1(f"{datei}:{funktion}".encode("utf-8")).hexdigest(), 16) % 3 == 0


# ---------------- Einen Übungsfehler bauen ----------------
class _Fehler(ast.NodeTransformer):
    TAUSCH = {ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE, ast.GtE: ast.Gt, ast.Eq: ast.NotEq, ast.NotEq: ast.Eq, ast.In: ast.NotIn,
              ast.NotIn: ast.In, ast.Is: ast.IsNot, ast.IsNot: ast.Is}

    def __init__(self, ziel):
        self.i, self.ziel, self.was = -1, ziel, ""

    def _hier(self):
        self.i += 1
        return self.i == self.ziel

    def visit_Compare(self, n):
        self.generic_visit(n)
        art = type(n.ops[0])
        if art in self.TAUSCH and self._hier():
            self.was = f"{art.__name__} statt {self.TAUSCH[art].__name__}"
            n.ops[0] = self.TAUSCH[art]()
        return n

    def visit_BoolOp(self, n):
        self.generic_visit(n)
        if self._hier():
            self.was = "and und or vertauscht"
            n.op = ast.Or() if isinstance(n.op, ast.And) else ast.And()
        return n

    def visit_BinOp(self, n):
        self.generic_visit(n)
        if isinstance(n.op, (ast.Add, ast.Sub)) and not isinstance(n.left, (ast.JoinedStr, ast.List)) and self._hier():
            self.was = "+ und - vertauscht"
            n.op = ast.Sub() if isinstance(n.op, ast.Add) else ast.Add()
        return n

    def visit_Constant(self, n):
        if type(n.value) is int and self._hier():
            self.was = f"Zahl {n.value} um eins verschoben"
            return ast.copy_location(ast.Constant(n.value + 1), n)
        return n

    def visit_Call(self, n):
        self.generic_visit(n)
        if isinstance(n.func, ast.Name) and n.func.id in ("min", "max", "any", "all") and self._hier():
            neu = {"min": "max", "max": "min", "any": "all", "all": "any"}[n.func.id]
            self.was = f"{n.func.id} und {neu} vertauscht"
            n.func.id = neu
        return n


def _kaputt(knoten, rng):
    """-> (kaputte Fassung, was) oder None"""
    zaehler = _Fehler(-9)
    zaehler.visit(copy.deepcopy(knoten))
    if zaehler.i < 0:
        return None
    f = _Fehler(rng.randint(0, zaehler.i))
    neu = f.visit(copy.deepcopy(knoten))
    return ast.unparse(ast.fix_missing_locations(neu)), f.was


def _tests(w, modul):
    return [f"tests/{p.name}" for p in sorted((Path(w) / "tests").glob(f"test_{modul}*.py"))][:3]


def _mit(w, datei, text, f):
    """Kurz eine andere Fassung der Datei einsetzen, f() ausführen, alte zurück."""
    pfad = Path(w) / datei
    original = c._lesen(pfad)
    try:
        pfad.write_bytes(text.encode("utf-8"))
        return f()
    finally:
        pfad.write_bytes(original.encode("utf-8"))


def fall(w, rng, pruefung, versuche=14):
    """Ein Fehler in der Kopie w, den die vorhandenen Tests sicher bemerken. -> {"datei", "funktion", "gut", "kaputt", "was"} oder None"""
    stellen = []
    for p in sorted(Path(w).glob("*.py")):
        if p.name in schutz.GESCHUETZT or p.name.startswith(("waechter", "test")) or not _tests(w, p.stem):
            continue
        try:
            stellen += [(p.name, n) for n in c._funktionen(c._lesen(p)) if ist_pruefung(p.name, n) == pruefung]
        except (OSError, SyntaxError, ValueError):
            continue
    rng.shuffle(stellen)
    heil = {}
    for datei, name in stellen[:versuche]:
        text = c._lesen(Path(w) / datei)
        if c.gefaehrlich(text, name):
            continue
        knoten = c._funktionen(text)[name]
        k = _kaputt(knoten, rng)
        if not k:
            continue
        ziele = _tests(w, Path(datei).stem)
        if datei not in heil:
            heil[datei] = c._rote(c.probe(w, {}, *ziele, timeout=40)[1])
        rc, aus = _mit(w, datei, c._ersetzen(text, name, k[0]), lambda: c.probe(w, {}, *ziele, timeout=40))
        if rc == 1 and c._rote(aus) - heil[datei]:
            return {"datei": datei, "funktion": name, "gut": ast.unparse(knoten), "kaputt": k[0], "was": k[1]}
    return None


# ---------------- Bewerten ----------------
def _suche(w, f, regel="", fassung="kaputt"):
    """Sucht in einer Fassung und wertet mit Tests: rot mit dem Fehler, grün ohne ihn."""
    datei, name = f["datei"], f["funktion"]
    text = c._lesen(Path(w) / datei)
    fund = c._suchen(datei, name, f[fassung], c._ersetzen(text, name, f[fassung]), regel)
    r = {"bewiesen": False, "fehlalarm": False, "satz": "", "test": "", "ausgabe": ""}
    if not fund:
        return r
    r["satz"], r["test"] = fund
    testen = lambda welche: _mit(w, datei, c._ersetzen(text, name, f[welche]), lambda: c.probe(w, {c._testname(datei, name): fund[1]}))
    heil = testen("gut")
    r["fehlalarm"] = c._beweist(*heil, datei[:-3])
    if fassung == "kaputt" and heil[0] == 0:
        rc, r["ausgabe"] = testen("kaputt")
        r["bewiesen"] = c._beweist(rc, r["ausgabe"], datei[:-3])
    return r


def _repariert(w, f, fund):
    """Gelingt die Reparatur, ohne dass die vorhandenen Tests etwas dagegen haben?"""
    datei, name, text = f["datei"], f["funktion"], c._lesen(Path(w) / f["datei"])
    kaputt = c._ersetzen(text, name, f["kaputt"])
    neu, _ = _mit(w, datei, kaputt, lambda: c._reparieren(w, datei, name, f["kaputt"], fund["test"], fund["ausgabe"]))
    if not neu:
        return False
    ziele = _tests(w, Path(datei).stem)
    heil = c._rote(c.probe(w, {}, *ziele, timeout=60)[1])
    rc, aus = _mit(w, datei, c._ersetzen(text, name, neu), lambda: c.probe(w, {}, *ziele, timeout=60))
    return rc == 0 or (rc == 1 and bool(c._rote(aus)) and c._rote(aus) <= heil)


def _kopie(programm, tun):
    with tempfile.TemporaryDirectory(prefix="watson-uebung-", ignore_cleanup_errors=True) as t:
        return tun(werkbank.anlegen(programm, t))


# ---------------- Üben ----------------
def ueben(programm, rng=None):
    """Eine Übung. -> Text für die Anzeige"""
    def tun(w):
        f = fall(w, rng or random.Random(), pruefung=False)
        if not f:
            return "keine passende Übung gefunden"
        r = _suche(w, f)
        lernheft.zaehlen("uebung")
        if r["bewiesen"]:
            lernheft.zaehlen("uebung_gut")
            return f"Übungsfehler in {f['funktion']} gefunden"
        lernheft.lernen("verpasst", f["datei"], f["funktion"], f["kaputt"], f"Hier war ein Fehler: {f['was']}.", neu=f["gut"], was=f["was"])
        if r["fehlalarm"]:
            lernheft.lernen("kein_fehler", f["datei"], f["funktion"], f["gut"], f"Falsch verdächtigt: {r['satz'][:200]}")
        return f"Übungsfehler in {f['funktion']} verpasst und dazugelernt"
    return _kopie(programm, tun)


# ---------------- Prüfung ----------------
def pruefung_faellig(jetzt=None):
    d = lernheft.laden()
    if d.get("pruefung"):
        return True
    n = d["noten"][-1] if d["noten"] else None
    return n is None or n["gehirn"] != qwen_lokal.kennung() or (jetzt or time.time()) - n["zeit"] > PRUEFUNG_ALLE


def _note(ergebnisse):
    n = len(ergebnisse)
    s = {k: sum(bool(e[k]) for e in ergebnisse) for k in ("bewiesen", "repariert", "fehlalarm")}
    return {**s, "von": n, "note": max(0, round(100 * (s["bewiesen"] + s["repariert"] - s["fehlalarm"]) / (2 * n))) if n else 0}


def pruefen(programm):
    """Eine Stelle der laufenden Prüfung. Unterbrochen geht es später mit derselben Prüfung weiter."""
    gehirn = qwen_lokal.kennung()

    def anfangen(d):
        p = d.get("pruefung")
        if not p or p["gehirn"] != gehirn or p["regeln"] != len(d["regeln"]):
            d["pruefung"] = {"gehirn": gehirn, "regeln": len(d["regeln"]), "saat": random.randrange(10 ** 9), "ergebnisse": [], "gehabt": []}
        return dict(d["pruefung"])
    p = lernheft.aendern(anfangen)

    def tun(w):
        rng, f = random.Random(p["saat"] + len(p["gehabt"])), None
        for _ in range(3):
            f = fall(w, rng, pruefung=True)
            if f and (f"{f['datei']}:{f['funktion']}" not in p["gehabt"] or _ == 2):
                break
        if not f:
            return None
        kaputt = _suche(w, f)
        e = {"bewiesen": kaputt["bewiesen"], "repariert": kaputt["bewiesen"] and _repariert(w, f, kaputt), "fehlalarm": _suche(w, f, fassung="gut")["fehlalarm"]}
        return f"{f['datei']}:{f['funktion']}", e
    r = _kopie(programm, tun)
    if r is None:
        lernheft.aendern(lambda d: d["pruefung"].update(saat=d["pruefung"]["saat"] + 100))
        return "keine passende Prüfungsstelle gefunden"

    def merken(d):
        q = d["pruefung"]
        q["gehabt"].append(r[0])
        q["ergebnisse"].append(r[1])
        if len(q["ergebnisse"]) < FAELLE:
            return f"Prüfung: Stelle {len(q['ergebnisse'])} von {FAELLE}"
        n = {**_note(q["ergebnisse"]), "zeit": time.time(), "gehirn": gehirn, "regeln": len(d["regeln"])}
        vorher = d["noten"][-1] if d["noten"] else None
        d["noten"] = (d["noten"] + [n])[-60:]
        del d["pruefung"]
        if vorher and vorher["gehirn"] == gehirn and d["regeln"] and n["regeln"] > vorher["regeln"] and n["note"] < vorher["note"] - GEFALLEN:
            d["verworfen"] = (d["verworfen"] + [d["regeln"].pop()["text"]])[-30:]
            return f"Prüfung fertig: Note {n['note']} von 100, letzte Regel zurückgenommen"
        return f"Prüfung fertig: Note {n['note']} von 100"
    return lernheft.aendern(merken)


# ---------------- Neue Regeln ----------------
TRAINER = """Du hast beim Prüfen von Python-Code diese Fehler übersehen. Leite daraus EINE kurze, allgemeine Regel ab, mit der du solche Fehler beim nächsten Mal findest.
Keine Namen von Funktionen oder Dateien, höchstens 25 Wörter, ein Arbeitsschritt, den man an jeder Funktion ausführen kann.
Antworte nur mit einer Zeile:
REGEL: <die Regel>"""


def _verpasste(d):
    return [x for x in d["faelle"] if x["art"] == "verpasst" and x["zeit"] > d.get("regel_zeit", 0)]


def regel_faellig():
    d = lernheft.laden()
    return bool(d.get("probe")) or len(_verpasste(d)) >= VERPASST


def regel_schritt(programm):
    """Regel ausdenken, dann Stelle für Stelle mit und ohne sie vergleichen."""
    d = lernheft.laden()
    if not d.get("probe"):
        zuletzt = _verpasste(d)[-6:]
        schon = [x["text"] for x in d["regeln"]] + d["verworfen"][-8:]
        text = "\n\n".join(f"{x['was']}\n{lernheft._unterschied(x['alt'], x['neu'])}" for x in zuletzt) + ("\n\nDiese Regeln gab es schon:\n" + "\n".join(schon) if schon else "")
        a = qwen_lokal.frage([{"role": "system", "content": TRAINER}, {"role": "user", "content": text}], max_tokens=120)[0]["content"]
        m = re.search(r"REGEL:\s*(.{15,220})", a)
        regel = m.group(1).strip().strip("*„“\"") if m else ""
        gut = regel and "```" not in regel and regel not in schon and not any(x["wo"].split(":")[1] in regel for x in zuletzt)

        def f(d):
            d["regel_zeit"] = time.time()
            if gut:
                d["probe"] = {"regel": regel, "ohne": 0, "mit": 0, "alarm_ohne": 0, "alarm_mit": 0, "n": 0}
        lernheft.aendern(f)
        return f"neue Regel wird ausprobiert: {regel}" if gut else "keine brauchbare Regel gefunden"
    regel = d["probe"]["regel"]

    def tun(w):
        f = fall(w, random.Random(), pruefung=False)
        return (_suche(w, f), _suche(w, f, regel)) if f else None
    r = _kopie(programm, tun)
    if r is None:
        return "keine passende Übung gefunden"

    def merken(d):
        p = d["probe"]
        p["n"] += 1
        for e, name in zip(r, ("ohne", "mit")):
            p[name] += e["bewiesen"]
            p["alarm_" + name] += e["fehlalarm"]
        if p["n"] < PROBEN:
            return f"Regel im Vergleich: {p['n']} von {PROBEN}"
        del d["probe"]
        if p["mit"] >= p["ohne"] + MINDESTENS_BESSER and p["alarm_mit"] <= p["alarm_ohne"]:
            d["regeln"] = (d["regeln"] + [{"text": p["regel"], "zeit": time.time()}])[-lernheft.REGELN:]
            return f"Regel übernommen ({p['mit']} statt {p['ohne']} Fehler gefunden): {p['regel']}"
        d["verworfen"] = (d["verworfen"] + [p["regel"]])[-30:]
        return f"Regel verworfen ({p['mit']} gegen {p['ohne']} Fehler gefunden)"
    return lernheft.aendern(merken)


def stand():
    """Für die Anzeige."""
    d = lernheft.laden()
    return {"gehirn": qwen_lokal.gehirn()["name"], "erfahrungen": len(d["faelle"]), "regeln": [x["text"] for x in d["regeln"]],
            "noten": [{k: n[k] for k in ("note", "bewiesen", "repariert", "fehlalarm", "von", "zeit")} for n in d["noten"][-12:]],
            "pruefung": len(d["pruefung"]["ergebnisse"]) if d.get("pruefung") else None, "pruefung_von": FAELLE}

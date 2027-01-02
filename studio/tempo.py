"""Tempo (02.01.2027, Wunsch des Nutzers): langsame Stellen finden und schneller machen, ohne dass sich am Ergebnis etwas ändert.

  1. MESSEN      Die Tests eines Programmteils laufen in einer Kopie mit Stoppuhr. Dabei werden echte Aufrufe der langsamsten
                 Funktion aufgeschrieben: Eingaben und Ergebnis.
  2. ÄNDERN      Die Prüferin schreibt die Funktion neu.
  3. VERGLEICHEN Beide Fassungen bekommen dieselben Eingaben. Es zählt nur, wenn jedes Ergebnis gleich ist, die neue mindestens
                 ein Viertel schneller ist und alle Tests grün bleiben. Eingebaut wird über dieselben Prüfer wie sonst.
"""
import json
import os
import subprocess
import tempfile
import time
from pathlib import Path

import codepruefer as c
import gesundheit
import lernheft
import notaus
import schutz
import uebung
import werkbank

MINDESTENS_MS = 15           # darunter lohnt es sich nicht
ANTEIL = 0.75

_UHR = '''
import cProfile, json, os, pstats
_p = cProfile.Profile(builtins=False)      # Zeit eingebauter Befehle zählt zu der Funktion, die sie ruft
def pytest_sessionstart(session): _p.enable()
def pytest_sessionfinish(session, exitstatus):
    _p.disable()
    out = [[os.path.basename(d), n, round(w[2] * 1000, 2)] for (d, z, n), w in pstats.Stats(_p).stats.items() if os.path.basename(d) == os.environ["W_DATEI"]]
    open(os.environ["W_AUS"], "w", encoding="utf-8").write(json.dumps(out))
'''
_MITSCHRIFT = '''
import importlib, os, pickle
_liste = []
def pytest_sessionstart(session):
    import sys; sys.path.insert(0, os.getcwd())
    m = importlib.import_module(os.environ["W_DATEI"][:-3]); name = os.environ["W_FUNKTION"]; alt = getattr(m, name)
    def neu(*a, **k):
        try: ein = pickle.dumps((a, k)) if len(_liste) < 40 else None
        except Exception: ein = None
        r = alt(*a, **k)
        if ein is not None and len(ein) < 2_000_000: _liste.append(ein)
        return r
    neu.__name__ = name; neu.__wrapped__ = alt
    setattr(m, name, neu)
def pytest_sessionfinish(session, exitstatus):
    open(os.environ["W_AUS"], "wb").write(pickle.dumps(_liste))
'''
_VERGLEICH = '''
import importlib, json, os, pickle, time
def test_vergleich():
    m = importlib.import_module(os.environ["W_DATEI"][:-3]); name = os.environ["W_FUNKTION"]; alt = getattr(m, name)
    exec(compile(open(os.environ["W_NEU"], encoding="utf-8").read(), "neu", "exec"), m.__dict__); neu = getattr(m, name); setattr(m, name, alt)
    faelle = pickle.loads(open(os.environ["W_EIN"], "rb").read())
    def lauf(f, ein):
        a, k = pickle.loads(ein)
        try: r = ("gut", f(*a, **k))
        except Exception as e: r = ("fehler", type(e).__name__)
        return pickle.dumps((r, a, k))
    gleich = all(lauf(alt, e) == lauf(alt, e) for e in faelle) and all(lauf(alt, e) == lauf(neu, e) for e in faelle)
    def zeit(f):
        best = 9e9
        for _ in range(5):
            ein = [pickle.loads(e) for e in faelle]; t = time.perf_counter()
            for a, k in ein:
                try: f(*a, **k)
                except Exception: pass
            best = min(best, time.perf_counter() - t)
        return best
    open(os.environ["W_AUS"], "w").write(json.dumps({"gleich": gleich, "alt": zeit(alt), "neu": zeit(neu), "n": len(faelle)}))
'''


def _lauf(w, t, plugin, ziele, **umgebung):
    """Tests mit SPERRE und einem Zusatz laufen lassen. -> Pfad der Ausgabe oder None"""
    t, aus = Path(t), Path(t) / "aus"
    aus.unlink(missing_ok=True)
    (t / "watson_sperre.py").write_text(c.SPERRE, encoding="utf-8")
    (t / "watson_zusatz.py").write_text(plugin, encoding="utf-8")
    env = {**gesundheit.testumgebung(t), "W_AUS": str(aus), **{"W_" + k.upper(): str(v) for k, v in umgebung.items()}}
    env["PYTHONPATH"] = str(t) + os.pathsep + env.get("PYTHONPATH", "")
    try:
        notaus.run([gesundheit._python(), "-m", "pytest", *ziele, "-q", "-p", "no:cacheprovider", "-p", "watson_sperre", "-p", "watson_zusatz"], cwd=str(w),
                   capture_output=True, timeout=120, env=env, creationflags=gesundheit.OHNE_FENSTER)
    except subprocess.TimeoutExpired:
        return None
    return aus if aus.exists() else None


def _teil(programm):
    """Der Programmteil, der am längsten nicht gemessen wurde."""
    gemessen = lernheft.laden().get("gemessen", {})
    teile = [p.name for p in Path(programm).glob("*.py") if p.name not in schutz.GESCHUETZT and not p.name.startswith(("waechter", "test")) and uebung._tests(programm, p.stem)]
    return min(teile, key=lambda n: (gemessen.get(n, 0), n)) if teile else None


def schritt(programm):
    """Einen Programmteil messen und die langsamste Stelle verbessern. -> Text für die Anzeige"""
    datei = _teil(programm)
    if not datei:
        return "nichts zu messen"
    text = c._lesen(Path(programm) / datei)
    quellen = {n: c.ast.get_source_segment(text, k) for n, k in c._funktionen(text).items()}
    with tempfile.TemporaryDirectory(prefix="watson-tempo-", ignore_cleanup_errors=True) as t:
        w, ziele = werkbank.anlegen(programm, t), uebung._tests(programm, Path(datei).stem)
        aus = _lauf(w, t, _UHR, ziele, datei=datei)
        langsam = sorted((z for z in json.loads(aus.read_text(encoding="utf-8")) if z[1] in quellen and not c.gefaehrlich(text, z[1])), key=lambda z: -z[2]) if aus else []
        ergebnis = f"{datei}: schnell genug"
        if langsam and langsam[0][2] >= MINDESTENS_MS:
            name = langsam[0][1]
            ergebnis = f"{name} in {datei}: nichts Schnelleres gefunden"
            aus = _lauf(w, t, _MITSCHRIFT, ziele, datei=datei, funktion=name)
            ein = Path(t) / "ein"
            if aus:
                os.replace(aus, ein)
                neu = c._code(c._frage("schneller", f"{quellen[name]}\n\nUMFELD:\n{c._umfeld(text, name, quellen[name])}", 1600))
                if c._passt(quellen[name], neu) and not c.GEFAHR.search(neu):
                    faktor = _vergleich(w, t, datei, name, neu, ein)
                    if faktor and _gruen(w, datei, text, name, neu, ziele):
                        satz = f"{name} ist jetzt {faktor:.1f}-mal so schnell, bei gleichem Ergebnis.".replace(".", ",", 1)
                        c.ablegen(datei, name, quellen[name], satz, "", neu, art="tempo")
                        ergebnis = f"{name} in {datei}: {faktor:.1f}-mal schneller, wartet auf die Prüfer"
    lernheft.aendern(lambda d: d.setdefault("gemessen", {}).update({datei: time.time()}))
    return ergebnis


def _vergleich(w, t, datei, name, neu, ein):
    (Path(t) / "neu.txt").write_text(neu, encoding="utf-8")
    test = Path(w) / "tests" / "test_watson_vergleich.py"
    test.write_text(_VERGLEICH, encoding="utf-8")
    try:
        aus = _lauf(w, t, "", ["tests/test_watson_vergleich.py"], datei=datei, funktion=name, neu=Path(t) / "neu.txt", ein=ein)
    finally:
        test.unlink(missing_ok=True)
    r = json.loads(aus.read_text(encoding="utf-8")) if aus else {}
    return r["alt"] / max(r["neu"], 1e-9) if r.get("gleich") and r["n"] and r["neu"] <= ANTEIL * r["alt"] else None


def _gruen(w, datei, text, name, neu, ziele):
    vorher = c._rote(c.probe(w, {}, *ziele, timeout=120)[1])
    rc, aus = uebung._mit(w, datei, c._ersetzen(text, name, neu), lambda: c.probe(w, {}, *ziele, timeout=120))
    return rc == 0 or (rc == 1 and bool(c._rote(aus)) and c._rote(aus) <= vorher)

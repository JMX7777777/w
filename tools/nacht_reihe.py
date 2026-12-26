"""Nachtarbeit in Reihe: erst warten, falls das Kontingent gerade pausiert, dann Worte Jesu markieren,
danach die übrige Nachtarbeit (Lexikon, Omega-Prüfung, Easton)."""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import jesusworte          # noqa: E402
import nacht_uebersetzen   # noqa: E402

log = lambda t: print(time.strftime("%d.%m. %H:%M"), t, flush=True)
bis = float(nacht_uebersetzen._json(nacht_uebersetzen.STAND).get("pause_bis") or 0)
if bis > time.time():
    log(f"warte auf das Kontingent bis {time.strftime('%H:%M', time.localtime(bis))}")
    time.sleep(bis - time.time() + 120)
    nacht_uebersetzen._speichern(nacht_uebersetzen.STAND, {"pause_bis": 0})
log("Worte Jesu: Start")
jesusworte.markieren(protokoll=lambda t: log("Worte Jesu: " + t))
for a in ("lexikon", "omega", "easton"):
    nacht_uebersetzen.omega_lauf(log) if a == "omega" else nacht_uebersetzen.lauf(a, protokoll=log)

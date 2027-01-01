"""Zusatz einrichten (26.12.2026, Wunsch des Nutzers): Hermes und n8n per Knopf – statt Befehle abzutippen.

Schritte: Computer prüfen -> WSL (Linux in Windows) -> Ubuntu 24.04 -> Docker -> n8n -> Hermes.
  - Startet NUR, wenn der Nutzer am Laptop auf den Knopf drückt. Kein Werkzeug für das Gehirn, nicht vom Handy.
  - Administrator-Rechte braucht nur der WSL-Schritt: Windows fragt selbst (blaues Fenster). Danach ist ein Neustart nötig;
    Watson merkt sich das und macht beim nächsten Start von selbst weiter.
  - Was schon da ist, bleibt unberührt. Geht etwas schief, bleibt Watson ganz normal benutzbar, und der Knopf macht dort weiter.
"""
import ctypes
import json
import os
import shutil
import subprocess
import threading
import time
from pathlib import Path

import hermes_werkstatt
import n8n_hub
import pfade

DATEI = pfade.DATEN / "zusatz_einrichten.json"
HIER = Path(__file__).resolve().parent
NOWIN = 0x08000000
PLATZ_GB = 15
WSL = str(Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "wsl.exe")
UMGEBUNG = {**os.environ, "WSL_UTF8": "1"}
TEILE = ("n8n", "hermes")
_lock = threading.Lock()
_laeuft = threading.Event()
_stand = {"schritt": "", "anteil": 0, "zeile": ""}


class Halt(RuntimeError):
    """Verständlicher Grund für den Nutzer."""


def _laden():
    try:
        d = json.loads(DATEI.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _merken(**werte):
    with _lock:
        d = {**_laden(), **werte}
        tmp = DATEI.with_suffix(".tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(DATEI)


def _start_zeit():
    """Wann wurde Windows gestartet? (auf die Minute; für: gab es seitdem einen Neustart?)"""
    f = ctypes.windll.kernel32.GetTickCount64
    f.restype = ctypes.c_uint64
    return time.time() - f() / 1000


def _ruf(args, sekunden=120):
    try:
        return subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=sekunden,
                              stdin=subprocess.DEVNULL, env=UMGEBUNG, creationflags=NOWIN)
    except (OSError, subprocess.SubprocessError) as e:
        return subprocess.CompletedProcess(args, 99, "", str(e))


def _lang(args, sekunden, grund):
    """Langer Befehl: letzte Zeile laufend anzeigen."""
    p = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                         env=UMGEBUNG, creationflags=NOWIN)
    uhr = threading.Timer(sekunden, p.kill)
    uhr.daemon = True
    uhr.start()
    zeilen = []
    try:
        for z in p.stdout:
            z = z.decode("utf-8", "replace").replace("\x00", "").strip()
            if z:
                zeilen = (zeilen + [z])[-15:]
                _stand["zeile"] = z[-160:]
        rc = p.wait()
    finally:
        uhr.cancel()
        _stand["zeile"] = ""
    if rc:
        raise Halt(f"{grund} ({' / '.join(zeilen[-2:])[-300:] or 'keine Meldung'})")


def _linux(skript, sekunden, grund):
    _lang([WSL, "-d", n8n_hub.DISTRO, "-u", "root", "--exec", "bash", "-c", skript], sekunden, grund)


# ---------------- Die Schritte ----------------
def _hypervisor():
    """(Virtualisierung läuft schon, im BIOS eingeschaltet)"""
    r = _ruf(["powershell.exe", "-NoProfile", "-Command",
              "(Get-CimInstance Win32_ComputerSystem).HypervisorPresent; "
              "(Get-CimInstance Win32_Processor | Select-Object -First 1).VirtualizationFirmwareEnabled"], 60)
    w = [z.strip().lower() == "true" for z in r.stdout.split()]
    return (w + [False, False])[:2]


def _wsl_da():
    return _ruf([WSL, "--version"], 60).returncode == 0 and _hypervisor()[0]


def _ubuntu_da():
    r = _ruf([WSL, "-l", "-q"], 60)
    return n8n_hub.DISTRO in [z.replace("\x00", "").strip() for z in r.stdout.splitlines()]


def pruefen():
    frei = shutil.disk_usage(str(pfade.DATEN)).free / 1e9
    if frei < PLATZ_GB:
        raise Halt(f"Es sind nur {frei:.0f} GB frei. Gebraucht werden etwa {PLATZ_GB} GB.")


def wsl_holen():
    """-> True, wenn jetzt ein Neustart nötig ist."""
    if _wsl_da():
        return False
    angefordert = _laden().get("wsl_angefordert", 0)
    if angefordert:
        if _start_zeit() < angefordert:
            return True                                  # noch nicht neu gestartet
        if not _hypervisor()[1]:
            raise Halt("Dein Computer hat die Virtualisierung ausgeschaltet. Sie muss einmal im BIOS eingeschaltet werden "
                       "(heißt dort oft „Virtualization“, „VT-x“ oder „SVM“). Danach hier noch einmal versuchen.")
    # Windows fragt den Nutzer selbst um Erlaubnis; ohne sein Ja passiert nichts
    r = _ruf(["powershell.exe", "-NoProfile", "-Command",
              "try { $p = Start-Process -FilePath '" + WSL + "' -ArgumentList '--install','--no-distribution' -Verb RunAs "
              "-WindowStyle Hidden -Wait -PassThru -ErrorAction Stop; exit $p.ExitCode } catch { exit 1223 }"], 1800)
    if r.returncode == 1223:
        raise Halt("Windows hat keine Erlaubnis bekommen. Es wurde nichts verändert.")
    if r.returncode not in (0, 3010):                    # 3010 = fertig, Neustart nötig
        raise Halt(f"Windows konnte Linux (WSL) nicht einrichten (Fehler {r.returncode}).")
    if _wsl_da():
        return False
    _merken(wsl_angefordert=time.time())
    return True


def ubuntu_holen():
    if not _ubuntu_da():
        _lang([WSL, "--install", n8n_hub.DISTRO, "--no-launch", "--web-download"], 3600, "Ubuntu konnte nicht geladen werden")
        if not _ubuntu_da():
            raise Halt("Ubuntu ist nach dem Laden nicht zu finden.")


DOCKER = """set -e
command -v docker >/dev/null && docker info >/dev/null 2>&1 && exit 0
if ! command -v docker >/dev/null; then
  export DEBIAN_FRONTEND=noninteractive
  apt-get update -q; apt-get install -y -q docker.io
fi
"""
SYSTEMD = """[ "$(cat /proc/1/comm)" = systemd ] && exit 0
grep -qs '^systemd=true' /etc/wsl.conf || printf '\\n[boot]\\nsystemd=true\\n' >> /etc/wsl.conf
exit 3"""


def docker_holen():
    _linux(DOCKER, 1800, "Docker konnte nicht eingerichtet werden")
    r = _ruf([WSL, "-d", n8n_hub.DISTRO, "-u", "root", "--exec", "bash", "-c", SYSTEMD], 120)
    if r.returncode == 3:                                # Ubuntu ohne Dienste-Verwaltung: einmal neu starten
        _ruf([WSL, "--terminate", n8n_hub.DISTRO], 60)
    _linux("systemctl enable --now docker >/dev/null 2>&1 || service docker start; "
           "for i in $(seq 60); do docker info >/dev/null 2>&1 && exit 0; sleep 1; done; "
           "echo 'Docker antwortet nicht'; exit 1", 180, "Docker startet nicht")


def _ordner(name):
    for p in (HIER / name, HIER.parent / name):          # installiert / im Quell-Ordner
        if (p / ("einrichten.sh" if name == "hermes-linux" else "einrichten-docker.sh")).is_file():
            return n8n_hub.win_to_wsl(p)
    raise Halt(f"Der Ordner {name} fehlt. Bitte W neu installieren.")


def _skript(ordner, datei, *mit):
    """Ordner ins Linux kopieren (ohne Windows-Zeilenenden) und dort ausführen."""
    zusatz = "".join(f"cp -r '{q}' \"$D/{z}\"; " for q, z in mit)
    return (f"set -e; D=$(mktemp -d); trap 'rm -rf \"$D\"' EXIT; for f in '{ordner}'/{{Dockerfile,*.sh}}; do "
            f"[ -f \"$f\" ] && tr -d '\\r' < \"$f\" > \"$D/$(basename \"$f\")\"; done; {zusatz}bash \"$D/{datei}\"" +
            "".join(f" \"$D/{z}\"" for _, z in mit) + " 2>&1")


def n8n_holen():
    if n8n_hub.installed():
        return
    _linux(_skript(_ordner("n8n-linux"), "einrichten-docker.sh", (n8n_hub.win_to_wsl(HIER / "ablaeufe"), "ablaeufe")), 3600,
           "n8n konnte nicht eingerichtet werden")
    n8n_hub._modus = n8n_hub._installed = None
    if not n8n_hub.installed():
        raise Halt("n8n ist nach dem Einrichten nicht zu finden.")


def hermes_holen():
    if hermes_werkstatt.bereit():
        return
    _linux(_skript(_ordner("hermes-linux"), "einrichten.sh"), 3600, "Hermes konnte nicht eingerichtet werden")
    hermes_werkstatt._da, hermes_werkstatt._gefragt = None, 0.0
    if not hermes_werkstatt.bereit():
        raise Halt("Hermes ist nach dem Einrichten nicht zu finden.")


# ---------------- Ablauf ----------------
def _arbeite(teile):
    schritte = [("Computer prüfen", 2, pruefen), ("Linux in Windows einrichten – bitte die Windows-Frage bestätigen", 5, wsl_holen),
                ("Ubuntu laden", 10, ubuntu_holen), ("Docker einrichten", 25, docker_holen)]
    if "n8n" in teile:
        schritte.append(("n8n laden", 40, n8n_holen))
    if "hermes" in teile:
        schritte.append(("Hermes laden", 65, hermes_holen))
    try:
        for text, anteil, f in schritte:
            _stand.update(schritt=text, anteil=anteil, zeile="")
            if f() is True:
                _merken(status="neustart", fehler="")
                return
        _merken(status="fertig", fehler="", wsl_angefordert=0)
        if "n8n" in teile:
            _stand.update(schritt="n8n starten", anteil=95)
            n8n_hub.start()
    except Halt as e:
        _merken(status="fehler", fehler=str(e))
    except Exception as e:
        _merken(status="fehler", fehler=f"Unerwarteter Fehler: {str(e)[:200]}")
    finally:
        _laeuft.clear()


def starten(teile):
    """Vom Knopf am Laptop."""
    teile = [t for t in TEILE if t in (teile or [])]
    if not teile:
        return {"error": "Bitte wähle n8n, Hermes oder beides."}
    with _lock:
        if _laeuft.is_set():
            return {"error": "Die Einrichtung läuft schon."}
        _laeuft.set()
    _merken(status="laeuft", teile=teile, fehler="")
    threading.Thread(target=_arbeite, args=(teile,), daemon=True).start()
    return {"ok": True}


def fortsetzen():
    """Beim Start von Watson: nach dem Windows-Neustart von selbst weitermachen."""
    d = _laden()
    if d.get("status") == "neustart" and _start_zeit() >= d.get("wsl_angefordert", 0):
        return starten(d.get("teile"))
    if d.get("status") == "laeuft" and not _laeuft.is_set():     # Watson wurde mittendrin beendet
        _merken(status="fehler", fehler="Die Einrichtung wurde unterbrochen. Sie macht dort weiter, wo sie war.")
    return None


def stand():
    d, laeuft = _laden(), _laeuft.is_set()
    out = {"status": "laeuft" if laeuft else d.get("status", ""), "fehler": d.get("fehler", ""), **_stand}
    if not laeuft:                                       # währenddessen nicht dazwischenfragen
        out.update(n8n=n8n_hub.installed(), hermes=hermes_werkstatt.bereit())
        if out["n8n"] and out["hermes"]:
            out["status"] = "fertig"
    return out

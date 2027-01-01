"""Laptop vom Handy neu starten (25.12.2026, Wunsch des Nutzers).

Windows startet neu, meldet den Nutzer danach selbst an und sperrt sofort den Bildschirm („Automatic Restart Sign-On“,
Befehl shutdown /g). Das geht nur mit verschlüsselter Festplatte (BitLocker) und wenn in den Einstellungen
„Meine Anmeldeinformationen verwenden, um das Einrichten nach einem Update automatisch abzuschließen“ an ist.
Walter und Tailscale starten dann von selbst – das Handy erreicht Walter wieder, ohne den Laptop anzufassen.
Kein Passwort wird von Walter gespeichert; Windows verwaltet die Anmeldung selbst.
"""
import namen
import os
import subprocess

WARTEN = 15      # Sekunden bis zum Neustart – die Antwort ans Handy muss noch hinausgehen
SYSTEM32 = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32")
SHUTDOWN = os.path.join(SYSTEM32, "shutdown.exe")
WHOAMI = os.path.join(SYSTEM32, "whoami.exe")   # nicht das „whoami“ aus Git-Bash
_OHNE_FENSTER = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _ausfuehren(befehl):
    subprocess.run(befehl, check=True, timeout=30, creationflags=_OHNE_FENSTER, capture_output=True)


def _sid():
    r = subprocess.run([WHOAMI, "/user", "/fo", "csv", "/nh"], capture_output=True, text=True, timeout=15,
                       creationflags=_OHNE_FENSTER)
    return r.stdout.strip().split(",")[-1].strip('"') if r.returncode == 0 else ""


def _optout():
    """0 = automatische Anmeldung an, 1 = aus, None = nicht festgelegt/unbekannt."""
    try:
        import winreg
        pfad = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Winlogon\UserARSO" + "\\" + _sid()
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, pfad) as k:
            return int(winreg.QueryValueEx(k, "OptOut")[0])
    except (OSError, ValueError, ImportError):
        return None


def status():
    o = _optout()
    return {"auto_anmeldung": None if o is None else o == 0}


def neustarten():
    _ausfuehren([SHUTDOWN, "/g", "/t", str(WARTEN), "/c", f"Neustart vom Handy ({namen.name()}). Anmeldung erfolgt automatisch, der Bildschirm bleibt gesperrt."])
    return {"ok": True, "sekunden": WARTEN}

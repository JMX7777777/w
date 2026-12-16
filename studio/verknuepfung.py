"""Startmenü- und Desktop-Verknüpfung tragen den Namen der Assistentin (z. B. „Wendy“) statt „W“ (Wunsch JMX,
16.12.2026). Ändert sich der Name, werden die eigenen Verknüpfungen umbenannt – fremde nie angefasst."""
import re
import subprocess
from pathlib import Path

RESERVIERT = {"CON", "PRN", "AUX", "NUL"} | {f"COM{i}" for i in range(1, 10)} | {f"LPT{i}" for i in range(1, 10)}


def sicherer_name(name):
    n = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", str(name or ""))
    n = re.sub(r"\s+", " ", n).strip(" .")[:40]
    if not n:
        return "W"
    if n.upper() in RESERVIERT:
        n += " (W)"
    return n


def _standard_ordner():
    try:
        from win32com.shell import shell, shellcon
        return [Path(shell.SHGetFolderPath(0, shellcon.CSIDL_PROGRAMS, None, 0)),
                Path(shell.SHGetFolderPath(0, shellcon.CSIDL_DESKTOPDIRECTORY, None, 0))]
    except Exception:
        import os
        app = Path(os.environ.get("APPDATA", ""))
        return [app / "Microsoft" / "Windows" / "Start Menu" / "Programs", Path.home() / "Desktop"]


def _ist_unsere(shell, pfad, programm):
    try:
        l = shell.CreateShortcut(str(pfad))
        ziel = (str(l.TargetPath) + " " + str(l.Arguments)).lower()
    except Exception:
        return False
    return str(Path(programm) / "watson_studio.py").lower() in ziel


def _ps_text(pfad):
    return "'" + str(pfad).replace("'", "''") + "'"


def powershell_aktion(befehl, alt, neu=None):
    """Datei-Aktion über einen eigenen PowerShell-Prozess. Grund: W läuft mit Python aus dem Microsoft Store, und
    Windows leitet dessen Schreibzugriffe im Startmenü in einen versteckten Paket-Ordner um. PowerShell schreibt echt."""
    if befehl == "umbenennen":
        cmd = f"Move-Item -LiteralPath {_ps_text(alt)} -Destination {_ps_text(neu)} -ErrorAction Stop"
    else:
        cmd = f"Remove-Item -LiteralPath {_ps_text(alt)} -Force -ErrorAction Stop"
    subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", cmd],
                   check=True, capture_output=True, timeout=30, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def umbenennen(name, ordner=None, programm=None, shell=None, aktion=powershell_aktion):
    """Benennt die Verknüpfungen auf dieses Programm in <Name>.lnk um. Rückgabe: Anzahl umbenannter Verknüpfungen."""
    if programm is None:
        import pfade
        programm = pfade.PROGRAMM
    if shell is None:
        import pythoncom
        import win32com.client
        pythoncom.CoInitialize()                  # läuft in einem eigenen Thread -> COM dort anmelden
        shell = win32com.client.Dispatch("WScript.Shell")
    neu = sicherer_name(name) + ".lnk"
    n = 0
    for o in (ordner if ordner is not None else _standard_ordner()):
        o = Path(o)
        if not o.is_dir():
            continue
        for lnk in o.glob("*.lnk"):
            if lnk.name == neu or not _ist_unsere(shell, lnk, programm):
                continue
            ziel = o / neu
            if ziel.exists():                     # gehört womöglich einem anderen Programm -> nichts überschreiben
                if not _ist_unsere(shell, ziel, programm):
                    continue
                aktion("loeschen", lnk)           # doppelte eigene Verknüpfung
                continue
            aktion("umbenennen", lnk, ziel)
            n += 1
    return n

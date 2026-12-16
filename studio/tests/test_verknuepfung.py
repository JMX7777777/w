"""Startmenü-/Desktop-Verknüpfung trägt den Namen der Assistentin und ändert sich mit ihm."""
from pathlib import Path

import verknuepfung

PROG = r"C:\Users\x\AppData\Local\Programs\Watson"


class FakeShell:
    """Wie WScript.Shell: CreateShortcut(pfad) liefert ein Objekt mit TargetPath/Arguments."""
    def __init__(self, ziele):
        self.ziele = ziele          # Dateiname -> Arguments

    def CreateShortcut(self, pfad):
        class L:
            pass
        l = L()
        l.TargetPath = PROG + r"\.venv\Scripts\pythonw.exe"
        l.Arguments = self.ziele.get(Path(pfad).name, "")
        return l


def lokal(befehl, alt, neu=None):
    """Ersatz für den PowerShell-Weg im Test: direkt im Dateisystem."""
    if befehl == "umbenennen":
        Path(alt).rename(neu)
    else:
        Path(alt).unlink()


def test_dateiaktion_laeuft_ueber_powershell(monkeypatch):
    """Store-Python leitet Schreibzugriffe im Startmenü in einen versteckten Ordner um –
    darum muss die Umbenennung über einen eigenen PowerShell-Prozess laufen."""
    aufrufe = []
    monkeypatch.setattr(verknuepfung.subprocess, "run", lambda args, **kw: aufrufe.append(args))
    verknuepfung.powershell_aktion("umbenennen", r"C:\a\W.lnk", r"C:\a\Wendy.lnk")
    verknuepfung.powershell_aktion("loeschen", r"C:\a\W.lnk")
    assert aufrufe[0][0].lower().startswith("powershell")
    assert "Move-Item" in aufrufe[0][-1] and "Wendy.lnk" in aufrufe[0][-1]
    assert "Remove-Item" in aufrufe[1][-1]


def anlegen(ordner, name, args):
    p = Path(ordner) / name
    p.write_bytes(b"lnk")
    return p


def test_sicherer_name():
    assert verknuepfung.sicherer_name("Wendy") == "Wendy"
    assert verknuepfung.sicherer_name('We<n>dy: "1"?') == "Wendy 1"
    assert verknuepfung.sicherer_name("   ") == "W"
    assert verknuepfung.sicherer_name("../CON") == "CON (W)"          # reservierte Windows-Namen gehen nicht


def test_benennt_eigene_verknuepfungen_um(tmp_path):
    start, desk = tmp_path / "start", tmp_path / "desk"
    start.mkdir(); desk.mkdir()
    main = f'"{PROG}\\watson_studio.py"'
    anlegen(start, "W.lnk", main); anlegen(desk, "W.lnk", main)
    anlegen(start, "Fremd.lnk", '"C:\\anderes\\prog.py"')
    shell = FakeShell({"W.lnk": main, "Fremd.lnk": '"C:\\anderes\\prog.py"'})
    n = verknuepfung.umbenennen("Wendy", ordner=[start, desk], programm=PROG, shell=shell, aktion=lokal)
    assert n == 2
    assert (start / "Wendy.lnk").exists() and (desk / "Wendy.lnk").exists()
    assert not (start / "W.lnk").exists()
    assert (start / "Fremd.lnk").exists()                 # fremde Verknüpfungen bleiben unberührt


def test_nichts_zu_tun_wenn_name_schon_passt(tmp_path):
    main = f'"{PROG}\\watson_studio.py"'
    anlegen(tmp_path, "Wendy.lnk", main)
    assert verknuepfung.umbenennen("Wendy", ordner=[tmp_path], programm=PROG,
                                   shell=FakeShell({"Wendy.lnk": main}), aktion=lokal) == 0
    assert (tmp_path / "Wendy.lnk").exists()


def test_ueberschreibt_keine_fremde_datei(tmp_path):
    main = f'"{PROG}\\watson_studio.py"'
    anlegen(tmp_path, "W.lnk", main)
    anlegen(tmp_path, "Wendy.lnk", '"C:\\anderes\\wendy.exe"')   # gehört einem anderen Programm
    shell = FakeShell({"W.lnk": main, "Wendy.lnk": '"C:\\anderes\\wendy.exe"'})
    assert verknuepfung.umbenennen("Wendy", ordner=[tmp_path], programm=PROG, shell=shell, aktion=lokal) == 0
    assert (tmp_path / "W.lnk").exists()


def test_fehlender_ordner_kein_fehler(tmp_path):
    assert verknuepfung.umbenennen("Wendy", ordner=[tmp_path / "gibtsnicht"], programm=PROG, shell=FakeShell({}), aktion=lokal) == 0

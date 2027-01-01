"""Funde aus /code-review (23.12.2026) – jeder Test war vor der Korrektur rot."""
import json
import os
from pathlib import Path

import einbau_retter


def test_retter_greift_beim_probestart_nicht_ein(tmp_path, monkeypatch):
    # Während der Selbst-Verbesserung lädt der Probestart watson_studio -> der Retter darf die NEUEN Dateien
    # nicht durch die Sicherung ersetzen (sonst ist jede Verbesserung still wieder weg, gilt aber als „eingebaut“)
    prog = tmp_path / "prog"; prog.mkdir()
    sich = tmp_path / "sicherung"; sich.mkdir()
    (prog / "a.py").write_text("neu", encoding="utf-8")
    (sich / "a.py").write_text("alt", encoding="utf-8")
    (prog / einbau_retter.MARKE).write_text(json.dumps({"sicherung": str(sich), "dateien": ["a.py"], "nr": 1}), encoding="utf-8")
    monkeypatch.setattr(einbau_retter, "__file__", str(prog / "einbau_retter.py"))
    monkeypatch.setenv("WATSON_DATEN", str(prog))
    monkeypatch.setenv("WATSON_PROBESTART", "1")
    assert einbau_retter.retten_beim_start() is False
    assert (prog / "a.py").read_text(encoding="utf-8") == "neu"
    assert (prog / einbau_retter.MARKE).exists()
    monkeypatch.delenv("WATSON_PROBESTART")
    assert einbau_retter.retten_beim_start() is True          # echter Start nach Absturz: Retter arbeitet weiter
    assert (prog / "a.py").read_text(encoding="utf-8") == "alt"


def test_marke_bleibt_wenn_zurueckholen_scheitert(tmp_path, monkeypatch):
    import selbstverbesserung as sv
    import werkbank
    (tmp_path / "einbau-laeuft.json").write_text(json.dumps({"sicherung": "x", "dateien": ["a.py"], "nr": 1}), encoding="utf-8")
    monkeypatch.setitem(sv.H, "daten", str(tmp_path))
    monkeypatch.setitem(sv.H, "programm", str(tmp_path))
    def gesperrt(*a, **k):
        raise PermissionError("Virenscanner sperrt die Datei")
    monkeypatch.setattr(werkbank, "zurueck", gesperrt)
    try:
        sv.aufraeumen_nach_start()
    except PermissionError:
        pass
    assert (tmp_path / "einbau-laeuft.json").exists()        # beim nächsten Start wird es erneut versucht


def _programm(tmp_path):
    p = tmp_path / "prog"
    (p / "tests").mkdir(parents=True)
    (p / "bibel").mkdir()
    for n in ("a.py", "app.html", "i18n_en.json", "requirements.txt", "mcp.json", "selbstverbessert.json",
              "handy_zuletzt.txt", "watson_status.txt"):
        (p / n).write_text("x", encoding="utf-8")
    (p / "tests" / "test_a.py").write_text("x", encoding="utf-8")
    (p / "bibel" / "menge1939.txt.gz").write_bytes(b"x")
    return p


def test_werkbank_nimmt_keine_datendateien(tmp_path):
    import werkbank
    d = werkbank._dateien(_programm(tmp_path))
    assert {"a.py", "app.html", "i18n_en.json", "requirements.txt", "tests/test_a.py"} <= set(d)
    assert not {"mcp.json", "selbstverbessert.json", "handy_zuletzt.txt", "watson_status.txt"} & set(d)


def test_werkbank_hat_bibeldaten_fuer_die_tests(tmp_path):
    import werkbank
    w = werkbank.anlegen(_programm(tmp_path), tmp_path / "werk")
    assert (w / "bibel" / "menge1939.txt.gz").exists()
    assert werkbank.unbekannte(w) == []                    # Daten-Ordner sind keine „unbekannten“ Dateien


def test_installation_bringt_pruefwerkzeuge_mit():
    # Ohne pytest/pyflakes kann der Gesundheits-Check im installierten Walter nie grün werden
    namen = {z.split("==")[0].strip().lower() for z in
             (Path(__file__).resolve().parents[1] / "requirements.txt").read_text(encoding="utf-8").splitlines() if z.strip()}
    assert {"pytest", "pyflakes"} <= namen


def test_testzahl_auch_wenn_danach_noch_meldungen_kommen(tmp_path, monkeypatch):
    import subprocess
    import gesundheit
    (tmp_path / "tests").mkdir()
    class R:
        returncode = 0
        stdout = "....\n12 passed in 1.2s\n"
        stderr = "DeprecationWarning: irgendwas ist veraltet\n"
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: R())
    assert gesundheit._tests(tmp_path, 60)["bestanden"] == 12


def _omega_probe(tmp_path, monkeypatch):
    import bibel
    import bibel_modern
    import omega
    ordner = tmp_path / "omega"; ordner.mkdir()
    (ordner / "JON.txt").write_text("JON 1:1 alt eins\nJON 1:2 alt zwei\n", encoding="utf-8")
    monkeypatch.setattr(bibel, "WALTER_ORDNER", ordner)
    monkeypatch.setattr(omega, "DATEI", tmp_path / "v.json")
    monkeypatch.setattr(bibel_modern, "lesefassung", lambda c: None)
    (tmp_path / "v.json").write_text(json.dumps({"JON 1:1": {"neu": "vorschlag", "stand": "offen"}}), encoding="utf-8")
    return omega, ordner / "JON.txt"


def test_eigene_fassung_mit_zeilenumbruch_bleibt_ein_vers(tmp_path, monkeypatch):
    omega, datei = _omega_probe(tmp_path, monkeypatch)
    assert omega.entscheiden("JON 1:1", True, "erster Teil\nzweiter Teil")["ok"]
    assert datei.read_text(encoding="utf-8").splitlines() == ["JON 1:1 erster Teil zweiter Teil", "JON 1:2 alt zwei"]


def test_eigene_fassung_falscher_typ_oder_leer(tmp_path, monkeypatch):
    omega, datei = _omega_probe(tmp_path, monkeypatch)
    assert omega.entscheiden("JON 1:1", True, 5)["ok"]                      # keine Abstürze bei Unsinn vom Handy
    assert "JON 1:1 5" in datei.read_text(encoding="utf-8")
    (tmp_path / "v.json").write_text(json.dumps({"JON 1:2": {"neu": "v", "stand": "offen"}}), encoding="utf-8")
    assert omega.entscheiden("JON 1:2", True, "   \n ")["ok"]               # leeres Feld -> Vorschlag gilt, Vers nie leer
    assert "JON 1:2 v" in datei.read_text(encoding="utf-8").splitlines()


def _nacht(monkeypatch, antwort, info):
    import importlib.util
    import sys
    p = Path(__file__).resolve().parents[2] / "tools" / "nacht_uebersetzen.py"
    if not p.exists():                                    # installierter Walter hat keinen tools-Ordner
        import pytest
        pytest.skip("tools/nacht_uebersetzen.py nur im Code-Ordner")
    spec = importlib.util.spec_from_file_location("nacht_uebersetzen", p)
    m = importlib.util.module_from_spec(spec); sys.modules["nacht_uebersetzen"] = m; spec.loader.exec_module(m)
    import bibel_modern
    monkeypatch.setattr(bibel_modern, "_aufruf", lambda *a, **k: (antwort, info))
    return m.omega_stapel_pruefen([("JON", 1, "1:1 text", {}), ("JON", 2, "2:1 text", {})])


def test_fehlertext_zaehlt_nicht_als_geprueft(monkeypatch):
    _, _, fertig = _nacht(monkeypatch, "Claude usage limit reached. Your limit resets at 2am.", {"fehler": True})
    assert fertig == []                                   # Kapitel bleiben offen und werden später geprüft


def test_unbrauchbare_antwort_zaehlt_nicht_als_geprueft(monkeypatch):
    _, _, fertig = _nacht(monkeypatch, "Entschuldigung, ich kann das gerade nicht.", {})
    assert fertig == []


def test_gute_antworten_zaehlen_als_geprueft(monkeypatch):
    assert _nacht(monkeypatch, "KEINE", {})[2] == ["JON 1", "JON 2"]
    assert _nacht(monkeypatch, "1:1 | alt | neu besser", {})[2] == ["JON 1", "JON 2"]


def test_leseplan_unabhaengig_von_halbfertiger_omega(monkeypatch):
    import bibel
    import schule
    voll = schule.plan_tage("nt90", ue="luther")
    echt = bibel.inhalt
    monkeypatch.setattr(bibel, "inhalt", lambda u=None: [b for b in echt(u) if b["code"] == "JON"] if u == "walter" else echt(u))
    monkeypatch.setattr(schule, "_ue", lambda: "walter")
    assert schule.plan_tage("nt90") == voll              # kein Absturz, und die Tage verschieben sich nicht


def test_fehlender_omega_ordner_stuerzt_nicht_ab(tmp_path, monkeypatch):
    import bibel
    monkeypatch.setattr(bibel, "WALTER_ORDNER", tmp_path / "gibt-es-nicht")
    bibel._CACHE.clear() if hasattr(bibel, "_CACHE") else None
    assert bibel.laden(uebersetzung="walter") == []


def test_versfeld_scrollbar():
    # Nutzertest 23.12.2026 (Omega-App, gleiche Oberfläche): „Speichern“ lag unerreichbar unter dem Fensterrand
    s = (Path(__file__).resolve().parents[1] / "handy.html").read_text(encoding="utf-8")
    regel = s.split("#bbMark.offen{", 1)[1].split("}", 1)[0]
    assert "overflow-y:auto" in regel and "max-height" in regel


def test_bibel_wischen_laedt_seite_nicht_neu():
    # Ben 23.12.2026: schnelles Wischen in der Bibel landete im Chat (Ziehen-zum-Aktualisieren lud die Seite neu)
    s = (Path(__file__).resolve().parents[1] / "handy.html").read_text(encoding="utf-8")
    regel = s.split("#bibelSeite{", 1)[1].split("}", 1)[0]
    assert "overscroll-behavior:contain" in regel
    assert "overscroll-behavior:contain" in s.split("#bbText{", 1)[1].split("}", 1)[0]
    oeffnen = s.split("async function bibelOeffnen", 1)[1].split("\n}", 1)[0]
    assert "overscrollBehaviorY" in oeffnen


def test_bibel_bleibt_offen_nach_neuladen():
    # Falls die Seite doch neu lädt: Bibel wieder öffnen, nicht im Chat landen; nur „✕“ schließt sie
    s = (Path(__file__).resolve().parents[1] / "handy.html").read_text(encoding="utf-8")
    oeffnen = s.split("async function bibelOeffnen", 1)[1].split("\n}", 1)[0]
    assert 'sessionStorage.setItem("bibelOffen"' in oeffnen
    zu = s.split('$("#bibelZu").onclick', 1)[1].split("\n", 1)[0]
    assert 'sessionStorage.removeItem("bibelOffen")' in zu
    start = s.split("async function start()", 1)[1].split("\n}", 1)[0]
    assert 'sessionStorage.getItem("bibelOffen")' in start


def test_lesemodus_zeigt_nur_text_und_zwei_knoepfe():
    """26.12.2026, Wunsch des Nutzers: Vollbild, unten nur Vorheriges und Nächstes."""
    s = (Path(__file__).resolve().parents[1] / "handy.html").read_text(encoding="utf-8")
    unten = s.split('<div id="bbUnten">')[1].split("</div>")[0]
    assert unten.count("<button") == 3 and "Vorheriges" in unten and "Nächstes" in unten and "bbLesenAus" in unten
    assert "#bibelSeite.lesen>header,#bibelSeite.lesen #bbLeiste" in s and "if (bbLiest()) return;" in s
    # die Zurück-Taste verlässt zuerst den Lesemodus, dann erst die Bibel
    assert s.index("() => bbVollbild(false)]") < s.index('() => $("#bibelZu").click()]')


def test_lesefenster_schaltet_nur_bei_aenderung():
    import lesefenster as m
    rufe = []
    f = m.Lesefenster()
    assert f.vollbild(True) is False                 # noch kein Fenster
    f._fenster = type("F", (), {"toggle_fullscreen": lambda self: rufe.append(1)})()
    assert f.vollbild(True) is True and f.vollbild(True) is True and f.vollbild(False) is False
    assert len(rufe) == 2

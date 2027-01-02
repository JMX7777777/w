"""Die Helferin ist ein eigenes Programm (qwen_dienst.py)."""
import subprocess
import time

import codepruefer
import leerlauf
import notaus
import notfall
import qwen_dienst as q
import qwen_lokal
import tempo
import uebung


def bereit(monkeypatch, **was):
    rief = []
    monkeypatch.setattr(q, "_an", lambda: was.get("an", True))
    monkeypatch.setattr(qwen_lokal, "darf", lambda: was.get("darf", True))
    monkeypatch.setattr(uebung, "pruefung_faellig", lambda: was.get("pruefung", False))
    monkeypatch.setattr(uebung, "regel_faellig", lambda: was.get("regel", False))
    for m, n in ((uebung, "pruefen"), (uebung, "regel_schritt"), (uebung, "ueben"), (tempo, "schritt")):
        monkeypatch.setattr(m, n, lambda programm, n=n: rief.append(n) or n)
    monkeypatch.setattr(codepruefer, "schritt", lambda programm: rief.append("lesen") or
                        {"gelesen": was.get("gelesen", 1), "bewiesen": 0, "repariert": 0, "abgebrochen": False})
    return rief


def test_reihenfolge_pruefung_dann_regel_dann_abwechselnd(monkeypatch, tmp_path):
    rief = bereit(monkeypatch, pruefung=True, regel=True)
    q.arbeiten(tmp_path)
    monkeypatch.setattr(uebung, "pruefung_faellig", lambda: False)
    q.arbeiten(tmp_path)
    assert rief == ["pruefen", "regel_schritt"]
    monkeypatch.setattr(uebung, "regel_faellig", lambda: False)
    for _ in range(12):
        q.arbeiten(tmp_path)
    assert {"lesen", "ueben", "schritt"} <= set(rief) and rief.count("lesen") > rief.count("ueben") and rief.count("schritt") == 1


def test_abgeschaltet_notaus_oder_nutzer_da_dann_nichts(monkeypatch, tmp_path):
    for was in ({"an": False}, {"darf": False}):
        rief = bereit(monkeypatch, **was)
        assert q.arbeiten(tmp_path) is None and rief == []
    rief = bereit(monkeypatch)
    notaus.ziehen("Test")
    assert q.arbeiten(tmp_path) is None and rief == []


def test_kommt_der_nutzer_dazwischen_ist_das_kein_fehler(monkeypatch, tmp_path):
    bereit(monkeypatch, pruefung=True)

    def weg(programm):
        raise RuntimeError("Qwen 4 musste aufhören")
    monkeypatch.setattr(uebung, "pruefen", weg)
    assert q.arbeiten(tmp_path) is None


def test_gespraech_in_watson_haelt_sie_an():
    assert leerlauf.ist_frei(0)
    with leerlauf.gespraech():
        vorher, leerlauf._stand["gespraeche"] = leerlauf._stand["gespraeche"], 0      # so sieht es das andere Programm
        assert not leerlauf.ist_frei(0)
        leerlauf._stand["gespraeche"] = vorher
    assert leerlauf.ist_frei(0)


def test_hilfsprogramme_enden_mit_watson(tmp_path):
    """Stürzt Watson ab, darf kein unsichtbarer Browser übrig bleiben (Fund 02.01.2027)."""
    import sys
    code = ("import sys,os; sys.path.insert(0, r'%s'); import notaus, pathlib; notaus.DATEI = pathlib.Path(r'%s');"
            "p = notaus.popen([sys.executable, '-c', 'import time; time.sleep(60)']); print(p.pid, flush=True); os._exit(0)"
            % (q.Path(q.__file__).parent, tmp_path / "n.json"))
    pid = int(subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=30).stdout)
    bis = time.time() + 10
    while notfall._lebt(pid) and time.time() < bis:
        time.sleep(0.1)
    assert not notfall._lebt(pid)


def test_nach_ihrem_neustart_weiss_sie_noch_was_sie_zuletzt_tat(monkeypatch, tmp_path):
    monkeypatch.setattr(q, "_stand", {**q._stand, "tut": "Prüfung: Stelle 2 von 8", "zeit": 5})
    q._schreiben(tmp_path)
    monkeypatch.setattr(q, "_stand", {**q._stand, "tut": "", "zeit": 0})
    q._erinnern(tmp_path)
    assert q._stand["tut"] == "Prüfung: Stelle 2 von 8" and q._stand["zeit"] == 5

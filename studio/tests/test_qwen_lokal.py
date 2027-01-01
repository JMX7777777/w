"""Qwen 4 auf dem Laptop (01.01.2027): arbeitet nur in Ruhe, bremst nie, geht sofort, wenn der Nutzer kommt."""
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

import dauerarbeit
import leerlauf
import qwen_lokal as q


@pytest.fixture(autouse=True)
def ruhe(monkeypatch, tmp_path):
    (tmp_path / "llama").mkdir()
    (tmp_path / "qwen4").mkdir()
    (tmp_path / "llama" / "llama-server.exe").write_bytes(b"x")
    (tmp_path / "qwen4" / "a-00001-of-00002.gguf").write_bytes(b"x")
    monkeypatch.setattr(q, "ORDNER", tmp_path)
    monkeypatch.setattr(q, "VERDACHT", tmp_path / "verdacht.json")
    monkeypatch.setattr(q, "frei_gb", lambda: 9.0)
    monkeypatch.setattr(q, "hand_am_laptop", lambda: 3600)
    monkeypatch.setattr(q, "_p", None)
    monkeypatch.setattr(dauerarbeit, "am_netz", lambda: True)
    monkeypatch.setattr(leerlauf, "_stand", {"gespraeche": 0, "zuletzt": 0})
    return tmp_path


def test_darf_nur_in_ruhe_am_strom_und_mit_speicher(monkeypatch, ruhe):
    assert q.darf()
    with monkeypatch.context() as m:
        m.setattr(q, "frei_gb", lambda: 4.0)
        assert not q.darf()
    with monkeypatch.context() as m:
        m.setattr(q, "hand_am_laptop", lambda: 30)
        assert not q.darf()
    with monkeypatch.context() as m:
        m.setattr(dauerarbeit, "am_netz", lambda: False)
        assert not q.darf()
    with leerlauf.gespraech():
        assert not q.darf()
    (ruhe / "llama" / "llama-server.exe").unlink()
    assert not q.darf()


def test_start_mit_den_gemessenen_einstellungen(ruhe):
    a = q._befehl()
    assert a[a.index("--host") + 1] == "127.0.0.1" and a[a.index("-t") + 1] == "6" and "--no-repack" in a
    assert a[a.index("-m") + 1].endswith("00001-of-00002.gguf")


class _Prozess:
    def __init__(self):
        self.aus = False

    def poll(self):
        return 0 if self.aus else None

    def terminate(self):
        self.aus = True

    def wait(self, t=None):
        return 0


def test_hoert_sofort_auf_wenn_der_nutzer_kommt(monkeypatch):
    p = _Prozess()
    monkeypatch.setattr(q, "_p", p)
    monkeypatch.setattr(q, "_zuletzt", time.time())
    q.aufpassen()
    assert not p.aus
    monkeypatch.setattr(q, "hand_am_laptop", lambda: 0.5)
    q.aufpassen()
    assert p.aus and q._p is None


def test_geht_nach_ein_paar_minuten_ohne_arbeit(monkeypatch):
    p = _Prozess()
    monkeypatch.setattr(q, "_p", p)
    monkeypatch.setattr(q, "_zuletzt", time.time() - q.OHNE_ARBEIT - 1)
    q.aufpassen()
    assert p.aus


def test_fragt_den_eigenen_laptop(monkeypatch):
    gesehen = []

    class S(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200); self.end_headers(); self.wfile.write(b"{}")

        def do_POST(self):
            gesehen.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            self.send_response(200); self.end_headers()
            self.wfile.write(json.dumps({"choices": [{"message": {"content": "Hallo"}}]}).encode())

        def log_message(self, *a):
            pass
    s = HTTPServer(("127.0.0.1", 0), S)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    monkeypatch.setattr(q, "ADRESSE", f"http://127.0.0.1:{s.server_port}")
    monkeypatch.setattr(q, "starten", lambda: True)
    msg, wer = q.frage([{"role": "user", "content": "x"}])
    s.shutdown()
    assert msg["content"] == "Hallo" and wer == q.MODELL and gesehen[0]["messages"][0]["content"] == "x"


def test_ohne_erlaubnis_kein_start(monkeypatch):
    monkeypatch.setattr(q, "frei_gb", lambda: 1.0)
    with pytest.raises(RuntimeError, match="gerade nicht"):
        q.frage([{"role": "user", "content": "x"}])


def test_fehlersuche_merkt_nur_belegte_stellen(monkeypatch, tmp_path):
    (tmp_path / "m.py").write_text("def mitte(a):\n    a = sorted(a)\n    return a[len(a)]\n\n\ndef gut(a):\n    b = a + 1\n    return b\n", encoding="utf-8")
    antworten = iter(['{"fehler": true, "zeile": "return a[len(a)]", "grund": "Index zu groß"}',
                      '{"fehler": true, "zeile": "return erfunden(b)", "grund": "gibt es nicht"}'])
    monkeypatch.setattr(q, "frage", lambda m, **k: ({"content": next(antworten)}, q.MODELL))
    r = q.fehlersuche(tmp_path / "m.py")
    assert r["angesehen"] == 2 and len(q.verdacht()["m.py"]) == 1
    assert "Index zu groß" in q.verdacht_text("m.py") and q.verdacht_text("anders.py") == ""


def test_fehlersuche_hoert_auf_wenn_der_nutzer_kommt(monkeypatch, tmp_path):
    (tmp_path / "m.py").write_text("def a():\n    x = 1\n    return x\n\n\ndef b():\n    y = 1\n    return y\n", encoding="utf-8")
    def frage(m, **k):
        raise RuntimeError("gerade nicht")
    monkeypatch.setattr(q, "frage", frage)
    r = q.fehlersuche(tmp_path / "m.py")
    assert r["abgebrochen"] and "m.py" not in q.verdacht()


def test_naechste_datei_ohne_geschuetzte_und_ohne_wiederholung(tmp_path):
    prog = tmp_path / "prog"
    prog.mkdir()
    for n in ("a.py", "b.py", "schutz.py", "waechter.py"):
        (prog / n).write_text("x = 1\n", encoding="utf-8")
    erste = q.naechste_datei(prog)
    q._merken(erste.name, [])
    zweite = q.naechste_datei(prog)
    q._merken(zweite.name, [])
    assert {erste.name, zweite.name} == {"a.py", "b.py"} and q.naechste_datei(prog) is None


def test_verdacht_kommt_bei_claude_zuerst_dran(monkeypatch, tmp_path):
    import selbstverbesserung as sv
    monkeypatch.setitem(sv.H, "programm", tmp_path)
    monkeypatch.setitem(sv.H, "fehler_gruppen", lambda: [])
    monkeypatch.setitem(sv.H, "fehler_datei", tmp_path / "f.jsonl")
    monkeypatch.setitem(sv.H, "wuensche_datei", tmp_path / "w.md")
    for n in ("alt.py", "neu.py"):
        (tmp_path / n).write_text("x = 1\n", encoding="utf-8")
    import os
    os.utime(tmp_path / "alt.py", (1, 1))
    q._merken("alt.py", [{"funktion": "f", "zeile": "x = 1", "grund": "falsch"}])
    a = sv._aufgaben({"versuche": {}, "jagd": {}})[0]
    assert a["jagd"] == "alt.py" and "verdächtig" in a["auftrag"]
    assert sv._aufgaben({"versuche": {}, "jagd": {"alt.py": time.time()}})[0]["jagd"] == "neu.py"


def test_springt_nur_in_ruhigen_zeiten_fuer_die_gratis_gehirne_ein(monkeypatch):
    import watson_studio as ws
    def weg(*a, **k):
        raise RuntimeError("Zu viele Anfragen")
    monkeypatch.setattr(ws, "brain_message", weg)
    monkeypatch.setattr(ws, "load_config", lambda: {"api_key": "x"})
    monkeypatch.setattr(ws, "PAUSE", {})
    monkeypatch.setattr(q, "frage", lambda m, **k: ({"content": "von Qwen"}, q.MODELL))
    m = [{"role": "user", "content": "Fasse den Text zusammen."}]
    with pytest.raises(RuntimeError):
        ws.gehirn_frage(m, ["a/b:free"])                          # der Nutzer bekommt nie heimlich eine andere Antwort
    with leerlauf.aufgabe():
        assert ws.gehirn_frage(m, ["a/b:free"]) == ("von Qwen", q.MODELL)
        with pytest.raises(RuntimeError):
            ws.gehirn_frage([{"role": "user", "content": "Was sagt die Bibel über Vergebung?"}], ["a/b:free"])

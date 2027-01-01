"""Hermes in der Code-Werkstatt: Tor, Käfig, Wechsel zwischen den KIs (25.12.2026, Wunsch des Nutzers)."""
import io
import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import codewerkstatt as cw
import hermes_tor
import hermes_werkstatt as hw
from test_codewerkstatt import welt  # noqa: F401


class Antwort:
    def __init__(self, status, text=b"{}"):
        self.status, self._b = status, io.BytesIO(text)

    def read(self, n=-1):
        return self._b.read(n)

    read1 = read

    def getheader(self, n):
        return "application/json"


def _tor(antworten, modelle=("a:free", "teuer", "b:free"), **k):
    t = hermes_tor.Tor("geheim", modelle, pausen=(0, 0), **k)
    t.gesendet = []

    def senden(koerper):
        t.gesendet.append(koerper)
        return antworten.pop(0)
    t.senden = senden
    return t


def test_tor_nur_kostenlos_und_naechstes_gehirn():
    t = _tor([Antwort(429), Antwort(200), Antwort(200)])
    assert t.fragen({"messages": [], "model": "openai/teuer", "plugins": [{"id": "web"}], "models": ["teuer"]}).status == 200
    assert [k["model"] for k in t.gesendet] == ["a:free", "b:free"]            # „teuer“ kommt nie dran
    assert all(set(k) == {"messages", "model"} for k in t.gesendet)            # nichts, was Geld kosten könnte
    t.fragen({"messages": []})
    assert t.gesendet[-1]["model"] == "b:free"                                 # wer antwortet, bleibt vorn


def test_tor_grenze_und_kein_gehirn():
    t = _tor([Antwort(429) for _ in range(9)], grenze=3)
    assert t.fragen({"messages": []})[0] == 402 and len(t.gesendet) == 3
    assert _tor([], modelle=("teuer",)).fragen({"messages": []})[0] == 503


def test_tor_adressen():
    t = _tor([Antwort(200, b'{"x":1}')])
    s = ThreadingHTTPServer(("127.0.0.1", 0), hermes_tor.bediener(t)); threading.Thread(target=s.serve_forever, daemon=True).start()
    b = f"http://127.0.0.1:{s.server_port}"
    try:
        assert json.load(urllib.request.urlopen(b + "/v1/models"))["data"][0]["id"] == "werkstatt"
        assert urllib.request.urlopen(b + "/v1/chat/completions", b'{"messages":[]}').read() == b'{"x":1}'
        for pfad in ("/api/v1/key", "/v1/embeddings"):
            try:
                urllib.request.urlopen(b + pfad, b"{}"); raise AssertionError(pfad)
            except urllib.error.HTTPError as e:
                assert e.code == 404
    finally:
        s.shutdown(); s.server_close()


def test_kaefig(tmp_path):
    s = hw.skript(7, tmp_path, "s-1", False)
    assert "/.git':/arbeit/.git:ro" in s and f"--network {hw.NETZ}" in s and "--cap-drop ALL" in s and "no-new-privileges" in s
    assert "file,terminal" in s and "file,terminal" not in hw.skript(7, tmp_path, "s-1", True)


class Prozess:
    def __init__(self, zeilen):
        self.stdin, self.stdout, self.pid = io.BytesIO(), iter([(z + "\n").encode() for z in zeilen]), 0
        self.stdin.close = lambda: None

    def wait(self, timeout=None):
        return 0

    def poll(self):
        return 0


def _zug(zeilen, **k):
    p, l, gesehen = Prozess(zeilen), {"prozess": None, "stopp": None, "schritt": ""}, []
    r = hw.zug(1, "C:/x", "Auftrag", "s", False, l, lambda *a: None, k.get("schluessel", "geheim"), ["a:free"], oeffnen=lambda a, **kw: gesehen.append(a) or p)
    return r, p, l, gesehen


def test_zug():
    r, p, l, gesehen = _zug(['{"type":"tool_use","name":"patch","input":{"path":"/arbeit/x.py"}}', '{"type":"result","exit_code":0,"text":"Fertig"}', "TOR GEHIRN nv/super:free"])
    assert r["ok"] and r["text"].startswith("Fertig") and "super" in r["text"] and l["schritt"] == "ändert x.py"
    assert "geheim" not in " ".join(gesehen[0]) and json.loads(p.stdin.getvalue().split(b"\n")[0])["schluessel"] == "geheim"
    assert "überlastet" in _zug(["TOR NEIN a:free 429"])[0]["text"]
    assert not _zug(['{"type":"result","exit_code":1,"text":"x","error":"kaputt"}'])[0]["ok"]
    assert "Zugang" in _zug([], schluessel="")[0]["text"]


def test_wechsel_zwischen_den_kis(welt, monkeypatch):  # noqa: F811
    monkeypatch.setattr(hw, "bereit", lambda: True); monkeypatch.setattr(hw, "_da", None)
    cw.H.update(schluessel=lambda: "k", gratis=lambda: ["a:free"])
    zuege = []
    monkeypatch.setattr(hw, "zug", lambda nr, kopie, prompt, sitzung, *a: zuege.append((prompt, sitzung)) or {"ok": True, "text": "Hallo"})

    def warte(nr):
        for t in threading.enumerate():
            if t.name == f"werkstatt-{nr}":
                t.join(30)
    nr = cw.starten("laden", "Erster Wunsch", "claude:sonnet")["nr"]; warte(nr)
    cw.schreiben(nr, "Zweiter Wunsch", "hermes:gratis"); warte(nr)
    assert "Erster Wunsch" in zuege[0][0] and "Zweiter Wunsch" in zuege[0][0] and "anderen KI" in zuege[0][0]
    cw.schreiben(nr, "Dritter", "hermes:gratis"); warte(nr)
    assert zuege[1] == ("Dritter", zuege[0][1])                                # gleiche KI: Gespräch geht weiter
    cw.schreiben(nr, "Vierter", "claude:sonnet"); warte(nr)
    assert welt.zuege[-1][3] is True and welt.zuege[-1][2] != welt.zuege[0][2]  # neue Claude-Sitzung, nicht die alte Nummer


def test_ohne_hermes_nicht_waehlbar(welt, monkeypatch):  # noqa: F811
    monkeypatch.setattr(hw, "bereit", lambda: False)
    assert "error" in cw.starten("laden", "x", "hermes:gratis")

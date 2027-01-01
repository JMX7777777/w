import json

import pytest

import gehirn_wacht as g

Z = "This model works fine on the Snapdragon X Plus X1P42100 laptop"


@pytest.fixture(autouse=True)
def _datei(tmp_path, monkeypatch):
    monkeypatch.setattr(g, "DATEI", tmp_path / "w.json")


def kand(**anders):
    w = {"speicher": 9, "kontext": 32000, "tempo": 18}
    m = {n: {"ok": True, "wert": w.get(n), "quelle": "https://x.example/a", "zitat": Z} for n in g.MERKMALE}
    for n, a in anders.items():
        m[n].update(a)
    return {"name": "Super 12B", "programm": "GenieX", "link": "https://x.example", "warum": "Gut.", "merkmale": m}


def claude(k, urteil=True, gesucht=9):
    def f(auftrag):
        if "WIDERLEGEN" in auftrag:
            return json.dumps({"empfehlen": urteil, "grund": "stürzt ab"})
        return "Hier: " + json.dumps({"gesucht": gesucht, "fazit": "Lage.", "kandidaten": [k] if k else []})
    return f


SEITE = lambda url: "<p>" + Z + ".</p>"


def test_guter_fund_wird_genau_einmal_gemeldet():
    assert g.faellig()
    assert g.runde(claude(kand()), SEITE)["fund"] == "Super 12B"
    assert not g.faellig()
    (text, s), = g.befunde({})
    assert "Super 12B" in text and "nichts installiert" in text
    assert g.befunde({s: 1}) == [] and g.befunde({}) == []
    assert g.runde(claude(kand()), SEITE)["fund"] is None      # derselbe später: nicht noch einmal
    assert g.befunde({}) == []


@pytest.mark.parametrize("anders", [
    {"kontext": {"wert": 4096}}, {"speicher": {"wert": 20}}, {"tempo": {"wert": 4}}, {"tempo": {"wert": None}},
    {"deutsch": {"ok": False}}, {"chip": {"zitat": "runs great on Snapdragon X Elite laptops"}},
    {"qualitaet": {"zitat": "this sentence was simply made up"}}])
def test_ein_mangel_reicht(anders):
    assert g.runde(claude(kand(**anders)), SEITE)["fund"] is None
    assert g.NAMEN[next(iter(anders))] in g.stand()["beinahe"][0]["fehlt"]
    assert g.befunde({}) == []


def test_gegenprobe_kann_kippen():
    assert g.runde(claude(kand(), urteil=False), SEITE)["fund"] is None
    assert "stürzt ab" in g.stand()["beinahe"][0]["fehlt"]


def test_nichts_gefunden_ist_kein_fehler():
    assert g.runde(claude(None), SEITE) == {"fund": None, "geprueft": 0}
    assert g.stand()["fehler"] == "" and not g.faellig()


def test_scheitern_wird_ehrlich_gemeldet():
    def kaputt(_):
        raise RuntimeError("Grenze deines Claude-Abos erreicht")
    for i in range(3):
        assert g.befunde({}) == []
        g.runde(kaputt)
    assert g.faellig() and "Grenze" in g.befunde({})[0][0]
    assert "wenige Quellen" in g.runde(claude(None, gesucht=0))["fehler"]


def test_nur_internet_werkzeuge_und_nichts_persoenliches(monkeypatch):
    monkeypatch.setattr(g.claude_code, "finden", lambda: "claude")
    gesehen = []

    class R:
        stdout, stderr = json.dumps({"type": "result", "subtype": "success", "result": "{}"}), ""
    g._claude(g._auftrag({}), starten=lambda a, **k: gesehen.append((a, k)) or R)
    a, k = gesehen[0]
    assert a[a.index("--tools") + 1] == "WebSearch,WebFetch" and "ANTHROPIC_API_KEY" not in k["env"]
    assert "c:\\users" not in k["input"].lower() and "@" not in k["input"]


def test_quellen_nur_aus_dem_internet():
    for u in ("http://example.com", "https://127.0.0.1/x", "https://localhost/x", "https://192.168.1.1/", "file:///c:/x"):
        assert not g._oeffentlich(u)


def test_zitat():
    assert g.zitat_steht("Runs at **18 tokens/s** on", "it runs at 18 tokens/s on ARM")
    assert not g.zitat_steht("runs at 28 tokens/s on", "it runs at 18 tokens/s on ARM")
    assert not g.zitat_steht("18 tokens", "18 tokens")


def test_nur_auf_dem_passenden_laptop(monkeypatch):
    monkeypatch.setattr(g, "runde", lambda: "gesucht")
    monkeypatch.setattr(g, "passt", lambda: False)
    assert g.nachts() is None and g.stand()["passt"] is False
    monkeypatch.setattr(g, "passt", lambda: True)
    assert g.nachts() == "gesucht"

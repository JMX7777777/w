"""Code-Werkstatt: Kopie, Übernehmen, Prüfer, Rückgängig, n8n – mit nachgemachter KI (25.12.2026, Wunsch des Nutzers)."""
import json
import subprocess
import time

import pytest

import codewerkstatt as cw
import programmierer

JA = {"wer": "x", "urteil": True, "grund": "", "schutz": False, "aussen": False}
NEIN = {"wer": "Aufräumer (x)", "urteil": False, "grund": "URTEIL: NEIN\nBEGRÜNDUNG: zu viel", "schutz": False, "aussen": False}


class N8n:
    rein = []
    ok = True

    def installed(self):
        return True

    def export_workflows(self, o):
        (o / "alt1.json").write_text(json.dumps({"id": "alt1", "name": "Alt", "nodes": [{"name": "a", "type": "t", "parameters": {}}], "connections": {}}), encoding="utf-8")

    def import_workflows(self, o):
        self.rein.append({p.name: json.loads(p.read_text(encoding="utf-8")) for p in o.glob("*.json")})
        return self.ok, "Fehler von n8n"


@pytest.fixture
def welt(monkeypatch, tmp_path):
    wurzel = tmp_path / "Code"
    p = wurzel / "laden"
    (p / "unter").mkdir(parents=True)
    git = lambda *a: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=p, check=True, capture_output=True)
    git("init", "-q")
    (p / ".gitattributes").write_text("* text=auto\n"); (p / ".gitignore").write_text("geheim.json\n")
    (p / "lf.py").write_bytes(b"x = 1\ny = 2\n"); (p / "unter" / "crlf.py").write_bytes(b"a = 1\r\nb = 2\r\n"); (p / "weg.py").write_bytes(b"1\n")
    git("add", "-A"); git("commit", "-qm", "1")
    (p / "lf.py").write_bytes(b"x = 1\ny = 3\n")                       # noch nicht eingecheckt -> muss mit in die Kopie
    (p / "geheim.json").write_text("k"); (p / ".env").write_text("KEY=1"); (p / "neu.txt").write_text("n")
    monkeypatch.setattr(cw, "ORDNER", tmp_path / "w"); monkeypatch.setattr(cw, "DATEI", tmp_path / "w" / "a.json"); monkeypatch.setattr(cw, "_laeuft", {})
    N8n.rein = []; N8n.ok = True
    w = type("W", (), {})()
    w.p, w.git, w.urteile, w.gemerkt, w.zuege, w.n8n = p, git, [JA] * 3, [], [], N8n()
    monkeypatch.setattr(cw, "H", {"projekte": lambda: wurzel, "massstab": lambda: "m", "n8n": w.n8n, "ablauf_merken": lambda *a: w.gemerkt.append(a)})

    def ki(nr, modell, prompt, sitzung, neu, n8n, **k):
        w.zuege.append((modell, prompt, sitzung, neu))
        return w.tun(cw._kopie(nr)) or {"ok": True, "text": "Fertig."}
    monkeypatch.setattr(cw, "_claude", ki)
    monkeypatch.setattr(programmierer, "ratgeber_liste", lambda w: [])
    monkeypatch.setattr(programmierer, "ratgeber_urteil", lambda *a, **k: {"ja": sum(u["urteil"] is True for u in w.urteile), "urteile": w.urteile})

    def aendern(k):
        (k / "lf.py").write_bytes(b"x = 9\ny = 3\n"); (k / "unter" / "crlf.py").write_bytes(b"a = 1\r\nb = 9\r\n")
        (k / "weg.py").unlink(); (k / "frisch.py").write_bytes(b"neu\n"); (k / "__pycache__").mkdir(exist_ok=True); (k / "__pycache__" / "x.pyc").write_bytes(b"1")
    w.tun = aendern
    return w


def warte(nr):
    for _ in range(600):
        if nr not in cw._laeuft:
            return cw.aufgabe(nr)
        time.sleep(0.05)
    raise AssertionError("dauert zu lange")


def _los(w, projekt="laden"):
    r = cw.starten(projekt, "Mach x zu 9", "claude:sonnet")
    assert r.get("ok"), r
    return warte(r["nr"])


def _alles(p):
    return {f.relative_to(p).as_posix(): f.read_bytes() for f in p.rglob("*") if f.is_file()}


def test_kopie_ohne_geheimnisse_und_projekt_bleibt_unberuehrt(welt):
    vorher = _alles(welt.p)
    a = _los(welt)
    k = cw._kopie(a["nr"])
    assert a["status"] == "bereit" and _alles(welt.p) == vorher            # auch das Git des Projekts
    assert (k / "neu.txt").exists() and not (k / ".env").exists() and not (k / "geheim.json").exists()
    assert {x["datei"]: x["art"] for x in a["dateien"]} == {"lf.py": "geaendert", "unter/crlf.py": "geaendert", "weg.py": "geloescht", "frisch.py": "neu"}
    assert "+x = 9" in cw.unterschied(a["nr"], "lf.py")["text"] and "y = 2" not in cw.unterschied(a["nr"], "lf.py")["text"]
    assert "error" in cw.unterschied(a["nr"], "../../x")


def test_uebernehmen_und_rueckgaengig_byte_genau(welt):
    vorher = _alles(welt.p)
    nr = _los(welt)["nr"]
    assert cw.uebernehmen(nr) == {"ok": True}
    assert warte(nr)["status"] == "uebernommen"
    assert (welt.p / "lf.py").read_bytes() == b"x = 9\ny = 3\n" and (welt.p / "unter" / "crlf.py").read_bytes() == b"a = 1\r\nb = 9\r\n"
    assert not (welt.p / "weg.py").exists() and (welt.p / "frisch.py").exists() and (welt.p / ".env").exists()
    assert "error" in cw.schreiben(nr, "noch was")
    assert cw.rueckgaengig(nr) == {"ok": True} and _alles(welt.p) == vorher
    assert "error" in cw.rueckgaengig(nr)


def test_ein_nein_haelt_an_trotzdem_geht_nur_danach(welt):
    welt.urteile = [JA, JA, NEIN]
    nr = _los(welt)["nr"]
    assert "error" in cw.uebernehmen(nr, trotzdem=True)
    cw.uebernehmen(nr); a = warte(nr)
    assert a["status"] == "bereit" and "zu viel" in a["verlauf"][-1]["text"] and (welt.p / "lf.py").read_bytes() == b"x = 1\ny = 3\n"
    cw.schreiben(nr, "kleiner bitte"); warte(nr)
    assert "error" in cw.uebernehmen(nr, trotzdem=True)                    # neue Antwort -> neu prüfen
    cw.uebernehmen(nr); warte(nr)
    assert cw.uebernehmen(nr, trotzdem=True) == {"ok": True} and warte(nr)["status"] == "uebernommen"


def test_inzwischen_geaenderte_datei_wird_nie_ueberschrieben(welt):
    nr = _los(welt)["nr"]
    (welt.p / "unter" / "crlf.py").write_bytes(b"von mir\r\n"); vorher = _alles(welt.p)
    cw.uebernehmen(nr); a = warte(nr)
    assert a["status"] == "fehler" and "inzwischen geändert" in a["verlauf"][-1]["text"] and _alles(welt.p) == vorher


def test_geheime_dateien_kann_die_ki_nicht_schreiben(welt):
    welt.tun = lambda k: (k / ".env").write_text("böse") and None
    vorher = _alles(welt.p)
    nr = _los(welt)["nr"]; cw.uebernehmen(nr)
    assert warte(nr)["status"] == "fehler" and _alles(welt.p) == vorher


def test_gespraech_geht_weiter_und_nach_fehler_kommen_die_wuensche_wieder_mit(welt):
    welt.tun = lambda k: {"ok": False, "text": "Grenze deines Claude-Abos erreicht"}
    nr = _los(welt)["nr"]
    assert cw.aufgabe(nr)["status"] == "fehler"
    welt.tun = lambda k: None
    cw.schreiben(nr, "mach weiter", "claude:opus"); assert warte(nr)["status"] == "antwort"
    cw.schreiben(nr, "danke"); warte(nr)
    (_, p1, s1, n1), (m2, p2, s2, n2), (_, p3, s3, n3) = welt.zuege
    assert n1 and n2 and not n3 and s1 != s2 == s3 and m2 == "opus" and "Mach x zu 9" in p2 and p3 == "danke"


def test_nur_echte_projekte_und_neue(welt):
    for boese in ("..", "../laden", "C:/Windows", "", "gibtsnicht"):
        assert "error" in cw.starten(boese, "x", "claude:sonnet")
        assert boese == "gibtsnicht" or "error" in cw.neues_projekt(boese)
    assert "error" in cw.starten("laden", "x", "codex") and "error" in cw.starten("laden", " ", "claude:sonnet")
    assert cw.neues_projekt("Mein Spiel")["ok"] and "error" in cw.neues_projekt("laden")
    welt.tun = lambda k: (k / "a.py").write_text("1") and None
    nr = _los(welt, "Mein Spiel")["nr"]; cw.uebernehmen(nr)
    assert warte(nr)["status"] == "uebernommen" and (welt.p.parent / "Mein Spiel" / "a.py").exists()


def test_loeschen_und_neustart(welt):
    nr = _los(welt)["nr"]
    cw._setzen(nr, status="arbeitet"); cw.init()
    assert cw.aufgabe(nr)["status"] == "fehler"
    assert cw.loeschen(nr) == {"ok": True} and not cw._kopie(nr).exists() and "error" in cw.loeschen(nr)


ABLAUF = {"name": "Morgen", "nodes": [{"name": "Start", "type": "n8n-nodes-base.webhook", "parameters": {"path": "morgen", "responseMode": "responseNode"}},
                                      {"name": "Ende", "type": "n8n-nodes-base.respondToWebhook", "parameters": {}}],
          "connections": {"Start": {"main": [[{"node": "Ende", "type": "main", "index": 0}]]}}}


def _ablauf(d):
    return lambda k: (k / "morgen.json").write_text(json.dumps(d), encoding="utf-8") and None


def test_n8n_ablauf_wird_eingespielt_und_eingetragen(welt):
    welt.tun = _ablauf(ABLAUF)
    nr = _los(welt, "n8n")["nr"]; cw.uebernehmen(nr); a = warte(nr)
    assert a["status"] == "uebernommen", a["verlauf"]
    assert list(welt.n8n.rein[0]) == ["morgen.json"]                        # nur das Geänderte: Import schaltet Abläufe ab
    assert len(welt.n8n.rein[0]["morgen.json"]["id"]) == 16 and welt.gemerkt == [("Morgen", "morgen")]


def test_n8n_kaputter_ablauf_und_abgelehnter_import(welt):
    welt.tun = _ablauf({**ABLAUF, "connections": {"Start": {"main": [[{"node": "Nirgends"}]]}}})
    nr = _los(welt, "n8n")["nr"]; cw.uebernehmen(nr); a = warte(nr)
    assert a["status"] == "bereit" and "ins Leere" in a["verlauf"][-1]["text"] and welt.n8n.rein == []
    welt.n8n.__class__.ok = False
    welt.tun = _ablauf(ABLAUF)
    cw.schreiben(nr, "nochmal"); warte(nr); cw.uebernehmen(nr)
    assert warte(nr)["status"] == "fehler" and not (cw._projekt("n8n") / "morgen.json").exists() and welt.gemerkt == []


def test_n8n_baustein_version_behebt_die_ki_selbst(welt):
    gut, schlecht = 3.4, 2.2                                           # „set“ 2.2 hat sich eine KI am 25.12.2026 ausgedacht
    ablauf = lambda v: {"name": "W", "nodes": [{"name": "s", "type": "n8n-nodes-base.manualTrigger", "typeVersion": 1, "parameters": {}},
                                               {"name": "a", "type": "n8n-nodes-base.set", "typeVersion": v, "parameters": {}}],
                        "connections": {"s": {"main": [[{"node": "a", "type": "main", "index": 0}]]}}}
    assert cw.ablauf_fehler(ablauf(gut)) is None and "2.2" in cw.ablauf_fehler(ablauf(schlecht))
    assert "gibt es" in cw.ablauf_fehler({"name": "W", "nodes": [{"name": "a", "type": "n8n-nodes-base.erfunden", "parameters": {}}], "connections": {}})
    assert "set 3" in cw._versionen()
    welt.tun = lambda k: (k / "w.json").write_text(json.dumps(ablauf(schlecht if len(welt.zuege) == 1 else gut)), encoding="utf-8") and None
    nr = cw.starten("n8n", "Baue W", "claude:sonnet")["nr"]
    while nr in cw._laeuft:
        time.sleep(.05)
    assert len(welt.zuege) == 2 and "typeVersion 2.2" in welt.zuege[1][1] and welt.zuege[1][3] is False
    assert cw.aufgabe(nr)["status"] == "bereit"


def test_neues_projekt_beim_starten_und_name_aus_dem_auftrag(welt):
    nr = cw.starten("+", "Baue eine kleine Seite mit einem Würfel. Ein Tipp würfelt.", "claude:sonnet")["nr"]; warte(nr)
    assert cw.aufgabe(nr)["projekt"] == "Seite Würfel" and cw._name_aus("Baue eine Seite mit einem Würfel") == "Seite Würfel 2"
    assert cw._name_aus("mach was") == "Projekt" and "error" in cw.starten("+", "x", "claude:sonnet", "../weg")
    vorher = len(cw.projekte())
    assert "error" in cw.starten("+", " ", "claude:sonnet", "Neu") and "error" in cw.starten("+", "x", "codex", "Neu") and len(cw.projekte()) == vorher


def test_projekt_loeschen_zurueckholen_ausblenden(welt, monkeypatch):
    nr = _los(welt)["nr"]
    cw._laeuft[nr] = {"schritt": ""}
    assert "arbeitet" in cw.projekt_loeschen("laden")["error"]
    del cw._laeuft[nr]
    for boese in ("..", "", "gibtsnicht", "C:/Windows"):
        assert "error" in cw.projekt_loeschen(boese)
    inhalt = sorted(p.name for p in welt.p.iterdir())
    assert cw.projekt_loeschen("laden")["ok"] and not welt.p.exists() and "error" in cw.aufgabe(nr)
    korb = cw.uebersicht()["papierkorb"]
    assert [k["name"] for k in korb] == ["laden"] and "error" in cw.projekt_zurueck("../laden")
    assert cw.projekt_zurueck(korb[0]["id"])["ok"] and sorted(p.name for p in welt.p.iterdir()) == inhalt
    cw.projekt_zeigen("laden", False); u = cw.uebersicht()
    assert "laden" not in [p["id"] for p in u["projekte"]] and u["versteckt"][0]["id"] == "laden" and welt.p.exists()
    cw.projekt_zeigen("laden", True); assert "laden" in [p["id"] for p in cw.uebersicht()["projekte"]]
    (welt.p / "studio").mkdir(); (welt.p / "studio" / "watson_studio.py").write_text("")
    assert "eigenes Programm" in cw.projekt_loeschen("laden")["error"] and welt.p.exists()
    (welt.p / "studio" / "watson_studio.py").unlink(); cw.projekt_loeschen("laden")
    alt = next((cw.ORDNER / "papierkorb").iterdir()); alt.rename(alt.with_name(f"{int(time.time()) - 31 * 86400}__laden"))
    assert cw.uebersicht()["papierkorb"] == [] and not list((cw.ORDNER / "papierkorb").iterdir())


def test_vorschau_setzt_eigene_dateien_ein_und_bleibt_im_ordner(welt):
    def bauen(k):
        (k / "index.html").write_text('<link rel="stylesheet" href="a.css"><script src="a.js"></script><script src="../../aufgaben.json"></script>', encoding="utf-8")
        (k / "a.css").write_text("b{}"); (k / "a.js").write_text("let x='</script>'")
    welt.tun = bauen
    nr = _los(welt)["nr"]; h = cw.vorschau(nr, "index.html")["html"]
    assert "<style>b{}</style>" in h and "let x='<\\/script>'" in h and 'src="../../aufgaben.json"' in h
    assert "error" in cw.vorschau(nr, "a.js") and "error" in cw.vorschau(nr, "../../aufgaben.json")

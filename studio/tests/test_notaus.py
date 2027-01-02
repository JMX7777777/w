"""Not-Aus: ein Knopf, und Watson tut nichts mehr, bis der Nutzer „Weiter“ tippt (02.01.2027, Wunsch des Nutzers)."""
import json
import subprocess
import sys
import threading
import time

import pytest

import auftraege
import claude_code
import codewerkstatt
import dauerarbeit
import haende
import herzschlag
import leerlauf
import mcp_hub
import n8n_hub
import notaus
import programmierer
import system_werkzeuge
import watson_studio as ws


@pytest.fixture(autouse=True)
def frisch(monkeypatch, tmp_path):
    monkeypatch.setattr(notaus, "DATEI", tmp_path / "notaus.json")
    monkeypatch.setattr(notaus, "_halt", {})
    monkeypatch.setattr(auftraege, "DATEI", tmp_path / "auftraege.json")
    monkeypatch.setattr(ws, "protokoll", lambda *a: None)
    monkeypatch.setattr(ws.vertrauen, "gestoppt", lambda: None)


def test_zustand_bleibt_auch_nach_einem_neustart():
    assert not notaus.an()
    notaus.ziehen("Handy")
    assert notaus.an() and notaus.stand()["von"] == "Handy"
    assert json.loads(notaus.DATEI.read_text(encoding="utf-8"))["an"] is True
    notaus.weiter("Laptop")
    assert not notaus.an()


def test_kaputte_datei_heisst_im_zweifel_angehalten():
    notaus.DATEI.write_text("{kaputt", encoding="utf-8")
    assert notaus.an()


def test_laufendes_hilfsprogramm_wird_sofort_beendet():
    threading.Timer(0.6, lambda: notaus.ziehen("Test")).start()
    t0 = time.time()
    with pytest.raises(notaus.Angehalten):
        notaus.run([sys.executable, "-c", "import time; time.sleep(30)"], capture_output=True, text=True)
    assert time.time() - t0 < 8


def test_run_arbeitet_sonst_wie_subprocess_run():
    r = notaus.run([sys.executable, "-c", "print(input()[::-1])"], input="abc", capture_output=True, text=True, timeout=20)
    assert r.returncode == 0 and r.stdout.strip() == "cba"
    with pytest.raises(subprocess.TimeoutExpired):
        notaus.run([sys.executable, "-c", "import time; time.sleep(30)"], capture_output=True, text=True, timeout=0.5)


@pytest.mark.parametrize("tat", [
    lambda: ws.brain_message("x:free", [{"role": "user", "content": "hi"}], "k"),
    lambda: ws._brain_message_roh("x:free", [{"role": "user", "content": "hi"}], "k"),
    lambda: haende.run("watson__tasten", {"tasten": "enter"}),
    lambda: system_werkzeuge.run("watson__system_auskunft", {}),
    lambda: n8n_hub.trigger("test"),
    lambda: mcp_hub.McpHub.call(object(), "google__send", {}),
    lambda: claude_code.nachricht("claude/sonnet", [{"role": "user", "content": "hi"}]),
    lambda: programmierer.code_lesen(".", [{"content": "x"}]),
])
def test_keine_tat_solange_angehalten(tat, monkeypatch):
    monkeypatch.setattr(claude_code, "finden", lambda: "claude.exe")
    monkeypatch.setattr(subprocess, "Popen", lambda *a, **k: pytest.fail("Programm gestartet"))
    notaus.ziehen("Test")
    with pytest.raises(notaus.Angehalten):
        tat()


def test_hintergrundarbeit_ruht(monkeypatch):
    monkeypatch.setattr(dauerarbeit, "_an", lambda: True)
    monkeypatch.setattr(dauerarbeit, "_naechste", lambda *a: pytest.fail("sucht Arbeit"))
    monkeypatch.setattr(herzschlag, "_laden", lambda: pytest.fail("schaut nach"))
    notaus.ziehen("Test")
    assert dauerarbeit.schritt() is None
    assert "angehalten" in herzschlag.schlag()["fehler"]


def _api(monkeypatch):
    monkeypatch.setattr(ws, "OHREN", None)
    monkeypatch.setattr(ws, "MUND", None)
    monkeypatch.setattr(ws, "WINDOW", None)
    monkeypatch.setattr(n8n_hub, "running", lambda: False)
    return ws.Api()


def test_knopf_bricht_antwort_fragen_und_auftraege_ab(monkeypatch):
    api = _api(monkeypatch)
    auftraege._speichern([{"id": "a", "titel": "Recherche A", "status": "läuft"}, {"id": "b", "titel": "B", "status": "wartet"},
                          {"id": "c", "titel": "C", "status": "fertig"}])
    f = {"ok": True, "ev": threading.Event()}
    monkeypatch.setattr(ws.Api, "_fragen", {"1": f})
    r = api.notaus_ziehen("Handy")
    assert r["an"] and f["ev"].is_set() and f["ok"] is False and api._stop
    assert {a["id"]: a["status"] for a in auftraege.alle()} == {"a": "abgebrochen", "b": "abgebrochen", "c": "fertig"}
    assert r["gestoppt"] == ["Recherche A", "B"]
    assert api.notaus_weiter("Handy")["an"] is False


def test_neuer_auftrag_wird_nicht_angenommen(monkeypatch):
    monkeypatch.setattr(auftraege, "arbeiter_starten", lambda: pytest.fail("gestartet"))
    notaus.ziehen("Test")
    with pytest.raises(notaus.Angehalten):
        auftraege.starten("Such etwas")


def test_gespraech_sagt_ehrlich_dass_er_angehalten_ist(monkeypatch):
    api = _api(monkeypatch)
    monkeypatch.setattr(ws, "load_config", lambda: {"api_key": "k"})
    monkeypatch.setattr(ws.MEM, "add_message", lambda *a, **k: pytest.fail("gespeichert"))
    notaus.ziehen("Test")
    r = api._chat({"text": "Schick die Mail", "von_handy": True})
    assert "angehalten" in r["error"] and "Weiter" in r["error"]


def test_mitten_in_der_antwort_kommt_kein_ersatzgehirn(monkeypatch):
    api, n = _api(monkeypatch), []

    def gehirn(model, *a, **k):
        n.append(model)
        api.notaus_ziehen("Handy")
        raise notaus.Angehalten()
    monkeypatch.setattr(ws, "brain_message", gehirn)
    monkeypatch.setattr(ws.HUB, "servers", {})
    text, _, _ = api._ask_tools("a/b:free", [{"role": "system", "content": "s"}, {"role": "user", "content": "Such mir im Internet etwas"}], "k")
    assert len(n) == 1 and "aufgehört" in text


def test_antwort_die_nach_dem_stopp_kommt_wird_nicht_ausgefuehrt(monkeypatch):
    api = _api(monkeypatch)

    def gehirn(model, *a, **k):
        api.stop()
        return {"content": "Ich habe die Mail verschickt."}, model
    monkeypatch.setattr(ws, "brain_message", gehirn)
    monkeypatch.setattr(ws.HUB, "servers", {})
    text, _, _ = api._ask_tools("a/b:free", [{"role": "system", "content": "s"}, {"role": "user", "content": "Schick die Mail"}], "k")
    assert "verschickt" not in text and "aufgehört" in text


def test_watson_hat_kein_werkzeug_zum_weitermachen():
    namen = json.dumps([t for t in ws.selbst.TOOLS + haende.TOOLS + system_werkzeuge.TOOLS], ensure_ascii=False).lower()
    assert "notaus" not in namen and "not-aus" not in namen


def test_ablaeufe_ruhen_und_kommen_wieder(monkeypatch):
    api, tat = _api(monkeypatch), []
    monkeypatch.setattr(n8n_hub, "running", lambda: True)
    monkeypatch.setattr(n8n_hub, "_kill", lambda: tat.append("aus"))
    monkeypatch.setattr(n8n_hub, "start", lambda *a: tat.append("an"))
    api.notaus_ziehen("Handy")
    for _ in range(50):
        if tat: break
        time.sleep(.05)
    api.notaus_weiter("Handy")
    for _ in range(50):
        if len(tat) > 1: break
        time.sleep(.05)
    assert tat == ["aus", "an"]


def test_werkstatt_und_ablaeufe_starten_nicht(monkeypatch):
    notiz = []
    monkeypatch.setattr(codewerkstatt, "_notiz", lambda nr, wer, text, **k: notiz.append((text, k["status"])))
    monkeypatch.setattr(subprocess, "Popen", lambda *a, **k: pytest.fail("gestartet"))
    notaus.ziehen("Test")
    codewerkstatt._los(1, lambda nr: pytest.fail("arbeitet"))
    assert notiz == [(notaus.TEXT, "fehler")] and n8n_hub.start() is False


def test_knopf_ist_ein_schalter_in_den_einstellungen(monkeypatch):
    """Jeder entscheidet selbst, ob er den Knopf haben will (Wunsch des Nutzers)."""
    import handy
    api, cfg = _api(monkeypatch), {}
    monkeypatch.setattr(ws, "load_config", lambda: dict(cfg))
    monkeypatch.setattr(ws, "save_config", lambda c: (cfg.clear(), cfg.update(c)))
    monkeypatch.setattr(ws, "sprache_anwenden", lambda *a: None)
    assert api.notaus_stand()["knopf"] is True
    monkeypatch.setitem(handy.H, "api", api)
    h = object.__new__(next(v for v in vars(handy).values() if isinstance(v, type) and hasattr(v, "_handy_aktion")))
    h._handy_aktion("einstellungen_setzen", {"notaus_knopf": 0})
    assert cfg["notaus_knopf"] is False and api.notaus_stand()["knopf"] is False
    assert h._handy_aktion("einstellungen", {})["notaus_knopf"] is False


def test_handy_wege(monkeypatch):
    import handy
    api = _api(monkeypatch)
    monkeypatch.setitem(handy.H, "api", api)
    h = object.__new__(next(v for v in vars(handy).values() if isinstance(v, type) and hasattr(v, "_handy_aktion")))
    assert h._handy_aktion("notaus", {"an": True})["an"] and notaus.stand()["von"] == "Handy"
    assert h._handy_aktion("notaus", {"an": False})["an"] is False


def test_schalter_aus_laesst_einen_gezogenen_notaus_bestehen(monkeypatch):
    api = _api(monkeypatch)
    notaus.ziehen("Handy")
    monkeypatch.setattr(ws, "load_config", lambda: {"notaus_knopf": False})
    assert api.notaus_stand()["an"] and api.notaus_stand()["knopf"] is False


def test_neue_datei_wird_ausgeliefert_und_eingepackt():
    import handy
    from pathlib import Path
    w = Path(ws.__file__).parent
    assert '"/notaus.js"' in handy.SW_JS and 'src="/notaus.js"' in (w / "handy.html").read_text(encoding="utf-8")
    assert 'src="notaus.js"' in (w / "app.html").read_text(encoding="utf-8") and (w / "notaus.js").exists()

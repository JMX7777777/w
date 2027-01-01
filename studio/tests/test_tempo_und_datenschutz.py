"""25.12.2026 (Wunsch des Nutzers): „Wie spät ist es?“ dauerte 32 s. Uhr/Datum direkt vom Laptop, kein Gehirn-Rat bei kurzen
Fragen, Wächter arbeitet nach dem Start vor. Dazu: Wächter und Datenschutz einzeln ein- und ausschaltbar."""
import time

import pytest

import handy
import waechter
import watson_studio as ws

JETZT = time.struct_time((2026, 12, 25, 2, 38, 3, 4, 359, 0))


@pytest.mark.parametrize("frage", ["Wie spät ist es jetzt?", "wie spät ist es", "Watson, wie spät ist es?", "Wie viel Uhr ist es?",
                                   "Wieviel Uhr haben wir gerade?", "Uhrzeit?", "Hey Watson, sag mir bitte die Uhrzeit"])
def test_uhrzeit_direkt(frage):
    import uhr
    assert uhr.antwort(frage, jetzt=JETZT) == "Es ist 02:38 Uhr."


@pytest.mark.parametrize("frage", ["Welcher Tag ist heute?", "Welches Datum haben wir heute?", "Der Wievielte ist heute?",
                                   "Welchen Tag haben wir?", "Was für ein Datum ist heute?"])
def test_datum_direkt(frage):
    import uhr
    assert uhr.antwort(frage, jetzt=JETZT) == "Heute ist Freitag, der 25. Dezember 2026."


@pytest.mark.parametrize("frage", ["Wie spät ist es in New York?", "Wie spät ist es, wenn ich in 3 Stunden ankomme?", "", None,
                                   "Welcher Tag ist heute in der Kirche?", "Wie spät ist es und wie wird das Wetter?",
                                   "Stell die Uhrzeit um", "Um wie viel Uhr ist mein Termin?"])
def test_andere_fragen_gehen_ans_gehirn(frage):
    import uhr
    assert uhr.antwort(frage, jetzt=JETZT) is None


def test_chat_uhrzeit_ohne_gehirn_und_gespeichert(monkeypatch):
    gespeichert = []

    class Mem:
        def new_chat(self): return 7

        def add_message(self, chat_id, role, content, name="", model=""):
            gespeichert.append((chat_id, role, content))
            return len(gespeichert)
    monkeypatch.setattr(ws, "MEM", Mem())
    monkeypatch.setattr(ws, "protokoll", lambda *a, **k: None)
    monkeypatch.setattr(ws, "load_config", lambda: {"api_key": "k", "model": "watson/dirigent"})
    api = ws.Api.__new__(ws.Api)

    def verboten(*a, **k):
        raise AssertionError("kein Gehirn, kein Rat, kein Kontext nötig")
    for n in ("_ask_tools", "_council", "_context"):
        monkeypatch.setattr(api, n, verboten, raising=False)
    r = api._chat({"text": "Wie spät ist es jetzt?", "von_handy": True})
    assert r["text"].startswith("Es ist ") and r["chat_id"] == 7 and r["user_id"] == 1
    assert [x[1] for x in gespeichert] == ["user", "assistant"]


def test_kein_rat_bei_kurzen_fragen():
    assert ws.rat_anzahl_fuer({"rat_anzahl": 3}, {}, "einfach") == 0
    assert ws.rat_anzahl_fuer({"rat_anzahl": 3}, {}, "normal") == 3
    assert ws.rat_anzahl_fuer({"rat_anzahl": 3}, {}, "schwer") == 3
    assert ws.rat_anzahl_fuer({"rat_anzahl": 3}, {"rat_anzahl": 2}, "einfach") == 2     # ausdrücklich gewünscht


def test_vorwaermen_prueft_die_festen_anweisungen(monkeypatch):
    texte = []
    monkeypatch.setattr(waechter, "_modell_personen", lambda t: texte.append(t) or [])
    monkeypatch.setattr(ws, "load_config", lambda: {"datenschutz": True})
    monkeypatch.setattr(ws, "read_memory", lambda nur_kern=False: "KERNWISSEN")
    monkeypatch.setattr(ws, "MEM", type("M", (), {"letztes_gespraech": lambda self, limit: [{"content": "LETZTER CHAT"}]})())
    ws.waechter_vorwaermen()
    alles = "\n".join(texte)
    assert "LETZTER CHAT" in alles                     # der offene Chat wird sonst nach jedem Neustart neu geprüft
    assert "KERNWISSEN" in alles and ws.HANDS_HINT.strip() in alles and "DATENSCHUTZ: Platzhalter" in alles


def test_vorwaermen_nicht_wenn_datenschutz_aus(monkeypatch):
    texte = []
    monkeypatch.setattr(waechter, "_modell_personen", lambda t: texte.append(t) or [])
    monkeypatch.setattr(ws, "load_config", lambda: {"datenschutz": False})
    ws.waechter_vorwaermen()
    assert texte == []


# ---------- Schalter ----------
@pytest.fixture
def tuer(monkeypatch):
    gesendet = []

    def roh(model, messages, api_key, tools=None, timeout=180, erstes_wort=None):
        gesendet.append(str(messages))
        return {"content": "ok", "tool_calls": []}, model
    monkeypatch.setattr(ws, "_brain_message_roh", roh)
    monkeypatch.setattr(ws.claude_code, "fast_leer", lambda: False)
    waechter.sitzung_setzen("schalter", speichern=False)
    return gesendet


POST = [{"role": "user", "content": "Mail an jan@x.de"}, {"role": "tool", "tool_call_id": "1", "content": "von max@firma.de"}]


def test_datenschutz_ist_ohne_eintrag_an():
    assert waechter.datenschutz_an({}) and waechter.datenschutz_an(None)
    assert ws.DEFAULT_CONFIG["datenschutz"] is True


def test_datenschutz_aus_schickt_alles_unveraendert(tuer, monkeypatch):
    monkeypatch.setattr(ws, "load_config", lambda: {"waechter": True, "datenschutz": False})
    for m in ("openrouter/free", "claude-code/sonnet"):
        ws.brain_message(m, POST, "k")
    assert all("jan@x.de" in g and "max@firma.de" in g for g in tuer) and len(tuer) == 2


def test_waechter_aus_allein_schuetzt_fremde_gehirne_weiter(tuer, monkeypatch):
    monkeypatch.setattr(ws, "load_config", lambda: {"waechter": False})
    ws.brain_message("openrouter/free", POST, "k")
    assert "jan@x.de" not in tuer[0] and "max@firma.de" not in tuer[0]


def test_waechter_gilt_nur_mit_datenschutz():
    assert waechter.aktiv({"waechter": True})
    assert not waechter.aktiv({"waechter": True, "datenschutz": False})


def test_einstellung_wird_gespeichert(monkeypatch):
    stand = {"waechter": True, "datenschutz": True}
    monkeypatch.setattr(ws, "load_config", lambda: dict(stand))
    monkeypatch.setattr(ws, "save_config", lambda c: stand.update(c))
    api = ws.Api.__new__(ws.Api)
    api.save_config({"datenschutz": False})
    assert stand["datenschutz"] is False and stand["waechter"] is True


def _handy(monkeypatch, erhoeht):
    gesetzt, log = [], []

    class Api:
        def save_config(self, teil): gesetzt.append(teil)
    monkeypatch.setitem(handy.H, "api", Api())
    monkeypatch.setattr(handy, "sicherheit_log", log.append)
    h = handy.Handler.__new__(handy.Handler)
    monkeypatch.setattr(h, "_erhoeht", lambda: erhoeht, raising=False)
    return h, gesetzt, log


def test_handy_schalter_nur_mit_fingerabdruck(monkeypatch):
    h, gesetzt, _ = _handy(monkeypatch, False)
    assert h._heikel("schutz_setzen", {"was": "datenschutz", "an": False}).get("bestaetigen")
    assert gesetzt == []


def test_handy_schalter_setzt_und_protokolliert(monkeypatch):
    h, gesetzt, log = _handy(monkeypatch, True)
    assert h._heikel("schutz_setzen", {"was": "datenschutz", "an": False}) == {"ok": True, "an": False}
    assert h._heikel("schutz_setzen", {"was": "waechter", "an": True})["ok"]
    assert h._heikel("schutz_setzen", {"was": "nur_gratis", "an": False}).get("error")
    assert gesetzt == [{"datenschutz": False}, {"waechter": True}] and len(log) == 2


def test_letztes_gespraech_ist_das_neueste(tmp_path):
    import gedaechtnis_db
    m = gedaechtnis_db.Memory(tmp_path / "t.db")
    assert m.letztes_gespraech(5) == []
    a, b = m.new_chat(), m.new_chat()
    m.add_message(b, "user", "alt")
    m.add_message(a, "user", "eins")
    m.add_message(a, "assistant", "zwei")
    assert [x["content"] for x in m.letztes_gespraech(5)] == ["eins", "zwei"]

"""Eine Tat ohne Beweis steht gar nicht erst in der Antwort (02.01.2027, Wunsch des Nutzers)."""
import pytest

import tatpruefung as tp
import watson_studio as ws


@pytest.fixture(autouse=True)
def ruhe(monkeypatch):
    monkeypatch.setattr(tp, "_protokoll_belegt", lambda *a, **k: False)
    monkeypatch.setattr(tp, "merken", lambda *a: None)
    monkeypatch.setattr(ws.fehlerbuch, "eintragen", lambda *a, **k: None)
    monkeypatch.setattr(ws, "load_config", lambda: {"charakter": {"sprache": "de"}})


def ende(text, taten=()):
    taten = list(taten)
    return ws.Api()._tat_abschluss(text, tp.pruefen(text, taten), taten, [], "x", True)


def test_falscher_satz_ist_weg_und_die_wahrheit_steht_vorn():
    t = ende("Klar! Ich habe die Mail an Anna verschickt. Sie bekommt sie gleich.\n\nEin Tipp: Ruf sie morgen kurz an.")
    assert "verschickt." not in t.replace("nichts verschickt.", "") and "Sie bekommt sie" not in t
    assert t.startswith("Ich habe **nichts verschickt**") and "Ruf sie morgen kurz an" in t


def test_fehlgeschlagen_heisst_hat_nicht_geklappt():
    t = ende("Ich habe den Termin eingetragen.", [{"name": "google__create_event", "ok": False}])
    assert "nicht geklappt" in t and "habe den Termin eingetragen" not in t


def test_belegte_tat_bleibt_wortgleich():
    s = "Ich habe den Termin eingetragen. Bis Montag!"
    assert ende(s, [{"name": "google__create_event", "ok": True}]) == s


@pytest.mark.parametrize("satz", ["Der Termin ist eingetragen.", "✅ Der Termin wurde eingetragen.", "Deine Mail ist verschickt.",
                                  "Die Erinnerung ist gespeichert.", "Die Datei wurde gelöscht."])
def test_auch_ohne_ich_ist_es_eine_behauptung(satz):
    assert tp.pruefen(satz, [])["falsch"]


@pytest.mark.parametrize("satz", ["Der Termin ist noch nicht eingetragen.", "Ist der Termin eingetragen?", "Wenn die Mail verschickt ist, sag Bescheid.",
                                  "Die Datei wurde 2019 erstellt.", "Jesus wurde in Bethlehem geboren.", "Eine Mail ist schnell verschickt.",
                                  "Sobald der Termin eingetragen ist, bekommst du eine Meldung."])
def test_normale_saetze_bleiben(satz):
    assert not tp.pruefen(satz, [])["falsch"]


def test_ohne_ich_zaehlt_ein_wirklich_benutztes_werkzeug_oder_das_protokoll(monkeypatch):
    assert not tp.pruefen("Der Termin ist eingetragen.", [{"name": "google__list_events", "ok": True}])["falsch"]
    monkeypatch.setattr(tp, "_protokoll_belegt", lambda *a, **k: True)
    assert not tp.pruefen("Der Termin ist eingetragen.", [])["falsch"]


def test_erledigt_zeile_geht_mit_weg():
    t = ende("Erledigt!\n\nIch habe die Mail verschickt.\n\n- Empfänger: Anna\n\nAlles erledigt.")
    assert "rledigt" not in t


def test_liste_ohne_leere_punkte():
    t = ende("- Ich habe die Mail verschickt.\n- Montag ist Feiertag.")
    assert "Montag ist Feiertag" in t and "\n- \n" not in t and not t.rstrip().endswith("-")


def test_kein_gestarteter_auftrag():
    t = ende("Ich starte jetzt einen Hintergrund-Auftrag und melde mich.")
    assert "läuft nichts" in t and "starte jetzt" not in t


def test_mehrere_taten_in_einem_satz():
    t = ende("Ich habe die Mail verschickt.\n\nIch habe die Datei gelöscht.")
    assert "nichts verschickt" in t and "nichts gelöscht" in t


def test_englisch(monkeypatch):
    monkeypatch.setattr(ws, "load_config", lambda: {"charakter": {"sprache": "en"}})
    t = ende("I have sent the email to Anna.")
    assert "have sent the email" not in t and "did not" in t


def test_auch_wenn_das_werkzeug_dem_gehirn_fehlt(monkeypatch):
    """Der Umweg „Gehirn kann keine Werkzeuge“ ging bisher an der Prüfung vorbei."""
    def kaputt(*a, **k):
        raise RuntimeError("404 no tool use")
    monkeypatch.setattr(ws, "load_config", lambda: {"charakter": {"sprache": "de"}, "use_hands": False, "use_n8n": False, "rangliste": []})
    monkeypatch.setattr(ws, "rank_list", lambda c: [])
    monkeypatch.setattr(ws.lokales_gehirn, "mit_notfall", lambda k, c: k)
    monkeypatch.setattr(ws, "brain_message", kaputt)
    monkeypatch.setattr(ws.HUB, "servers", {})
    api = ws.Api()
    monkeypatch.setattr(api, "_ask", lambda *a: ("Ich habe die Mail verschickt.", "x"))
    t, _, _ = api._ask_tools("a/b:free", [{"role": "system", "content": "s"}, {"role": "user", "content": "Schick die Mail"}], "k")
    assert "nichts verschickt" in t

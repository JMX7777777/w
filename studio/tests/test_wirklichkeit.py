"""Watson darf nicht verleugnen, was verbunden ist oder was er getan hat (31.12.2026, so im echten Gespräch passiert)."""
import time
import types

import pytest

import termine
import watson_studio as ws
import wirklichkeit as w

DA = ["Google Kalender", "Gmail"]
FALSCH = [
    "Ich habe keinen Zugriff auf deinen Google Kalender und kein Werkzeug, um dort Termine zu erstellen.",
    "Ich kann mich nicht mit deinem Google Kalender verbinden und habe keinen Zugriff darauf.",
    "Ich kann dir dabei nicht helfen, weil ich keine Verbindung zu deinem Google-Konto habe.",
    "Ich habe keinen Kalender- oder Erinnerungstool, mit dem ich Termine für dich speichern könnte.",
    "Nein, ich kann mich nicht mit deinem Google Kalender verbinden.",
    "Aktuell habe ich leider keinen Zugang zu deinem Kalender.",
    "Ich kann keine Termine in deinen Kalender eintragen.",
    "I don't have access to your Google Calendar."]
GUT = [
    "Der Termin steht in deinem Google Kalender.", "Du hast morgen keinen Termin im Kalender.",
    "Ich habe in deinem Kalender keinen Termin mit dem Zahnarzt gefunden.", "Ich habe keinen Zugriff auf dein Bankkonto.",
    "Ich kann dir nicht sagen, wie das Wetter wird. Der Kalender ist leer.", "Ohne dein Ja trage ich nichts in den Kalender ein.",
    "Soll ich den Termin in deinen Kalender eintragen?"]


@pytest.mark.parametrize("satz", FALSCH)
def test_falsche_absage_wird_erkannt(satz):
    assert w.widerspruch(satz, DA, [])
    assert not w.widerspruch(satz, [], [])                # nicht verbunden -> die Aussage stimmt


@pytest.mark.parametrize("satz", GUT)
def test_ehrliche_saetze_bleiben(satz):
    assert not w.widerspruch(satz, DA, ["19:17 termin_eintragen: Der Termin steht jetzt im Google-Kalender: Probe"])


def test_anderer_dienst_bleibt_ehrlich():
    assert not w.widerspruch("Ich habe keinen Zugriff auf dein Notion.", DA, [])


def test_getane_tat_wird_nicht_verleugnet():
    tat = ["31.12.2026 19:17 termin_eintragen: Der Termin steht jetzt im Google-Kalender: Probe"]
    for s in ("Den Termin habe ich **nicht** wirklich eingetragen.", "Der Termin war nicht von mir eingetragen.",
              "Deshalb habe ich den Termin auch nie wirklich dort eingetragen."):
        assert w.widerspruch(s, DA, tat) and not w.widerspruch(s, DA, [])


def test_taten_aus_dem_protokoll(tmp_path, monkeypatch):
    j, alt = time.strftime("%d.%m.%Y %H:%M:%S"), "01.01.2020 10:00:00"
    p = tmp_path / "protokoll.log"
    p.write_text(f"{alt}  watson → termin_eintragen {{}}  =>  Der Termin steht jetzt im Google-Kalender: Uralt\n"
                 f"{j}  watson → termin_eintragen {{}}  =>  Der Termin steht jetzt im Google-Kalender: Probe\n"
                 f"{j}  watson → termin_eintragen {{}}  =>  FEHLER: Nein\n"
                 f"{j}  watson → termin_vorlage {{}}  =>  vorbereitet\n{j}  watson → zeiten {{}}  =>  Kontext\n", encoding="utf-8")
    monkeypatch.setattr(w.tatpruefung, "PROTOKOLL", p)
    t = w.taten()
    assert len(t) == 1 and "Probe" in t[0]


def test_alte_absagen_verschwinden_nur_fuer_das_gehirn():
    v = [{"role": "user", "content": "Ich habe keinen Zugriff auf meinen Kalender"}, {"role": "assistant", "content": FALSCH[0]},
         {"role": "assistant", "content": "Gern."}]
    n = w.verlauf(v, DA, [])
    assert n[0] == v[0] and n[2] == v[2] and "keinen Zugriff" not in n[1]["content"] and "verbunden" in n[1]["content"]
    assert v[1]["content"] == FALSCH[0]


@pytest.fixture
def gespraech(monkeypatch):
    g = {"antworten": [], "anfragen": []}

    def gehirn(model, msgs, key, tools, **k):
        g["anfragen"].append([dict(m) for m in msgs])
        return {"content": g["antworten"].pop(0)}, model
    monkeypatch.setattr(ws, "brain_message", gehirn)
    monkeypatch.setattr(ws.tatpruefung, "merken", lambda *a: None)
    monkeypatch.setattr(ws.fehlerbuch, "eintragen", lambda *a, **k: None)
    monkeypatch.setattr(w, "taten", lambda *a, **k: ["19:17 termin_eintragen: Der Termin steht jetzt im Google-Kalender: Probe"])
    monkeypatch.setattr(ws.HUB, "servers", {termine.SERVER: {"session": object(), "tools": [], "error": "", "trusted": False,
                        "safe_tools": set(), "stack": None, "disabled": False, "katalog": None, "beschreibung": ""}})
    g["los"] = lambda: ws.Api()._ask_tools("test/gehirn", [
        {"role": "system", "content": "Du bist Watson."}, {"role": "assistant", "content": FALSCH[1]},
        {"role": "user", "content": "Warum sehe ich den Termin nicht in meinem Kalender?"}], "k")
    return types.SimpleNamespace(**g, g=g)


def test_gehirn_kennt_den_wirklichen_stand(gespraech):
    gespraech.antworten.append("Er steht am Freitag um 12 Uhr drin.")
    gespraech.los()
    a = gespraech.anfragen[0]
    assert "WIRKLICHER STAND" in a[0]["content"] and "Google Kalender" in a[0]["content"] and "Probe" in a[0]["content"]
    assert "keinen Zugriff" not in a[1]["content"]


def test_gehirn_darf_sich_einmal_verbessern(gespraech):
    gespraech.antworten += [FALSCH[0], "Der Termin steht drin, bitte lade die App neu."]
    text, _, log = gespraech.los()
    assert text == "Der Termin steht drin, bitte lade die App neu." and len(gespraech.anfragen) == 2


def test_bleibt_es_dabei_sagt_watson_selbst_die_wahrheit(gespraech):
    gespraech.antworten += [FALSCH[0], FALSCH[2]]
    text, _, log = gespraech.los()
    assert "keinen Zugriff" not in text and "keine Verbindung" not in text
    assert "Google Kalender" in text and "Probe" in text


@pytest.mark.parametrize("alt, neu", [
    ("Mi, 07.01.2027, 11:00", "Do, 07.01.2027, 11:00"), ("am Mittwoch, den 7. Januar 2027", "am Donnerstag, den 7. Januar 2027"),
    ("Donnerstag, 07.01.2027", "Donnerstag, 07.01.2027"), ("**Freitag, 7.1.2027**", "**Donnerstag, 7.1.2027**"),
    ("Mo, 31.02.2027", "Mo, 31.02.2027"), ("Di, 14 Uhr", "Di, 14 Uhr")])
def test_wochentag_wird_nachgerechnet(alt, neu):
    assert w.wochentage(alt) == neu


def test_nein_des_nutzers_ist_keine_fehlende_verbindung(gespraech, monkeypatch):
    gespraech.antworten += ["", "Gut, ich trage nichts ein."]
    monkeypatch.setattr(ws.vertrauen, "stufe", lambda c: 2)
    monkeypatch.setattr(ws.Api, "_frage", lambda *a, **k: False)
    echt, erst = ws.brain_message, [True]

    def gehirn(model, msgs, key, tools, **k):
        r, m = echt(model, msgs, key, tools, **k)
        if erst:
            erst.clear()
            r = {"content": "", "tool_calls": [{"id": "1", "function": {"name": termine.NAME, "arguments": '{"titel": "X", "start": "2099-01-05T10:00"}'}}]}
        return r, m
    monkeypatch.setattr(ws, "brain_message", gehirn)
    gespraech.los()
    e = [m for m in gespraech.anfragen[1] if m["role"] == "tool"][0]["content"]
    assert "Nein" in e and "Verbindung" in e

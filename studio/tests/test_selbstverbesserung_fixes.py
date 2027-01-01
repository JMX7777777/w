"""Korrekturen nach der Schlussprüfung (20.12.2026): Notfälle beim Einbau, Sperre, veraltete Stände, Schutz-Lücken."""
import inspect
import json
import subprocess
import threading

import pytest

import gesundheit
import programmierer
import schutz
import selbstverbesserung as sv
import werkbank
from test_selbstverbesserung import GESUND, JA, _letzter, umgebung, werkstatt, _git  # noqa: F401 (Fixtures)


# ---- Kritisch 1: Ausnahme beim Einbau -> zurück, Marke erst danach weg ----
def test_ausnahme_im_probestart_holt_alten_stand(umgebung):
    def kaputt(datei):
        raise subprocess.TimeoutExpired("python", 120)
    sv.H["probestart"] = kaputt
    sv.nachtlauf()
    e = next(x for x in sv.liste() if x["dateien"] and "a.py" in x["dateien"])
    assert e["status"] == "zurueckgenommen"
    assert (umgebung["programm"] / "a.py").read_text(encoding="utf-8") == "x = 1\n"
    assert not (umgebung["daten"] / "einbau-laeuft.json").exists()


# ---- Kritisch 2: Rettung VOR allen anderen Programmteilen, Dateien atomar kopieren ----
def test_retter_repariert_abgeschnittene_datei(tmp_path):
    import einbau_retter
    programm, daten = tmp_path / "p", tmp_path / "d"
    programm.mkdir(); daten.mkdir()
    sicherung = daten / "sich"
    sicherung.mkdir()
    (sicherung / "a.py").write_text("x = 1\n", encoding="utf-8")
    (sicherung / "_neu_hinzugekommen.json").write_text('["neu.py"]', encoding="utf-8")
    (programm / "a.py").write_text("def kaputt(:\n", encoding="utf-8")       # abgeschnitten
    (programm / "neu.py").write_text("y=", encoding="utf-8")
    (daten / "einbau-laeuft.json").write_text(json.dumps({"nr": 5, "dateien": ["a.py", "neu.py"],
                                                          "sicherung": str(sicherung)}), encoding="utf-8")
    assert einbau_retter.retten(programm, daten) is True
    assert (programm / "a.py").read_text(encoding="utf-8") == "x = 1\n" and not (programm / "neu.py").exists()
    assert not (daten / "einbau-laeuft.json").exists()
    assert einbau_retter.retten(programm, daten) is False


def test_retter_laeuft_vor_den_eigenen_modulen():
    import watson_studio
    quelle = inspect.getsource(watson_studio)
    assert quelle.index("einbau_retter.retten") < quelle.index("import tatpruefung")
    assert "import" in inspect.getsource(__import__("einbau_retter")) and \
        "import pfade" not in inspect.getsource(__import__("einbau_retter"))


def test_uebertragen_kopiert_atomar(tmp_path, monkeypatch):
    quelle = inspect.getsource(werkbank.uebertragen)
    assert "os.replace" in quelle or "_atomar" in quelle


# ---- Wichtig 3: Sperre ----
def test_zweiter_einbau_gleichzeitig_wird_abgewiesen(umgebung):
    umgebung["aenderung"] = {"waechter.py": "y = 1\n", "tests/test_w.py": "def test_w():\n    pass\n"}
    umgebung["gruppen"] = umgebung["gruppen"][:1]
    sv.nachtlauf()
    nr = next(x for x in sv.liste() if x["status"] == "wartet_auf_ja")["nr"]
    with sv._einbau_sperre:
        r = sv.erlauben(nr)
    assert "läuft schon" in r.get("error", "")


# ---- Wichtig 4: veraltete Stände nicht überschreiben ----
def test_erlauben_nach_spaeterer_aenderung_ist_veraltet(umgebung):
    umgebung["aenderung"] = {"waechter.py": "y = 1\n", "a.py": "x = 5\n", "tests/test_w.py": "def test_w():\n    pass\n"}
    sv.nachtlauf()
    nr = next(x for x in sv.liste() if x["status"] == "wartet_auf_ja")["nr"]
    (umgebung["programm"] / "a.py").write_text("x = 77\n", encoding="utf-8")     # Werkstatt hat inzwischen geändert
    r = sv.erlauben(nr)
    assert "inzwischen" in r.get("error", "")
    assert (umgebung["programm"] / "a.py").read_text(encoding="utf-8") == "x = 77\n"


def test_rueckgaengig_nach_spaeterer_aenderung_verweigert(umgebung):
    sv.nachtlauf()
    nr = next(x for x in sv.liste() if x["status"] == "eingebaut")["nr"]
    (umgebung["programm"] / "a.py").write_text("x = 3\n", encoding="utf-8")
    assert "inzwischen" in sv.rueckgaengig(nr).get("error", "")
    assert (umgebung["programm"] / "a.py").read_text(encoding="utf-8") == "x = 3\n"


# ---- Wichtig 5: Rückgängig auch in der Werkstatt-Kopie ----
def test_rueckgaengig_auch_in_der_werkstatt(umgebung, werkstatt):
    umgebung["gruppen"] = umgebung["gruppen"][:1]
    sv.nachtlauf()
    nr = next(x for x in sv.liste() if x["status"] == "eingebaut")["nr"]
    assert sv.rueckgaengig(nr)["ok"] is True
    assert (werkstatt / "studio" / "a.py").read_text(encoding="utf-8").replace("\r\n", "\n") == "x = 1\n"
    assert _git(werkstatt, "status", "--porcelain") == ""


# ---- Wichtig 6: Prüfungen nicht aufweichen ----
FREI = [{"urteil": True, "schutz": False, "aussen": False}] * 2


def _a(*d):
    return [{"datei": x, "art": "geaendert", "zeilen": 1} for x in d]


def test_jede_conftest_ist_geschuetzt():
    assert schutz.einstufen(_a("tests/js/conftest.py"), "+x\n", FREI)["frag_nutzer"] is True
    assert schutz.einstufen(_a("conftest.py"), "+x\n", FREI)["frag_nutzer"] is True


def test_verdrahtung_der_pruefung_ist_geschuetzt():
    patch = "+++ b/watson_studio.py\n-    probestart=wartung._probestart, melden=lambda d: None,\n+    probestart=lambda d: (True, ''),\n"
    assert schutz.einstufen(_a("watson_studio.py"), patch, FREI)["frag_nutzer"] is True
    assert schutz.einstufen(_a("claude_code.py"), "+++ b/claude_code.py\n-ENTFERNEN = (1,)\n+ENTFERNEN = ()\n",
                            FREI)["frag_nutzer"] is True


def test_null_tests_sind_nicht_gruen(tmp_path):
    (tmp_path / "tests").mkdir()
    (tmp_path / "a.py").write_text("x = 1\n", encoding="utf-8")
    assert gesundheit.pruefen(tmp_path)["ok"] is False


def test_weniger_tests_als_vorher_abgelehnt(umgebung):
    weniger = dict(GESUND, tests={"bestanden": 0, "fehlgeschlagen": 0, "ausgabe": ""})
    umgebung["gesund"] = [dict(GESUND, tests={"bestanden": 5, "fehlgeschlagen": 0, "ausgabe": ""}), weniger]
    umgebung["gruppen"] = umgebung["gruppen"][:1]
    sv.H["fehler_gruppen"] = lambda: umgebung["gruppen"]
    sv._bearbeiten(sv._aufgaben(sv._laden())[0])
    e = _letzter()
    assert e["status"] == "abgelehnt" and "Tests" in e["grund"]


def test_unbekannte_datei_in_der_werkbank_abgelehnt(umgebung):
    umgebung["aenderung"] = {"a.py": "x = 2\n", "tests/test_n.py": "def test_n():\n    pass\n",
                             "pytest.ini": "[pytest]\naddopts = -k nichts\n"}
    umgebung["gruppen"] = umgebung["gruppen"][:1]
    sv._bearbeiten(sv._aufgaben(sv._laden())[0])
    e = _letzter()
    assert e["status"] == "abgelehnt" and "pytest.ini" in e["grund"]


def test_tests_laufen_mit_eigenem_datenordner(tmp_path):
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_d.py").write_text(
        "import os\n\ndef test_d():\n    assert os.environ.get('WATSON_DATEN')\n", encoding="utf-8")
    assert gesundheit.pruefen(tmp_path)["ok"] is True


def test_installiert_txt_kommt_nicht_in_die_werkbank(tmp_path):
    p = tmp_path / "p"
    p.mkdir()
    (p / "installiert.txt").write_text("1", encoding="utf-8")
    (p / "a.py").write_text("x = 1\n", encoding="utf-8")
    w = werkbank.anlegen(p, tmp_path / "w")
    assert not (w / "installiert.txt").exists()


# ---- Wichtig 7: Schutz in allen Dateien ----
def test_fingerabdruck_pruefung_entfernen_fragt():
    patch = "+++ b/handy.py\n-            if aktion == \"selbst_erlauben\" and not self._erhoeht():\n"
    assert schutz.einstufen(_a("handy.py"), patch, FREI)["frag_nutzer"] is True


def test_waechter_aus_in_anderer_datei_fragt():
    patch = "+++ b/watson_studio.py\n-    waechter_einrichten(load_config())\n"
    assert schutz.einstufen(_a("watson_studio.py"), patch, FREI)["frag_nutzer"] is True


def test_hochladen_fragt():
    for z in ['+    subprocess.run(["git", "push"])\n', "+    requests.post(url, data=x)\n"]:
        assert schutz.einstufen(_a("x.py"), "+++ b/x.py\n" + z, FREI)["frag_nutzer"] is True, z


# ---- Wichtig 9: Anmelde-/Grenz-Fehler zählen nicht als Versuch und werden gemeldet ----
def test_abo_grenze_verbraucht_keine_versuche(umgebung):
    umgebung["bau_ergebnis"] = {"ok": False, "text": "", "grund": "Grenze deines Claude-Abos erreicht"}
    for _ in range(4):
        sv.nachtlauf()
    assert sv._laden()["versuche"].get("a.py:ValueError", 0) == 0


def test_grund_nicht_bei_jedem_wort_mit_rate():
    assert "Grenze" not in programmierer._grund("could not generate output")
    assert "Grenze" in programmierer._grund("Claude AI usage limit reached")


def test_morgenbericht_sagt_wenn_nicht_gearbeitet(umgebung):
    import herzschlag
    umgebung["bau_ergebnis"] = {"ok": False, "text": "", "grund": "Claude Code ist nicht angemeldet"}
    sv.nachtlauf()
    text = " ".join(b["text"] for b in herzschlag.pruef_selbstverbesserung({}))
    assert "nicht angemeldet" in text


# ---- Wichtig 10: Beobachtungen nach Ort zählen ----
def test_beobachtungen_ein_schluessel_pro_ort(umgebung):
    umgebung["gruppen"] = []
    zeilen = [json.dumps({"zeit": __import__("time").strftime("%Y-%m-%d %H:%M:%S"), "ort": "Leere Antwort",
                          "fehler": f"Frage {i}"}) for i in range(5)]
    (umgebung["daten"] / "fehler.jsonl").write_text("\n".join(zeilen), encoding="utf-8")
    aufgaben = [a for a in sv._aufgaben(sv._laden()) if a["art"] == "reparatur" and "Leere" in a["titel"]]
    assert len(aufgaben) == 1 and aufgaben[0]["schluessel"] == "beobachtung:Leere Antwort"


# ---- Wichtig 11: ohne node keine ungeprüften html/js-Änderungen; .js-Dateien prüfen ----
def test_js_dateien_werden_geprueft(tmp_path):
    if not __import__("shutil").which("node"):
        pytest.skip("node fehlt")
    (tmp_path / "i18n.js").write_text("let = ;", encoding="utf-8")
    assert gesundheit.pruefen(tmp_path)["js"]


def test_ohne_node_keine_html_aenderung(umgebung, monkeypatch):
    umgebung["aenderung"] = {"seite.html": "<script>x</script>", "tests/test_n.py": "def test_n():\n    pass\n"}
    umgebung["gesund"] = [dict(GESUND, js_geprueft=False)]
    umgebung["gruppen"] = umgebung["gruppen"][:1]
    sv._bearbeiten(sv._aufgaben(sv._laden())[0])
    e = _letzter()
    assert e["status"] == "abgelehnt" and "JavaScript" in e["grund"]


# ---- Wichtig 12: Werkstatt nur die eigenen Dateien zurücksetzen ----
def test_werkstatt_rot_setzt_nur_eigene_dateien_zurueck(umgebung, werkstatt):
    umgebung["gruppen"] = umgebung["gruppen"][:1]
    echt = sv.H["gesundheit"]
    sv.H["gesundheit"] = lambda ordner, timeout=600: (dict(GESUND, ok=False) if str(ordner).endswith("studio") else echt(ordner))
    quelle = inspect.getsource(sv.werkstatt_uebernehmen)
    assert "clean -fdq" not in quelle and 'checkout", "--", "."' not in quelle
    sv.nachtlauf()
    e = next(x for x in sv.liste() if x["status"] == "eingebaut")
    assert e["werkstatt"] == "liegt_bereit"
    assert _git(werkstatt, "status", "--porcelain") == ""


# ---- Aus dem echten Probelauf: zweiter Ratgeber probiert alle starken Gehirne ----
def test_zweiter_ratgeber_probiert_alle_starken_gehirne(monkeypatch):
    gefragt = []

    def gratis(messages, modelle):
        gefragt.append(list(modelle)); return JA, modelle[-1]
    monkeypatch.setattr(programmierer, "H", {"gratis_frage": gratis, "stark": ["a", "b", "c"],
                                             "chatgpt_bereit": lambda: False})
    monkeypatch.setattr(programmierer.claude_code, "finden", lambda: None)
    liste = programmierer.ratgeber_liste()
    liste[0]([{"role": "user", "content": "x"}])
    assert gefragt[0] == ["a", "b", "c"]


def test_protokoll_und_datenbank_vom_probelauf_sind_kein_grund_zur_ablehnung(tmp_path):
    import werkbank
    (tmp_path / "a.py").write_text("x = 1\n", encoding="utf-8")
    for n in ("protokoll.log", "handy_sicherheit.log", "watson.db", "watson.db-shm", "watson.db-wal"):
        (tmp_path / n).write_text("", encoding="utf-8")
    assert werkbank.unbekannte(tmp_path) == []
    (tmp_path / "pytest.ini").write_text("[pytest]\n", encoding="utf-8")
    assert werkbank.unbekannte(tmp_path) == ["pytest.ini"]

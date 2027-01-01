"""Selbst-Verbesserung: Nachtlauf, Einbau, Rückgängig – alles mit nachgemachtem Claude und nachgemachten Ratgebern."""
import json

import pytest

import selbstverbesserung as sv

GESUND = {"ok": True, "tests": {"bestanden": 1, "fehlgeschlagen": 0, "ausgabe": ""}, "pyflakes": [], "js": []}
KRANK = {"ok": False, "tests": {"bestanden": 0, "fehlgeschlagen": 1, "ausgabe": "FAILED"}, "pyflakes": [], "js": []}
JA = "URTEIL: JA\nSCHUTZ: NEIN\nAUSSEN: NEIN\nBEGRÜNDUNG: gut"
NEIN = "URTEIL: NEIN\nSCHUTZ: NEIN\nAUSSEN: NEIN\nBEGRÜNDUNG: falsch"


def _schreiben(werkbank, dateien):
    for rel, inhalt in dateien.items():
        (werkbank / rel).parent.mkdir(parents=True, exist_ok=True)
        (werkbank / rel).write_text(inhalt, encoding="utf-8")


@pytest.fixture
def umgebung(tmp_path):
    programm, daten = tmp_path / "programm", tmp_path / "daten"
    (programm / "tests").mkdir(parents=True)
    daten.mkdir()
    (programm / "a.py").write_text("x = 1\n", encoding="utf-8")
    (programm / "tests" / "test_a.py").write_text("def test_a():\n    pass\n", encoding="utf-8")
    u = {"programm": programm, "daten": daten, "bau_aufrufe": [], "gemeldet": [],
         "aenderung": {"a.py": "x = 2\n", "tests/test_neu.py": "def test_neu():\n    pass\n"},
         "bau_ergebnis": {"ok": True, "text": "ERKLÄRUNG FÜR DEN NUTZER: Absturz behoben.", "grund": ""},
         "gesund": [GESUND], "probe": (True, ""), "urteile": [JA, JA, JA],
         "gruppen": [{"datei": str(programm / "a.py"), "zeile": 1, "fehler": "ValueError: kaputt", "ablauf": "...",
                      "anzahl": 2}]}

    def bauen(werkbank, auftrag, art, **kw):
        u["bau_aufrufe"].append((auftrag, art))
        if u["bau_ergebnis"]["ok"]:
            _schreiben(werkbank, u["aenderung"])
        return u["bau_ergebnis"]

    def gesundheit(ordner, timeout=600):
        return u["gesund"][0] if len(u["gesund"]) == 1 else u["gesund"].pop(0)

    sv.init(programm=programm, daten=daten, bauen=bauen, gesundheit=gesundheit,
            probestart=lambda datei: u["probe"], melden=lambda d: u["gemeldet"].append(d),
            ratgeber=lambda w: [lambda m, t=t: (t, f"r{i}") for i, t in enumerate(u["urteile"])],
            massstab=lambda: "Die Bibel ist der Maßstab.", fehler_gruppen=lambda: u["gruppen"],
            wuensche_datei=daten / "werkstatt-wuensche.md", fehler_datei=daten / "fehler.jsonl",
            werkstatt=lambda: None, alltag=lambda ordner: [])
    return u


def _letzter():
    return sv.liste()[0]


def test_reparatur_wird_eingebaut(umgebung):
    r = sv.nachtlauf()
    e = _letzter()
    assert e["status"] == "eingebaut", e
    assert (umgebung["programm"] / "a.py").read_text(encoding="utf-8") == "x = 2\n"
    assert (umgebung["daten"] / "selbstverbessert" / f"{e['nr']}.patch").exists()
    assert e["erklaerung"] == "Absturz behoben." and r["gemacht"]
    assert "ValueError: kaputt" in umgebung["bau_aufrufe"][0][0]


def test_ohne_test_keine_reparatur(umgebung):
    umgebung["aenderung"] = {"a.py": "x = 2\n"}
    sv.nachtlauf()
    e = _letzter()
    assert e["status"] == "abgelehnt" and "Test" in e["grund"]
    assert (umgebung["programm"] / "a.py").read_text(encoding="utf-8") == "x = 1\n"


def test_rote_tests_nicht_eingebaut(umgebung):
    umgebung["gesund"] = [KRANK]
    sv.nachtlauf()
    assert _letzter()["status"] == "abgelehnt"
    assert (umgebung["programm"] / "a.py").read_text(encoding="utf-8") == "x = 1\n"


def test_ein_nein_reicht_und_der_grund_steht_da(umgebung):
    umgebung["urteile"] = [JA, JA, NEIN]
    sv.nachtlauf()
    e = _letzter()
    assert e["status"] == "abgelehnt" and "2 von 3" in e["grund"] and "sagt Nein" in e["grund"]
    assert (umgebung["programm"] / "a.py").read_text(encoding="utf-8") == "x = 1\n"


def test_schutz_wartet_auf_ja_und_erlauben(umgebung):
    umgebung["aenderung"] = {"waechter.py": "y = 1\n", "tests/test_w.py": "def test_w():\n    pass\n"}
    sv.nachtlauf()
    e = _letzter()
    assert e["status"] == "wartet_auf_ja" and e["gruende"]
    assert not (umgebung["programm"] / "waechter.py").exists()
    assert any(m.get("art") == "frage" for m in umgebung["gemeldet"])
    assert sv.erlauben(e["nr"])["ok"] is True
    assert _letzter()["status"] == "eingebaut" and (umgebung["programm"] / "waechter.py").exists()


def test_probestart_kaputt_zurueck(umgebung):
    umgebung["probe"] = (False, "ImportError")
    sv.nachtlauf()
    assert _letzter()["status"] == "zurueckgenommen"
    assert (umgebung["programm"] / "a.py").read_text(encoding="utf-8") == "x = 1\n"
    assert not (umgebung["programm"] / "tests" / "test_neu.py").exists()


def test_rueckgaengig(umgebung):
    sv.nachtlauf()
    nr = _letzter()["nr"]
    assert sv.rueckgaengig(nr)["ok"] is True
    assert _letzter()["status"] == "rueckgaengig"
    assert (umgebung["programm"] / "a.py").read_text(encoding="utf-8") == "x = 1\n"


def test_abo_grenze_nichts_halbes(umgebung):
    umgebung["bau_ergebnis"] = {"ok": False, "text": "", "grund": "Grenze deines Claude-Abos erreicht"}
    r = sv.nachtlauf()
    assert "Grenze" in (r["grund"] or "")
    assert len(umgebung["bau_aufrufe"]) == 1                         # danach nicht weiterprobieren
    assert all(e["status"] != "eingebaut" for e in sv.liste())
    assert (umgebung["programm"] / "a.py").read_text(encoding="utf-8") == "x = 1\n"


def test_abbruch_waehrend_einbau(umgebung):
    p, d = umgebung["programm"], umgebung["daten"]
    sicherung = d / "selbstverbessert" / "sicherung" / "9"
    sicherung.mkdir(parents=True)
    (sicherung / "a.py").write_text("x = 1\n", encoding="utf-8")
    (sicherung / "_neu_hinzugekommen.json").write_text('["neu.py"]', encoding="utf-8")
    (p / "a.py").write_text("x = 99\n", encoding="utf-8")            # halb kopiert
    (p / "neu.py").write_text("z = 1\n", encoding="utf-8")
    (d / "einbau-laeuft.json").write_text(json.dumps({"nr": 9, "dateien": ["a.py", "neu.py"],
                                                      "sicherung": str(sicherung)}), encoding="utf-8")
    assert sv.aufraeumen_nach_start() is True
    assert (p / "a.py").read_text(encoding="utf-8") == "x = 1\n" and not (p / "neu.py").exists()
    assert not (d / "einbau-laeuft.json").exists()
    assert sv.aufraeumen_nach_start() is False


def test_drei_versuche_dann_schluss(umgebung):
    umgebung["gesund"] = [KRANK]
    for _ in range(4):
        sv.nachtlauf()
    reparaturen = [a for a in umgebung["bau_aufrufe"] if a[0].startswith("Dieser Fehler")]
    assert len(reparaturen) == 3


def test_groessengrenze(umgebung):
    umgebung["aenderung"] = {f"d{i}.py": "x = 1\n" for i in range(7)}
    umgebung["aenderung"]["tests/test_n.py"] = "def test_n():\n    pass\n"
    sv.nachtlauf()
    e = _letzter()
    assert e["status"] == "abgelehnt" and "groß" in e["grund"]


def test_wunsch_wird_verbesserung_und_abgehakt(umgebung):
    umgebung["gruppen"] = []
    (umgebung["daten"] / "werkstatt-wuensche.md").write_text(
        "# Wünsche\n\n- [ ] 18.12.2026 10:00: Zeig die Uhrzeit im Handy-Kopf\n", encoding="utf-8")
    sv.nachtlauf()
    e = _letzter()
    assert e["art"] == "verbesserung" and e["status"] == "eingebaut"
    assert "Uhrzeit" in umgebung["bau_aufrufe"][0][0]
    assert "- [x]" in (umgebung["daten"] / "werkstatt-wuensche.md").read_text(encoding="utf-8")


# ---------- Werkstatt-Kopie (Git, nur lokal) ----------
import subprocess


def _git(ordner, *args):
    return subprocess.run(["git", *args], cwd=ordner, capture_output=True, text=True, check=True).stdout


@pytest.fixture
def werkstatt(umgebung, tmp_path):
    w = tmp_path / "werkstatt"
    (w / "studio" / "tests").mkdir(parents=True)
    (w / "studio" / "a.py").write_text("x = 1\n", encoding="utf-8")
    (w / "studio" / "tests" / "test_a.py").write_text("def test_a():\n    pass\n", encoding="utf-8")
    _git(w, "init", "-q", "-b", "main")
    _git(w, "-c", "user.name=t", "-c", "user.email=t@t", "add", "-A")
    _git(w, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "start")
    sv.H["werkstatt"] = lambda: w
    sv.H["git_name"] = ["-c", "user.name=Walter", "-c", "user.email=walter@localhost"]
    return w


def test_sauber_wird_committet(umgebung, werkstatt):
    umgebung["gruppen"] = umgebung["gruppen"][:1]
    sv.nachtlauf()
    e = next(x for x in sv.liste() if x["status"] == "eingebaut")
    assert e["werkstatt"] == "uebernommen"
    assert (werkstatt / "studio" / "a.py").read_text(encoding="utf-8") == "x = 2\n"
    assert (werkstatt / "studio" / "tests" / "test_neu.py").exists()
    assert "Walter:" in _git(werkstatt, "log", "-1", "--format=%s")
    assert _git(werkstatt, "status", "--porcelain") == ""


def test_unsauber_liegt_bereit(umgebung, werkstatt):
    (werkstatt / "studio" / "b.py").write_text("ungespeichert\n", encoding="utf-8")
    sv.nachtlauf()
    e = next(x for x in sv.liste() if x["status"] == "eingebaut")
    assert e["werkstatt"] == "liegt_bereit"
    assert (werkstatt / "studio" / "a.py").read_text(encoding="utf-8") == "x = 1\n"
    assert _git(werkstatt, "log", "--format=%s") .count("\n") == 1          # nichts committet
    assert sv.liegende_patches()


def test_ohne_werkstatt(umgebung):
    sv.nachtlauf()
    e = next(x for x in sv.liste() if x["status"] == "eingebaut")
    assert e["werkstatt"] == "keine_werkstatt"

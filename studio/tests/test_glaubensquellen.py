"""Christliche Quellen zuerst, nie Wikipedia (27.12.2026, Wunsch des Nutzers)."""
import json
from pathlib import Path

import pytest

import bibel_warum
import glaubensquellen as g
import suche
import wachstum


@pytest.fixture
def notiz(tmp_path, monkeypatch):
    p = tmp_path / "ueber-glaube.md"
    p.write_text("# Glaube\n\n- Max Muster: muster.org, muster.de\n- Eva Beispiel\n- kein Name, sondern ein Satz. Und noch einer\n", encoding="utf-8")
    monkeypatch.setattr(g, "NOTIZ", p)
    return p


def test_wiki_gesperrt():
    for u in ("https://de.wikipedia.org/wiki/X", "https://de.m.wikipedia.org/x", "https://www.wikiwand.com/de/X", "https://dewiki.de/X"):
        assert g.ist_wiki(u) and suche.gesperrt(u)
        out = []
        wachstum._treffer_aufnehmen(out, "t", u, 5)
        assert not out
    assert not g.ist_wiki("https://www.derekprince.com/x?ref=wikipedia")


def test_lehrer_und_glaubensfrage(notiz, monkeypatch):
    assert g.lehrer() == {"Max Muster": ["muster.org", "muster.de"], "Eva Beispiel": []}
    assert g.genannt("Was lehrt max muster über Heilung?") == ["Max Muster"]
    assert g.ist_glaube("Gaben des Heiligen Geistes") and g.ist_glaube("Eva Beispiel Vortrag")
    assert not g.ist_glaube("Preis Waschmaschine") and not g.ist_glaube("Bibliothek Öffnungszeiten")
    monkeypatch.setattr(g, "NOTIZ", None); monkeypatch.setattr(g, "AKTIV", lambda: False)
    assert not g.ist_glaube("Bibel")                      # wer Religion nicht eingestellt hat, sucht wie bisher


def test_reihenfolge_und_fremde_treffer_weg(notiz, monkeypatch):
    fragen = []

    def ddg(q, n):
        fragen.append(q)
        return [("fremd", "https://fremd.de/a"), ("M", "https://www.muster.org/heilung")] if "site:muster.org" in q else [("B", "https://www.bibleserver.com/x")]
    monkeypatch.setattr(wachstum, "_ddg", ddg)
    monkeypatch.setattr(wachstum, "_ddg_lite", lambda q, n: [])
    monkeypatch.setattr(wachstum, "internet_suchen", lambda q, n: [("W", "https://de.wikipedia.org/wiki/H"), ("R", "https://rest.de/")])
    monkeypatch.setattr(g, "youtube_suchen", lambda q, name="", anzahl=2: [("Predigt", "https://www.youtube.com/watch?v=abcdefghijk")])
    urls = [u for _, u in g.treffer("Max Muster Heilung")]
    assert urls == ["https://www.youtube.com/watch?v=abcdefghijk", "https://www.muster.org/heilung", "https://www.bibleserver.com/x", "https://rest.de/"]
    assert any(q.startswith("Heilung (site:muster.org") for q in fragen)


def test_youtube_nur_mit_namen_und_offizieller_kanal_zuerst(monkeypatch):
    import youtube
    v = lambda i, t, k: {"videoRenderer": {"videoId": i * 11, "title": {"runs": [{"text": t}]}, "ownerText": {"runs": [{"text": k}]}}}
    seite = "<script>var ytInitialData = " + json.dumps({"a": [v("a", "Max Muster hier", "Fan"), v("b", "Etwas", "Fremd"), v("c", "Liebe", "Max Muster - Official")]}) + ";</script>"
    monkeypatch.setattr(youtube, "_holen", lambda *a, **k: seite)
    assert [u[-11:] for _, u in g.youtube_suchen("x", "Max Muster")] == ["c" * 11, "a" * 11]


def test_warum_ohne_wikipedia(tmp_path, monkeypatch):
    zitat = "Die Juden hatten damals keinen Umgang mit den Samaritern"
    p = {"satz": "S", "zitat": zitat}
    gut, weg = bibel_warum._pruefen([dict(p, url="https://de.wikipedia.org/wiki/S"), dict(p, url="https://museum.de/s")], lambda u: zitat)
    assert [x["url"] for x in gut] == ["https://museum.de/s"] and weg == 1
    d = tmp_path / "w.json"
    d.write_text(json.dumps({"JOH 4:9": {"fertig": True, "punkte": [{"satz": "S", "url": "https://en.wikipedia.org/wiki/S"}]}}), encoding="utf-8")
    monkeypatch.setattr(bibel_warum, "DATEI", d)
    assert bibel_warum.stand("JOH", 4, 9, "menge") == {}


def test_bing_unsinn_fliegt_raus():
    t = [("DAN Europe", "https://www.daneurope.org/de/"), ("Dan Mohler über Liebe", "https://x.org/1"), ("x", "https://y.org/dan-mohler")]
    assert wachstum._passend("Dan Mohler Liebe", t) == t[1:]
    assert wachstum._passend("Watson", [("Watson hier", "https://z.de")])


def test_ohne_suchmaschine_predigten_aus_der_notiz(notiz, monkeypatch):
    monkeypatch.setattr(g, "_auf_seiten", lambda *a: [])
    monkeypatch.setattr(wachstum, "internet_suchen", lambda q, n: [])
    monkeypatch.setattr(g, "youtube_suchen", lambda q, name="", anzahl=2: [(name, "https://www.youtube.com/watch?v=" + name[:3])])
    assert [t for t, _ in g.treffer("Gaben des Heiligen Geistes")] == ["Max Muster", "Eva Beispiel"]


def test_belege_ohne_wikipedia():
    fakten = json.loads((Path(g.__file__).parent / "bibel" / "geschichte.json").read_text(encoding="utf-8"))["fakten"]
    assert not [f["titel"] for f in fakten if g.ist_wiki(f.get("link"))]


def test_stichworte_aus_der_frage():
    assert g.stichworte("Was sagt Dan Mohler über die Liebe?") == "Dan Mohler Liebe"
    assert g.stichworte("Was ist das?") == "Was ist das?"


def test_waechter_laesst_gott_stehen_und_schuetzt_menschen(monkeypatch):
    import waechter
    monkeypatch.setattr(waechter, "_modell_personen", lambda t: [])
    namen = ["God", "Jesus Christ", "Christ Jesus", "Holy Spirit", "Jesus Moreno", "Erika Beispiel"]
    werte = {f.wert for f in waechter.finde("God, Jesus Christ, Christ Jesus, Holy Spirit; Jesus Moreno; Erika Beispiel", waechter.Sitzung("test"), namen)}
    assert "Jesus Moreno" in werte and "Erika Beispiel" in werte
    assert not werte & {"God", "Jesus Christ", "Christ Jesus", "Holy Spirit", "Jesus", "Christ"}


def test_claude_fuer_texte_nur_wenn_angemeldet_und_nicht_in_pause(monkeypatch):
    import time
    import claude_code
    monkeypatch.setattr(claude_code, "finden", lambda: "claude")
    assert claude_code.fuer_texte({"claude_code_an": False})
    assert not claude_code.fuer_texte({"claude_code_status": "anmelden"})
    assert not claude_code.fuer_texte({"claude_code_pause_bis": time.time() + 99})

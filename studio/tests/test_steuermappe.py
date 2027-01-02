"""Steuer-Tresor (02.01.2027): Papiere verschlüsselt ablegen, sagen was fehlt, alles als Mappe. Alles erfunden."""
import io
import zipfile

import pytest

import finanzen as f
import sicherung
import steuermappe as s
from test_finanzen import HEUTE, KOPF, ordner, zeile  # noqa: F401
from test_kontoauszug import pdf

PNG = b"\x89PNG\r\n\x1a\n" + b"bild" * 20


def papier(*zeilen):
    return pdf([[(50, 60 + 20 * i, z) for i, z in enumerate(zeilen)]])


@pytest.fixture(autouse=True)
def tresor(tmp_path, monkeypatch):
    monkeypatch.setattr(s, "ORDNER", tmp_path / "steuer-tresor")


def thema(x, tid):
    return next(t for t in x["themen"] if t["id"] == tid)


def test_erkennt_papier_und_jahr(ordner):
    r = s.ablegen("scan.pdf", papier("Ausdruck der elektronischen Lohnsteuerbescheinigung für 2025"), "2026", "", HEUTE)
    assert (r["thema"], r["jahr"], r["erkannt"]) == ("lohn", "2025", True)
    assert s.ablegen("b.pdf", papier("Zuwendungsbestätigung", "Spende"), "2026", "", HEUTE)["thema"] == "spenden"
    assert s.ablegen("c.pdf", papier("Irgendwas"), "2026", "", HEUTE)["thema"] == "sonstiges"


def test_gewaehltes_fach_gilt(ordner):
    r = s.ablegen("x.pdf", papier("Lohnsteuerbescheinigung für 2025"), "2026", "haus", HEUTE)
    assert (r["thema"], r["jahr"]) == ("haus", "2026")


def test_verschluesselt_und_nicht_in_der_cloud(ordner, tmp_path):
    roh = papier("Lohnsteuerbescheinigung GEHEIMWORT")
    r = s.ablegen("Lohn Geheimname.pdf", roh, "2026", "", HEUTE)
    for p in s.ORDNER.rglob("*"):
        assert b"%PDF" not in p.read_bytes() and b"Geheimname" not in p.read_bytes() and "Geheimname" not in p.name
    assert s.holen(r["id"])["inhalt"] == roh
    assert s.ORDNER.name in sicherung.SKIP_DIRS


def test_zweimal_dasselbe_liegt_nur_einmal(ordner):
    a = s.ablegen("a.png", PNG, "2026", "arzt", HEUTE)
    assert s.ablegen("b.png", PNG, "2026", "arzt", HEUTE) == {**a, "schon_da": True}
    assert thema(s.stand("2026", HEUTE), "arzt")["papiere"][0]["name"] == "a.png"


@pytest.mark.parametrize("roh", [b"", b"MZ\x90programm", b"<html><script>"])
def test_nur_pdf_und_bilder(ordner, roh):
    with pytest.raises(ValueError, match="PDF"):
        s.ablegen("x.pdf", roh, "2026", "", HEUTE)


def test_sagt_was_fehlt(ordner):
    f.einlesen("u.csv", (KOPF + zeile("01.06.26", "Brot fuer die Welt", "-50,00", "Spende") + zeile("02.06.26", "Beispiel GmbH", "2.000,00", "Gehalt")).encode("utf-8-sig"))
    x = s.stand("2026", HEUTE)
    assert thema(x, "spenden")["status"] == "fehlt" and "Brot fuer die Welt" in thema(x, "spenden")["hinweis"]
    assert thema(x, "lohn")["status"] == "fehlt" and thema(x, "handwerker")["status"] == "vielleicht"
    offen = x["fehlt"]
    s.ablegen("x.png", PNG, "2026", "spenden", HEUTE)
    s.egal("2026", "lohn", True)
    x = s.stand("2026", HEUTE)
    assert thema(x, "spenden")["status"] == "da" and thema(x, "lohn")["status"] == "egal" and x["fehlt"] == offen - 2
    assert thema(s.stand("2025", HEUTE), "lohn")["status"] != "egal"


def test_verschieben_und_loeschen(ordner):
    r = s.ablegen("x.png", PNG, "2026", "sonstiges", HEUTE)
    s.verschieben(r["id"], "2025", "arzt")
    assert thema(s.stand("2025", HEUTE), "arzt")["papiere"][0]["id"] == r["id"]
    s.loeschen(r["id"])
    assert not thema(s.stand("2025", HEUTE), "arzt")["papiere"] and len(list(s.ORDNER.glob("*.dat"))) == 1       # nur das Verzeichnis
    with pytest.raises(ValueError):
        s.holen(r["id"])


def test_mappe_per_knopfdruck(ordner):
    f.einlesen("u.csv", (KOPF + zeile("01.06.26", "Brot fuer die Welt", "-50,00", "Spende")).encode("utf-8-sig"))
    s.ablegen("../../böse.png", PNG, "2026", "spenden", HEUTE)
    s.ablegen("böse.png", PNG + b"2", "2026", "spenden", HEUTE)
    s.ablegen("alt.png", PNG + b"3", "2025", "spenden", HEUTE)
    m = s.mappe("2026", HEUTE)
    z = zipfile.ZipFile(io.BytesIO(m["inhalt"]))
    n = z.namelist()
    assert m["name"] == "Steuer-2026.zip" and len([x for x in n if "Spenden" in x and x.endswith(".png")]) == 2
    assert not any(".." in x or x.startswith("/") for x in n)
    t = z.read("Inhalt.txt").decode("utf-8-sig")
    assert "50,00 €" in t and "Fehlt noch" in t and "Lohn" in t
    assert "Brot fuer die Welt" in z.read("Spenden-2026.csv").decode("utf-8-sig")


def test_alles_aus_finanzen_loeschen_laesst_den_tresor(ordner):
    r = s.ablegen("x.png", PNG, "2026", "arzt", HEUTE)
    f.loeschen()
    assert s.holen(r["id"])["inhalt"] == PNG


@pytest.mark.parametrize("angemeldet", [True, False])
def test_ueber_das_handy_nur_angemeldet(ordner, monkeypatch, angemeldet):
    import json
    import threading
    import urllib.error
    import urllib.request
    from http.server import ThreadingHTTPServer
    import handy
    import watson_studio as ws
    klasse = next(k for k in vars(handy).values() if isinstance(k, type) and hasattr(k, "_steuer_datei"))
    monkeypatch.setattr(klasse, "_angemeldet", lambda self: angemeldet)
    monkeypatch.setitem(handy.H, "api", ws.Api())
    srv = ThreadingHTTPServer(("127.0.0.1", 0), klasse)
    threading.Thread(target=srv.serve_forever, daemon=True).start()

    def ruf(weg, daten=None):
        try:
            with urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{srv.server_port}/api/handy/{weg}", daten, {"Content-Type": "application/json"}), timeout=10) as r:
                return r.status, r.read(), dict(r.headers)
        except urllib.error.HTTPError as e:
            return e.code, b"", {}
    try:
        a = ruf("steuer_datei?name=B%C3%B6se%20Rechnung.png&jahr=2026&thema=arzt", PNG)
        if not angemeldet:
            assert a[0] == 401 and not s.ORDNER.exists() and ruf("steuer?jahr=2026")[0] == 401
            return
        pid = json.loads(a[1])["id"]
        b = ruf("steuer?id=" + pid)
        assert (b[0], b[1], b[2]["Content-Type"]) == (200, PNG, "image/png") and b[2]["Cache-Control"] == "no-store"
        c = ruf("steuer?jahr=2026")
        assert c[1][:2] == b"PK" and "attachment" in c[2]["Content-Disposition"] and ruf("steuer?id=../../x")[0] == 404
        assert json.loads(ruf("finanzen", b'{"was":"steuer","jahr":"2026"}')[1])["anzahl"] == 1
    finally:
        srv.shutdown(); srv.server_close()

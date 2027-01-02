"""Papierkorb: nichts aus Finanzen ist nach einem falschen Tipp sofort weg."""
import datetime

import pytest

import finanzen as f
from test_finanzen import KOPF, zeile

HEUTE = datetime.date(2026, 12, 27)


@pytest.fixture
def da(tmp_path, monkeypatch):
    monkeypatch.setattr(f, "DATEI", tmp_path / "finanzen.dat")
    f.einlesen("u.csv", (KOPF + zeile("20.12.26", "REWE Markt", "-10,00", "Einkauf") + zeile("21.12.26", "Muster", "-20,00", "x")).encode("utf-8"))
    return tmp_path


def test_alles_geloescht_und_zurueckgeholt(da):
    vorher = f._laden()
    f.loeschen()
    s = f.stand(None, HEUTE)
    assert s["leer"] and s["kopien"][0]["art"] == "geloescht" and s["kopien"][0]["buchungen"] == 2
    f.kopie_holen(s["kopien"][0]["id"])
    assert f._laden() == vorher


def test_umsaetze_geloescht_und_zurueckgeholt(da):
    f.loeschen("umsaetze")
    f.kopie_holen(f.kopien()[0]["id"])
    assert len(f._laden()["buchungen"]) == 2


def test_zurueckholen_wirft_den_jetzigen_stand_nicht_weg(da):
    f.loeschen("umsaetze", von="2026-12-21", bis="2026-12-21")
    f.kopie_holen(f.kopien()[0]["id"])
    assert sorted(k["buchungen"] for k in f.kopien() if k["art"] == "geloescht") == [1, 2]


def test_jeden_tag_eine_kopie_vor_der_ersten_aenderung(da):
    for _ in range(3):
        f._speichern(f._laden())
    tage = [k for k in f.kopien() if k["art"] == "tag"]
    assert len(tage) == 1 and tage[0]["buchungen"] == 2


def test_nach_30_tagen_ist_eine_kopie_weg(da):
    o = f._kopien_ordner(); o.mkdir(exist_ok=True)
    alt = (datetime.date.today() - datetime.timedelta(31)).isoformat(); jung = (datetime.date.today() - datetime.timedelta(29)).isoformat()
    (o / f"tag_{alt}_120000_5.dat").write_bytes(b"x"); (o / f"tag_{jung}_120000_5.dat").write_bytes(b"x")
    f.stand(None, HEUTE)
    assert not list(o.glob(f"*{alt}*")) and list(o.glob(f"*{jung}*"))


def test_papierkorb_leeren(da):
    f.loeschen()
    f.kopien_leeren()
    assert f.kopien() == [] and not list(f._kopien_ordner().glob("*"))


@pytest.mark.parametrize("name", ["", "../finanzen.dat", "tag_2026-12-01_120000_5.dat", None])
def test_falsche_kopie_wird_abgelehnt(da, name):
    with pytest.raises(ValueError):
        f.kopie_holen(name)
    assert len(f._laden()["buchungen"]) == 2


def test_beschaedigte_kopie_ersetzt_nichts(da):
    f.loeschen("umsaetze", von="2026-12-21", bis="2026-12-21")
    k = f.kopien()[0]["id"]; (f._kopien_ordner() / k).write_bytes(b"kaputt")
    with pytest.raises(ValueError):
        f.kopie_holen(k)
    assert len(f._laden()["buchungen"]) == 1


def test_kopie_ist_verschluesselt(da):
    f.loeschen()
    assert b"REWE" not in (f._kopien_ordner() / f.kopien()[0]["id"]).read_bytes()


def test_loeschen_geht_nur_wenn_die_kopie_gelingt(da, monkeypatch):
    monkeypatch.setattr(f.shutil, "copyfile", lambda *a: (_ for _ in ()).throw(OSError("voll")))
    with pytest.raises(OSError):
        f.loeschen()
    assert f.DATEI.exists()

"""Omega-Bibel nachprüfen: Vorschläge lesen, annehmen (ändert die Datei), ablehnen."""
import shutil

import bibel
import bibel_modern
import omega


def test_antwort_lesen_und_entscheiden(tmp_path, monkeypatch):
    src = bibel.WALTER_ORDNER / "JON.txt"
    if not src.exists():
        return
    ordner = tmp_path / "bm"
    ordner.mkdir()
    shutil.copy(src, ordner / "JON.txt")
    monkeypatch.setattr(bibel, "WALTER_ORDNER", ordner)
    monkeypatch.setattr(omega, "DATEI", tmp_path / "v.json")
    monkeypatch.setattr(bibel_modern, "lesefassung", lambda c: None)
    _, om = omega.pruef_posten("JON", 1)
    alt = om[1]
    v = omega.antwort_lesen("JON", f"1:1 | {alt} NEU | Test\n1:2 | {om[2]} | gleich\nKEINE\nquatsch", {1: om})
    assert list(v) == ["JON 1:1"] and v["JON 1:1"]["alt"] == alt
    omega.hinzufuegen(v)
    l = omega.liste()
    assert l["offen"] == 1 and l["vorschlaege"][0]["stelle"] == "Jona 1,1" and l["vorschlaege"][0]["luther"]
    assert omega.entscheiden("JON 1:1", True, "Mein eigener Vers.")["ok"]
    assert "JON 1:1 Mein eigener Vers." in (ordner / "JON.txt").read_text(encoding="utf-8")
    assert omega.liste()["angenommen"] == 1
    omega.hinzufuegen({"JON 1:1": {"alt": "x", "neu": "y", "grund": "z"}})     # entschieden bleibt entschieden
    assert omega.liste()["offen"] == 0

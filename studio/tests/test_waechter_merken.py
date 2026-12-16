"""Wächter merkt sich die Funde des Namens-Modells pro Text (Tempo, 16.12.2026) – der Schutz bleibt gleich."""
import waechter


class FakeModell:
    def __init__(self):
        self.aufrufe = 0
    def bereit(self):
        return True
    def finde_personen(self, text):
        self.aufrufe += 1
        self.texte = getattr(self, "texte", []) + [text]
        i = text.find("Klaus Becker")
        return [(i, i + 12, "Klaus Becker")] if i >= 0 else []


def test_gleicher_text_wird_nur_einmal_vom_modell_geprueft(monkeypatch):
    import sys
    m = FakeModell()
    monkeypatch.setitem(sys.modules, "waechter_modell", m)
    waechter._MODELL_MERKER.clear()
    a = waechter._modell_personen("Gestern traf ich Klaus Becker im Park.")
    b = waechter._modell_personen("Gestern traf ich Klaus Becker im Park.")
    assert m.aufrufe == 1 and a == b and a[0].wert == "Klaus Becker"
    waechter._modell_personen("Ein ganz anderer Text.")
    assert m.aufrufe == 2


def test_ergebnis_ist_eine_kopie(monkeypatch):
    import sys
    m = FakeModell()
    monkeypatch.setitem(sys.modules, "waechter_modell", m)
    waechter._MODELL_MERKER.clear()
    a = waechter._modell_personen("Hallo Klaus Becker")
    a.clear()
    assert len(waechter._modell_personen("Hallo Klaus Becker")) == 1


def test_merker_bleibt_klein(monkeypatch):
    import sys
    monkeypatch.setitem(sys.modules, "waechter_modell", FakeModell())
    waechter._MODELL_MERKER.clear()
    for i in range(waechter._MERKER_MAX + 50):
        waechter._modell_personen(f"Text Nummer {i}")
    assert len(waechter._MODELL_MERKER) == waechter._MERKER_MAX


def test_nur_geaenderte_absaetze_werden_neu_geprueft(monkeypatch):
    import sys
    m = FakeModell()
    monkeypatch.setitem(sys.modules, "waechter_modell", m)
    waechter._MODELL_MERKER.clear()
    anweisung = "Du bist Wendy, eine Assistentin.\nSei freundlich, ehrlich und hilfsbereit, und antworte immer kurz und klar."
    a = waechter._modell_personen(anweisung + "\n\nWissen: Klaus Becker wohnt in Köln, er ist der Nachbar und hilft oft im Garten mit.")
    b = waechter._modell_personen(anweisung + "\n\nWissen: heute regnet es den ganzen Tag, darum bleiben alle lieber drinnen im warmen Haus.\n\nNotiz: Klaus Becker anrufen.")
    assert m.texte.count(anweisung) == 1                       # gleicher Absatz nur einmal geprüft
    t2 = anweisung + "\n\nWissen: heute regnet es den ganzen Tag, darum bleiben alle lieber drinnen im warmen Haus.\n\nNotiz: Klaus Becker anrufen."
    assert [(f.start, f.ende, f.wert) for f in b] == [(t2.find("Klaus"), t2.find("Klaus") + 12, "Klaus Becker")]
    t1 = anweisung + "\n\nWissen: Klaus Becker wohnt in Köln, er ist der Nachbar und hilft oft im Garten mit."
    assert a[0].start == t1.find("Klaus") and t1[a[0].start:a[0].ende] == "Klaus Becker"


def test_kurze_absaetze_werden_mit_dem_naechsten_geprueft(monkeypatch):
    import sys
    m = FakeModell()
    monkeypatch.setitem(sys.modules, "waechter_modell", m)
    waechter._MODELL_MERKER.clear()
    waechter._modell_personen("## Lizenz\n\n" + "Dieses Programm ist freie Software unter einer offenen Lizenz für alle Menschen.")
    assert m.aufrufe == 1 and m.texte[0].startswith("## Lizenz")

"""Hintergrund-Team: mehrere Suchen pro Rechercheur-Aufgabe, keine Ausrede „mir fehlen Werkzeuge“ (18.12.2026)."""
import json
import team


def _lauf(plan, quellen_je_suche=None):
    gesucht, aufrufe = [], []

    def frage(rolle, anweisung, prompt, werkzeuge):
        aufrufe.append((rolle, anweisung, prompt))
        if rolle == "Chef":
            return json.dumps(plan), "m"
        if rolle == "Prüfer":
            return '{"luecken":[],"ok":true}', "m"
        return "Ein ausreichend langes Ergebnis mit Stichpunkten und echten Angaben aus den Quellen.", "m"

    def recherche(text):
        gesucht.append(text)
        if quellen_je_suche is not None:
            return quellen_je_suche(text)
        return [(f"Titel {text}", "x" * 300, f"https://beispiel.de/{len(gesucht)}")]

    r = team.lauf("Auftrag", frage, recherche=recherche)
    return r, gesucht, aufrufe


def test_chef_suchbegriffe_werden_alle_gesucht():
    plan = {"aufgaben": [{"helfer": "Rechercheur", "aufgabe": "KI-Produkte",
                          "suchen": ["etsy ki regeln", "kdp ki inhalte", "print on demand ki"]}], "punkte": ["a"]}
    _, gesucht, aufrufe = _lauf(plan)
    assert gesucht == ["etsy ki regeln", "kdp ki inhalte", "print on demand ki"]
    prompt = [p for r, _, p in aufrufe if r == "Rechercheur"][0]
    assert prompt.count("https://beispiel.de/") == 3


def test_hoechstens_drei_suchen_und_doppelte_adressen_einmal():
    plan = {"aufgaben": [{"helfer": "Rechercheur", "aufgabe": "A",
                          "suchen": ["s1", "s2", "s3", "s4", "s5"]}], "punkte": ["a"]}
    _, gesucht, aufrufe = _lauf(plan, lambda t: [("T", "y" * 300, "https://gleich.de")])
    assert gesucht == ["s1", "s2", "s3"]
    prompt = [p for r, _, p in aufrufe if r == "Rechercheur"][0]
    assert prompt.count("https://gleich.de") == 1


def test_ohne_suchbegriffe_wird_die_aufgabe_gesucht():
    plan = {"aufgaben": [{"helfer": "Rechercheur", "aufgabe": "Steuern Nebengewerbe"}], "punkte": ["a"]}
    _, gesucht, _ = _lauf(plan)
    assert gesucht == ["Steuern Nebengewerbe"]


def test_team_weiss_dass_die_suche_schon_erledigt_ist():
    plan = {"aufgaben": [{"helfer": "Rechercheur", "aufgabe": "A"}], "punkte": ["a"]}
    _, _, aufrufe = _lauf(plan)
    for rolle, anweisung, _ in aufrufe:
        assert "watson__internet_suchen" in anweisung, rolle
    rech = [a for r, a, _ in aufrufe if r == "Rechercheur"][0]
    assert "Benutze Werkzeuge" not in rech


def test_chef_wird_nach_suchbegriffen_gefragt():
    plan = {"aufgaben": [{"helfer": "Rechercheur", "aufgabe": "A"}], "punkte": ["a"]}
    _, _, aufrufe = _lauf(plan)
    chef = [p for r, _, p in aufrufe if r == "Chef"][0]
    assert '"suchen"' in chef


def test_auftrag_werkzeug_sagt_was_das_team_kann():
    import auftraege
    text = auftraege.TOOL["function"]["description"]
    assert "keine Werkzeug-Namen" in text and "YouTube" in text


def test_rechercheur_darf_selbst_weiter_suchen():
    plan = {"aufgaben": [{"helfer": "Rechercheur", "aufgabe": "A"}], "punkte": ["a"]}
    _, _, aufrufe = _lauf(plan)
    rech = [a for r, a, _ in aufrufe if r == "Rechercheur"][0]
    assert "KEINE Werkzeuge" not in rech and "selbst weiter suchen" in rech
    tex = [a for r, a, _ in aufrufe if r == "Texter"][0]
    assert "KEINE Werkzeuge" in tex

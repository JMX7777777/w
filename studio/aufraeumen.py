"""Löschen auf der Wachstum-Seite (25.12.2026, Wunsch des Nutzers): einzelne Einträge, ein ganzes Buch oder alles.

Vor jedem Löschen kommt der alte Stand nach <Daten>/geloescht/<Datei> (nur der jeweils letzte), damit ein Versehen
rückholbar ist. Nicht gelöscht wird, was noch gebraucht wird: eingebaute Verbesserungen (für „Rückgängig“) und solche,
die gerade laufen. Reparatur-Vorschläge werden abgelehnt, damit Watson sie nicht gleich noch einmal vorschlägt.
"""
import shutil
import pfade

BUECHER = ("ideen", "meinungen", "fehler", "reparaturen", "verbesserungen")


def _sichern(datei):
    if datei.exists():
        ordner = pfade.DATEN / "geloescht"
        ordner.mkdir(parents=True, exist_ok=True)
        shutil.copy2(datei, ordner / datei.name)


def _weg(modul, datei, liste, schluessel, nr, behalten=lambda e: False):
    with modul._lock:
        d = modul._laden()
        bleibt = [e for e in d[liste] if (nr is not None and e[schluessel] != nr) or behalten(e)]
        n = len(d[liste]) - len(bleibt)
        if n:
            _sichern(datei)
            d[liste] = bleibt
            modul._speichern(d)
    return n


def loeschen(buch, nr=None):
    """nr=None: das ganze Buch; buch="alles": alle Bücher. -> {"ok", "anzahl"} oder {"error"}"""
    if buch == "alles":
        return {"ok": True, "anzahl": sum(loeschen(b)["anzahl"] for b in BUECHER)}
    if buch not in BUECHER:
        return {"error": "Das kann ich nicht löschen."}
    nr = None if nr is None else int(nr)
    if buch == "ideen":
        import erfinder
        n = erfinder.loeschen(nr, _sichern)
    elif buch == "meinungen":
        import meinungsbuch
        n = _weg(meinungsbuch, meinungsbuch.DATEI, "meinungen", "id", nr)
    elif buch == "fehler":
        import fehlerbuch
        n = _weg(fehlerbuch, fehlerbuch.DATEI, "fehler", "id", nr)
    elif buch == "reparaturen":
        import wartung
        offen = [v["id"] for v in wartung._laden()["vorschlaege"]
                 if v["status"] == "vorgeschlagen" and nr in (None, v["id"])]
        for vid in offen:
            wartung.ablehnen(vid)
        n = len(offen)
    else:
        import selbstverbesserung as sv
        for e in sv._laden()["eintraege"]:            # wartet auf ein Ja -> sauber ablehnen (räumt die Kopie weg)
            if e["status"] == "wartet_auf_ja" and nr in (None, e["nr"]):
                sv.ablehnen(e["nr"])
        n = _weg(sv, sv._datei(), "eintraege", "nr", nr, lambda e: e["status"] in ("eingebaut", "laeuft"))
    return {"ok": True, "anzahl": n}

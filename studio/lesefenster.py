"""Vollbild für das Bibel-Fenster am Laptop (26.12.2026)."""


class Lesefenster:
    """Einzige Brücke der Bibelseite zum Fenster: Vollbild fürs Lesen an oder aus."""
    def __init__(self):
        self._fenster, self._an = None, False

    def vollbild(self, an):
        if self._fenster is not None and bool(an) != self._an:
            self._an = bool(an)
            self._fenster.toggle_fullscreen()
        return self._an

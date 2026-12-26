"""Uhrzeit und Datum direkt von der Laptop-Uhr – ohne Gehirn (25.12.2026: „Wie spät ist es?“ dauerte 32 s).

Nur wenn die GANZE Frage danach fragt. Alles andere (andere Orte, Termine, Zusätze) beantwortet wie immer das Gehirn.
"""
import re
import time

TAGE = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]
MONATE = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"]

_FUELL = r"(?:\s+(?:es|wir|jetzt|gerade|denn|eigentlich|bitte|heute|aktuell))*"
_UHR = re.compile(r"(?:wie\s+spät\s+(?:ist|haben)|wie\s*viel\s+uhr\s+(?:ist|haben)|"
                  r"(?:(?:sag|nenn)e?\s+mir\s+(?:bitte\s+)?)?(?:die\s+)?(?:aktuelle\s+)?uhrzeit)" + _FUELL, re.I)
_TAG = re.compile(r"(?:(?:welche[rsn]?|was\s+für\s+ein(?:en)?)\s+(?:wochen)?(?:tag|datum)\s+(?:ist|haben)|"
                  r"de[rn]\s+wievielte[n]?\s+(?:ist|haben))" + _FUELL, re.I)


def antwort(text, name="Watson", jetzt=None):
    """-> fertige Antwort oder None (dann ist es keine reine Uhr-/Datumsfrage)."""
    t = " ".join(str(text or "").split()).strip(" ?!.")
    if not t or len(t) > 80:
        return None
    t = re.sub(rf"^(?:(?:hallo|hey|hi)\s+)?(?:{re.escape(name or 'Watson')}|watson)\s*[,:!]?\s+", "", t, flags=re.I)
    n = jetzt or time.localtime()
    if _UHR.fullmatch(t):
        return f"Es ist {n.tm_hour:02d}:{n.tm_min:02d} Uhr."
    if _TAG.fullmatch(t):
        return f"Heute ist {TAGE[n.tm_wday]}, der {n.tm_mday}. {MONATE[n.tm_mon - 1]} {n.tm_year}."
    return None

"""Dokumente lesen (25.12.2026): PDF, Word, Excel und PowerPoint mit MarkItDown (Microsoft, MIT-Lizenz) – ganz auf dem
Laptop, ohne Zusatz-Programme (Plugins) und ohne Internet. Tabellen und Überschriften bleiben erhalten.
"""
import threading
import zipfile
from pathlib import Path

ENDUNGEN = (".pdf", ".docx", ".xlsx", ".pptx")
MAX_ZEICHEN = 20000
MAX_BYTES = 60_000_000
KAPUTT = "Die Datei konnte nicht gelesen werden – vielleicht ist sie beschädigt oder mit einem Passwort geschützt."
_lock = threading.Lock()
_md = None


def _umwandeln(pfad):
    global _md
    with _lock:
        if _md is None:
            from markitdown import MarkItDown         # erst beim ersten Dokument laden (dauert 1–2 Sekunden)
            _md = MarkItDown(enable_plugins=False)
        return _md.convert_local(str(pfad)).text_content or ""


def kuerzen(text):
    """Lange Texte kürzen – sichtbar, damit das Gehirn nicht so tut, als hätte es alles gelesen."""
    if len(text) <= MAX_ZEICHEN:
        return text
    return text[:MAX_ZEICHEN] + f"\n\n[Gekürzt: Das Dokument ist länger. Gelesen wurden die ersten {MAX_ZEICHEN} von {len(text)} Zeichen.]"


def lesen(pfad):
    """-> {"text", "name"} oder {"error"}"""
    p = Path(pfad)
    if p.stat().st_size > MAX_BYTES:
        return {"error": "Die Datei ist zu groß (mehr als 60 MB)."}
    if p.suffix.lower() != ".pdf" and not zipfile.is_zipfile(p):      # Word, Excel und PowerPoint sind Zip-Dateien
        return {"error": KAPUTT}
    try:
        text = _umwandeln(p).strip()
    except Exception:
        return {"error": KAPUTT}
    if text.startswith("%PDF-"):                      # kaputte PDF: MarkItDown gibt sonst den Rohtext zurück
        return {"error": KAPUTT}
    if not text:
        return {"error": "In der Datei steht kein lesbarer Text. Vermutlich sind es eingescannte Seiten (Bilder)."}
    return {"text": kuerzen(text), "name": p.name}

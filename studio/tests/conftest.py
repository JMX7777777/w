import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest


@pytest.fixture(autouse=True)
def _nie_in_echte_notizen(monkeypatch, tmp_path):
    """Kein Test darf Watsons echte Notizen zu Vorhaben oder den echten Not-Aus anfassen."""
    import codepruefer
    import notaus
    import vorhaben
    monkeypatch.setattr(vorhaben, "DATEI", tmp_path / "_vorhaben.json")
    monkeypatch.setattr(codepruefer, "DATEI", tmp_path / "_codepruefer.json")
    monkeypatch.setattr(notaus, "DATEI", tmp_path / "_notaus.json")

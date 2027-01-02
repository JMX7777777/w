import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest


@pytest.fixture(autouse=True)
def _nie_in_echte_notizen(monkeypatch, tmp_path):
    """Kein Test darf Watsons echte Notizen zu Vorhaben oder den echten Not-Aus anfassen."""
    import codepruefer
    import leerlauf
    import lernheft
    import notaus
    import qwen_lokal
    import vorhaben
    monkeypatch.setattr(vorhaben, "DATEI", tmp_path / "_vorhaben.json")
    monkeypatch.setattr(codepruefer, "DATEI", tmp_path / "_codepruefer.json")
    monkeypatch.setattr(lernheft, "DATEI", tmp_path / "_lernheft.json")
    monkeypatch.setattr(qwen_lokal, "ADRESSE", "http://127.0.0.1:9")          # nie das echte Gehirn auf dem Laptop
    monkeypatch.setattr(qwen_lokal, "ORDNER", tmp_path / "_gehirn")
    monkeypatch.setattr(leerlauf, "MARKE", tmp_path / "_gespraech.txt")
    monkeypatch.setattr(notaus, "DATEI", tmp_path / "_notaus.json")

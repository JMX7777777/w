"""Ein Hinweis am unteren Rand darf das Tippfeld nie blockieren (02.01.2027: „Schreib mir“ reagierte nicht mehr)."""
import re
from pathlib import Path

HANDY = (Path(__file__).resolve().parent.parent / "handy.html").read_text(encoding="utf-8")


def test_hinweisblase_laesst_jeden_druck_durch():
    stil = re.search(r't\.id = "bbToast"; t\.style\.cssText = "([^"]+)"', HANDY).group(1)
    assert "pointer-events:none" in stil

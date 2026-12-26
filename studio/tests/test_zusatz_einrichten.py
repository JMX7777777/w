import subprocess
import time

import pytest

import zusatz_einrichten as z


@pytest.fixture(autouse=True)
def _welt(tmp_path, monkeypatch):
    monkeypatch.setattr(z, "DATEI", tmp_path / "z.json")
    monkeypatch.setattr(z.n8n_hub, "installed", lambda: False)
    monkeypatch.setattr(z.n8n_hub, "start", lambda *a: True)
    monkeypatch.setattr(z.hermes_werkstatt, "bereit", lambda: False)
    monkeypatch.setattr(z, "_ruf", lambda *a, **k: pytest.fail("Test darf Windows nicht anfassen"))
    monkeypatch.setattr(z, "_lang", lambda *a, **k: pytest.fail("Test darf nichts laden"))
    z._laeuft.clear()


def _schritte(monkeypatch, **anders):
    lauf = []
    for n in ("pruefen", "wsl_holen", "ubuntu_holen", "docker_holen", "n8n_holen", "hermes_holen"):
        monkeypatch.setattr(z, n, anders.get(n) or (lambda n=n: lauf.append(n)))
    return lauf


def _warten():
    for _ in range(200):
        if not z._laeuft.is_set():
            return
        time.sleep(.01)
    pytest.fail("hängt")


def test_nur_gewaehltes(monkeypatch):
    lauf = _schritte(monkeypatch)
    assert z.starten(["hermes", "quatsch"]) == {"ok": True}
    _warten()
    assert lauf == ["pruefen", "wsl_holen", "ubuntu_holen", "docker_holen", "hermes_holen"]
    assert z.stand()["status"] == "fertig"
    assert "error" in z.starten([]) and "error" in z.starten(["; rm"])


def test_neustart_und_von_selbst_weiter(monkeypatch):
    def wsl():
        z._merken(wsl_angefordert=1000)
        return True
    lauf = _schritte(monkeypatch, wsl_holen=wsl)
    z.starten(["n8n"]); _warten()
    assert z.stand()["status"] == "neustart" and lauf == ["pruefen"]
    monkeypatch.setattr(z, "_start_zeit", lambda: 900)            # noch nicht neu gestartet
    assert z.fortsetzen() is None
    monkeypatch.setattr(z, "_start_zeit", lambda: 1100)
    lauf = _schritte(monkeypatch)
    assert z.fortsetzen() == {"ok": True}
    _warten()
    assert lauf[-1] == "n8n_holen" and z.stand()["status"] == "fertig"


def test_fehler_verstaendlich_und_nochmal(monkeypatch):
    def kaputt():
        raise z.Halt("Es sind nur 3 GB frei.")
    lauf = _schritte(monkeypatch, pruefen=kaputt)
    z.starten(["n8n"]); _warten()
    assert z.stand()["status"] == "fehler" and "3 GB" in z.stand()["fehler"] and lauf == []
    _schritte(monkeypatch)
    z.starten(["n8n"]); _warten()
    assert z.stand()["status"] == "fertig" and z.stand()["fehler"] == ""


def test_unterbrochen(monkeypatch):
    z._merken(status="laeuft", teile=["n8n"])
    assert z.fortsetzen() is None and z.stand()["status"] == "fehler"


@pytest.mark.parametrize("rc,text", [(1223, "keine Erlaubnis"), (5, "Fehler 5")])
def test_wsl_abgelehnt_oder_fehler(monkeypatch, rc, text):
    monkeypatch.setattr(z, "_wsl_da", lambda: False)
    monkeypatch.setattr(z, "_ruf", lambda a, s=0: subprocess.CompletedProcess(a, rc, "", ""))
    with pytest.raises(z.Halt, match=text):
        z.wsl_holen()
    assert "wsl_angefordert" not in z._laden()


def test_wsl_verlangt_neustart_dann_bios(monkeypatch):
    monkeypatch.setattr(z, "_wsl_da", lambda: False)
    monkeypatch.setattr(z, "_ruf", lambda a, s=0: subprocess.CompletedProcess(a, 0, "", ""))
    assert z.wsl_holen() is True
    monkeypatch.setattr(z, "_ruf", lambda *a, **k: pytest.fail("nicht noch einmal um Erlaubnis fragen"))
    monkeypatch.setattr(z, "_start_zeit", lambda: time.time() - 999)
    assert z.wsl_holen() is True
    monkeypatch.setattr(z, "_start_zeit", lambda: time.time() + 999)
    monkeypatch.setattr(z, "_hypervisor", lambda: [False, False])
    with pytest.raises(z.Halt, match="BIOS"):
        z.wsl_holen()


def test_vorhandenes_bleibt_unberuehrt(monkeypatch):
    monkeypatch.setattr(z.n8n_hub, "installed", lambda: True)
    monkeypatch.setattr(z.hermes_werkstatt, "bereit", lambda: True)
    monkeypatch.setattr(z, "_ubuntu_da", lambda: True)
    z.n8n_holen(); z.hermes_holen(); z.ubuntu_holen()             # _lang würde den Test abbrechen
    assert z.stand()["status"] == "fertig"

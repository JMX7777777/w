"""Schutz-Einstufung: Wann muss Ben gefragt werden?"""
import schutz

FREI = [{"urteil": True, "schutz": False, "aussen": False}] * 2


def _a(*dateien, art="geaendert"):
    return [{"datei": d, "art": art, "zeilen": 3} for d in dateien]


def test_normale_reparatur_frei():
    r = schutz.einstufen(_a("youtube.py", "tests/test_youtube.py"), "+++ b/youtube.py\n+    teil = int(teil)\n", FREI)
    assert r == {"frag_nutzer": False, "gruende": []}


def test_waechter_fragt():
    assert schutz.einstufen(_a("waechter_regeln.py"), "+x = 1\n", FREI)["frag_nutzer"] is True


def test_handy_pin_fragt():
    r = schutz.einstufen(_a("handy.py"), "+++ b/handy.py\n+    if pin == alt:\n", FREI)
    assert r["frag_nutzer"] is True and any("Schutz" in g for g in r["gruende"])


def test_handy_sonst_frei():
    assert schutz.einstufen(_a("handy.py"), "+++ b/handy.py\n+    # Lebenszeichen\n", FREI)["frag_nutzer"] is False


def test_loeschen_im_patch_fragt():
    r = schutz.einstufen(_a("sicherung.py"), "+++ b/sicherung.py\n+    shutil.rmtree(DATEN)\n", FREI)
    assert r["frag_nutzer"] is True


def test_entfernte_zeile_mit_loeschen_ist_frei():
    assert schutz.einstufen(_a("sicherung.py"), "--- a/sicherung.py\n-    shutil.rmtree(DATEN)\n", FREI)["frag_nutzer"] is False


def test_ratgeber_aussen_fragt():
    urteile = [{"urteil": True, "schutz": False, "aussen": True}, FREI[0]]
    assert schutz.einstufen(_a("youtube.py"), "+x\n", urteile)["frag_nutzer"] is True


def test_eigene_regeln_fragen():
    assert schutz.einstufen(_a("schutz.py"), "+x\n", FREI)["frag_nutzer"] is True
    assert schutz.einstufen(_a("selbstverbesserung.py"), "+x\n", FREI)["frag_nutzer"] is True


def test_datei_loeschen_fragt():
    assert schutz.einstufen(_a("alt.py", art="geloescht"), "", FREI)["frag_nutzer"] is True


def test_gesundheits_check_ist_geschuetzt():
    assert schutz.einstufen(_a("gesundheit.py"), "+x\n", FREI)["frag_nutzer"] is True
    assert schutz.einstufen(_a("tests/conftest.py"), "+x\n", FREI)["frag_nutzer"] is True

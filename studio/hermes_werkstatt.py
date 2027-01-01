"""Hermes Agent als zweite KI in der Code-Werkstatt (25.12.2026, Wunsch des Nutzers). Arbeitet mit den kostenlosen Gehirnen.

Der Käfig (Docker im Ubuntu):
  - Hermes sieht nur die Projektkopie. Deren .git ist schreibgeschützt, sonst könnte er Windows-Git fremde Befehle unterschieben.
  - Sein Netz endet am Tor (hermes_tor.py): kein Internet, kein Laptop, kein n8n. Den Schlüssel kennt nur das Tor.
  - Keine Sonderrechte, begrenzter Speicher, höchstens 30 Minuten und GRENZE Anfragen pro Zug.
Eingerichtet wird er mit hermes-linux/einrichten.sh.
"""
import json
import subprocess
import tempfile
import threading
import time
from pathlib import Path

import gesundheit
import n8n_hub

IMAGE, TOR_IMAGE = "watson-hermes:1.1.1", "python:3.12-slim"
KISTE, TOR, NETZ = "werkstatt-hermes", "werkstatt-tor", "werkstatt-innen"
DATEN = "/opt/watson-hermes"
GRENZE = 80
KI = {"id": "hermes:gratis", "name": "Hermes (kostenlose KIs, langsamer)"}
EINSTELLUNGEN = """model:
  provider: custom
  base_url: http://tor:8080/v1
  api_key: ohne
  default: werkstatt
  context_length: 128000
agent:
  max_turns: 60
  run_budget_seconds: 1500
memory:
  memory_enabled: false
  user_profile_enabled: false
skills:
  creation_nudge_interval: 0
updates:
  check: false
"""
_da, _gefragt = None, 0.0


def bereit():
    global _da, _gefragt
    if not _da and time.time() - _gefragt > 60:          # „nein“ nicht ewig glauben: nach dem Hochfahren braucht Docker etwas
        _gefragt = time.time()
        try:
            r = subprocess.run(n8n_hub._bash(f"docker image inspect {IMAGE} >/dev/null 2>&1 && docker network inspect {NETZ} >/dev/null 2>&1 && echo ja"),
                               capture_output=True, text=True, timeout=60, creationflags=gesundheit.OHNE_FENSTER)
            _da = r.stdout.strip() == "ja"
        except (OSError, subprocess.SubprocessError):
            _da = False
    return bool(_da)


def skript(nr, kopie, sitzung, n8n):
    """Erste Zeile der Eingabe = Angaben für das Tor, zweite = Einstellungen (JSON), Rest = Auftrag. So steht der Schlüssel in keinem Befehl."""
    d, k, tor = f"{DATEN}/{int(nr)}", n8n_hub.win_to_wsl(Path(kopie)), n8n_hub.win_to_wsl(Path(__file__).resolve().parent / "hermes_tor.py")
    riegel = "--cap-drop ALL --security-opt no-new-privileges"
    return f"""set -u; umask 077
aufraeumen() {{ docker rm -f {KISTE} {TOR} >/dev/null 2>&1; rm -rf "$K"; }}
K=$(mktemp -d /run/werkstatt.XXXXXX); trap aufraeumen EXIT
IFS= read -r T; printf '%s' "$T" > "$K/tor.json"; chown -R 65534:65534 "$K"
mkdir -p {d}/home; IFS= read -r E; printf '%b' "$E" > {d}/config.yaml; cat > {d}/auftrag.txt; chown -R 1000:1000 {d}
docker rm -f {KISTE} {TOR} >/dev/null 2>&1
docker run -d --name {TOR} {riegel} --read-only --user 65534:65534 --memory 256m --pids-limit 100 -v '{tor}':/tor.py:ro -v "$K":/k:ro {TOR_IMAGE} python -I /tor.py /k/tor.json >/dev/null || exit 9
docker network connect --alias tor {NETZ} {TOR} || exit 9
for i in $(seq 1 40); do docker logs {TOR} 2>&1 | grep -q BEREIT && break; sleep 0.25; done
rm -f "$K/tor.json"
timeout 1800 docker run --rm --name {KISTE} {riegel} --network {NETZ} --user 1000:1000 --memory 4g --cpus 4 --pids-limit 512 --tmpfs /tmp:exec,mode=1777 \
 -v {d}:/daten -v '{k}':/arbeit -v '{k}/.git':/arbeit/.git:ro -w /arbeit -e HERMES_HOME=/daten -e HOME=/daten/home -e HERMES_WRITE_SAFE_ROOT=/arbeit \
 -e GIT_CONFIG_COUNT=1 -e GIT_CONFIG_KEY_0=safe.directory -e GIT_CONFIG_VALUE_0=/arbeit -e GIT_OPTIONAL_LOCKS=0 \
 --entrypoint /opt/hermes/.venv/bin/hermes {IMAGE} chat --query-file /daten/auftrag.txt --format stream-json --yolo \
 --continue {sitzung} --create-if-missing --in /arbeit -t {"file" if n8n else "file,terminal"} </dev/null
R=$?; docker logs {TOR} 2>&1 | sed 's/^/TOR /'; exit $R"""


def _schritt(e):
    name = Path(str((e.get("input") or {}).get("path") or "")).name
    return {"read_file": f"liest {name}", "write_file": f"schreibt {name}", "patch": f"ändert {name}", "search_files": "sucht im Code",
            "terminal": "testet"}.get(e.get("name"), "arbeitet")


def aufraeumen(nr=None):
    """Hält die Kisten der Werkstatt an; mit nr auch das Gedächtnis dieser Aufgabe löschen."""
    weg = f"docker rm -f {KISTE} {TOR} >/dev/null 2>&1" if nr is None else f"rm -rf {DATEN}/{int(nr)}"
    try:
        subprocess.run(n8n_hub._bash(weg + "; true"), capture_output=True, timeout=60, creationflags=gesundheit.OHNE_FENSTER)
    except (OSError, subprocess.SubprocessError):
        pass


def zug(nr, kopie, prompt, sitzung, n8n, l, beenden, schluessel, modelle, oeffnen=subprocess.Popen):
    """Ein Zug mit Hermes. l = Laufzettel der Werkstatt ("prozess", "stopp", "schritt"). -> {"ok", "text"}"""
    if not schluessel or not modelle:
        return {"ok": False, "text": "Für Hermes fehlt der Zugang zu den kostenlosen KIs (OpenRouter)."}
    eingabe = "\n".join([json.dumps({"schluessel": schluessel, "modelle": modelle, "grenze": GRENZE}), EINSTELLUNGEN.replace("\n", "\\n"), prompt])
    ergebnis, tor = None, []
    with tempfile.TemporaryFile() as fehler:
        p = oeffnen(n8n_hub._bash(skript(nr, kopie, sitzung, n8n)), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=fehler,
                    creationflags=gesundheit.OHNE_FENSTER)
        l["prozess"], l["ende"] = p, aufraeumen
        uhr = threading.Timer(1860, lambda: beenden(nr, "zeit")); uhr.daemon = True; uhr.start()
        try:
            if l["stopp"]:
                beenden(nr, l["stopp"])
            try:
                p.stdin.write(eingabe.encode("utf-8")); p.stdin.close()
            except OSError:
                pass
            for zeile in p.stdout:
                zeile = zeile.decode("utf-8", "replace").strip()
                if zeile.startswith("TOR "):
                    tor.append(zeile[4:]); continue
                try:
                    e = json.loads(zeile)
                except ValueError:
                    continue
                if e.get("type") == "tool_use":
                    l["schritt"] = _schritt(e)
                elif e.get("type") == "result":
                    ergebnis = e
            p.wait(timeout=60)
        finally:
            uhr.cancel()
        fehler.seek(0)
        err = fehler.read().decode("utf-8", "replace")
    if l["stopp"]:
        return {"ok": False, "text": "Angehalten." if l["stopp"] == "nutzer" else "Nach 30 Minuten abgebrochen."}
    if not ergebnis or ergebnis.get("exit_code") or ergebnis.get("error") or not str(ergebnis.get("text") or "").strip():
        if any(z.startswith("NEIN") for z in tor) and not any(z.startswith("GEHIRN") for z in tor):
            return {"ok": False, "text": "Die kostenlosen KIs sind gerade überlastet. Versuch es später noch einmal oder nimm Claude."}
        return {"ok": False, "text": "Hermes ist nicht fertig geworden: " + str((ergebnis or {}).get("error") or err[-300:] or "keine Antwort")[:300]}
    kis = [z.split()[1].split("/")[-1].removesuffix(":free") for z in tor if z.startswith("GEHIRN ")]
    return {"ok": True, "text": ergebnis["text"].strip() + (f"\n\n(Hermes mit {', '.join(kis)})" if kis else "")}

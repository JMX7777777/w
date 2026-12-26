"""n8n soll nichts an die Firma n8n senden (Wunsch 25.12.2026)."""
import n8n_hub


def test_n8n_ohne_verbindung_zum_hersteller():
    s = n8n_hub._docker_start_skript()
    for h in ("api.n8n.io", "license.n8n.io", "telemetry.n8n.io", "ph.n8n.io"):
        assert f"--add-host {h}:127.0.0.1" in s
    for k in ("DIAGNOSTICS", "TEMPLATES", "VERSION_NOTIFICATIONS", "DYNAMIC_BANNERS", "COMMUNITY_PACKAGES"):
        assert f"N8N_{k}_ENABLED=false" in s

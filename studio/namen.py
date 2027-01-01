"""Der gewählte Name des Assistenten für Texte, die nicht über die Oberfläche laufen (26.12.2026, Wunsch des Nutzers).
In der Oberfläche steht überall „Watson“; i18n.js setzt dort den gewählten Namen ein."""
holen = None                        # setzt watson_studio beim Start


def name():
    try:
        return str((holen() if holen else "") or "").strip()[:40] or "Watson"
    except Exception:                                   # noqa: BLE001 – ein Name darf nie etwas aufhalten
        return "Watson"

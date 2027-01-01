"""
Wirklichkeit (31.12.2026): Watson verleugnet nicht, was verbunden ist und was er getan hat.

So passiert: Watson trug einen Termin richtig in den Google-Kalender ein und behauptete danach dreimal, er habe keinen
Zugriff darauf. Gründe: Kleine Gehirne glauben alten Antworten im Gespräch mehr als dem Hinweis „verbunden“, und beim
nächsten Satz wussten sie nicht mehr, was Watson getan hatte. Die Tat-Prüfung kennt nur den umgekehrten Fall.

  stand()       steht bei jeder Frage ganz am Ende der Anweisung: Verbindungen und letzte Taten (aus dem Protokoll)
  verlauf()     ersetzt überholte Absagen in alten Antworten – nur für das Gehirn, gespeichert bleibt alles, wie es war
  widerspruch() findet falsche Absagen in der neuen Antwort: einmal nachbessern lassen, sonst klarstellung()
"""
import datetime
import re
import time

import tatpruefung
import verbinden

TUN = re.compile(r"→ (termin_eintragen|auftrag_hintergrund|(create|update|delete|send|reply|forward|trash|write|"
                 r"upload|copy|share|move|edit)\w*) ", re.I)
WORTE = {"Google Kalender": r"kalender|calendar|termin\w*|google", "Gmail": r"gmail|postfach|e-?mails?|google",
         "Google Drive": r"drive|google"}
# „keinen Zugriff“, „nicht verbinden“, „kein Werkzeug“, „kann keine Termine … eintragen“
ABSAGE = re.compile(
    r"\bkein\w*\b[^.!?\n]{0,40}\b(zugriff|zugang|verbindung|anbindung|werkzeug\w*|tool\w*|\w*tool|möglichkeit)\b"
    r"|\bkann\b[^.!?\n]{0,30}\bnicht\b[^.!?\n]{0,60}\b(verbinden|zugreifen|eintragen|auslesen|einsehen)\b"
    r"|\bkann\b[^.!?\n]{0,30}\bkeine?n?\b[^.!?\n]{0,60}\b(eintragen|anlegen|erstellen|auslesen|einsehen)\b"
    r"|\bnicht (mit|auf)\b[^.!?\n]{0,50}\b(verbunden|zugreifen)\b"
    r"|\b(no|don't have|do not have)\b[^.!?\n]{0,20}\baccess\b|\bcan(no|')t\b[^.!?\n]{0,30}\b(access|connect)\b", re.I)
VERLEUGNET = re.compile(r"\b(nicht|nie|niemals)\b(\s+(wirklich|tatsächlich|von|mir|dort|selbst|auch|in|deinen?|den|google|kalender))*\s+"
                        r"(eingetragen|angelegt)\b", re.I)


TAGE = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]
MONATE = ["januar", "februar", "märz", "april", "mai", "juni", "juli", "august", "september", "oktober", "november", "dezember"]
DATUM = re.compile(r"\b(" + "|".join(TAGE) + r"|Mo|Di|Mi|Do|Fr|Sa|So)(\.?,? (?:den |dem )?)(\d{1,2})\. ?(\d{1,2}\.|" +
                   "|".join(m.capitalize() for m in MONATE) + r") ?(\d{4})\b")


def wochentage(text):
    """Kleine Gehirne verrechnen sich beim Wochentag – der steht im Kalender fest."""
    def neu(m):
        mon = m.group(4).rstrip(".").lower()
        try:
            d = datetime.date(int(m.group(5)), int(mon) if mon.isdigit() else MONATE.index(mon) + 1, int(m.group(3)))
        except ValueError:
            return m.group(0)
        tag = TAGE[d.weekday()]
        return (tag if len(m.group(1)) > 2 else tag[:2]) + m.group(0)[len(m.group(1)):]
    return DATUM.sub(neu, text or "")


def verbunden(hub):
    try:
        return [d["name"] for d in verbinden.liste(hub) if d["zustand"] == "verbunden" and verbinden.dienst(d["id"])]
    except Exception:
        return []


def taten(stunden=48, hoechstens=6):
    """Die letzten wirklich gelungenen Handlungen aus dem Protokoll, neueste zuletzt."""
    try:
        zeilen = tatpruefung.PROTOKOLL.read_text(encoding="utf-8", errors="replace").splitlines()[-1000:]
    except OSError:
        return []
    grenze, out = time.time() - stunden * 3600, []
    for z in reversed(zeilen):
        try:
            t = time.mktime(time.strptime(z[:19], "%d.%m.%Y %H:%M:%S"))
        except ValueError:
            continue
        if t < grenze or len(out) >= hoechstens:
            break
        was, _, ergebnis = z[19:].partition("=>")
        m, ergebnis = TUN.search(was), ergebnis.strip()
        if m and ergebnis and not ergebnis.upper().startswith("FEHLER"):
            out.append(f"{z[:16]} {m.group(1)}: {ergebnis[:150]}")
    return out[::-1]


def _absagen(text, da):
    if not da:
        return []
    muster = re.compile(r"\b(" + "|".join(WORTE.get(n, re.escape(n)) for n in da) + r")", re.I)
    text = re.sub(r"[*_`]", "", text or "")
    return [s for s in tatpruefung._saetze(text) if not s.endswith("?") and ABSAGE.search(s) and muster.search(s)
            and re.search(r"\b(ich|mir|i)\b", s, re.I)]


def widerspruch(text, da, getan):
    """Sätze, die der Wirklichkeit widersprechen."""
    falsch = _absagen(text, da)
    if any("termin_eintragen" in t for t in getan):
        falsch += [s for s in tatpruefung._saetze(re.sub(r"[*_`]", "", text or "")) if VERLEUGNET.search(s) and s not in falsch
                   and not s.endswith("?")]
    return falsch


def _kann(da):
    return (f"Ich bin mit {', '.join(da)} verbunden und kann dort lesen und eintragen." if da else "")


def verlauf(messages, da, getan):
    neu = []
    for m in messages:
        if m.get("role") == "assistant" and isinstance(m.get("content"), str) and widerspruch(m["content"], da, getan):
            m = dict(m, content="Meine Antwort an dieser Stelle war falsch oder ist überholt. " + _kann(da))
        neu.append(m)
    return neu


def stand(da, getan):
    if not da and not getan:
        return ""
    t = "\n\nWIRKLICHER STAND JETZT (vom Programm geprüft; gilt mehr als alles, was früher im Gespräch steht):"
    if da:
        t += (f"\n- Verbunden und benutzbar: {', '.join(da)}. Sag nie, du hättest darauf keinen Zugriff. Fragt der Nutzer nach einem Termin oder warum er ihn "
              "nicht sieht, schau zuerst mit dem Kalender-Werkzeug nach und antworte dann.")
    if getan:
        t += "\n- Das hast DU zuletzt wirklich getan (Protokoll):\n" + "\n".join("  · " + x for x in getan)
    return t


def nachhaken(falsch, da, getan):
    return ("PRÜFUNG: Das stimmt nicht:\n" + "\n".join(f"- „{s[:200]}“" for s in falsch[:4]) + stand(da, getan) +
            "\n\nSchau wenn nötig mit dem passenden Werkzeug nach und schreib deine Antwort neu. Schreib nur die neue Antwort an "
            "den Nutzer, ohne diese Prüfung zu erwähnen.")


def klarstellung(da, getan):
    """Wenn das Gehirn auch beim zweiten Mal danebenliegt, antwortet das Programm selbst."""
    t = f"Ich bin mit {', '.join(da)} verbunden und kann dort für dich arbeiten." if da else ""
    termin = next((x for x in reversed(getan) if "termin_eintragen" in x), "")
    if termin:
        t += ("\n\nLaut meinem Protokoll habe ich zuletzt eingetragen: **" + termin.split("Google-Kalender:")[-1].strip() +
              "**\n\nSiehst du den Termin noch nicht, zieh die Kalender-App einmal nach unten, damit sie neu lädt.")
    return (t + "\n\nSag mir einfach, was ich eintragen oder nachschauen soll.").strip()

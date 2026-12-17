"""Satz für Satz sprechen, während das Gehirn noch schreibt (Wunsch JMX, 17.12.2026).

Das Gehirn (vorerst Claude Code) liefert Text in kleinen Stücken. Der Saetzer macht daraus ganze Sätze. Jeder Satz
wird geprüft (Tat-Prüfung, Platzhalter zurück), bevor er in den Strom kommt. Laptop oder Handy holen nur die Sätze
IHRER eigenen Frage (Kennung) – so spricht nie das falsche Gerät. Fällt ein Satz durch, stoppt der Strom; dann
spricht die Oberfläche wie bisher die fertige, ganz geprüfte Antwort."""
import re
import threading
import time

WERKZEUG = "<werkzeug"
_ABK = {"z", "b", "d", "h", "u", "a", "o", "nr", "bzw", "ca", "usw", "etc", "dr", "hr", "fr", "st", "vgl", "ggf",
        "inkl", "evtl", "mio", "mrd", "std", "min", "sek", "tel", "str", "abs", "bspw", "zb", "dh", "ua", "s", "ff",
        "jh", "mr", "mrs", "prof", "geb", "max", "zzgl", "allg", "bsp", "kap", "nov", "dez", "okt", "sept", "jan",
        "feb", "aug", "apr"}
_ENDE = ".!?…"


def _leer(s):
    return re.sub(r"\s+", " ", s or "").strip()


class Saetzer:
    """Text-Stücke rein, ganze Sätze raus. Ab einem Werkzeug-Block wird nichts mehr gesprochen."""

    def __init__(self):
        self.buf = ""
        self.werkzeug = False

    def futter(self, stueck):
        if self.werkzeug:
            return []
        self.buf += stueck or ""
        i = self.buf.find(WERKZEUG)
        if i >= 0:
            self.buf, self.werkzeug = self.buf[:i], True
            out = self._schneiden(endgueltig=False)
            self.buf = ""
            return out
        return self._schneiden(endgueltig=False)

    def rest(self):
        if self.werkzeug:
            return ""
        return " ".join(self._schneiden(endgueltig=True))

    def _schneiden(self, endgueltig):
        text = re.sub(r"```.*?```", " ", self.buf, flags=re.S)       # fertige Codeblöcke nie vorlesen
        halt = ""
        if text.count("```") % 2:                                    # offener Codeblock -> ab da zurückhalten
            k = text.index("```")
            text, halt = text[:k], text[k:]
        if not endgueltig:
            for n in range(min(len(WERKZEUG), len(text)), 0, -1):    # „<“, „<werk“ … könnte ein Werkzeug werden
                if text.endswith(WERKZEUG[:n]):
                    text, halt = text[:-n], text[-n:] + halt
                    break
        saetze, start = [], 0
        for m in re.finditer(r"[.!?…]+(?=\s)|\n\s*\n", text):
            ende = m.end()
            if m.group(0).startswith(".") and len(m.group(0)) == 1:
                wort = re.search(r"([A-Za-zÄÖÜäöüß]+|\d+)$", text[start:m.start()])
                if wort and (wort.group(1).isdigit() or wort.group(1).lower() in _ABK):
                    continue
            s = _leer(text[start:ende])
            if s:
                saetze.append(s)
            start = ende
        rest = text[start:]
        if endgueltig:
            if _leer(rest):
                saetze.append(_leer(rest))
            self.buf = ""
        else:
            self.buf = rest + halt
        return saetze


# ---------------- Strom je Frage ----------------
_lock = threading.Lock()
_stroeme = {}
_hier = threading.local()       # welche Kennung gehört zur Frage, die in diesem Thread läuft


def beginnen(kennung):
    jetzt = time.time()
    with _lock:
        for k in [k for k, v in _stroeme.items() if jetzt - v["zeit"] > 600]:
            del _stroeme[k]
        if kennung:
            _stroeme[kennung] = {"saetze": [], "fertig": False, "gestoppt": False, "zeit": jetzt}
    _hier.kennung = kennung or None


def _meins():
    return _stroeme.get(getattr(_hier, "kennung", None))


def laeuft():
    with _lock:
        s = _meins()
        return bool(s) and not s["fertig"] and not s["gestoppt"]


def satz(text):
    with _lock:
        s = _meins()
        if s and not s["fertig"] and not s["gestoppt"] and _leer(text):
            s["saetze"].append(_leer(text))


def stoppen():
    with _lock:
        s = _meins()
        if s:
            s["gestoppt"] = True


def beenden():
    with _lock:
        s = _meins()
        if s:
            s["fertig"] = True
    _hier.kennung = None


def holen(kennung, ab=0):
    with _lock:
        s = _stroeme.get(kennung)
        if not s:
            return {"saetze": [], "fertig": True}
        return {"saetze": list(s["saetze"][int(ab or 0):]), "fertig": s["fertig"]}


def alle(kennung):
    return holen(kennung, 0)["saetze"]


def rueckruf(pruefen, zurueck=lambda s: s):
    """Für das Gehirn: jeder fertige Satz -> Platzhalter zurück -> prüfen -> in den Strom (oder Strom stoppen)."""
    def cb(text):
        if not laeuft():
            return
        try:
            t = zurueck(text)
            ok = pruefen(t)
        except Exception:
            ok = False
        if ok:
            satz(t)
        else:
            stoppen()
    return cb


def rest(fertiger_text, gesprochen):
    """Was von der fertigen Antwort noch nicht gesprochen wurde."""
    s = Saetzer()
    teile = s.futter((fertiger_text or "") + " ")
    letzter = s.rest()
    if letzter:
        teile.append(letzter)
    offen = [_leer(x) for x in gesprochen]
    uebrig = []
    for t in teile:
        if t in offen:
            offen.remove(t)
        else:
            uebrig.append(t)
    return " ".join(x for x in uebrig if x)

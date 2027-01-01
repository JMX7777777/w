"""Lebenszeichen: Was macht Walter gerade WIRKLICH? (gebaut 19.12.2026)

Ben wollte sehen, ob Walter beschäftigt ist – und wie weit ein Hintergrund-Auftrag ist. Vorher zeigte das Handy
nur zufällige Wörter („Grüble …“), und Hintergrund-Aufträge waren unsichtbar, bis sie fertig waren.

Hier sammelt Watson echte Schritte:
  - Gespräch: chat_beginn() / chat_schritt("Sucht im Internet …") / chat_ende() – nur aus dem Gesprächs-Thread,
    damit die Helfer des Teams (andere Threads) nicht dazwischenschreiben.
  - Hintergrund-Aufträge: auftrag_schritt(id, ev) mit den Meldungen des Teams (team.py: Chef, Rechercheur, …).
zustand() fasst alles fürs Handy zusammen, samt Zeitschätzung aus früheren Aufträgen.
"""
import threading
import time
from urllib.parse import urlparse

_lock = threading.Lock()
_chat = {"thread": None, "seit": None, "schritte": []}      # schritte: [{"text", "seit"}]
_auftraege = {}                                            # id -> {"schritte": [...], "aufgaben": n, "fertig": set()}
MAX_SCHRITTE = 8


# ---------- Gespräch ----------
def chat_beginn():
    with _lock:
        _chat.update(thread=threading.get_ident(), seit=time.time(), schritte=[])


def chat_ende():
    with _lock:
        _chat.update(thread=None, seit=None, schritte=[])


def chat_schritt(text):
    """Neuer Schritt im laufenden Gespräch (gleicher Text wie der letzte -> nichts Neues)."""
    with _lock:
        if _chat["thread"] != threading.get_ident():
            return
        s = _chat["schritte"]
        if s and s[-1]["text"] == text:
            return
        s.append({"text": text, "seit": time.time()})
        del s[:-MAX_SCHRITTE]


def werkzeug_text(name, args):
    """Werkzeug-Aufruf in Bens Worten."""
    args = args if isinstance(args, dict) else {}
    n = (name or "").lower()
    if n.endswith("bibel_nachschlagen"):
        return "Schlägt in der Bibel nach" + (f": {str(args.get('stelle'))[:40]}" if args.get("stelle") else "")
    if n.endswith("watson__pruefen"):
        return "Vergleicht den Vers mit der Bibel" if args.get("art") == "vers" else "Sucht nach Warnzeichen"
    if n.endswith("youtube_lesen"):
        teil = args.get("teil") or 1
        return "Liest das YouTube-Video" + (f" · Teil {teil}" if int(teil or 1) > 1 else "")
    if n.endswith("internet_suchen"):
        b = str(args.get("suchbegriffe") or "").strip()
        return f"Sucht im Internet: „{b[:60]}“" if b else "Sucht im Internet"
    if n.endswith("__fetch"):
        host = urlparse(str(args.get("url") or "")).netloc.replace("www.", "")
        return f"Liest die Seite {host}" if host else "Liest eine Webseite"
    if n.endswith("auftrag_hintergrund"):
        return "Gibt den Auftrag an sein Team"
    if n.endswith("__katalog_suchen"):
        return f"Schaut im Werkzeugkasten {name.split('__')[0]} nach"
    if n.endswith("__katalog_benutzen"):
        return f"Benutzt {name.split('__')[0]}: {str(args.get('werkzeug') or '')[:40]}".rstrip(": ")
    if "bildschirm" in n or "screen" in n:
        return "Schaut auf den Bildschirm"
    kurz = name.split("__")[-1].replace("_", " ")
    return f"Benutzt das Werkzeug „{kurz[:40]}“"


# ---------- Hintergrund-Aufträge ----------
def auftrag_schritt(aid, ev):
    """Meldung des Teams (team.py) für einen laufenden Hintergrund-Auftrag."""
    with _lock:
        a = _auftraege.setdefault(aid, {"schritte": [], "aufgaben": 0, "fertig": set()})
        if ev.get("plan"):
            a["aufgaben"] = len(ev["plan"])
        if ev.get("status") == "fertig" and "nr" in ev:
            a["fertig"].add(ev["nr"])
        wer, info = ev.get("helfer", ""), str(ev.get("info") or "")
        text = f"{wer}: {info}"[:140]
        if ev.get("status") == "fertig" and wer == "Chef":
            text = f"Chef hat geplant: {a['aufgaben']} Aufgaben"
        elif ev.get("status") == "fertig":
            text = f"{wer} ist fertig" + (f": {info[:90]}" if wer == "Rechercheur" else "")
        elif ev.get("status") == "fehler":
            text = f"{wer} hatte ein Problem"
        a["schritte"].append({"text": text, "seit": time.time(), "status": ev.get("status", "arbeitet")})
        del a["schritte"][:-MAX_SCHRITTE]


def auftrag_vergessen(aid):
    with _lock:
        _auftraege.pop(aid, None)


def schaetzung(liste):
    """Typische Dauer (Sekunden) aus den letzten fertigen Aufträgen: Median, sonst None."""
    d = sorted(max(0, a["fertig"] - a["gestartet"]) for a in liste
               if a.get("status") == "fertig" and a.get("fertig") and a.get("gestartet"))[-10:]
    d = [x for x in d if 20 <= x <= 6 * 3600]
    if not d:
        return None
    return d[len(d) // 2]


def zustand(auftraege_liste):
    """Alles fürs Handy. auftraege_liste: alle Aufträge aus auftraege.alle()."""
    jetzt = time.time()
    with _lock:
        chat = None
        if _chat["seit"]:
            chat = {"seit": round(jetzt - _chat["seit"]),
                    "schritte": [{"text": s["text"], "vor": round(jetzt - s["seit"])} for s in _chat["schritte"]]}
        typisch = schaetzung(auftraege_liste)
        laufend, wartend = [], 0
        for a in auftraege_liste:
            if a.get("status") == "wartet":
                wartend += 1
            elif a.get("status") == "läuft":
                info = _auftraege.get(a["id"], {"schritte": [], "aufgaben": 0, "fertig": set()})
                laufend.append({"id": a["id"], "titel": a.get("titel") or "Auftrag",
                                "seit": round(jetzt - (a.get("gestartet") or jetzt)),
                                "aufgaben": info["aufgaben"], "erledigt": len(info["fertig"]),
                                "schritte": [{"text": s["text"], "status": s["status"]} for s in info["schritte"]],
                                "typisch": typisch})
    return {"chat": chat, "auftraege": laufend, "wartend": wartend, "jetzt": jetzt}

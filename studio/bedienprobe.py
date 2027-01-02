"""Bedienprobe (02.01.2027, Wunsch des Nutzers: „kontrollieren wie ein Mensch“).

Öffnet die Handy-Seite unsichtbar in einem echten Browser, geht durch das ganze Menü und drückt überall dorthin, wo ein Mensch
drücken würde. Entscheidend ist, was an dieser Stelle wirklich OBEN liegt. So fällt auf, was kein Code-Leser sieht: Am 02.01.2027
lag ein unsichtbarer Hinweis über „Schreib mir“, und jedes Tippen verschwand darin.
Alles mit erfundenen, leeren Antworten: Es liest keine Daten des Nutzers, sendet nichts und löst nichts aus.
"""
import json
import os
import subprocess
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import notaus

HIER = Path(__file__).resolve().parent
GROESSEN = [(360, 740), (412, 915)]
ART = {".js": "text/javascript", ".css": "text/css", ".png": "image/png", ".svg": "image/svg+xml", ".woff2": "font/woff2", ".json": "application/json"}
ANTWORTEN = {"/api/status": {"angemeldet": True, "pin_gesetzt": True, "name": "Watson", "ui_sprache": "de"},
             "/api/lebenszeichen": {"chat": None, "auftraege": [], "wartend": 0, "fragen": 0, "seite": "", "notaus": {"an": False, "knopf": True}},
             "/api/fragen": {"fragen": []}}

HAND = r"""<script>window.addEventListener("load", async () => {
  const funde = [], warte = ms => new Promise(r => setTimeout(r, ms)); let gedrueckt = 0;
  const wer = e => !e ? "nichts" : (e.id ? "#" + e.id : e.tagName.toLowerCase() + (typeof e.className === "string" && e.className ? "." + e.className.trim().split(/\s+/)[0] : ""));
  const nenne = e => (e.getAttribute("aria-label") || e.title || e.placeholder || e.textContent || e.id || e.tagName).trim().replace(/\s+/g, " ").slice(0, 50);
  const sichtbar = e => { const r = e.getBoundingClientRect(), s = getComputedStyle(e); return r.width > 2 && r.height > 2 && s.visibility !== "hidden" && s.display !== "none" && +s.opacity > 0.05 && !e.disabled; };
  const finger = (e, wo) => {                         // trifft ein Finger in der Mitte wirklich dieses Teil?
    let r = e.getBoundingClientRect();
    if (r.top < 0 || r.bottom > innerHeight) { e.scrollIntoView({block: "center"}); r = e.getBoundingClientRect(); }
    const x = r.x + r.width / 2, y = r.y + r.height / 2, oben = document.elementFromPoint(x, y); gedrueckt++;
    if (oben && (e === oben || e.contains(oben) || oben.contains(e) || (oben.closest("label") && oben.closest("label").control === e))) return true;
    funde.push(`${wo}: „${nenne(e)}“ lässt sich nicht drücken, darüber liegt ${wer(oben)}`); return false;
  };
  const alles = (wurzel, wo) => {
    for (const e of wurzel.querySelectorAll("button,a[href],input:not([type=hidden]):not([type=file]),textarea,select")) if (sichtbar(e)) finger(e, wo);
    if (document.documentElement.scrollWidth > innerWidth + 1) funde.push(`${wo}: Die Seite ragt rechts ${document.documentElement.scrollWidth - innerWidth} Punkte hinaus`);
  };
  const schreiben = wo => {                           // das Wichtigste: eine Nachricht eintippen können
    const t = document.querySelector("#eingabe"); if (!sichtbar(t)) return funde.push(`${wo}: Das Schreibfeld ist nicht zu sehen`);
    if (!finger(t, wo)) return; t.focus(); if (document.activeElement !== t) funde.push(`${wo}: Das Schreibfeld nimmt keine Eingabe an`); t.blur();
  };
  const offen = () => getComputedStyle(document.querySelector("#menuSeite")).display !== "none";
  try {
    zeigeApp(); await warte(500); schreiben("Start"); alles(document.querySelector("#app"), "Start");
    toast("Probe"); await warte(60); schreiben("Während ein Hinweis da ist"); await warte(4000); schreiben("Nachdem ein Hinweis verschwunden ist");
    for (const k of [...document.querySelectorAll("#menuStart [data-t]")].map(b => b.dataset.t)) {
      document.querySelector("#menuBtn").click(); await warte(60); const b = document.querySelector(`#menuStart [data-t="${k}"]`);
      if (!offen() || !sichtbar(b)) continue;
      const wo = "Menü „" + nenne(b) + "“"; if (!finger(b, "Menü")) continue;
      if (k === "bibel" || k === "stimme" || k === "video") continue;      // eigene Vollbild-Seiten
      b.click(); await warte(250); alles(document.querySelector("#menuSeite"), wo);
      for (let i = 0; i < 4 && offen(); i++) { menuOrt ? menuOeffnen() : menuSchliessen(); await warte(30); }
      schreiben("Nach " + wo);
    }
  } catch (e) { funde.push("Die Probe kam nicht durch: " + e); }
  fetch("/ergebnis", {method: "POST", body: JSON.stringify({funde: [...new Set(funde)], gedrueckt})});
});</script>"""


def browser():
    for w in ("ProgramFiles(x86)", "ProgramFiles"):
        p = Path(os.environ.get(w, "")) / "Microsoft/Edge/Application/msedge.exe"
        if p.exists():
            return p
    return None


def _server(ordner, fertig):
    class S(BaseHTTPRequestHandler):
        def _raus(self, inhalt, art="application/json", code=200):
            self.send_response(code)
            self.send_header("Content-Type", art + "; charset=utf-8")
            self.send_header("Content-Length", str(len(inhalt)))
            self.end_headers()
            self.wfile.write(inhalt)

        def do_GET(self):
            pfad = self.path.split("?")[0]
            if pfad == "/":
                seite = (ordner / "handy.html").read_text(encoding="utf-8")
                return self._raus(seite.replace("</body>", HAND + "</body>", 1).encode("utf-8") if "</body>" in seite else (seite + HAND).encode("utf-8"), "text/html")
            if pfad.startswith("/api/"):
                return self._raus(json.dumps(ANTWORTEN.get(pfad, {})).encode())
            datei = ordner / ("assets/watson-logo.png" if pfad == "/logo.png" else pfad.lstrip("/"))
            if ".." in pfad or pfad == "/sw.js" or datei.suffix not in ART or not datei.is_file():
                return self._raus(b"", "text/plain", 404)
            self._raus(datei.read_bytes(), ART[datei.suffix])

        def do_POST(self):
            daten = self.rfile.read(int(self.headers.get("Content-Length") or 0))
            if self.path == "/ergebnis":
                fertig["r"] = json.loads(daten)
                fertig["da"].set()
            self._raus(b"{}")

        def log_message(self, *a):
            pass
    return ThreadingHTTPServer(("127.0.0.1", 0), S)


def _eine(ordner, breite, hoehe, warten):
    fertig = {"da": threading.Event(), "r": None}
    s = _server(ordner, fertig)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    with tempfile.TemporaryDirectory(prefix="watson-probe-", ignore_cleanup_errors=True) as t:
        p = notaus.popen([str(browser()), "--headless=new", "--disable-gpu", "--no-first-run", "--mute-audio", "--disable-extensions",
                              f"--user-data-dir={t}", f"--window-size={breite},{hoehe}", f"http://127.0.0.1:{s.server_port}/"],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=0x08004000)
        try:
            da = fertig["da"].wait(warten)
        finally:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True, creationflags=0x08000000)   # samt Unterprogrammen
            p.wait(10)
            s.shutdown()
            s.server_close()
    return fertig["r"] if da else {"funde": ["Die Handy-Seite wurde im Browser nicht fertig"], "gedrueckt": 0}


def pruefen(ordner=HIER, warten=60):
    """-> {"funde": [Sätze], "gedrueckt": Zahl}, oder None ohne Browser"""
    if not browser():
        return None
    ergebnisse = [None] * len(GROESSEN)

    def eins(i):
        ergebnisse[i] = _eine(Path(ordner), *GROESSEN[i], warten)
    faeden = [threading.Thread(target=eins, args=(i,)) for i in range(len(GROESSEN))]
    for f in faeden:
        f.start()
    for f in faeden:
        f.join()
    return {"funde": list(dict.fromkeys(x for r in ergebnisse for x in r["funde"])), "gedrueckt": sum(r["gedrueckt"] for r in ergebnisse)}

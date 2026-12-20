# Selbst-Verbesserung: Walter verbessert sein Programm selbst (Design, 20.12.2026)

## Absicht
Jim (kein Programmierer) will, dass Walter sein eigenes Programm **ständig verbessert, ohne ihn viel zu fragen** –
Rat holt er sich bei anderen KIs (Claude, ChatGPT, Gemini). Richtschnur jeder Verbesserung ist der Maßstab
(Jesus und die Bibel), der schon heute Walters Erfinder-Zeit leitet. Sicherungen sind **Schutz vor Versehen**,
kein Misstrauen gegen Walters Absicht („Wo viele Ratgeber sind, findet sich Hilfe“, Spr 11,14).

Anlass: Die heutige Selbst-Wartung (wartung.py) bleibt stecken – 3 Vorschläge warten seit 18./19.12. auf die
Oberprüfung „Claude in der Werkstatt“, die nur passiert, wenn Jim zufällig mit Claude spricht. Echte Verbesserungen
(Ideenbuch, Werkstatt-Wünsche) kann Walter gar nicht selbst umsetzen. Die Fehlersuche liest 2 × 170 Zeilen pro
Nacht ohne Zusammenhang (22.400 Zeilen -> ~2 Monate pro Runde); die 324 Tests laufen nie von selbst.

## Ziele
1. **Gesundheits-Check** jede Nacht und vor/nach jeder Änderung: alle Tests + Pyflakes (kostenlos, ohne KI).
   Die Tests werden dafür mit installiert.
2. **Fehler -> Test -> Reparatur:** Jede Reparatur bringt einen Test mit, der den Fehler zeigt (vorher rot, nachher grün).
3. **Stärkerer Fehlersucher:** Claude Code (Jims Abo) liest ganze Dateien mit Aufrufern; zuerst zuletzt geänderte
   und fehleranfällige Dateien.
4. **Selbst-Beobachtung:** hängender Auftrag (> 30 Min), leere Antwort, angekündigter-aber-nicht-gestarteter Auftrag
   -> Eintrag im Fehler-Sammler, wird nachts verfolgt.
5. **Selbst einbauen ohne Jim:** Reparaturen UND Verbesserungen (Ideenbuch „Einbauen lassen“, Werkstatt-Wünsche,
   gute eigene Ideen) baut Walter nachts selbst ein, wenn alle Bedingungen erfüllt sind (siehe Regeln).
6. **Morgens Bericht** auf Handy/Laptop: „Heute Nacht verbessert: …“ mit Knopf **Rückgängig** je Änderung.

## Nicht-Ziele
- Walter lädt nie selbst etwas zu GitHub hoch und veröffentlicht nichts (das bleibt bei Jim + Claude-Werkstatt).
- Keine großen Umbauten in einer Nacht: höchstens 1 Verbesserung + 2 Reparaturen pro Nacht, je Änderung begrenzte Größe.

## Anti-Ziele (wäre ein Fehlschlag, auch wenn es „funktioniert“)
- Walter startet nach einer Selbst-Änderung nicht mehr / Jim muss Claude holen, um ihn zu retten.
- Jims Verbesserungen aus der Werkstatt und Walters eigene überschreiben sich gegenseitig.
- Jim wird doch ständig gefragt.
- Eine Änderung schwächt still Jims Schutz (PIN, Fingerabdruck, Datenschutz-Wächter, Tresor, Vertrauensstufen).

## Regeln (von Jim bestätigt)
Selbst einbauen nur, wenn ALLES stimmt:
- Arbeit in einer **Werkbank** (Kopie des Programms), nie direkt im laufenden Programm.
- Alle Tests grün + Pyflakes ohne neue Funde + Probestart (import watson_studio; Api()) in der Werkbank.
- **Zwei Ratgeber sagen Ja:** Claude Code (Prüfer-Rolle, ohne Werkzeuge, eigener Aufruf) + ChatGPT-Plan, falls
  verbunden, sonst Gemini, falls verbunden, sonst zwei starke Gratis-Gehirne. Prüffrage enthält den Maßstab:
  „Dient die Änderung dem Nutzer und ist sie im Einklang mit dem Maßstab?“
- Sicherung vorher; nach dem Einbau Probestart im echten Programm, sonst automatisch zurück.
Jim wird gefragt (ein Tipp: „Einbauen?“) nur bei:
1. **Schutz:** Änderungen an tresor.py, waechter*.py, vertrauen.py, den Anmelde-/PIN-/Passkey-/Zwei-Schritt-Teilen
   von handy.py, oder wenn ein Prüfer „berührt Schutz/Sicherheit“ meldet.
2. **Nach außen / Daten:** Änderungen, die Geld, Veröffentlichen/Hochladen oder das Löschen von Nutzerdaten
   betreffen (Prüfer meldet es, oder Code-Muster wie rmtree/unlink auf DATEN, git push, Zahlungen).

## Gewählter Weg (Approaches)
- **A (gewählt): Claude Code als Programmierer in einer Werkbank.** `claude -p` mit nur Read/Edit/Write/Glob/Grep
  und `Bash(python -m pytest:*)`, nur im Werkbank-Ordner, ohne MCP/Einstellungen. Ergebnis = Unterschied
  Werkbank vs. Programm. Stark, nutzt Jims Abo, kann Tests selbst laufen lassen.
- B: Gratis-Gehirne schreiben alt->neu-Ausschnitte (heutiger Weg) – zu schwach für Verbesserungen, oft falsche Funde.
- C: Alles nur vorschlagen, Claude-Werkstatt baut ein – genau das, was heute stecken bleibt.

## Doppeltes Programm (Werkstatt-Kopie)
Auf Jims Laptop gibt es neben dem installierten Programm die Werkstatt-Kopie (Git, `C:\Users\jimme\Code\watson`).
Selbst-Änderungen werden als Patch in `DATEN/selbstverbessert/<nr>.patch` gespeichert und – wenn eine
Werkstatt-Kopie eingetragen ist und sauber auf `main` steht – dort angewendet, getestet und **lokal** committet
(nie gepusht). Ist die Werkstatt-Kopie gerade nicht sauber, bleibt der Patch liegen und die Werkstatt (Claude)
übernimmt ihn beim nächsten Mal; Claude prüft vor jedem Ausrollen auf liegende Patches.

## Dem Builder überlassen
Genaue Prompt-Texte, Größengrenzen je Änderung, Reihenfolge der Fehler-Prioritäten, Aussehen des Morgenberichts
(an vorhandene Meldungen/Lebenszeichen angelehnt), wie Gemini angebunden wird (eigener Schalter, später).

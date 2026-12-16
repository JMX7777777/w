# Skill-Gehirn – Design (W)

**Wunsch (Jim, 16.12.2026):** Wendy soll ein „Skill-Gehirn“ bekommen, lebendiger werden und **selbst entscheiden** –
Jim möchte keine Entscheidungen treffen; gefällt ihm etwas nicht, sagt er es. Skills sollen in seinem Obsidian liegen.
Ähnliche Skills werden zu einem neuen mit dem Besten von beiden; Wendy sucht auch selbst nach guten Skills.

## Ausgangslage
W hat schon „Fertigkeiten“ (`studio/rezepte.py`): Anleitungen, die passend zur Aufgabe mitgegeben werden, gespeichert in
`DATEN/rezepte.json`. Wendy kann sie selbst schreiben (Werkzeug `watson__fertigkeit_schreiben`), fragt aber, solange die
Einstellung `fertigkeiten_ohne_frage` aus ist. Nachts gibt es die Abendrunde (`wachstum.abendrunde`) mit u. a. einer
Widerspruchs-Prüfung, die thematisch nahe Paare findet (`widerspruch.kandidaten`).

## Ziele
1. **Skills in Obsidian:** eine Markdown-Notiz pro Skill in `<Obsidian-Tresor = WATSON_HOME>/06_Skills/`. Jim kann sie
   lesen, ändern, selbst schreiben; W liest den Ordner jedes Mal neu. Archiv: `06_Skills/_Archiv/`.
   Nutzungszähler und Prüf-Merker in `DATEN/skills.json` (nicht in den Notizen, damit Obsidian ruhig bleibt).
   Einmalige Übernahme alter Einträge aus `rezepte.json`.
2. **Wendy entscheidet selbst:** `fertigkeiten_ohne_frage` ist standardmäßig an (auch bei Jim).
3. **Nachts zusammenführen:** bis zu 3 ähnliche Paare pro Nacht; ein Gehirn entscheidet „zusammen“ oder „getrennt“ und
   schreibt bei „zusammen“ den neuen Skill. Neuer Skill gespeichert (Quelle „Zusammengeführt“), beide alten ins Archiv,
   Nutzung addiert. Geprüfte Paare werden gemerkt (neu geprüft nur, wenn sich ein Text ändert).
4. **Nachts selbst suchen:** höchstens ein neuer Skill pro Nacht. Thema aus den Gesprächen des Tages bzw. Wendys
   Interessen, das noch kein Skill abdeckt. Internetsuche → Gehirn schreibt den Skill **in eigenen Worten** (Quelle
   „Internet“, Adressen in der Notiz).
5. **Tagebuch:** Abendrunde zeigt, was gelernt/zusammengeführt wurde.

## Anti-Ziele / Sicherheit (bleibt automatisch, ohne Jim)
- Ein Skill ist nur Text-Anleitung; er gibt **keine** Rechte und hebt keine Schutzregel auf (Fragen vor Handlungen,
  keine Befehle aus Webseiten/E-Mails, Datenschutz-Wächter bleiben).
- Sicherheitsprüfung für jeden Skill aus dem Internet und jeden zusammengeführten: verworfen wird, was Daten versenden,
  Programme herunterladen/installieren, Befehle/Code ausführen, Passwörter/Schlüssel anfassen oder Regeln umgehen
  will, oder Internet-Adressen/Befehlszeilen in den Schritten enthält (Wortfilter + Urteil des Gehirns).
- Nichts wird gelöscht: Löschen und Zusammenführen verschieben ins Archiv.

## Ansätze
- **A (gewählt):** vorhandene Fertigkeiten ausbauen – Speicher nach Obsidian, Abendrunde um zwei Schritte erweitern,
  Paarsuche wiederverwenden. Wenig Neues, alles passt zu Ws Aufbau.
- B: eigenes neues Skill-Modul neben den Fertigkeiten – doppelt, zwei Arten „Anleitung“ verwirren.
- C: fertige Skill-Dateien aus dem Internet unverändert übernehmen – fremder Text als Anweisung, zu riskant.

## Dem Bauenden überlassen
Dateinamen-Bereinigung, genaues Notiz-Format (Frontmatter `wann`, `quelle`, `erstellt`, `quellen`), Prompt-Wortlaut.

# Omega-Bibel – eigenständige Bibel-App (Entwurf)

Stand: 23.12.2026 · Wunsch des Nutzers · Status: von Ben freigegeben (23.12.2026)

## Wozu

Ben gibt Bibelschule und hat in Walter (W) eine umfangreiche Bibel-Abteilung gebaut: Omega/Menge/Luther, Grundtext,
Lexika, Kommentare, Karte, Zeitleiste, Bibelschule. Er will diese Bibel **als eigene App**, die man **ohne Walter**
öffnen kann (und auch aus Walter heraus), die er **auf GitHub hochladen** kann und die später vielleicht anderen
Bibellehrern hilft. Alles darin muss **frei von Urheberrechtsproblemen** sein.

## Ziele

- Eigenständige Windows-App „Omega-Bibel“: eigenes Fenster, eigenes Symbol im Startmenü, läuft offline, kein Konto.
- Enthält alles aus Walters Bibel, was ohne Walter Sinn ergibt: Leser mit Wählregister und Suche, Fassungen
  Omega/Menge/Luther, Worte Jesu rot, Markieren, Notizen, Register, Nebeneinander, Querverweise, Volltextsuche,
  Grundtext + Lexikon/Konkordanz, Kommentare, Personen/Orte/Easton, Zeitleiste, Karte, Bibelschule (Lektionen
  bearbeiten, Arbeitsblatt, Folien), Lesepläne, „Bibel aufs Handy speichern“ entfällt (nur Laptop, siehe Nicht-Ziele).
- Alle schon übersetzten deutschen Texte (Lexikon 22.717, Easton 6.743, Omega-Bibel) kommen mit.
- **EN | DE-Schalter:** Englische Kommentare/Lexikon-Einträge zeigen auf Knopfdruck die gespeicherte deutsche Fassung,
  sofort und offline.
- **Eigene KI:** „📋 Für eigene KI kopieren“ (Text + fertige Anweisung) und „📥 Übersetzung einfügen“ (dauerhaft
  gespeichert, „selbst übersetzt“) – der Nutzer wählt seine KI selbst, die App braucht keine.
- **Zusatz-Module selbst herunterladen:** KingComments (deutsch) und Griechisch-Deutsch-Strong-Lexikon. Die App liefert
  sie **nicht** mit; der Nutzer lädt sie mit einem Knopf selbst von CrossWire, sieht vorher die Lizenz und bestätigt
  „nur für mich persönlich“.
- **Weitere deutsche Bibeln (Bens Wunsch 23.12.):** gemeinfreie Fassungen von CrossWire werden **mitgeliefert**:
  Elberfelder 1871, Elberfelder 1905 (unrevidiert), Textbibel 1906, Tafelbibel 1911, Zürcher 1931, Albrecht NT und
  Psalmen, Luther 1545 (moderne Rechtschreibung), Reinhardt Evangelien, katholisch: Allioli 1839, Grünewald 1924;
  dazu Offene Bibel Studienfassung (CC BY-SA 4.0, noch nicht vollständig). **Nur zum Selbst-Download** (wie
  KingComments): Schlachter 1951 (nicht-kommerziell), Neue evangelistische Übersetzung (nur CrossWire darf verteilen),
  Leonberger Bibel NT (CC BY-NC-ND).
  Nicht übernommen: die modernisierten Fassungen aus github.com/dfoerder/free-bible-translations (dort noch keine
  Lizenz festgelegt; Schlachter 1951 dort „Rechtelage ungeklärt“) – später aufnehmen, falls der Autor eine freie
  Lizenz festlegt. Dächsel-Bibelwerk und Keil & Delitzsch im deutschen Original gibt es nur als Buch-Scans in
  Frakturschrift – eigenes späteres Projekt.
- Walter kann die App öffnen (Menüpunkt „Bibel“ bleibt, öffnet wahlweise die eingebaute Bibel wie bisher).

## Nicht-Ziele (jetzt nicht)

- Handy-/Web-Version, Tailscale, PIN (die App läuft nur am eigenen Laptop).
- Walters KI-Funktionen in der App: „Walter übersetzt“, Lektionen automatisch von Walter, Omega-Prüfungs-Vorschläge,
  Nachtarbeit. (In Walter bleiben sie.)
- Verkauf, Konten, Abrechnung.
- Abgleich von Notizen/Markierungen zwischen Walter und der App (beide haben getrennte Daten).

## Darf auf keinen Fall passieren

- Nicht freie Inhalte im GitHub-Projekt oder im Installer (KingComments, Strong-Lexikon NC-ND, geschützte Bibeln).
- Die App verbraucht Bens Claude-Kontingent oder braucht seinen Schlüssel.
- Walter wird durch den Bau beschädigt oder verändert sich ungewollt.
- Lizenzpflichten (Namensnennung, gleiche Lizenz bei CC BY-SA) werden vergessen.

## Rahmen

- Lizenzen (geprüft 23.12.2026): gemeinfrei – Luther 1912, Menge 1939 (CC0), Rieger, Matthew Henry,
  Jamieson-Fausset-Brown, Keil & Delitzsch, Easton 1897, Natural Earth, KJV (Worte Jesu); laut CrossWire gemeinfrei –
  Matthias Ansorgs Kommentar (vom Autor freigegeben); CC BY 4.0 – STEPBible (Grundtext, Lexikon), OpenBible
  (Querverweise); CC BY-SA 4.0 – Tyndale Open Study Notes, Theographic (Personen/Orte/Ereignisse) und unsere
  Übersetzungen davon. Eigene Werke (Omega-Bibel, Lexikon-Übersetzungen, Worte-Jesu-Zuordnung) – Lizenz wählt Ben.
- Nicht mitliefern: KingComments („Copyrighted; Free non-commercial distribution“), GerStrongsGreek (CC BY-NC-ND 4.0,
  Text darf nicht verändert werden → in der App nie übersetzen/umformen, nur anzeigen).
- Technik wie Walter (Python + Fenster über pywebview, Windows auf Snapdragon/ARM), damit der Code fast 1:1 übernommen
  werden kann. Daten etwa 39 MB (studio/bibel) + 18 MB eigene Übersetzungen – passt in GitHub (keine Datei > 100 MB).

## Wege (betrachtet)

- **A – Omega ist das Original, Walter nutzt dieselben Dateien:** eine Stelle zum Pflegen; mehr Umbau in Walter.
- **B – getrennte Kopie (gewählt):** Omega wird einmal aus Walter herauskopiert und entwickelt sich eigenständig weiter.
  Schnell, unabhängig, Walter bleibt unberührt. Nachteil: Verbesserungen später zweimal.
- **C – Webseite auf GitHub Pages:** läuft auf jedem Gerät ohne Installation, aber fast alles müsste neu gebaut werden.

Ben hat **B** gewählt (23.12.2026): eine einfache, unabhängige Kopie, die man getrennt öffnen kann.

## Von Ben entschieden

- Weg B (Kopie), eigene App „Omega-Bibel“, später auf GitHub (Hochladen nur nach seinem Ja).
- Copy-Paste für beliebige KI, in der App und in Walter (in Walter am 23.12. schon eingebaut, Commit 701b5cd).
- KingComments und Strong-Lexikon nur als Selbst-Download durch den Nutzer.
- Alles im Projekt muss frei verwendbar sein.
- Beim ersten Start übernimmt die App **einmal alles** aus Walter: Markierungen, Notizen, Register, Lektionen,
  Lesepläne, eingefügte/übersetzte Texte (Ben, 23.12.2026). Danach getrennte Daten.

## Dem Bauenden überlassen (Vorschläge von James)

- **Ort:** neues Projekt `C:\Users\NAME\Code\omega-bibel` (eigenes Git), Daten des Nutzers in
  `%LOCALAPPDATA%\OmegaBibel` (Markierungen, Notizen, Lektionen, eingefügte Übersetzungen, Zusatz-Module).
- **Aufbau:** kleine Python-App: `omega.py` (Start, Fenster), Server nur auf 127.0.0.1 mit zufälligem Port und
  Einmal-Schlüssel (wie Walters Laptop-Bibel), `bibel.py`/`bibliothek.py`/`schule.py` aus Walter kopiert und von
  Walter-Pfaden gelöst; `omega.html` = Bibel- und Schul-Teil aus Walters Handy-Seite herausgelöst, ohne Chat, Login,
  Einstellungen von Walter. Tests aus Walter mitnehmen (test_bibel, test_bibliothek, Schul-Tests).
- **Bibelschule ohne Walter:** Lektionen bearbeiten, Arbeitsblatt, Folien, Lesepläne bleiben. „Neue Lektion“ und
  „Lektion ändern lassen“ laufen über Copy-Paste: die App kopiert eine Anweisung, der Nutzer fügt die Antwort seiner KI
  (fester Textaufbau) wieder ein.
- **EN | DE:** ein Schalter oben im Kommentar-/Lexikonbereich, merkt sich die Wahl; ohne deutsche Fassung zeigt DE den
  englischen Text mit den Copy-Paste-Knöpfen.
- **Weitere Bibeln:** aus den CrossWire-Paketen (zText) einmalig ins App-Format umwandeln (wie tools/bibel_daten.py bei
  Menge), Verszählung gegen Luther 1912 abgleichen, damit Nebeneinander, Querverweise und Grundtext passen; Fassungs-
  Auswahl im Leser mit Gruppen (heute / klassisch / katholisch / selbst geladen). Prüf-Skript kennt die erlaubten
  Fassungen.
- **Zusatz-Module:** Seite „Zusatz-Module“ mit Lizenztext; Download der CrossWire-Pakete (raw zip), eigener Leser für
  die SWORD-Formate zCom (KingComments) und zLD (Strong-Lexikon); KingComments erscheint als weiterer Kommentar,
  Strong-Lexikon neben dem Grundtext-Lexikon; beide mit Hinweis „nur persönlich, nicht weitergeben“; keine
  Copy-Paste-/Übersetzungsknöpfe beim Strong-Lexikon (keine Bearbeitung erlaubt).
- **Installer:** wie bei Walter (setup.ps1 / bauen.ps1 / Starter), eigener Startmenü-Eintrag „Omega-Bibel“.
- **Walter:** Menüpunkt „Bibel“ bleibt wie heute; zusätzlich öffnet Walter die Omega-App, wenn sie installiert ist
  (kleiner Knopf „In Omega-App öffnen“). Sonst keine Änderung an Walter.
- **Lizenz des Codes:** GPL v3 wie W (Ben kann anders entscheiden); Daten behalten ihre Lizenzen, Quellenliste
  `QUELLEN.md` + Lizenzhinweise in der App („Über“-Seite). Omega-Bibel und eigene Übersetzungen: Vorschlag CC BY-SA 4.0.
- **Prüfung vor GitHub:** Skript, das alle Dateien gegen eine Liste erlaubter Quellen prüft und abbricht, wenn etwas
  Unbekanntes (z. B. ein Zusatz-Modul) im Projekt liegt.

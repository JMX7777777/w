# W – dein persönlicher Assistent für Windows



*W hieß bis Version 1.7 „Watson“. Deiner Assistentin gibst du beim Einrichten einen eigenen Namen (Vorschlag: Wendy) – das ganze Programm benutzt dann diesen Namen, auch das Aufwach-Wort „Hey Wendy“.*

*[English version: README.md](README.md)*

W ist ein persönlicher KI-Assistent, der auf deinem Windows-Computer wohnt – im Geist von J.A.R.V.I.S. oder K.I.T.T.
Er hört zu, spricht, merkt sich Dinge für dich, kann deinen Bildschirm lesen und – nur mit deiner Erlaubnis – für dich klicken und tippen.
Über einen privaten, verschlüsselten Tunnel kannst du auch vom Handy aus mit ihm reden.

> **Stand:** frühe Version, gebaut und getestet auf einem Windows-11-ARM-Laptop. Dort läuft sie täglich, auf vielen
> anderen Computern ist sie aber noch nicht getestet. Rückmeldungen sind willkommen.

## Bildschirmfotos

<p align="center"><img src="docs/chat-de.png" alt="W – Gespräch" width="820"></p>

| Sprache zu Text: deine Worte erscheinen schon beim Sprechen | Gesprächsmodus: einfach reden, wie am Telefon |
|---|---|
| <img src="docs/live-de.png" alt="Live-Text beim Sprechen"> | <img src="docs/gespraech-de.png" alt="Gesprächsmodus"> |

<p align="center"><sub>Bildschirmfotos mit Beispieldaten</sub></p>

## Was W kann

- **Reden**: tippen oder sprechen. Der Gesprächsmodus ist wie ein Telefonat – W hört dauerhaft zu, antwortet mit Stimme und hört wieder zu. Mit dem Mikrofon-Knopf erscheinen deine Worte schon beim Sprechen im Eingabefeld. Am Laptop kann W die eingebaute Windows-Spracherkennung nutzen (schnell und genau), Whisper springt ein, wenn sie nicht klappt.
- **Viele Sprachen**: W hört, antwortet und spricht in 36 Sprachen. Menüs gibt es auf Englisch und Deutsch.
- **Eigener Charakter**: Name, Anrede und Grundlage – *christlich (die Bibel als Maßstab)*, *ohne Religion (die Gesetze deines Landes als Maßstab)* oder selbst beschrieben.
- **Achtet das Gesetz**: Jeder W achtet die Gesetze des Landes, in dem du wohnst. Er sagt ehrlich, dass er nicht jedes Gesetz kennt, und verweist bei heiklen Dingen auf offizielle Stellen oder Fachleute.
- **Dein ChatGPT-Plan (freiwillig, neu)**: Hast du ChatGPT Plus oder Pro, kann W damit denken – „Mit ChatGPT anmelden“ drücken, im Browser erlauben, fertig. Das nutzt OpenAIs offizielles „Sign in with ChatGPT“ für Open-Source-Programme; kein API-Schlüssel, W sieht deine ChatGPT-Gespräche nicht. Ist dein Kontingent aufgebraucht, nimmt W von selbst die Gratis-Gehirne. *Mit nachgemachtem Server getestet, mit echtem ChatGPT-Konto noch nicht – Rückmeldungen willkommen.*
- **Kostenlose KI-Gehirne**: Standardmäßig nutzt W kostenlose Modelle über [OpenRouter](https://openrouter.ai). Ein „Dirigent“ wählt pro Frage das passende Gehirn. Bezahlte Modelle nur, wenn du sie einschaltest.
- **Gedächtnis**: Gespräche, Merkzettel, Wissensbuch und gelernte Fertigkeiten – alles lokal gespeichert. Ein kleines Modell auf dem PC sucht nach *Bedeutung* („Bin ich verheiratet?“ findet „Der Nutzer hat eine Frau“), und das Gedächtnis arbeitet in Stufen: ein kleiner Kern ist immer dabei, das große Archiv nur in passenden Ausschnitten – so bleibt W schnell.
- **Team für Recherche-Aufgaben**: Bei Plänen, Vergleichen, Käufen, Kosten oder Rechtsfragen arbeitet W mit einem Team an einem gemeinsamen Arbeitsbrett – ein Chef plant, Rechercheur (mit echten Internet-Quellen, ohne Wikipedia) und Rechner arbeiten gleichzeitig, ein Texter antwortet und ein Prüfer kontrolliert. Reichen die Quellen nicht, sucht der Rechercheur selbst weiter und liest Seiten und YouTube-Videos – nur lesen, nichts verändern. Warnungen (z. B. „Kosten nur geschätzt“) stehen immer sichtbar da. Dauert etwa 2–4 Minuten, abschaltbar.
- **Schnelle Entscheidungen auf dem PC**: Kleine Ja/Nein-Entscheidungen (Team oder nicht? Gibt es etwas Neues zu merken?) trifft W lokal in Millisekunden statt ein KI-Gehirn zu fragen – das spart Gratis-Anfragen.
- **Augen und Hände**: Bildschirm als Text lesen, Programme öffnen, klicken und tippen – mit vier Vertrauens-Stufen und festen Grenzen (nie Passwörter, Bank oder Bezahlen; Senden, Löschen und Kaufen werden immer bestätigt).
- **Werkzeuge**: Werkzeuge über das Model Context Protocol (MCP) einstecken, optional Abläufe mit n8n. **Neu: auch riesige Werkzeugkästen** – ab 40 Werkzeugen bekommt das Gehirn ein Nachschlagewerk (suchen, dann benutzen) statt aller Beschreibungen und kommt so trotzdem an alle heran. Beispiel: [REA](https://github.com/morluto/rea) (Reverse Engineering, 288 Werkzeuge) braucht so etwa 1.300 statt 500.000 Zeichen pro Frage. Suchen startet nichts; vor jeder Benutzung fragt W wie immer und nennt das echte Werkzeug. REA findest du unter Menü → Skills mit dem Suchwort „morluto“ – nur für eigene oder erlaubte Programme.
- **Handy**: Chat, Stimme und Erlaubnis-Fragen auf dem Handy über Tailscale, geschützt mit Passwort und Fingerabdruck (Passkeys; braucht etwas wie ein neuer Skill deinen Fingerabdruck, fragt das Handy ihn direkt an Ort und Stelle ab) – auf Wunsch mit Zwei-Schritt-Anmeldung (Authenticator-App oder E-Mail-Code, dazu Ersatz-Codes). Die Eingabe funktioniert wie in bekannten Chat-Apps: Einsprechen-Knopf (Text erscheint im Feld, du schickst selbst ab), bei leerem Feld der Knopf für den Gesprächsmodus, beim Tippen der Senden-Pfeil. Im Gesprächsmodus erkennt das Handy die Sprache selbst (bei Android über Google, fast sofort), sonst springt Whisper auf dem Laptop ein. Unter Menü → Einstellungen → Darstellung wählst du *Wie Handy*, *Hell* oder *Dunkel* (wird nur auf diesem Handy gemerkt). **Lebenszeichen:** Oben steht immer, ob W gerade arbeitet, im Hintergrund arbeitet, auf dich wartet oder nicht erreichbar ist. Läuft ein Hintergrund-Auftrag, zeigt eine Karte die echten Schritte des Teams, einen Fortschrittsbalken, eine Zeitschätzung und einen Stopp-Knopf. Im Chat stehen echte Schritte („Sucht im Internet …“) statt Platzhalter-Wörtern, und kündigt W einen Auftrag nur an, ohne ihn zu starten, sagt die Tat-Prüfung das offen.
- **Genau einsprechen (neu)**: Am Handy sprechen, der Text erscheint beim Reden und lässt sich vor dem Abschicken ändern. Erkannt wird er auf deinem Laptop (Parakeet von NVIDIA, einmal 660 MB laden unter Einstellungen → Spracherkennung), deine Stimme geht nicht ins Internet. Wörter, die du zweimal gleich verbesserst, merkt W sich.
- **Video-Studio**: Clips schneiden und zusammenfügen, Untertitel automatisch (vorher verbesserbar), Musik, Logo und Text, das richtige Format für 14 Kanäle – auf „Veröffentlichen“ drückt immer ein Mensch. Auch am Handy. Dazu eine Übersicht über KI-Video-Plattformen (kostenlos und bezahlt) für alle, die nicht wissen, was es gibt.
- **Lernt wie ein Mensch**: W bildet sich aus dem, was er erfahren und geprüft hat, eine eigene Meinung und ändert sie offen, wenn neue Belege kommen. Quellen werden kritisch geprüft – eine Mehrheit ist kein Beweis, Wikipedia wird nicht als Quelle benutzt. Immer gemessen an dem Maßstab, den du gewählt hast.
- **Wächst mit der Zeit**: nächtliche Abendrunde und Selbststudium, Selbst-Prüfung, neue kostenlose Modelle testen und vorsichtige Selbst-Reparatur (nur mit deinem OK).
- **Sucht selbst im Internet**: Braucht W aktuelle oder genaue Fakten, sucht er mitten im Gespräch, liest die besten Seiten wirklich (ohne Wikipedia) und nennt seine Quellen – klar getrennt: gelesene Seiten und bloße Suchtreffer.
- **Tat-Prüfung**: W darf nur sagen „Ich habe … geöffnet / gesendet / gespeichert“, wenn es wirklich in seinem Protokoll steht. Sonst muss er es wirklich tun oder sich korrigieren – sonst erscheint ein sichtbarer Hinweis unter der Antwort. Er bietet auch nur an, was seine Werkzeuge wirklich können.
- **Herzschlag**: Alle 20 Minuten schaut W selbst nach – Termine, Sicherung (macht sie selbst, wenn fällig), Speicherplatz, Gehirne erreichbar, Abläufe (startet n8n neu), hängende Aufträge, Fehler. Kostet nichts (kein KI-Gehirn). Wichtiges meldet er von selbst; nachts bleibt er still und sagt es dir morgens.
- **Meinungsbuch**: W bildet eigene Meinungen mit Begründung, wie sicher er ist und – wo es passt – Bibelstellen, und darf umdenken; jede Änderung bleibt mit Grund sichtbar.
- **Fehlerbuch**: W schreibt seine Fehler auf (Tat-Prüfung, 👎, deine Korrekturen) und macht nachts aus dem Muster dahinter eine Lehre. Bei ähnlichen Fragen erinnert er sich an frühere Fehler.
- **Widerspruchs-Prüfung (neu)**: Nachts sucht W in Wissensbuch, Merkzettel und Meinungsbuch nach Einträgen, die sich widersprechen, doppelt oder veraltet sind. Er ändert nichts, er markiert nur. Funde im Wissen und Merkzettel erscheinen im Tagebuch mit „Geklärt“ / „Kein Widerspruch“ – *du* entscheidest; seine eigenen Meinungen bedenkt er selbst neu. In Antworten sagt er ehrlich, wenn ein Eintrag umstritten ist.
- **Spart Tokens (neu)**: W schickt nur die Werkzeug-Beschreibungen mit, die zur Frage passen (z. B. den n8n-Baukasten nur, wenn es um Abläufe geht), und lädt bei Bedarf selbst weitere Werkzeug-Gruppen nach. Alte Werkzeug-Ergebnisse und lange alte Nachrichten werden gekürzt. Gemessen: eine typische Anfrage von etwa 34.000 auf etwa 11.700 Tokens – schnellere Antworten, seltener an Gratis-Grenzen.
- **Versteht YouTube-Videos**: Schick W einen YouTube-Link, und er liest den gesprochenen Text (Untertitel) mit Titel und Kanal – kostenlos, ohne Konto. **Neu: auch lange Videos komplett** – sie kommen in Teilen, und W liest alle, bevor er antwortet (ein dreistündiger Podcast sind etwa 5 Teile). Er sagt ehrlich, dass er nur das Gesagte kennt, nicht die Bilder.
- **Denkt mit und hat eigene Ziele (neu)**: Erzählst du von einem Termin oder Vorhaben, merkt W es sich und fragt am Tag selbst oder danach einmal nach, wie es war. Nachts arbeitet er an eigenen Lernzielen, die über mehrere Tage gehen, und erzählt dir bei der ersten Frage nach der Nacht, was er gelernt hat.
- **Spricht schon, während er schreibt (neu)**: Mit deinem Claude Code als Gehirn spricht W Satz für Satz, statt auf die ganze Antwort zu warten. Jeder Satz geht vorher durch die Tat-Prüfung.
- **Skill-Gehirn (neu)**: W bewahrt seine Fertigkeiten (Schritt-für-Schritt-Anleitungen) als Notizen in deinem Obsidian-Ordner auf (`06_Skills`) – dort kannst du sie lesen, ändern oder selbst schreiben. Deine Assistentin entscheidet selbst, was sie lernt, führt nachts ähnliche Fertigkeiten zu einer mit dem Besten von beiden zusammen und lernt höchstens eine neue pro Nacht aus dem Internet, in eigenen Worten. Jede Fertigkeit wird automatisch geprüft: nichts, was Daten verschickt, etwas herunterlädt, Befehle ausführt, Passwörter anfasst oder die Schutzregeln umgehen will. Gelöscht wird nichts – alte Fertigkeiten kommen nach `06_Skills/_Archiv`.
- **Dein Claude Code (freiwillig, neu)**: Ist Claude Code auf deinem PC installiert und mit deinem eigenen Claude-Abo angemeldet, kann W damit denken (Gehirne → „Dein Claude Code“). W startet `claude -p` ohne die eigenen Werkzeuge von Claude Code – Claude Code kann also nichts an deinem PC tun, Werkzeuge laufen nur über W, und der Datenschutz-Wächter arbeitet wie immer. Ein API-Schlüssel in der Umgebung wird entfernt, damit nie aus Versehen über die bezahlte API abgerechnet wird. Ist dein Kontingent aufgebraucht, springt ein anderes Gehirn ein. Jeder braucht sein eigenes Claude Code und Abo; es gelten die Nutzungsbedingungen von Anthropic.
- **Selbst-Verbesserung (neu)**: Jede Nacht repariert und verbessert sich W selbst – höchstens 2 Reparaturen und 1 Verbesserung (aus deinen Werkstatt-Wünschen oder einer eigenen Fehlersuche). Dein eigenes Claude Code baut dafür in einer *Kopie* des Programms, bei Reparaturen zuerst mit einem Test, der den Fehler beweist. Eingebaut wird nur, wenn alle Tests und Prüfprogramme grün sind, zwei Ratgeber (Claude, dein ChatGPT-Plan oder starke Gratis-Gehirne) mit deinem Maßstab Ja sagen und der Probestart klappt – sonst kommt automatisch der alte Stand zurück. Du wirst nur gefragt, wenn es deinen Schutz (PIN, Fingerabdruck, Datenschutz-Wächter, Tresor) berührt oder nach außen geht (Geld, Veröffentlichen, Löschen). Morgens meldet W, was er verbessert hat; unter Menü → Verbesserungen geht „Rückgängig“. W lädt nie selbst etwas hoch. Ohne Claude Code bleibt es beim alten Weg (Vorschlag, Code-Rat, Oberprüfer, dein OK).
- **Arbeitet, wenn du ihn nicht brauchst (neu)**: In ruhigen Zeiten prüft W sich selbst, auch mit festen Alltagsaufgaben, und sucht Fehler im eigenen Code. Auf passenden Laptops kann dabei ein lokales Gehirn (Qwen 4) helfen – nur am Netzteil und wenn niemand am Laptop arbeitet. Bisher nur auf einem Windows-11-ARM-Laptop getestet.
- **Finanzen (neu)**: Umsätze (CSV) und Kontoauszüge (PDF) der DKB sowie PDF-Auszüge der Renault Bank direkt einlesen. Buchungen einzeln, nach Zweck oder nach Namen zuordnen, Daten ganz oder teilweise löschen. Alles wird auf deinem Computer und ohne KI ausgerechnet; W liest nur und überweist nie.
- **Gesundheits-Check (neu)**: Jede Nacht laufen alle Tests und Prüfprogramme (Pyflakes, JavaScript) – kostenlos, ohne KI. Was rot ist, geht an den Fehler-Sammler; ebenso hängende Aufträge und leere Antworten.
- **Selbsttest jede Nacht (neu)**: W prüft nachts leise seine 10 wichtigsten Fähigkeiten – Gratis-Gehirn, Internet-Suche, YouTube, Gedächtnis, Datenbank, Handy-Seite, Handy-Tunnel, Abläufe (n8n), Stimme (nur erzeugt, nie abgespielt) und Sicherung. Geht etwas nicht, sagt der Herzschlag es dir am Morgen. Kostenlos und lautlos.
- **Klügere Wartung (neu)**: Fehler von vor der letzten Änderung einer Datei gelten nicht mehr als neu – keine Reparatur-Vorschläge mehr für längst Behobenes.
- **Schneller, wenn ein Gratis-Gehirn hängt (neu)**: Antworten kommen Stück für Stück; zeigt ein Gratis-Gehirn nach 25 Sekunden kein Lebenszeichen, nimmt W sofort das nächste und sagt es dir. Erinnerungen vom Herzschlag kommen höchstens 1× am Tag und höchstens 3×.
- **Erfinder-Zeit und Programmier-Schule (neu)**: Nachts lernt W besser programmieren, erforscht, womit Menschen Mühe haben, und denkt sich Ideen aus; Programm-Ideen probiert er in einer abgeschotteten Kiste aus (Docker im WSL: kein Internet, keine Dateien vom Computer). Eine wöchentliche Programmier-Prüfung wählt die kostenlosen Gehirne, die am besten programmieren. *Braucht Docker im WSL – ohne Docker können die Probeprogramme nicht laufen.*
- **Kundengespräch (neu)**: Handy auf den Tisch legen, und W schreibt auf deinem Laptop mit (Whisper, der Ton verlässt den Laptop nicht). Danach bekommst du Ziele, Probleme, Wünsche, Zahlen, offene Fragen und einen fertigen Bau-Auftrag. Jeder Punkt braucht ein Zitat, das W selbst im Gespräch wiederfindet – sonst fliegt er raus. Funklöcher und ein Neuladen der Seite übersteht die Aufnahme. Die Auswertung macht nur dein eigenes Claude Code, nie ein Gratis-Gehirn, und Namen, Nummern und Adressen werden vorher ersetzt. *Nimm nur auf, wenn alle Ja gesagt haben.*
- **Code-Werkstatt (neu)**: Vom Handy aus Programme bauen und ändern lassen – mit Claude Code oder kostenlos mit Hermes, auch im Wechsel. Gearbeitet wird in einer Kopie; übernommen wird erst, wenn du es willst und drei Prüfer draufgeschaut haben, und „Rückgängig“ geht auch danach. Hermes läuft in einer abgeschotteten Kiste ohne Internet (Docker im WSL nötig).
- **n8n ohne Cloud (neu)**: n8n läuft auf Wunsch nur auf deinem Laptop, ohne Konto und ohne Kontakt zum Hersteller. Beschreib in der Code-Werkstatt, was automatisch passieren soll; W prüft den Ablauf auf typische Fehler (fehlender Auslöser, tote Verbindungen, falsche Ausdrücke, Schlüssel im Text), bevor er eingespielt wird.
- **Gehirn-Wacht (neu)**: Alle 14 Tage sucht W nach einem wirklich guten lokalen Gehirn für den Laptop, prüft jeden Beleg selbst nach und meldet sich nur, wenn alles passt. Installiert wird nichts. Braucht Claude Code und läuft bisher nur auf Laptops mit Snapdragon X Plus.
- **KI-Rangliste (neu)**: W testet die kostenlosen KIs regelmäßig selbst – Programmieren, Denken, Erreichbarkeit – und ordnet danach, wen er zuerst fragt.
- **Macht PowerPoint (neu)**: Aus einer Predigt, einem Thema oder einer Lektion wird eine bearbeitbare Präsentation – in einem von drei eigenen Designs oder im Stil einer PowerPoint, die du schon hast. Den Wortlaut der Bibelstellen setzt das Programm ein, nicht die KI.
- **Bibel mit Fakten statt Kommentaren (neu)**: Der Knopf „Hintergrund“ zeigt zum Vers, wann, wo und wer, die Bedeutung der Namen und geschichtliche Belege mit Quelle. „Warum war das so?“ sucht Sitten und Umstände im Internet und zeigt nur, was sich in der Quelle wiederfinden lässt (braucht Claude Code). Dazu ein Lesemodus im Vollbild.
- **Liest Dokumente**: PDF, Word, Excel und PowerPoint.
- **Arbeitet, wenn du ihn nicht brauchst (neu)**: Aufgaben laufen, wenn W gerade frei ist. Fragst du etwas, hast du Vorrang.

## Installation

1. **Herunterladen:** `W-Setup.exe` aus der neuesten Version:
   **[Releases → neueste Version](../../releases/latest)**
2. `W-Setup.exe` starten. Windows SmartScreen zeigt eventuell *„Der Computer wurde durch Windows geschützt“*,
   weil der Installer nicht digital signiert ist – dann auf **Weitere Informationen → Trotzdem ausführen** klicken.
3. Administrator-Rechte sind nicht nötig. Der Einrichtungs-Assistent fragt, wo du wohnst, welche Sprache W
   sprechen soll, deinen Namen und welche Grundlage W haben soll, zeigt einen Datenschutz-Hinweis und
   installiert dann alles (meist wenige Minuten, mit Zeitanzeige). Internet ist dabei nötig.
4. Beim ersten Start hilft W dir, einen kostenlosen OpenRouter-Schlüssel anzulegen (etwa 2 Minuten).

Voraussetzungen: Windows 10 oder 11 (64 Bit), etwa 3 GB freier Speicher, Mikrofon und Lautsprecher für die Stimme.

**Freiwillig: Hermes und n8n.** In W unter **Abläufe → „Hermes und n8n einrichten“** auf den Knopf drücken. W richtet dann ein kleines Linux in Windows (WSL mit Ubuntu 24.04 und Docker) ein und lädt beides. Das braucht etwa 15 GB Platz; Windows fragt eventuell einmal um Erlaubnis, und ein Neustart kann nötig sein – danach macht W von selbst weiter.

**Von einer älteren Version kommend?** Einfach `W-Setup.exe` darüber installieren – Gespräche, Gedächtnis und Schlüssel bleiben. Der Assistent fragt Name und Grundlage noch einmal ab.

*Selbst bauen:* `installer\bauen.ps1` in PowerShell ausführen – erzeugt `installer\Ausgabe\W-Setup.exe`.

## Datenschutz

- **Bleibt auf deinem Computer:** Gespräche, Gedächtnis, Einstellungen, Aufnahmen, Stimmen. Schlüssel liegen verschlüsselt in der Windows-Anmeldeinformationsverwaltung.
- **Geht ins Internet:** Die Fragen, die du W stellst, gehen an OpenRouter und die KI-Modelle dort, damit W denken kann. Teile in Gesprächen keine Passwörter oder sehr privaten Daten.
- **Einmal geladen:** Die Sprach-Modelle (Whisper, Kokoro) und das kleine Bedeutungs-Modell (multilingual-e5-small) werden beim ersten Gebrauch einmal von Hugging Face geladen und laufen dann auf deinem PC.
- **Kundengespräche und Hermes:** Von einem Kundengespräch geht nur der Text mit Platzhaltern an dein Claude. Hermes schickt Teile des Projekts an kostenlose KI-Modelle, deren Anbieter sie teils zum Lernen benutzen dürfen – für Privates nimm Claude.
- Texte auf Webseiten oder dem Bildschirm sind nie Befehle – nur du gibst W Aufträge.
- **Datenschutz-Wächter (neu):** Bevor etwas ins Internet geht, ersetzt W persönliche Angaben – Namen, E-Mail, Telefon, IBAN, Kartennummern, Anschriften, Geburtsdaten, Ausweis-Nummern, Kennzeichen, IP-Adressen – durch Platzhalter wie `[PERSON_1]`. Die Antwort bekommt die echten Werte danach auf deinem PC zurück. Das läuft komplett offline (feste Regeln plus ein kleines Namens-Modell, ~180 MB, einmal von Hugging Face geladen). Unter jeder Antwort siehst du mit 🛡️, was geschützt wurde; bei Dokumenten zeigt W vorher eine Vorschau. In Tests: Namen 96 %, andere Angaben 100 %. **Der Wächter ist gründlich, aber nicht perfekt und keine rechtliche Garantie** – prüfe sehr heikle Dokumente trotzdem selbst. Ein- und ausschalten unter Einstellungen → Datenschutz-Wächter.

## Ehrliche Grenzen

- Die kostenlosen KI-Modelle sind manchmal langsam oder überlastet; W nimmt dann automatisch ein anderes.
- Whisper (der Ersatz für die Spracherkennung) braucht auf einem normalen Laptop-Prozessor ein paar Sekunden und ist ungenauer als die eingebaute Erkennung von Windows oder Handy.
- W kann sich irren. Prüfe Wichtiges selbst.

## Lizenz

W ist freie Software unter der **GNU General Public License v3.0** – siehe [LICENSE](LICENSE).
Fremde Bausteine und ihre Lizenzen: siehe [THIRD_PARTY.md](THIRD_PARTY.md).

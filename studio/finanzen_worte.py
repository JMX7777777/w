"""Wörterbuch für „Finanzen“ (01.01.2027, Wunsch des Nutzers): Eine Waschmaschine gehört zum Haushalt, auch wenn sie von Amazon kommt.
Alles läuft auf dem Laptop, nichts davon fragt ein Gehirn.

ware()     sicher: Was gekauft wurde. Es zählt das Wort, das zuerst im Text steht („Staubsauger …, tolles Geschenk“ ist ein Staubsauger).
haendler() sicher: bekannte Läden und Anbieter.
hinweis()  unsicher: ein Wort wie „Auto“ oder „Urlaub“. Das legt Watson zum Abnicken vor und entscheidet es nicht allein.
"""
import functools
import gzip
import re
from pathlib import Path

_WAREN = {
    "Geschenke": r"\bgeschenk\b(?!\s*(?:für|idee|papier))|geburtstagsgeschenk|weihnachtsgeschenk|hochzeitsgeschenk|\bgeschenkgutschein|geschenk für (?!mama|papa|männer|frauen|kinder|damen|herren|ihn|sie)",
    "Haushalt": r"waschmaschine|waschtrockner|wäschetrockner|trockner\b|geschirrspüler|spülmaschine|spuelmaschine|geschirrsp|kühlschrank|kuehlschrank|gefrierschrank|gefriertruhe|kühltruhe|"
                r"staubsauger|saugroboter|wischroboter|wischmopp|\bmopp\b|\bwischer\b|dampfreiniger|backofen|\bherd\b|kochfeld|dunstabzug|mikrowelle|heißluftfritteuse|airfryer|fritteuse|"
                r"wasserkocher|kaffeemaschine|kaffeevollautomat|\btoaster|\bmixer|küchenmaschine|kuechenmaschine|thermomix|pfanne\b|kochtopf|\btopf\b|topfset|\btöpfe\b|besteck|geschirr|\bteller\b|"
                r"\bgläser\b|trinkglas|\btassen?\b|messerset|küchenmesser|schneidebrett|backform|brotdose|frischhalte|vorratsdose|müllbeutel|mülleimer|waschmittel|weichspüler|spülmittel|"
                r"putzmittel|\breiniger|entkalker|\bschwämme?\b|handtuch|handtücher|geschirrtuch|bettwäsche|spannbettlaken|bettlaken|\bkissen|bettdecke|matratze|lattenrost|\bgardine|vorhang|"
                r"\brollo\b|teppich|\blampe\b|\bleuchte|stehlampe|deckenleuchte|glühbirne|led[- ]birne|\bregal|\bkommode|kleiderschrank|\bschrank\b|\bsofa\b|\bcouch|\bsessel\b|\bstühle?\b|esstisch|"
                r"schreibtisch|\btisch\b|bügeleisen|bügelbrett|wäscheständer|wäschekorb|kleiderbügel|duschkopf|duschvorhang|\bwasserhahn|toilettensitz|klobürste|ventilator|luftentfeuchter|heizlüfter|"
                r"bohrmaschine|akkuschrauber|schraubendreher|werkzeugkoffer|werkzeugset|\bdübel|\bschrauben\b|wandfarbe|farbroller|\bleiter\b|verlängerungskabel|steckdosenleiste|rasenmäher|"
                r"gartenschlauch|blumenerde|blumentopf|gießkanne|rauchmelder|batterien\b",
    "Kinder & Schule": r"\bspielzeug|\blego\b|playmobil|\bpuppe|kuscheltier|plüschtier|\bpuzzle|brettspiel|kinderspiel|holzspielzeug|bauklötze|kinderwagen|buggy\b|kindersitz|babyphone|\bwindeln?\b|"
                       r"feuchttücher|\bbaby|schnuller|fläschchen|strampler|kinderkleid|kinderschuh|kinderbett|kinderzimmer|kinderfahrrad|laufrad|\broller für kinder|schulranzen|schulrucksack|federmäppchen|"
                       r"buntstifte|wachsmalstifte|filzstifte|malbuch|malkasten|wasserfarben|fingerfarben|bastelset|\bbasteln|\bknete\b|kinderbuch|tonies?\b|toniebox|schulheft|klassenfahrt|schulessen|kita[- ]?beitrag",
    "Auto & Reise": r"scheibenwischer|motoröl|\bautoreifen|winterreifen|sommerreifen|ganzjahresreifen|autobatterie|wagenheber|starthilfe|autopflege|autositzbezug|\bauto[- ]?(?:teile|zubehör|reparatur|versicherung)|"
                    r"kofferraum|bremsbeläge|bremsscheiben|zündkerze|scheibenreiniger|tankrechnung|\bkoffer\b|reisekoffer|\bhotel|ferienwohnung|\bflug(?:ticket|buchung)?\b|fahrkarte|fahrradschlauch",
    "Gesundheit": r"\bvitamin|magnesium|ibuprofen|paracetamol|nasenspray|\bpflaster\b|verbandskasten|blutdruckmessgerät|fieberthermometer|nahrungsergänzung|\bomega[- ]3|probiotik|\btabletten|\bkapseln\b(?!.*kaffee)|"
                  r"zahnbürste|zahnpasta|zahnseide|kontaktlinsen|lesebrille|massage(?:gerät|pistole)|physiotherapie",
    "Lebensmittel": r"kaffeebohnen|kaffeekapseln|\bschokolade|\bgewürz|\bnudeln\b|olivenöl|\bmüsli|haferflocken|\bshampoo|duschgel|toilettenpapier|küchenrolle|deodorant|sonnencreme",
    "Einkaufen": r"\bhandyhülle|schutzfolie|ladekabel|ladegerät|powerbank|kopfhörer|lautsprecher|\blaptop|notebook|\btablet\b|smartphone|monitor\b|tastatur|drucker(?:patrone)?|\bssd\b|usb[- ]stick|speicherkarte|"
                 r"\bhose|\bjeans\b|\bjacke|t-shirt|\bhemd\b|\bkleid\b|\bpullover|\bsocken|\bunterwäsche|\bschuhe\b|sneaker|\bstiefel|\bgürtel\b|armbanduhr|handtasche|rucksack",
    "Freizeit": r"\broman\b|taschenbuch|hörbuch|\bzelt\b|schlafsack|campingstuhl|angelrute|\bhantel|yogamatte|fitnessband|gitarre|\bnoten(?:heft|ständer)|nintendo|playstation|\bxbox",
}
_LAEDEN = {
    "Spenden & Gemeinde": r"open doors|compassion|world vision|\bsos[- ]kinderd|\bcaritas|diakonie|rotes kreuz|\bunicef|brot für die welt|bibelgesellschaft|bibelbund|gemeindebund|bund freikirch|evangeliums|welthungerhilfe",
    "Lebensmittel": r"\bmarktkauf|\bglobus\b|\bhit markt|\bnp[- ]markt|\bnah ?und ?gut|nahkauf|denns|denn.?s bio|\bbiomarkt|reformhaus|\bcap[- ]markt|getränke|getraenke|\bhol ?ab\b|trinkgut|fleischerei|metzgerei|schlachterei|"
                    r"wochenmarkt|hofladen|fischhandel|gemüse|gemuese|obsthof|supermarkt|lebensmittel|\bmüller (?:handels|drogerie|gmbh|ltd)|mueller drogerie|drogerie|\bbudni|hello ?fresh|\bpicnic\b|\bflink\b|\bgorillas\b|"
                    r"\bjumbo\b|albert heijn|\bspar\b|\bcarrefour|\bwasgau|\bsky[- ]markt|mix[- ]markt|\basia[- ]?markt|too good to go|toogoodtogo|nordsee[- ]fisch|\btchibo|\bhussel",
    "Auto & Reise": r"tiefgarage|carglass|car ?sharing|stadtmobil|rastanlage|brandstoffen|\bpark(?:eren|ing)\b|\btotal\b.*(?:station|energies)|\bstar\b.*(?:station|tank)|\bhem\b|\bclassic\b.*tank|\bq1\b|\bhoyer\b|\braiffeisen.*tank|\btank|\bbft\b|\bwestfalen ag|\bsprint tank|\bcleancar|waschpark|waschstra|autowasch|car ?wash|"
                    r"\ba\.?t\.?u\b|\bvergölst|euromaster|\bkfz\b|autoteile|kfzteile24|autodoc|\bpitstop|\btüv\b|\btuev\b|\bdekra\b|\bgtü\b|easypark|paybyphone|parkster|\bapcoa|contipark|\bq-park|parkraum|parkgebühr|"
                    r"\bbooking\.com|\bairbnb|\bexpedia|\btrivago|\bhotel|\bhostel|jugendherberge|\bryanair|eurowings|lufthansa|easyjet|\bcondor\b|\bwizz|flughafen|airport|\bdb fernverkehr|\bbahn(?:hof|card)?\b|nordwestbahn|"
                    r"metronom|\bvbn\b|verkehrsbetrieb|stadtverkehr|\bnahverkehr|\btaxi|\buber\b(?! ?eats)|\bbolt\b|\bsixt\b|europcar|\bhertz\b|\bavis\b|fähre|faehre|reederei|\btui\b|check24 reise|fahrrad|raststätte|\btank ?& ?rast|sanifair|"
                    r"\bionity|\benbw mobility|\bewe go|charge|ladestation",
    "Handy & Internet": r"\balditalk|aldi talk|lidl connect|\bblau\.de|freenet|mobilcom|\bklarmobil|simply|\bsim\.de|\bpyur|unitymedia|\bstrato|\bionos|\bnetcup|hetzner|all-inkl|namecheap|godaddy|fonic|lebara|otelo|\b1&amp;1",
    "Strom & Wasser": r"\beprimo|\byello\b|\be wie einfach|\bmontana\b.*energ|\benergie|\benervie|\bmaingau|\boctopus|abwasser|\babfall|müllabfuhr|entsorgung|\bbeitragsservice|\bard zdf|zweckverband|heizöl|schornstein",
    "Versicherung": r"versicher|\bvhv\b|\bcosmos ?direkt|\bhannoversche\b|\bgothaer|generali|\badmiral ?direkt|\bda direkt|\bgetsafe|\blemonade|\bwgv\b|\bprovinzial|\böva\b|\bnürnberger|\bbarmenia|\bhanse ?merkur|\bdkv\b|\bzurich\b|\barag\b|"
                    r"\br\+v\b|\bhdi\b|\bwürttembergische|\böffentliche (?:vers|lebens)|\bcanada life|\bstuttgarter leben|\bdie bayerische|\bluko\b|\bclark\b",
    "Abos & Medien": r"\bprime\b|\bwow\b|sky deutschland|\brtl\+|\bjoyn\b|paramount|\bhbo\b|\bdeezer|\btidal\b|soundcloud|\bsteam\b|\bvalve\b|epic games|\bnintendo e|playstation network|\bpatreon|dropbox|\bnotion\b|\bgithub|\bopenrouter|"
                     r"\bzoom\b|evernote|\bblinkist|\bstorytel|\bbookbeat|\bnextory|kindle unlimited|\bzeitung|zeitschrift|\bverlag|\babo(?:nnement)?\b|\bprotonvpn|nordvpn|\blinkedin|\bfigma|elevenlabs|midjourney|logos bible|\bfaithlife|ccli\b|songselect",
    "Haushalt": r"\bikea\b|\bobi\b|bauhaus|hornbach|\baction\b|\btedi\b|\bbloemen|\bjysk\b|dänisches bettenlager|\broller (?:gmbh|möbel)|\bmöbel|\bmoebel|\bpoco\b|xxxl|\bhöffner|\bporta\b|\bsegmüller|mömax|moemax|home24|wayfair|westwing|butlers|\bdepot (?:handel|gmbh|dek)|\bnanu|\btoom\b|\bhagebau|\bhellweg|"
                r"\braiffeisen|\blandi\b|\bglobus baumarkt|baumarkt|\bbaustoff|\bwürth\b|\bdehner|pflanzen|gärtnerei|gaertnerei|gartencenter|\bgartenbau|\bblumen|tedox|\bsonderpreis baumarkt|\bwmf\b|\bdyson|\bvorwerk|\bmiele\b|\bao\.de|"
                r"\bcyberport haus|matratzen|\bemma[- ]sleep|haushaltswaren|\bwoolworth|\bmäc.?geiz|\bmac.?geiz|\btk ?maxx|thomas philipps|\bfutterhaus|fressnapf|zooplus|\btierarzt|tierbedarf",
    "Kinder & Schule": r"\bkita|kindertages|kinderpark|\branzen|smyths|toys ?r ?us|\bmytoys|\bbaby ?(?:one|walz|markt)|\bjako-?o|\btausendkind|\bvertbaudet|\bspielwaren|\btonies|\blego\b|\bplaymobil|\bernsting|schulbuch|\bschulverp|\bmensa|förderverein|\bjugendamt|nachhilfe|"
                       r"\bvhs\b|volkshochschule|spielplatz|indoor ?spiel|kinderland|\bfahrschule",
    "Essen gehen": r"\bback(?:er|erei)\b|\bbakker|\bbackfactory|\bditsch\b|pannenkoek|pannekoek|\bcucina|\bpho\b|speciali?teiten|backhaus|backwaren|backstube|\bback ?shop|\bbrot|backwerk|konditorei|kaffee|\bcoffee|starbucks|\beis(?:diele|café|cafe|salon)\b|\bgelat|bistro|\bgrill|\bkebap|\bkebab|\bsushi|\basia\b|\bchina|\bthai|"
                   r"trattoria|ristorante|\bosteria|taverna|gasthof|gasthaus|gaststätte|\bbrauhaus|steakhouse|\bnordsee\b|\bdomino.?s|\bvapiano|\bdean ?& ?david|\bl.?osteria|takeaway|uber ?eats|\bcatering|\bkantine|\bfood\b|\bfischbude|\bbar\b|\bdiner\b|\bgastro|"
                   r"\bhans im glück|peter pane|block house|\bfive guys",
    "Freizeit": r"\bcinema|cineplex|cinemaxx|\buci\b|freizeitpark|\btierpark|heide ?park|\beuropapark|phantasialand|\btickets?\b|\breservix|\bmcfit|\bclever ?fit|\bfit ?(?:x|one|/one)\b|\bjohn reed|kletter|bowling|minigolf|\btherme|\bsauna|hallenbad|freibad|"
                r"\bverein\b|\bklub\b|\bclub\b|musikhaus|\bthomann|\bbibliothek|bücherei|buecherei|\bcamping|jump|trampolin|erlebnisbad",
    "Gesundheit": r"\bapo\b|doc ?morris|shop-?apotheke|medpex|\bsanicare|sanitätshaus|sanitaetshaus|\bdr\.? med|zahnmed|kieferortho|physio|\bhebamme|krankenhaus|hospital|\bhautarzt|augenoptik|\bapollo\b|\bhörgeräte|\bfriseur|\bfrisör|\bfriseursalon|"
                  r"\bhair|\bhaar|barber|kosmetik|nagelstudio|\bnails?\b|\biherb|\bsunday natural|\baok\b|\btk\b|techniker krank|\bbarmer\b|\bdak\b|\bikk\b|\bbkk\b|massage",
    "Einkaufen": r"\bboeken?\b|deichmann|\breno\b|\bsiemes|\bc ?& ?a\b|\bnew yorker|takko|primark|\bzara\b|\bmango\b|\bgalerie\b|karstadt|kaufhof|peek ?& ?cloppenburg|\bp&c\b|about ?you|\bshein\b|\btemu\b|aliexpress|\bwish\b|\bvinted|\bmomox|rebuy|"
                 r"\basos\b|bonprix|\bbaur\b|\bheine\b|\bklingel\b|\bgalaxus|\bdigitec|notebooksbilliger|\balternate\b|mindfactory|\bcyberport|\bconrad\b|\breichelt|\bexpert\b|\beuronics|\bep:|\bvodafone shop|\bgravis|\bsamsung|\bnkd\b|"
                 r"\bfamila nonfood|\bpfennigpfeiffer|\bflying tiger|\bsøstrene|\bsostrene|\bnanu-nana|\bdouglas\b|\brituals|\bhugendubel|weltbild|\bbuch|\bosiander|\bscm\b|\bgerth|\bbasteln|\bidee\.|\bstaples|\bmcpaper|\bvistaprint|\bcewe|\bfotobuch|"
                 r"\bintersport|sport ?scheck|\bsnipes|foot ?locker|\bjd sports|\badidas|\bnike\b|\bpuma\b|\bcos\b|\bonly\b|\bvero moda|\bjack ?& ?jones|\btom tailor|s\.?oliver|\besprit|\bgerry weber|\bbershka|\bpull ?& ?bear|\bunderground|"
                 r"\betsy|\bklarna|\briverty|afterpay|\bratepay|\bdhl\b|deutsche post|\bhermes\b|\bdpd\b|\bgls\b|\bkiosk|\btabak|\bjuwelier|\bschuh|\bmode\b|\bfashion|\bhema\b|\baction\d|\b(?:1|ein).?euro",
    "Steuern & Gebühren": r"^stadt\b|^kreis\b|\bschufa\b|\bstadtkasse|stadtverwaltung|landkreis|\bgemeindekasse|hauptkasse|ordnungsamt|bußgeld|bussgeld|einwohnermelde|\bzulassung|\bkontoführung|entgelt(?:abschluss)?\b|sollzins|\bzoll\b|amtsgericht|justizkasse|steuerberat|\belster|wiso steuer|taxfix|smartsteuer",
    "Kredite": r"creditplus|\btargobank|santander consumer|\bconsors finanz|\bcetelem|\bbausparkasse|schwäbisch hall|wüstenrot|\blbs\b|\beasycredit|teambank|\bbafög|\bkfw\b|bundesverwaltungsamt",
    "Bargeld": r"\bga nr|\bcash ?(?:back|point)|geldauto|\bsparkasse.*ga\b|cardprocess|euronet",
}
_HINWEISE = {
    "Auto & Reise": r"\bautos?\b|\bbenzin\b|\bdiesel\b|\bsprit\b|\btanken\b|\btüv\b|\breifen\b|\burlaub\b|\breise\b|\bparken\b|\bzug\b|\bbahn\b|\bfahrt(?:kosten)?\b|\bferien\b",
    "Strom & Wasser": r"\bheizung\b|\benergie\b|\babschlag\b|\bmüll\b|\bgrundsteuer\b",
    "Haushalt": r"\bhaushalt\b|\bhaus\b|\bgarten\b|\bküche\b|\bmöbel\b|\bbad\b|\brenovierung\b|\breparatur\b|\bwerkzeug\b|\bputz\w*|\bfarbe\b|\bmaterial\b",
    "Kinder & Schule": r"\bkinder\b|\bkind\b|\btaschengeld\b|\bausflug\b|\bhefte\b|\bbücher\b|\bbabysitt\w*",
    "Geschenke": r"\bgeburtstag\b|\bhochzeit\b|\bweihnachten\b|\bblumen\b|\bgeschenke?\b|\bgutschein\b|\btaufe\b|\bkonfirmation\b",
    "Lebensmittel": r"(?<!dein )(?<!ihr )\beinkauf\b(?! bei)|\blebensmittel\b|\bgetränke\b",
    "Essen gehen": r"\bessen\b|\bpizza\b|\beis\b|\bkaffee\b|\bfrühstück\b|\bmittagessen\b",
    "Wohnen": r"\bwohnung\b|\bkaution\b|\bgarage\b|\bstellplatz\b|\bnebenkosten\b",
    "Gesundheit": r"\barzt\b|\bbrille\b|\bmedikamente?\b|\btherapie\b|\bfriseur\b",
    "Spenden & Gemeinde": r"\bgemeinde\b|\bopfer\b|\bkollekte\b|\bmission\b|\bfreizeitbeitrag\b",
    "Handy & Internet": r"\bhandy\b|\binternet\b|\bmobilfunk\b|\bdsl\b",
    "Freizeit": r"\bfreizeit\b|\bkonzert\b|\bticket\b|\beintritt\b|\bmitgliedsbeitrag\b|\bbeitrag\b|\bverein\b|\btraining\b",
    "Sparen": r"\bsparen\b|\bspargeld\b|\brücklagen?\b|\bruecklagen?\b|\bersparnis",
    "Kredite": r"\brate\b|\braten\b|\bschulden\b|\brückzahlung\b",
    "Versicherung": r"\bhaftpflicht\b|\bhausrat\b|\brechtsschutz\b",
}


def _bauen(d):
    return {k: re.compile(m, re.I) for k, m in d.items()}


_WAREN, _LAEDEN, _HINWEISE = _bauen(_WAREN), _bauen(_LAEDEN), _bauen(_HINWEISE)


def _erstes(muster, text):
    funde = [(m.start(), -len(m.group()), kat, m.group()) for kat, r in muster.items() if (m := r.search(text))]
    return min(funde)[2:] if funde else None


@functools.lru_cache(20000)
def ware(text):
    """-> (Kategorie, Wort) oder None"""
    return _erstes(_WAREN, text)


@functools.lru_cache(20000)
def haendler(text):
    return next((kat for kat, r in _LAEDEN.items() if r.search(text)), None)


@functools.lru_cache(20000)
def hinweis(text):
    return _erstes(_HINWEISE, text)


@functools.lru_cache(1)
def _marken():
    """Ketten und Marken aus dem freien Name Suggestion Index (OpenStreetMap, BSD-3-Clause), siehe THIRD_PARTY.md."""
    try:
        zeilen = gzip.decompress((Path(__file__).parent / "assets" / "laeden.txt.gz").read_bytes()).decode("utf-8").splitlines()
    except (OSError, EOFError):
        return {}
    return {name: kat for kat, namen in (z.split("\t") for z in zeilen if "\t" in z) for name in namen.split("|") if kat != "Bargeld" and len(name) > 3}


@functools.lru_cache(20000)
def marke(text):
    """Steht der Name am Anfang im Marken-Verzeichnis? Der längste Treffer zählt."""
    w = re.sub(r"[^a-zäöüß&]+", " ", re.sub(r"^\s*(?:sumup|zettle|izettle|sq)\b", "", text.lower())).split()
    return next((_marken()[n] for i in range(min(5, len(w)), 0, -1) if (n := " ".join(w[:i])) in _marken()), None)

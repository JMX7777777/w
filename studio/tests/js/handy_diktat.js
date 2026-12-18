// Diktat-Knopf am Handy (18.12.2026): einsprechen -> Text steht im Feld -> du schickst selbst ab.
const fs = require("fs");
const html = fs.readFileSync(process.argv[2], "utf8");
const a = html.indexOf("// DIKTAT-START"), e = html.indexOf("// DIKTAT-ENDE");
if (a < 0 || e < 0) { console.error("FEHLER: Diktat-Code fehlt"); process.exit(1); }
const log = [], erk = [];
const el = () => ({value: "", textContent: "", hidden: false, style: {}, dataset: {},
  classList: {s: new Set(), add(c) { this.s.add(c); }, remove(c) { this.s.delete(c); }, contains(c) { return this.s.has(c); }}});
const els = {};
global.$ = s => (els[s] = els[s] || el());
global.blase = t => { log.push(t); return {}; };
global.groesse = () => {};
global.senden = () => { log.push("SENDEN:" + $("#eingabe").value); };
global.setInterval = () => 1; global.clearInterval = () => {};
global.beschaeftigt = false;
class FakeErk {
  constructor() { erk.push(this); }
  start() { this.gestartet = true; }
  stop() { this.gestoppt = true; setTimeout(() => this.onend && this.onend(), 0); }
  abort() { this.abgebrochen = true; }
  teil(text, fertig) { this.onresult({resultIndex: 0, results: [Object.assign([{transcript: text}], {isFinal: fertig})]}); }
}
global.ErkKlasse = FakeErk;
eval(html.slice(a, e) + "; global.T = {diktatUmschalten, diktatAbbrechen, diktatStopp, diktatSenden, DK};");
const warte = () => new Promise(r => setTimeout(r, 10));
const pruefe = (ok, was) => { if (!ok) { console.error("FEHLER: " + was); process.exit(1); } };
(async () => {
  $("#eingabe").value = "Hallo";
  T.diktatUmschalten();
  pruefe(erk.length === 1 && erk[0].gestartet && erk[0].lang === "de-DE" && erk[0].interimResults, "Erkennung deutsch gestartet");
  pruefe($("footer").classList.contains("diktiert"), "Leiste mit Abbrechen, Linie, Stopp und Senden ist da");
  erk[0].teil("wie spät", false);
  pruefe($("#eingabe").value === "Hallo wie spät", "Zwischentext erscheint im Feld");
  erk[0].teil("wie spät ist es", true);
  pruefe($("#eingabe").value === "Hallo wie spät ist es", "fertiger Text im Feld");
  erk[0].onend();                                   // Handy macht nach einer Pause Schluss -> weiter zuhören
  pruefe(erk.length === 2 && erk[1].gestartet, "nach einer Pause hört er weiter zu");
  erk[1].teil("in Berlin", true);
  pruefe($("#eingabe").value === "Hallo wie spät ist es in Berlin", "zweiter Teil wird angehängt");
  T.diktatUmschalten();
  await warte();
  pruefe(erk[1].gestoppt && !$("footer").classList.contains("diktiert"), "zweiter Tipp beendet das Diktat");
  pruefe(erk.length === 2, "nach dem Beenden kein neues Zuhören");
  pruefe($("#eingabe").value === "Hallo wie spät ist es in Berlin", "Text bleibt stehen, nichts wird gesendet");
  T.diktatUmschalten();
  erk[2].onerror({error: "not-allowed"});
  pruefe(!T.DK.an && log.some(t => /Mikrofon/.test(t)), "keine Erlaubnis -> Hinweis und aus");
  // Abbrechen (X): Gesprochenes verwerfen, alter Text bleibt
  $("#eingabe").value = "Vorher";
  T.diktatUmschalten(); erk[erk.length - 1].teil("weg damit", true);
  T.diktatAbbrechen(); await warte();
  pruefe($("#eingabe").value === "Vorher" && !T.DK.an && !$("footer").classList.contains("diktiert"), "X verwirft das Gesprochene");
  // Stopp (■): Text bleibt, nichts gesendet
  T.diktatUmschalten(); erk[erk.length - 1].teil("bleibt stehen", true);
  T.diktatStopp(); await warte();
  pruefe($("#eingabe").value === "Vorher bleibt stehen" && !log.some(t => /^SENDEN/.test(t)), "Stopp behält den Text");
  // Senden (↑): sofort abschicken
  $("#eingabe").value = "";
  T.diktatUmschalten(); erk[erk.length - 1].teil("Wie spät ist es", false);
  T.diktatSenden(); await warte();
  pruefe(log.includes("SENDEN:Wie spät ist es") && !T.DK.an, "Pfeil schickt den Text sofort ab");
  console.log("ok");
})();

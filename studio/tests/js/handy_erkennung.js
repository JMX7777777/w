// Spielt den Gesprächsmodus von handy.html mit einer nachgebauten Handy-Spracherkennung durch (18.12.2026).
const fs = require("fs");
const html = fs.readFileSync(process.argv[2], "utf8");
const a = html.indexOf("const GS = {"), e = html.indexOf('$("#gBtn").onclick');
const code = html.slice(a, e);
const log = [], erk = [];
let mikro = 0;
const el = () => ({textContent: "", innerHTML: "", dataset: {}, style: {}, classList: {add() {}, remove() {}, toggle() {}}});
const els = {};
global.$ = s => (els[s] = els[s] || el());
global.esc = t => t; global.name = "Walter"; global.beschaeftigt = false; global.chatId = null;
global.blase = (t, w) => { log.push(["blase", t]); return {}; };
global.lernLeiste = () => {}; global.lehrerKarte = () => {}; global.fragenHolen = () => {};
global.performance = {now: () => 0};
global.localStorage = {setItem() {}};
global.document = {addEventListener() {}, visibilityState: "visible"};
global.api = async (pfad, d) => {
  log.push(["api", pfad, d && d.text]);
  if (pfad === "/api/chat") return {text: "Es ist zwölf Uhr.", chat_id: "c1"};
  if (pfad.startsWith("/api/saetze")) return {saetze: [], fertig: true};
  if (pfad === "/api/sprich") return {arrayBuffer: async () => new ArrayBuffer(8)};
  return {};
};
class FakeErk {
  constructor() { erk.push(this); this.gestartet = false; }
  start() { this.gestartet = true; }
  abort() { this.abgebrochen = true; }
  sag(text) { this.onresult({resultIndex: 0, results: [Object.assign([{transcript: text}], {isFinal: true})]}); this.onend(); }
}
global.window = {webkitSpeechRecognition: FakeErk, AudioContext: class {
  resume() {} close() {} createBufferSource() { const q = {connect() {}, start() { setTimeout(() => q.onended(), 0); }, stop() {}}; return q; }
  decodeAudioData() { return Promise.resolve({}); } createMediaStreamSource() { return {connect() {}, disconnect() {}}; }
  createScriptProcessor() { return {connect() {}, disconnect() {}}; } get destination() { return {}; } get sampleRate() { return 48000; }
}};
Object.defineProperty(global, "navigator", {configurable: true, value: {mediaDevices: {getUserMedia: async () => { mikro++; return {getTracks: () => []}; }}}});
global.setInterval = (f, t) => 0; global.clearInterval = () => {};
eval(code + "; global.T = {GS, gAuf, gZu, gEndeSatz};");
const warte = () => new Promise(r => setTimeout(r, 20));
const pruefe = (ok, was) => { if (!ok) { console.error("FEHLER: " + was); process.exit(1); } };
(async () => {
  await T.gAuf();
  pruefe(T.GS.modus === "handy", "Handy-Erkennung wird benutzt");
  pruefe(mikro === 0, "kein eigenes Mikrofon neben der Handy-Erkennung");
  pruefe(erk.length === 1 && erk[0].gestartet && erk[0].lang === "de-DE", "Erkennung deutsch gestartet");
  erk[0].sag("Wie spät ist es");
  await warte(); await warte();
  pruefe(log.some(x => x[1] === "/api/chat" && x[2] === "Wie spät ist es"), "erkannter Text geht an Walter");
  pruefe(T.GS.p === "hoert" && erk.length >= 2 && erk[erk.length - 1].gestartet, "danach hört er wieder zu");
  erk[erk.length - 1].sag("Tschüss Walter");
  await warte();
  pruefe(T.GS.an === false, "„Tschüss Walter“ beendet das Gespräch");
  pruefe(T.gEndeSatz("Gespräch beenden.") && !T.gEndeSatz("Wie beende ich ein Gespräch höflich?"), "Ende-Satz genau");
  // Fehler der Handy-Erkennung -> Whisper auf dem Laptop
  await T.gAuf();
  const n = erk.length;
  erk[n - 1].onerror({error: "network"});
  await warte();
  pruefe(T.GS.modus === "laptop" && mikro === 1, "bei Netzfehler springt der Laptop ein");
  // Stille ohne Text -> einfach weiter zuhören
  T.gZu(); await T.gAuf();
  const m = erk.length;
  erk[m - 1].onend();
  await new Promise(r => setTimeout(r, 200));
  pruefe(erk.length === m + 1, "nach Stille ohne Text wieder zuhören");
  console.log("ok");
})();

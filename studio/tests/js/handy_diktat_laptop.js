// Diktat über den Laptop (Parakeet): Text erscheint beim Sprechen, bleibt änderbar, gesendet wird nur auf Tippen.
const fs = require("fs");
const html = fs.readFileSync(process.argv[2], "utf8");
const a = html.indexOf("// DIKTAT-START"), e = html.indexOf("// DIKTAT-ENDE");
const log = [], erk = [], anfragen = [];
const el = () => ({value: "", textContent: "", style: {}, dataset: {}, children: [],
  classList: {s: new Set(), add(c) { this.s.add(c); }, remove(c) { this.s.delete(c); }, contains(c) { return this.s.has(c); }}});
const els = {};
global.$ = s => (els[s] = els[s] || el());
global.blase = t => { log.push(t); return {}; };
global.groesse = () => {};
global.senden = () => { log.push("SENDEN:" + $("#eingabe").value); };
global.setInterval = () => 1; global.clearInterval = () => {};
global.hx = async (w, d) => { log.push([w, d]); return {ok: true}; };
global.ErkKlasse = class { constructor() { erk.push(this); } start() {} stop() {} abort() {} };
global.ohrLaptop = () => true;
let proc, mikroAus = 0, kaputt = false, ohneMikro = false, bremse = null;
Object.defineProperty(global, "navigator", {configurable: true, value: {mediaDevices: {getUserMedia: async () => {
  if (ohneMikro) throw Object.assign(new Error("nein"), {name: "NotAllowedError"});
  return {getTracks: () => [{stop() { mikroAus++; }}]}; }}}});
global.window = {AudioContext: class { constructor() { this.sampleRate = 16000; this.destination = {}; }
  async resume() {} async close() {} createMediaStreamSource() { return {connect() {}, disconnect() {}}; }
  createScriptProcessor() { proc = {connect() {}, disconnect() {}}; return proc; }}};
let antwort = () => "Text";
global.hoerSenden = async (teile, rate, live) => {
  const n = teile.reduce((s, t) => s + t.length, 0) / rate; anfragen.push({n, live});
  if (kaputt) throw new Error("weg");
  if (bremse && !live) await bremse;
  return {text: antwort(n, live)};
};
eval(html.slice(a, e) + "; global.T = {diktatUmschalten, diktatAbbrechen, diktatStopp, diktatSenden, DK};");
const warte = (ms = 15) => new Promise(r => setTimeout(r, ms));
const pruefe = (ok, was) => { if (!ok) { console.error("FEHLER: " + was); process.exit(1); } };
const ton = (sek, laut) => { for (let i = 0; i < sek * 4; i++) proc.onaudioprocess && proc.onaudioprocess({inputBuffer: {getChannelData: () => new Float32Array(4000).fill(laut)}}); };
(async () => {
  $("#eingabe").value = "Hallo";
  antwort = (n, live) => live ? "wie spä" : "wie spät ist es?";
  T.diktatUmschalten(); await warte();
  pruefe(erk.length === 0 && $("footer").classList.contains("diktiert"), "hört über den Laptop, nicht über Google");
  ton(2, 0.1); await warte();
  pruefe($("#eingabe").value === "Hallo wie spä", "Text erscheint schon beim Sprechen: " + $("#eingabe").value);
  ton(1.5, 0.0005); await warte();
  pruefe($("#eingabe").value === "Hallo wie spät ist es?", "nach der Pause steht der genaue Text da: " + $("#eingabe").value);
  antwort = () => "Und in Rom?";
  ton(1, 0.1); T.diktatStopp(); await warte();
  pruefe($("#eingabe").value === "Hallo wie spät ist es? Und in Rom?", "Stopp schreibt den Rest fertig: " + $("#eingabe").value);
  pruefe(!T.DK.an && mikroAus === 1 && !$("footer").classList.contains("diktiert"), "Mikrofon ist aus");
  pruefe(!log.some(t => /^SENDEN/.test(t)), "nichts wird von selbst gesendet");
  // X verwirft, auch wenn eine Antwort später kommt
  $("#eingabe").value = "Vorher"; T.diktatUmschalten(); await warte(); ton(1, 0.1); T.diktatAbbrechen(); await warte();
  pruefe($("#eingabe").value === "Vorher" && mikroAus === 2, "X verwirft das Gesprochene");
  // Senden wartet auf den genauen Text
  $("#eingabe").value = ""; antwort = (n, live) => live ? "halb" : "Ganzer Satz.";
  let los; bremse = new Promise(r => los = r);
  T.diktatUmschalten(); await warte(); ton(1, 0.1); T.diktatSenden(); T.diktatSenden(); await warte();
  pruefe(!log.some(t => /^SENDEN/.test(t)), "wartet auf den fertigen Text");
  los(); bremse = null; await warte();
  pruefe(log.filter(t => t === "SENDEN:Ganzer Satz.").length === 1, "schickt genau einmal den fertigen Text");
  // langes Reden ohne Pause wird geteilt
  anfragen.length = 0; $("#eingabe").value = ""; T.diktatUmschalten(); await warte(); ton(45, 0.1); await warte();
  pruefe(anfragen.filter(x => !x.live).length >= 2 && anfragen.every(x => x.n <= 26), "lange Rede in Stücken");
  T.diktatAbbrechen();
  // Laptop weg: Hinweis, Handy-Erkennung springt ein, Text bleibt
  $("#eingabe").value = "Bleibt"; kaputt = true; T.diktatUmschalten(); await warte(); ton(1, 0.1); ton(1.5, 0.0005); await warte();
  pruefe(erk.length === 1 && $("#eingabe").value.startsWith("Bleibt") && T.DK.an, "Handy-Erkennung springt ein");
  T.diktatAbbrechen(); kaputt = false;
  // Mikrofon verboten
  ohneMikro = true; T.diktatUmschalten(); await warte();
  pruefe(!T.DK.an && log.some(t => /Mikrofon/.test(t)) && !$("footer").classList.contains("diktiert"), "Mikrofon verboten -> Hinweis");
  console.log("ok");
})();

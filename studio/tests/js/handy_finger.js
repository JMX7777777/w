// Fingerabdruck direkt beim Skill (19.12.2026): Walter verlangt ihn -> Handy fragt sofort -> macht von selbst weiter.
const fs = require("fs");
const html = fs.readFileSync(process.argv[2], "utf8");
const a = html.indexOf("const hx = async"), e = html.indexOf("// HX-ENDE", a);
if (a < 0 || e < 0) { console.error("FEHLER: hx fehlt"); process.exit(1); }
const pruefe = (ok, was) => { if (!ok) { console.error("FEHLER: " + was); process.exit(1); } };
let antworten, aufrufe, finger;
global.api = async (pfad, d) => { aufrufe.push(pfad); return antworten.shift(); };
global.fingerBestaetigen = async () => { finger++; if (global.fingerFehler) { const x = new Error("abgebrochen"); x.name = "NotAllowedError"; throw x; } return 300; };
eval(html.slice(a, e).replace("const hx", "global.hx"));
(async () => {
  // 1) Bestätigung nötig -> Fingerabdruck -> zweiter Versuch klappt
  antworten = [{error: "bitte bestätigen", bestaetigen: true}, {ok: true}]; aufrufe = []; finger = 0;
  let r = await hx("werkzeug_einstecken", {id: "x"});
  pruefe(finger === 1 && r.ok && aufrufe.length === 2 && aufrufe[1] === "/api/handy/werkzeug_einstecken", "nach Fingerabdruck automatisch weiter");
  // 2) keine Bestätigung nötig -> kein Fingerabdruck
  antworten = [{ok: true}]; aufrufe = []; finger = 0;
  r = await hx("werkzeuge");
  pruefe(finger === 0 && r.ok && aufrufe.length === 1, "ohne Bestätigung kein Fingerabdruck");
  // 3) Fingerabdruck abgebrochen -> nichts wird ein zweites Mal geschickt
  global.fingerFehler = true;
  antworten = [{error: "bitte bestätigen", bestaetigen: true}, {ok: true}]; aufrufe = []; finger = 0;
  r = await hx("werkzeug_einstecken", {id: "x"});
  pruefe(finger === 1 && r.error && /nichts geändert/.test(r.error) && aufrufe.length === 1, "abgebrochen -> nichts geändert");
  console.log("ok");
})();

// Seite „Finanzen“ für Laptop (app.html) und Handy (handy.html). Gerechnet wird in finanzen.py, hier wird nur gezeigt.
(() => {
  const css = `
.fz{display:flex;flex-direction:column;gap:12px;max-width:860px;font-variant-numeric:tabular-nums}
.fz *{box-sizing:border-box}
.fzK{background:var(--panel);border:1px solid var(--line);border-radius:18px;padding:16px;min-width:0}
.fzK h3{margin:0 0 10px;font-size:16px}
.fzHeld{background:linear-gradient(135deg,#0f4c81,#0e7490 60%,#0f766e);color:#fff;border:0}
.fzHeld .gross{font-size:34px;font-weight:700;letter-spacing:-.02em;line-height:1.15}
.fzHeld .klein{opacity:.92;font-size:14px}
.fzZwei{display:grid;grid-template-columns:1fr 1fr;gap:12px}
.fzZwei b{display:block;font-size:20px}
.fzReiter{display:grid;grid-template-columns:repeat(5,auto);gap:2px;background:var(--panel2);border-radius:14px;padding:4px}
.fz .fzReiter button{border:0;background:transparent;border-radius:11px;padding:10px 2px;min-height:44px;font-size:14px;min-width:0;box-shadow:none}
@media(max-width:420px){.fz .fzReiter button{font-size:12.5px;letter-spacing:-.01em}}
.fz .fzReiter button.an{background:color-mix(in srgb,var(--accent) 78%,#000);color:#fff}
.fzZeile{display:flex;align-items:center;gap:10px;width:100%;text-align:left;padding:11px 0;border:0;border-bottom:1px solid var(--line);background:none;border-radius:0;color:var(--text);min-height:48px}
.fz button.fzZeile:hover{background:none}
.fzZeile:last-child{border-bottom:0}
.fzZeile .n{flex:1;min-width:0;overflow-wrap:anywhere}.fzZeile .n small{display:block;color:var(--muted);font-size:13px}
.fzZeile .b{white-space:nowrap;font-weight:600;text-align:right}
.fzBalken{height:8px;border-radius:99px;background:var(--panel2);overflow:hidden;margin-top:5px}
.fzBalken i{display:block;height:100%;border-radius:99px;background:var(--accent)}
.fzBalken i.zuviel{background:var(--err)}
.fzWas{flex-wrap:wrap}.fz .fzWas>button.n,.fz .fzWas>button.n:hover{background:none;border:0;padding:0;margin:0;text-align:left;color:var(--text);font:inherit;min-height:44px;height:auto;white-space:normal;box-shadow:none}
.fz .fzWas .fzAuf{color:var(--accentText,var(--accent));font-weight:600}
.fzDahinter{flex-basis:100%;display:flex;flex-direction:column;gap:14px;padding:6px 0 8px;overflow-wrap:anywhere;font-size:14.5px}.fzDahinter[hidden]{display:none}
.fzDahinter>div{border-left:3px solid var(--line);padding-left:12px}.fzTag{display:flex;justify-content:space-between;gap:10px;margin-bottom:2px}
.fzMehr{overflow-wrap:anywhere;padding:4px 0 14px;display:flex;flex-direction:column;gap:10px;border-bottom:1px solid var(--line)}
.fzKn{display:flex;flex-wrap:wrap;gap:8px}.fzKn button{min-height:44px}
.fz input,.fz select,.fz textarea{min-height:44px;font-size:16px;max-width:100%}
.fz textarea{width:100%;min-height:330px;font-family:inherit;line-height:1.45}
.fzKopf{display:flex;flex-wrap:wrap;gap:8px;align-items:center}.fzKopf select{flex:1 1 185px;min-width:0}.fzKopf button{flex:0 1 auto}
.fz .fzGut{color:var(--ok)}.fz .fzWarn,.fzZeile .n small.fzWarn{color:var(--err)}.fzGrau{color:var(--muted);font-size:13.5px}
.fz ol{margin:0 0 14px;padding-left:22px}.fz li{margin:6px 0}
.fz svg.linie{width:100%;height:130px;display:block}
.fz{--ein:#00b894;--aus:#257de0}
@media(prefers-color-scheme:dark){.fz{--ein:#00a888;--aus:#338ced}}
.fzTipp{display:flex;gap:10px;align-items:flex-start;padding:11px 0;border-bottom:1px solid var(--line)}.fzTipp:last-child{border-bottom:0}
.fzTipp .n{flex:1;min-width:0;overflow-wrap:anywhere}.fzTipp button{min-height:44px;white-space:nowrap}
.fzSaeulen{display:flex;align-items:flex-end;gap:2px;height:170px;border-bottom:1px solid var(--line)}
.fz .fzSaeulen button{flex:1 1 0;min-width:0;height:100%;display:flex;align-items:flex-end;justify-content:center;gap:2px;padding:0;border:0;border-radius:8px 8px 0 0;background:none;box-shadow:none}
.fz .fzSaeulen button.an{background:var(--panel2)}
.fzSaeulen i{display:block;width:36%;max-width:18px;min-height:2px;border-radius:4px 4px 0 0}
.fzEin{background:var(--ein)}.fzAus{background:var(--aus)}
.fzUnter{display:flex;gap:2px;font-size:12px;color:var(--muted)}.fzUnter span{flex:1 1 0;min-width:0;text-align:center}
.fzLeg{display:flex;gap:16px;font-size:13.5px;margin-bottom:10px}.fzLeg i{display:inline-block;width:11px;height:11px;border-radius:3px;margin-right:6px}
.fz table{width:100%;border-collapse:collapse;font-size:14px}.fz th,.fz td{padding:8px 3px;text-align:right;border-bottom:1px solid var(--line)}.fz th:first-child,.fz td:first-child{text-align:left}.fz th{color:var(--muted);font-weight:500}
.fz .fzTipp+.fzDahinter{margin:0 0 10px}
.fz button.fzAuf{display:block;border:0;background:none;color:var(--accentText,var(--accent));padding:6px 0;min-height:44px;font-weight:600;box-shadow:none}
.fzZu{display:grid;gap:8px;margin-top:10px}.fzZu input,.fzZu select{width:100%;min-height:44px}.fzZu label{font-size:13.5px;color:var(--muted)}
.fzNr{margin-top:10px;padding:10px 12px;border-radius:12px;background:var(--panel2)}.fzNr>span{color:var(--muted);font-size:13px;margin-right:8px}.fzNr b{overflow-wrap:anywhere;user-select:all}.fzNr .fzKn{margin-top:8px}
.fzLink{display:inline-flex;align-items:center;min-height:44px;padding:0 14px;border-radius:12px;background:var(--accent);color:#fff;text-decoration:none;font-weight:600}
.fzGruppe{display:flex;align-items:center;gap:10px;flex:1 1 100%;padding-left:14px;border-left:3px solid var(--line)}.fzGruppe .n{flex:1;min-width:0;overflow-wrap:anywhere}.fzGruppe small{display:block;color:var(--muted);font-size:13px}.fzGruppe select{width:44%;min-height:44px}
@media(max-width:480px){.fz .fzKopf select{flex:1 1 100%}.fz .fzKopf button{flex:1 1 auto;padding-left:8px;padding-right:8px;font-size:14px;white-space:nowrap}}
.fz .fzKopf button.an{outline:2px solid var(--accent)}
.fz .fzVersteckt{position:absolute;width:1px;min-height:0;height:1px;padding:0;border:0;opacity:0;pointer-events:none}
.fz button.fzWahl{min-height:44px;min-width:0;display:flex;align-items:center;justify-content:space-between;gap:6px;text-align:left;font-size:15px;color:var(--text)}.fzWahl span{min-width:0;overflow-wrap:anywhere}.fzGruppe .fzWahl{width:44%}.fzZu .fzWahl{width:100%}
.fzBlatt{position:fixed;inset:0;z-index:90;max-width:none;justify-content:flex-end;align-items:center;gap:0;background:rgba(3,5,10,.6)}
.fzBlatt>div{width:100%;max-width:560px;max-height:90vh;max-height:90dvh;display:flex;flex-direction:column;background:var(--bg2,var(--panel));color:var(--text);border-radius:24px 24px 0 0;padding:16px 16px calc(10px + env(safe-area-inset-bottom))}
.fzBlattKopf{display:flex;align-items:center;justify-content:space-between;margin-bottom:8px}.fzBlattKopf h3{margin:0;font-size:19px}
.fzListe{min-height:0;overflow:auto;overscroll-behavior:contain}
.fzEintrag{display:flex;align-items:center;gap:4px;border-bottom:1px solid var(--line)}.fzEintrag:last-child{border-bottom:0}
.fz .fzEintrag button{background:none;border:0;box-shadow:none;color:var(--text);min-height:52px;min-width:46px;padding:0}.fz .fzEintrag button.n{flex:1;min-width:0;text-align:left;font-size:17px;overflow-wrap:anywhere}.fz .fzEintrag button.an{color:var(--accentText,var(--accent));font-weight:700}
.fzEintrag small{display:block;color:var(--muted);font-size:13px;font-weight:400}.fzEintrag svg{width:22px;height:22px;display:block;margin:auto;fill:none;stroke:currentColor;stroke-width:1.9;stroke-linecap:round;stroke-linejoin:round}.fz .fzEintrag button[data-eimer]{color:var(--err)}
.fzEintrag.offen{padding:10px 0;gap:8px;flex-wrap:wrap}.fzEintrag.offen input{flex:1 1 170px;min-width:0}.fz .fzEintrag.offen button{min-height:46px;padding:0 16px;border-radius:12px;background:var(--panel2)}.fz .fzEintrag.offen button.primary{background:var(--accent);color:#fff}
.fzNeu,.fzBlattKopf{flex-shrink:0}.fzNeu{display:flex;gap:8px;margin:4px 0 8px}.fzNeu input{flex:1;min-width:0}.fzNeu button{white-space:nowrap}
.fz.fzMeld{position:fixed;left:12px;right:12px;bottom:calc(14px + env(safe-area-inset-bottom));z-index:95;max-width:520px;margin:0 auto;display:block}
.fzInfo{display:flex;align-items:center;gap:10px;background:#1f2533;color:#fff;border:1px solid rgba(255,255,255,.18);box-shadow:0 10px 34px rgba(0,0,0,.45);border-radius:16px;padding:8px 8px 8px 16px;min-height:54px;line-height:1.3}.fzInfo span{flex:1;min-width:0;overflow-wrap:anywhere}.fz .fzInfo button{background:#4a5be0;color:#fff;border:0;min-height:44px;border-radius:12px;white-space:nowrap}
.fz,.fzListe{touch-action:pan-y pinch-zoom}.fzBlatt .fzListe{padding-bottom:76px;-webkit-mask-image:linear-gradient(#000 calc(100% - 34px),transparent);mask-image:linear-gradient(#000 calc(100% - 34px),transparent)}
.fzKal{display:grid;grid-template-columns:repeat(7,1fr);gap:3px;text-align:center;margin-bottom:10px}
.fzKal span{font-size:12px;color:var(--muted)}
.fzKal div{min-height:42px;border-radius:10px;padding:5px 0;font-size:14px;background:var(--panel2)}
@media(max-width:520px){.fzTipp{flex-wrap:wrap}.fzTipp>.n{flex:1 1 calc(100% - 44px)}.fzTipp>button{margin-left:auto}}
.fzKal div.vorbei{opacity:.45}.fzKal div.heute{outline:2px solid var(--accent)}
.fzKlapp{padding:0}.fzKlapp>summary{display:flex;align-items:center;gap:10px;min-height:58px;padding:10px 16px;cursor:pointer;list-style:none}.fzKlapp>summary::-webkit-details-marker{display:none}
.fzKlapp>summary h3{margin:0;flex:1;min-width:0}.fzKlapp>summary h3 small{display:block;color:var(--muted);font-size:13px;font-weight:400;margin-top:2px}.fzKlapp>summary .b{font-weight:600;white-space:nowrap}
.fzKlapp>summary:after,.fz button.fzTor:after{content:"";flex:0 0 auto;width:9px;height:9px;border:solid var(--muted);border-width:0 2px 2px 0;transform:rotate(45deg);margin:-4px 4px 0 2px;transition:transform .15s}.fzKlapp[open]>summary:after{transform:rotate(225deg);margin-top:4px}.fz button.fzTor:after{transform:rotate(-45deg);margin-top:0}
.fzKlapp>div{padding:0 16px 14px}.fzKlapp .fzZwei .fzK{padding:12px}
.fz button.fzTor{display:flex;align-items:center;gap:10px;text-align:left;width:100%;min-height:58px;padding:10px 16px;background:var(--panel);border:1px solid var(--line);border-radius:18px;color:var(--text);box-shadow:none}.fzTor .n{flex:1;min-width:0;font-weight:700}.fzTor small{display:block;color:var(--muted);font-size:13px;font-weight:400}
.fz button.fzKachel{display:flex;flex-direction:column;justify-content:flex-start;align-items:flex-start;text-align:left;background:var(--panel);border:1px solid var(--line);border-radius:18px;padding:14px 16px;min-width:0;color:var(--text);box-shadow:none;min-height:88px;height:100%}.fzKachel span,.fzKachel small{display:block;color:var(--muted);font-size:13.5px;font-weight:400}.fz .fzKachel b{display:block;font-size:20px}
.fzFrage{border-color:color-mix(in srgb,var(--accent) 55%,var(--line))}.fzFrage .fzZeile{border:0}.fzChips{display:flex;flex-wrap:wrap;gap:8px;margin:4px 0 10px}.fz .fzChips button{min-height:46px;border-radius:99px;padding:0 16px}.fz .fzChips button.an{background:color-mix(in srgb,var(--accent) 78%,#000);color:#fff}
.fzFeld{display:block;margin-bottom:12px}.fzFeld input{width:100%;margin-top:4px}.fzFeld small{display:block;color:var(--muted);font-size:13px;overflow-wrap:anywhere}
.fzTeil{display:flex;height:16px;border-radius:99px;overflow:hidden;gap:2px;margin:6px 0 12px}.fzTeil i{display:block;height:100%}
.fzFach{padding:12px 0;border-bottom:1px solid var(--line)}.fzFach:last-child{border-bottom:0}.fzFach>b{display:block;font-size:16.5px}.fzFach .fzKn{margin-top:8px}
.fz [hidden]{display:none!important}
.fzPunkt{display:inline-block;width:11px;height:11px;border-radius:3px;margin-right:8px}
.fzKal i{display:inline-block;width:7px;height:7px;border-radius:50%;margin:0 1px}`;
  const esc = t => String(t ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
  const euro = c => (c / 100).toLocaleString("de-DE", {style: "currency", currency: "EUR"});
  const tag = t => t ? t.split("-").reverse().join(".") : "";
  const monat = m => new Date(m + "-15T12:00").toLocaleDateString("de-DE", {month: "long", year: "numeric"});
  const Z = {reiter: "start", monat: "", offen: "", suche: "", kat: "", brief: null, meldung: "", saeule: "", jahr: "", liste: null, auf: new Set(), spaeter: new Set(), alle: false, form: null, kredit: "", plus: 10000, sjahr: "", papier: ""};
  const kurz = m => new Date(m + "-15T12:00").toLocaleDateString("de-DE", {month: "short"}).replace(".", "").slice(0, 3);
  try { Z.reiter = sessionStorage.getItem("fzReiter") || "start"; } catch (e) { /* ohne Speicher beginnt es bei der Übersicht */ }
  // was aufgeklappt ist und ob alle Fragen auf einmal kommen, bleibt auf diesem Gerät gemerkt
  const merke = () => { try { localStorage.setItem("fzAuf", [...Z.auf].join(",")); localStorage.setItem("fzAlle", Z.alle ? "1" : ""); } catch (x) { /* dann gilt es nur bis zum Schließen */ } };
  try { Z.auf = new Set((localStorage.getItem("fzAuf") || "").split(",").filter(Boolean)); Z.alle = !!localStorage.getItem("fzAlle"); } catch (x) { /* siehe oben */ }
  const rund = c => Math.round(c / 100).toLocaleString("de-DE") + "\u00a0€";
  let N = {};                                   // selbst vergebene Gruppen-Namen
  const G = k => N[k] ?? k;
  const ZEICHEN = {doppelt: "👀", hoch: "📈", teurer: "📈", frist: "⏰", budget: "🎯", minus: "⚠️", bank: "⚠️"};

  function kurve(v) {
    if (!v || v.length < 2) return "";
    const w = v.map(x => x.cent), hoch = Math.max(...w, 0), tief = Math.min(...w, 0), H = 110, B = 600;
    const y = c => 10 + (hoch - c) / ((hoch - tief) || 1) * H, x = i => i / (v.length - 1) * B;
    const pfad = v.map((p, i) => (i ? "L" : "M") + x(i).toFixed(1) + " " + y(p.cent).toFixed(1)).join(" ");
    const min = v.reduce((a, b) => b.cent < a.cent ? b : a), ende = v[v.length - 1];
    return `<div><svg class="linie" viewBox="0 0 ${B} 130" preserveAspectRatio="none" role="img" aria-label="Voraussichtlicher Kontostand"><line x1="0" x2="${B}" y1="${y(0)}" y2="${y(0)}" stroke="var(--muted)" stroke-dasharray="4 5" vector-effect="non-scaling-stroke"/><path d="${pfad}" fill="none" stroke="var(--accent)" stroke-width="2.5" vector-effect="non-scaling-stroke"/></svg>
      <div class="fzZeile"><span class="n">Tiefster Stand am ${tag(min.tag)}</span><span class="b ${min.cent < 0 ? "fzWarn" : ""}">${euro(min.cent)}</span></div>
      <div class="fzZeile"><span class="n">Am ${tag(ende.tag)}</span><span class="b">${euro(ende.cent)}</span></div>
      <div class="fzGrau">Geschätzt aus deinen Verträgen, regelmäßigen Eingängen und deinen üblichen Ausgaben.</div></div>`;
  }
  // Was über eine Buchung bekannt ist: gekaufte Artikel, Verwendungszweck, Konto und Fundstelle im Kontoauszug
  const details = b => `${b.kauf.length ? `<div><b>Gekauft:</b><ul style="margin:4px 0 0;padding-left:20px">${b.kauf.map(k => `<li>${esc(k)}</li>`).join("")}</ul></div>` : ""}<div>${b.zweck ? esc(b.zweck) : "Die Bank hat keinen Verwendungszweck mitgeschickt."}</div>
    ${b.notiz ? `<div><b>${esc(b.notiz)}</b></div>` : ""}<div class="fzGrau">${[b.bank && "über " + b.bank, b.art, b.konto].filter(Boolean).map(esc).join(" · ")}${b.auszug.length ? `<br>Steht im Kontoauszug vom ${tag(b.auszug[0])} bis ${tag(b.auszug[1])}` : ""}</div>`;
  // Bestellung ansehen, dazuschreiben was es war, und zuordnen: nur diese, alle mit demselben Zweck oder alle mit dem Namen
  const auswahl = (d, jetzt, leer) => `${leer ? `<option value="">${leer}</option>` : ""}${d.kategorien_liste.map(k => `<option value="${esc(k)}" ${k === jetzt ? "selected" : ""}>${esc(G(k))}</option>`).join("")}`;
  const bestellt = b => b.bestellung.map(n => `<div class="fzNr"><span>Bestellnummer</span><b>${esc(n)}</b><div class="fzKn"><a class="fzLink" href="https://www.amazon.de/gp/your-account/order-details?orderID=${encodeURIComponent(n)}" data-url>Bei Amazon ansehen</a><button data-nr="${esc(n)}">Nummer kopieren</button></div></div>`).join("") + (b.paypal ? `<div class="fzNr"><span>PayPal-Nummer der Bank</span><b>${esc(b.paypal)}</b><div class="fzGrau">Suche bei PayPal nach ${euro(-b.cent)}, kurz vor dem ${tag(b.tag)}.</div><div class="fzKn"><a class="fzLink" href="https://www.paypal.com/myaccount/activities/" data-url>Bei PayPal ansehen</a><button data-nr="${esc(b.paypal)}">Nummer kopieren</button></div></div>` : "");
  const bearbeiten = (b, d) => `${bestellt(b)}<div class="fzZu" data-id="${esc(b.id)}" data-wer="${esc(b.wer)}">
    <label>Was war das? (freiwillig)<br><input type="text" maxlength="120" data-notiz value="${esc(b.notiz)}" placeholder="Zum Beispiel Geschenk"></label>
    ${b.cent < 0 ? `<label>Gehört zu<br><select data-zukat>${auswahl(d, b.kat, b.einzeln ? "Zuordnung zurücknehmen" : "")}</select></label>
    <label>Das gilt für<br><select data-umfang><option value="nur">nur diese Buchung</option>${b.zweck_name ? `<option value="zweck">alle mit „${esc(b.zweck_name)}“</option>` : ""}<option value="alle" ${b.zweck_name || b.bestellung.length || b.einzeln ? "" : "selected"}>alle von „${esc(b.wer)}“</option></select></label>` : `<label>Was war das für Geld?<br><select data-zukat data-ein>${b.einzeln ? '<option value="">Zuordnung zurücknehmen</option>' : ""}${eingangswahl(d, b.kat)}</select></label><select data-umfang hidden><option value="nur">nur diese Buchung</option></select>`}
    <button class="primary" data-merken>Speichern</button></div>`;
  const einzeln = (l, d) => `<div class="fzDahinter" hidden>${l.map(b => `<div><div class="fzTag"><b>${tag(b.tag)}</b><b>${euro(b.cent)}</b></div>${details(b)}${bearbeiten(b, d)}</div>`).join("")}</div>`;
  const anleitung = `<div class="fzK"><h3>So kommen deine Umsätze herein</h3><ol>
    <li>Öffne <b>banking.dkb.de</b> im Browser, nicht in der DKB-App. Am Handy hilft im Browser-Menü „Desktop-Website“.</li>
    <li>Tippe auf dein Girokonto und wähle einen möglichst langen Zeitraum.</li>
    <li>Tippe auf <b>Exportieren</b> und wähle <b>CSV</b>.</li>
    <li>Wähle die Datei hier aus:</li></ol>
    <button class="primary" data-f="datei" style="width:100%;min-height:50px">Dateien auswählen</button>
    <h3 style="margin-top:18px">Auch 2023 und 2024</h3><ol>
    <li>Öffne bei der DKB dein <b>Postfach</b> und lade die <b>Kontoauszüge als PDF</b> herunter.</li>
    <li>Tippe oben auf „Dateien auswählen“ und markiere <b>alle PDFs auf einmal</b>.</li></ol>
    <h3 style="margin-top:18px">Renault Bank</h3><ol>
    <li>Melde dich im <b>Online-Banking der Renault Bank direkt</b> an und tippe oben rechts auf das <b>Brief-Symbol</b>.</li>
    <li>Lade die <b>Kontoauszüge als PDF</b> herunter und wähle sie oben aus. Es gibt jeden Monat einen neuen.</li></ol>
    <h3 style="margin-top:18px">Amazon und PayPal</h3>
    <p><b>PayPal:</b> Den Händler liest Watson meistens schon aus deinen Umsätzen. Mit der Datei von PayPal weiß er auch, was gekauft wurde, wenn PayPal den Artikel nennt:</p><ol>
    <li>Öffne <b>paypal.com</b> im Browser, nicht in der PayPal-App. Am Handy brauchst du im Browser-Menü die „Desktopwebsite“.</li><li>Gehe zu <b>Aktivitäten</b> und tippe rechts über der Liste auf den kleinen <b>Pfeil nach unten</b>.</li>
    <li>Wähle <b>Benutzerdefiniert</b>, einen Zeitraum bis zu 12 Monaten und <b>CSV</b>.</li><li>PayPal schreibt dir, wenn die Datei fertig ist. Wähle sie dann oben aus.</li></ol>
    <p>Habt ihr zwei PayPal-Konten, lade aus beiden eine Datei herunter. Watson erkennt selbst, was wohin gehört.</p>
    <p><b>Amazon, sofort:</b> Tippe bei „Was war das bei Amazon?“ auf einen Kauf und dann auf „Bei Amazon ansehen“.</p>
    <p><b>Amazon, alle auf einmal:</b> Öffne auf amazon.de <b>Mein Konto</b> und dort die Datenschutz-Einstellungen. Fordere deine Daten an und wähle nur deine <b>Bestellungen</b>. Amazon schickt dir einen Link, das kann Tage bis zu einem Monat dauern. Wähle die ZIP-Datei dann hier aus.</p>
    <p class="fzGrau" style="margin-bottom:0">🔒 Alles bleibt verschlüsselt auf deinem Laptop. Keine KI im Internet bekommt deine Umsätze. Unbekannte Läden schlägt Watson in einem festen Verzeichnis auf deinem Laptop nach. Watson braucht kein Bank-Passwort und kann nichts überweisen.</p></div>`;

  // Aufklappbare Karte: Titel und wichtigste Zahl sind immer zu sehen
  const klapp = (k, titel, unter, wert, inhalt) => `<details class="fzK fzKlapp" data-klapp="${k}" ${Z.auf.has(k) ? "open" : ""}><summary><h3>${titel}${unter ? `<small>${unter}</small>` : ""}</h3><span class="b">${wert}</span></summary><div>${inhalt}</div></details>`;
  const hinweisZeile = (h, d) => `<div class="fzTipp"><span aria-hidden="true">${ZEICHEN[h.art] || "💡"}</span><span class="n">${esc(h.text).replace(/ €/g, "\u00a0€")}${h.buchungen.length ? '<button class="fzAuf" data-auf aria-expanded="false">Ansehen</button>' : ""}</span><button data-ok="${esc(h.id)}" aria-label="Hinweis ausblenden: ${esc(h.text)}">Passt so</button></div>${h.buchungen.length ? einzeln(h.buchungen, d) : ""}`;
  const wasZeile = (u, d) => `<div class="fzZeile fzWas"><button class="n" data-was aria-expanded="false">${esc(u.wer)}<small>${u.anzahl} ${u.anzahl === 1 ? "Buchung" : "Buchungen"}, ${euro(u.cent)}</small>${u.bisher ? `<small class="fzWarn">Bisher alles „${esc(u.bisher)}“. Stimmt das für jede?</small>` : ""}<small class="fzAuf">Ansehen</small></button><select data-neu="${esc(u.wer)}" aria-label="Kategorie für alle von ${esc(u.wer)}" style="width:46%"><option value="">${u.gruppen.length > 1 ? "Alle" : "Wählen"}</option>${auswahl(d, "")}</select>${u.gruppen.length > 1 ? u.gruppen.map(g => `<div class="fzGruppe"><span class="n">${g.name ? "„" + esc(g.name) + "“" : "ohne Zweck"}<small>${g.anzahl} ${g.anzahl === 1 ? "Buchung" : "Buchungen"}, ${euro(g.cent)}</small></span><select data-gr="${esc(g.id)}" data-um="${g.name ? "zweck" : "nur"}" aria-label="Kategorie für ${esc(g.name || "ohne Zweck")}">${g.name || g.anzahl === 1 ? `<option value="">Wählen</option>${auswahl(d, "")}` : '<option value="">einzeln öffnen</option>'}</select></div>`).join("") : ""}<div class="fzDahinter" hidden>${u.buchungen.map(b => `<div><div class="fzTag"><b>${tag(b.tag)}</b><b>${euro(b.cent)}</b></div>${details(b)}${bearbeiten(b, d)}</div>`).join("")}${u.anzahl > u.buchungen.length ? `<div class="fzGrau">Das sind die neuesten ${u.buchungen.length} von ${u.anzahl}.</div>` : ""}</div></div>`;
  const KOPF = {hinweis: "Das solltest du wissen", geld: "Was war dieses Geld?", wohin: "Wohin gehört das?", nicken: "Stimmt das so?"};
  // Alles, was eine Antwort braucht, in einer Reihe: das Wichtigste zuerst
  const fragen = d => [...d.hinweise.map(h => ({id: "h" + h.id, titel: KOPF.hinweis, html: hinweisZeile(h, d)})),
    ...d.eingaenge_offen.map(u => ({id: "e" + u.wer, titel: KOPF.geld, text: "Bis du antwortest, zählt es nicht als Einnahme.", html: geldZeile(u, d), chips: ["Gesundheit", "Erstattung", "Umbuchung"].filter(k => eingangsliste(d).includes(k)), was: "eingang", wer: u.wer})),
    ...d.unsortiert.map(u => ({id: "u" + u.wer, titel: KOPF.wohin, text: u.gruppen.length > 1 ? "Hier steckt Verschiedenes drin. Du kannst jeden Teil einzeln zuordnen." : "", html: wasZeile(u, d), chips: u.gruppen.length > 1 ? [] : d.gruppen.filter(g => !g.fest && g.anzahl).sort((a, b) => b.anzahl - a.anzahl).slice(0, 3).map(g => g.id), was: "kategorie", wer: u.wer})),
    ...d.vorschlaege.map(v => ({id: "v" + v.kategorie, titel: KOPF.nicken, text: "Das hat Watson selbst eingeordnet. Stimmt es, tippe auf „Stimmt“.", html: nickZeile(v, d)})),
    ...d.kaeufe.map(b => ({id: "k" + b.id, titel: kaufTitel(d), text: "Öffne den Kauf und schreib kurz dazu, was es war.", html: kaufZeile(b, d)}))];
  function frage(d) {
    const alle = fragen(d), l = alle.filter(f => !Z.spaeter.has(f.id)), f = l[0];
    if (!alle.length) return '<div class="fzK">✓ Alles geklärt. Watson hat keine Fragen an dich.</div>';
    if (!f) return `<div class="fzK"><div>Für jetzt fertig. ${alle.length === 1 ? "Eine Frage hast" : alle.length + " Fragen hast"} du auf später gelegt.</div><div class="fzKn" style="margin-top:10px"><button data-f="wieder">Noch einmal zeigen</button></div></div>`;
    return `<div class="fzK fzFrage"><div class="fzGrau">${l.length === 1 ? "Noch eine Frage" : `Noch ${l.length} Fragen`}</div><h3>${f.titel}</h3>${f.text ? `<div class="fzGrau">${f.text}</div>` : ""}${f.html}
      ${f.chips?.length ? `<div class="fzChips">${f.chips.map(k => `<button data-chip="${esc(k)}" data-cw="${f.was}" data-cn="${esc(f.wer)}">${esc(G(k))}</button>`).join("")}</div>` : ""}<div class="fzKn"><button data-spaeter="${esc(f.id)}">Später</button>${alle.length > 1 ? '<button data-f="alle">Alle zeigen</button>' : ""}</div></div>`;
  }
  const alleFragen = d => `<button data-f="einzeln" style="min-height:48px">Fragen wieder einzeln zeigen</button>${d.hinweise.length ? `<div class="fzK"><h3>${KOPF.hinweis}</h3>${d.hinweise.map(h => hinweisZeile(h, d)).join("")}</div>` : ""}${abnicken(d)}${geldfragen(d)}
    ${d.unsortiert.length ? `<div class="fzK"><h3>${KOPF.wohin}</h3><div class="fzGrau">Tippe auf einen Namen, um jede Buchung einzeln zu sehen. Watson merkt sich deine Antwort.</div>${d.unsortiert.map(u => wasZeile(u, d)).join("")}</div>` : ""}${gekauft(d)}`;
  const rueckblick = d => !d.rueckblick ? "" : `<div class="fzK"><h3>Rückblick ${monat(d.rueckblick.monat)}</h3>${d.rueckblick.saetze.map(s => `<p style="margin:0 0 6px">${esc(s).replace(/ €/g, "\u00a0€")}</p>`).join("")}</div>`;
  const zeile = (n, k, c, stark) => `<div class="fzZeile"><span class="n">${stark ? `<b>${n}</b>` : n}${k ? `<small>${k}</small>` : ""}</span><span class="b">${c === null ? "–" : euro(c)}</span></div>`;
  const vermoegen = d => { const x = d.hypothek; return x.eigen === null ? "" : zeile("Haus", "Kaufpreis", x.wert) + zeile("Hypothek", "noch zu bezahlen", -x.schuld) + zeile("Euer Vermögen", "Konten plus Haus minus Hypothek", x.vermoegen, true); };
  // Nebenkosten fürs Haus sind angespart: Sie stehen beim Monat dabei, aber nie im Ergebnis
  const hauskosten = c => c > 0 ? `<div class="fzZeile" data-hauskosten style="margin-top:10px"><span class="n"><b>🏡 ${esc(G("Hauskauf"))}</b><small>Dafür habt ihr vorher gespart. Zählt nicht zum Ergebnis vom Monat.</small></span><span class="b">${euro(c)}</span></div>` : "";
  const ergebnis = c => `<div class="fzZeile" style="margin-top:10px"><span class="n"><b>${c < 0 ? "Mehr ausgegeben als eingenommen" : "Übrig geblieben"}</b></span><span class="b ${c < 0 ? "fzWarn" : "fzGut"}">${euro(Math.abs(c))}</span></div>`;
  function start(d) {
    const max = Math.max(1, ...d.kategorien.map(k => k.cent)), x = d.hypothek, top = d.kategorien[0], uebrig = d.einnahmen - d.ausgaben;
    return `<div class="fzK fzHeld">${d.frei === null ? `<div class="klein">Ausgaben im ${monat(d.monat)}</div><div class="gross">${euro(d.ausgaben)}</div>` :
        `<div class="klein">Frei bis Monatsende</div><div class="gross">${euro(d.frei)}</div><div class="klein">Kontostand ${euro(d.kontostand)} am ${tag(d.kontostand_vom)}${d.offen ? `, davon gehen noch ${euro(d.offen)} für Verträge ab.` : ". Für Verträge ist bis Monatsende nichts mehr offen."}</div>${d.pro_tag ? `<div class="klein" style="margin-top:6px"><b>Das sind etwa ${euro(d.pro_tag)} pro Tag.</b></div>` : ""}`}</div>
      <div class="fzZwei"><button class="fzKachel" data-oeffne="konten"><span>Euer Geld</span><b>${d.zusammen === null ? "–" : rund(d.zusammen)}</b><small>auf euren Konten</small></button>
        <button class="fzKachel" data-r="haus"><span>Euer Haus</span>${!x.kredite.length ? "<b>Eintragen</b><small>Hypothek und Kaufpreis</small>" : x.eigen === null ? `<b>${rund(x.schuld)}</b><small>${x.ab ? `Hypothek ab ${tag(x.ab)}` : "noch zu bezahlen"}</small>` : `<b>${rund(x.eigen)}</b><small>gehört euch schon</small>`}</button></div>
      ${Z.alle ? alleFragen(d) : frage(d)}
      <button class="fzTor" data-r="steuer"><span class="n">Steuer<small>Papiere sicher ablegen, sehen was fehlt, alles als Mappe</small></span></button>
      ${new Date().getDate() <= 10 ? rueckblick(d) : ""}
      ${klapp("weg", "Wofür dein Geld weggeht", top ? `Am meisten: ${esc(G(top.name))}` : "", euro(d.ausgaben), `${d.kategorien.map(k => `<button class="fzZeile" data-kat="${esc(k.name)}"><span class="n">${esc(G(k.name))}${k.schnitt ? `<small>sonst im Monat etwa ${euro(k.schnitt)}</small>` : ""}<span class="fzBalken" style="display:block"><i style="width:${Math.max(0, k.cent) / max * 100}%"></i></span></span><span class="b">${euro(k.cent)}</span></button>`).join("") || '<div class="fzGrau">In diesem Monat gibt es keine Ausgaben.</div>'}<button data-r="gruppen" style="width:100%;min-height:48px;margin-top:12px">Gruppen bearbeiten</button>`)}
      ${klapp("monat", "Einnahmen und Ausgaben", monat(d.monat), `<span class="${uebrig < 0 ? "fzWarn" : "fzGut"}">${uebrig > 0 ? "+" : ""}${euro(uebrig)}</span>`, `<div class="fzZwei"><div class="fzK"><span class="fzGrau">Einnahmen</span><b class="fzGut">${euro(d.einnahmen)}</b>${d.einkommen.map(e => `<small class="fzGrau" style="display:block">${esc(G(e.name))} ${euro(e.cent)}</small>`).join("")}</div><div class="fzK"><span class="fzGrau">Ausgaben</span><b>${euro(d.ausgaben)}</b></div></div>${ergebnis(uebrig)}${hauskosten(d.haus_monat)}${bewegt(d)}`)}
      ${d.konten.length ? klapp("konten", "Euer Geld zusammen", x.eigen === null ? "" : "mit Haus und Hypothek", x.vermoegen === null ? "–" : euro(x.vermoegen), `${d.konten.map(k => `<div class="fzZeile"><span class="n">${esc(k.name)}<small>${k.tag ? "Stand vom " + tag(k.tag) : "kein Kontostand bekannt"}</small></span><span class="b">${k.cent === null ? "–" : euro(k.cent)}</span></div>`).join("")}<div class="fzZeile"><span class="n"><b>Zusammen</b><small>ohne Konten, deren Stand älter als zwei Monate ist</small></span><span class="b">${d.zusammen === null ? "–" : euro(d.zusammen)}</span></div>${vermoegen(d)}`) : ""}
      ${d.haus.buchungen.length ? klapp("haus", "🏡 Hauskauf und Nebenkosten", "", euro(d.haus.cent), `<div class="fzZeile"><span class="n"><b>Bisher bezahlt</b><small>Zählt nicht zu den Monatsausgaben, damit euer Alltag vergleichbar bleibt.</small></span><span class="b">${euro(d.haus.cent)}</span></div><button class="fzAuf" data-auf aria-expanded="false">Ansehen</button>${einzeln(d.haus.buchungen, d)}`) : ""}
      ${d.vorschau.length > 1 ? klapp("vorschau", "Vorschau auf 30 Tage", "Tiefster Stand", euro(Math.min(...d.vorschau.map(v => v.cent))), kurve(d.vorschau)) : ""}`;
  }
  // Watsons Vermutungen, nach Kategorie gesammelt: ein Tipp genügt
  const wieviele = n => `${n} ${n === 1 ? "Buchung" : "Buchungen"}`;
  const nickZeile = (v, d) => `<div class="fzZeile fzWas"><button class="n" data-was aria-expanded="false"><b>${esc(G(v.kategorie))}</b><small>${wieviele(v.anzahl)}, ${euro(v.cent)}</small>${v.fragt ? '<small class="fzWarn">Zählt erst als Sparen, wenn du „Stimmt“ tippst.</small>' : ""}<small class="fzAuf">Ansehen</small></button><button class="primary" data-ja="${v.gruppen.map(g => esc(g.id)).join(" ")}" aria-label="${esc(G(v.kategorie))} stimmt" style="min-height:44px">Stimmt</button>
    <div class="fzDahinter" hidden>${v.gruppen.map(g => `<div><div class="fzGruppe"><span class="n">${esc(g.wer)}${g.zweck ? `<small>„${esc(g.zweck)}“</small>` : ""}<small>${wieviele(g.anzahl)}, ${euro(g.cent)} · wegen „${esc(g.wort)}“</small></span><select data-vg="${esc(g.id)}" aria-label="Kategorie für ${esc(g.wer)}">${auswahl(d, v.kategorie)}</select></div>${g.buchungen.map(b => `<div class="fzGrau">${tag(b.tag)} · ${euro(b.cent)}${b.kauf.length ? " · " + b.kauf.map(esc).join(", ") : b.zweck ? " · " + esc(b.zweck) : ""}</div>`).join("")}</div>`).join("")}</div></div>`;
  const abnicken = d => !d.vorschlaege.length ? "" : `<div class="fzK"><h3>Stimmt das so?</h3><div class="fzGrau">Das hat Watson selbst eingeordnet. <b>Du musst nichts tun.</b> Ist etwas falsch, ändere es unter „Ansehen“. Mit „Stimmt“ verschwindet es von hier.</div>${d.vorschlaege.map(v => nickZeile(v, d)).join("")}</div>`;
  // Was hereinkam und kein Einkommen ist: eigenes Geld, Erstattungen, und was nur der Nutzer weiß
  const geldZeile = (u, d) => `<div class="fzZeile fzWas"><button class="n" data-was aria-expanded="false">${esc(u.wer)}<small>${wieviele(u.anzahl)}, ${euro(u.cent)}</small><small class="fzAuf">Ansehen</small></button><select data-ein="${esc(u.wer)}" aria-label="Was war das Geld von ${esc(u.wer)}" style="width:46%"><option value="">Wählen</option>${eingangswahl(d, "")}</select><div class="fzDahinter" hidden>${u.buchungen.map(b => `<div><div class="fzTag"><b>${tag(b.tag)}</b><b>${euro(b.cent)}</b></div>${details(b)}</div>`).join("")}</div></div>`;
  const geldfragen = d => !d.eingaenge_offen.length ? "" : `<div class="fzK"><h3>Was war dieses Geld?</h3><div class="fzGrau">Diese Eingänge zählen nicht als Einnahme. Wähle, wozu das Geld gehört. Dann sinkt diese Ausgabe wieder. Arztkosten, die zurückkommen, gehören zu „${esc(G("Gesundheit"))}“.</div>${d.eingaenge_offen.map(u => geldZeile(u, d)).join("")}</div>`;
  const bewegt = d => {
    const e = d.eigene_bewegung, z = (n, k, c) => c ? zeile(n, k, c) : "";
    const l = z("Auf eigene Konten gelegt", "Sparen und Umbuchen ist keine Ausgabe", e.weg) + z("Von eigenen Konten geholt", "Das ist euer Geld, kein Einkommen", e.zurueck) + z(esc(G("Andere Eingänge")), "Zum Beispiel Erstattungen und Geschenke", d.andere_eingaenge);
    return l ? `<h3 style="margin-top:16px">Zählt nicht als Einnahme</h3>${l}` : "";
  };
  // dieselben Gruppen wie bei den Ausgaben; eine Gruppe heißt hier: Das Geld senkt diese Ausgabe wieder
  const eingangsliste = d => { const g = d.gruppen.filter(x => !x.fest).map(x => x.id); return [...g, ...d.eingang_liste.filter(k => !g.includes(k))]; };
  const eingangswahl = (d, jetzt) => [...new Set([...eingangsliste(d), ...(jetzt ? [jetzt] : [])])].map(k => `<option value="${esc(k)}" ${k === jetzt ? "selected" : ""}>${esc(G(k))}</option>`).join("");

  // Meldung unten am Bildschirm: immer zu sehen, egal wohin gerollt ist, und sie verschiebt nichts
  const NETZ = "Das hat nicht geklappt. Bitte prüfe die Verbindung und versuche es noch einmal.";
  let uhr = 0;
  function melde(text, knopf, tat) {
    clearTimeout(uhr); document.querySelector(".fzMeld")?.remove(); if (!text) return;
    const e = document.createElement("div"); e.className = "fz fzMeld"; e.innerHTML = `<div class="fzInfo" role="status"><span>${esc(text)}</span>${knopf ? `<button data-tat>${esc(knopf)}</button>` : ""}</div>`;
    e.onclick = ev => { e.remove(); if (tat && ev.target.closest("[data-tat]")) tat(); };
    document.body.append(e); ruhe(e, 600); uhr = setTimeout(() => e.remove(), knopf ? 8000 : 4500);
  }
  // „Rückgängig“ wirkt immer, auch wenn die Liste zu ist oder eine andere Seite offen; gezeichnet wird, was gerade zu sehen ist
  let sichtbar = null;
  const auffrischen = () => sichtbar && sichtbar.m.isConnected && sichtbar.m.querySelector(".fz") && ![...sichtbar.m.querySelectorAll("[data-notiz]")].some(n => n.value !== n.defaultValue) ? sichtbar.neu() : null;
  const nimmZurueck = async (ruf, nr) => { const r = await ruf("zurueck", {nr}); await auffrischen(); melde(r.error || "✓ Zurückgenommen."); };
  // kurz nach einer Änderung zählt kein Tipp: Ein Doppeltipp träfe sonst den nächsten Eintrag
  const ruhe = (el, ms) => { el.fzRuhe = Date.now() + ms; if (!el.fzWacht) { el.fzWacht = true; el.addEventListener("click", ev => { if (Date.now() < el.fzRuhe) { ev.stopPropagation(); ev.preventDefault(); } }, true); } };

  // ---------- Die Liste: antippen = wählen, Stift = umbenennen, Eimer = löschen ----------
  const STIFT = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 20l1-4L16.5 4.5a2.1 2.1 0 013 3L8 19l-4 1z"/></svg>', EIMER = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v5M14 11v5"/></svg>';
  // box: wohin, w: {ruf, ids(d), wahl(id) oder nichts, jetzt, danach(d)}
  function liste(box, d, w) {
    const st = {offen: "", neu: "", weg: []};
    const male = () => {
      const anzahl = Object.fromEntries(d.gruppen.map(g => [g.id, g.anzahl])), oben = box.querySelector(".fzListe")?.scrollTop || 0;
      box.innerHTML = `<div class="fzNeu"><input type="text" maxlength="30" placeholder="Neue Gruppe" aria-label="Name der neuen Gruppe" value="${esc(st.neu)}" data-neuname><button class="primary" data-dazu>Dazufügen</button></div>
        <div class="fzListe">${w.ids(d).map(k => st.offen === k ? `<div class="fzEintrag offen"><input type="text" maxlength="30" value="${esc(G(k))}" aria-label="Neuer Name für ${esc(G(k))}" data-name><button class="primary" data-sichern="${esc(k)}">Speichern</button></div>` :
          `<div class="fzEintrag"><button class="n ${k === w.jetzt ? "an" : ""}" data-id="${esc(k)}">${esc(G(k))}${!w.wahl && anzahl[k] ? `<small>${wieviele(anzahl[k])}</small>` : ""}</button><button data-stift="${esc(k)}" aria-label="${esc(G(k))} umbenennen">${STIFT}</button>${k === "Sonstiges" ? '<span style="width:46px"></span>' : `<button data-eimer="${esc(k)}" aria-label="${esc(G(k))} löschen">${EIMER}</button>`}</div>`).join("")}</div>`;
      const $ = s => box.querySelector(s), alle = (s, f) => box.querySelectorAll(s).forEach(f); $(".fzListe").scrollTop = oben;
      const stift = k => { melde(""); st.offen = k; male(); const i = box.querySelector("[data-name]"); i.focus({preventScroll: true}); i.select(); i.scrollIntoView({block: "center"}); };
      const sichern = () => tun("gruppe_name", {id: st.offen, name: $("[data-name]").value}, () => { st.offen = ""; melde("✓ Umbenannt."); });
      const dazu = () => { const n = $("[data-neuname]").value.trim(); if (!n) return $("[data-neuname]").focus(); tun("gruppe_neu", {name: n}, r => { st.neu = ""; melde(`✓ „${n}“ ist jetzt in der Liste.`, w.wahl && "Gleich wählen", () => w.wahl(r.id)); }); };
      const holen = async () => {
        const x = st.weg[st.weg.length - 1]; if (!x) return;
        const was = d.gruppen_weg.some(y => y.id === x.id) ? "gruppe_zurueck" : "gruppe_neu", daten = {id: x.id, name: x.name}, gut = () => { st.weg.pop(); melde(`✓ „${x.name}“ ist wieder da.`, st.weg.length && "Noch eins zurück", holen); };
        if (box.isConnected) return tun(was, daten, gut);
        const r = await w.ruf(was, daten); if (r.error) return melde(r.error);
        await auffrischen(); gut();
      };
      $("[data-neuname]").oninput = e => { st.neu = e.target.value; };
      alle("[data-id]", b => b.onclick = () => w.wahl ? w.wahl(b.dataset.id) : stift(b.dataset.id));
      alle("[data-stift]", b => b.onclick = () => stift(b.dataset.stift));
      alle("[data-eimer]", b => b.onclick = () => {
        const id = b.dataset.eimer, n = G(id), z = anzahl[id];
        tun("gruppe_weg", {id}, () => { st.offen = ""; st.weg.push({id, name: n}); melde(`„${n}“ ist gelöscht.` + (z ? ` ${z === 1 ? "Die Buchung ist" : `Die ${wieviele(z)} sind`} jetzt in „${G("Sonstiges")}“.` : ""), "Rückgängig", holen); });
      });
      if ($("[data-sichern]")) { $("[data-sichern]").onclick = sichern; $("[data-name]").onkeydown = e => { if (e.key === "Enter") sichern(); }; }
      $("[data-dazu]").onclick = dazu; $("[data-neuname]").onkeydown = e => { if (e.key === "Enter") dazu(); };
    };
    const tun = async (was, daten, gut) => {
      const knoepfe = [...box.querySelectorAll("button")]; if (knoepfe[0].disabled) return; knoepfe.forEach(b => b.disabled = true);
      if (st.alt) {                                                            // beim letzten Mal kam nach dem Speichern keine Antwort mehr
        const x = await w.ruf("stand", {monat: Z.monat}); knoepfe.forEach(b => b.disabled = false); if (x.error) return melde(x.error);
        st.alt = false; st.offen = ""; d = x; N = d.namen || {}; w.danach(d); male(); ruhe(box, 600); return melde("Die Liste ist wieder aktuell. Bitte noch einmal tippen.");
      }
      const r = await w.ruf(was, daten), s = r.error ? r : await w.ruf("stand", {monat: Z.monat});
      if (!r.error && s.error) { st.alt = true; w.danach(null); }
      if (s.error) { knoepfe.forEach(b => b.disabled = false); melde(s.error); return; }      // alles Getippte bleibt stehen
      d = s; N = d.namen || {}; gut(r); w.danach(d); male(); ruhe(box, 600);
    };
    male();
  }
  window.visualViewport?.addEventListener("resize", () => { if (document.activeElement?.matches?.(".fzEintrag [data-name]")) document.activeElement.scrollIntoView({block: "center"}); });      // die Tastatur ging auf
  window.finanzenListeZu = () => document.getElementById("fzBlatt")?.zu();
  // ersetzt das Auswahlfeld des Handys, in dem man nichts ändern kann
  function wahlfeld(s, d, ruf, neu) {
    const text = () => s.selectedOptions[0]?.textContent || "Wählen", b = document.createElement("button");
    b.type = "button"; b.className = "fzWahl"; b.style.width = s.style.width; b.innerHTML = `<span></span><i aria-hidden="true" style="font-style:normal">▾</i>`; b.firstChild.textContent = text();
    b.setAttribute("aria-label", `${s.getAttribute("aria-label") || "Gehört zu"}: ${text()}`); s.classList.add("fzVersteckt"); s.tabIndex = -1; s.setAttribute("aria-hidden", "true"); s.style.width = ""; s.after(b);
    s.fzText = () => { b.firstChild.textContent = text(); }; s.addEventListener("change", s.fzText);
    b.onclick = ev => {
      ev.preventDefault(); let anders = false;
      const ein = "ein" in s.dataset, blatt = document.createElement("div"), leer = "zukat" in s.dataset && s.querySelector('option[value=""]');
      blatt.id = "fzBlatt"; blatt.className = "fz fzBlatt"; blatt.innerHTML = `<div role="dialog" aria-modal="true" aria-label="Gruppe wählen"><div class="fzBlattKopf"><h3>Wohin gehört das?</h3><button data-zu aria-label="Schließen" style="min-width:46px;min-height:46px">✕</button></div>${leer ? '<button data-leer style="min-height:46px;margin-bottom:8px">Zuordnung zurücknehmen</button>' : ""}<div style="display:flex;flex-direction:column;min-height:0"></div></div>`;
      const weg = () => { blatt.remove(); document.removeEventListener("keydown", taste); }, taste = e => { if (e.key === "Escape") blatt.zu(); };
      blatt.zu = () => { weg(); if (anders && !s.closest(".fzZu")) neu(); };
      const nimm = id => { weg(); ruhe(s.closest(".fz").parentElement, 400); if (![...s.options].some(x => x.value === id)) s.add(new Option(G(id), id)); s.value = id; s.dispatchEvent(new Event("change")); };
      blatt.onclick = e => { if (e.target === blatt) blatt.zu(); };
      blatt.querySelector("[data-zu]").onclick = blatt.zu; if (leer) blatt.querySelector("[data-leer]").onclick = () => nimm("");
      document.addEventListener("keydown", taste); document.body.append(blatt); ruhe(blatt, 400); melde("");
      liste(blatt.firstChild.lastChild, d, {ruf, jetzt: s.value, wahl: nimm, ids: x => ein ? eingangsliste(x) : x.kategorien_liste, danach: x => {
        anders = true; if (!x) return; d = x; [...s.options].forEach(o => { if (o.value) o.textContent = G(o.value); }); const ziel = x.gruppen_weg.find(g => g.id === s.value && g.nach); if (ziel) { if (![...s.options].some(o => o.value === ziel.nach)) s.add(new Option(G(ziel.nach), ziel.nach)); s.value = ziel.nach; }      // die gewählte Gruppe ist gerade gelöscht worden
        b.firstChild.textContent = text(); }});
    };
  }
  const arzt = d => !d.arzt.some(a => a.zurueck) ? "" : `<div class="fzK"><h3>Arztkosten</h3><table><tr><th>Jahr</th><th>Bezahlt</th><th>Zurück</th><th>Nicht zurück</th></tr>${d.arzt.map(a => `<tr><td>${a.jahr}</td><td>${euro(a.bezahlt)}</td><td>${euro(a.zurueck)}</td><td>${euro(a.bezahlt - a.zurueck)}</td></tr>`).join("")}</table><div class="fzGrau">Was Versicherung und Beihilfe zurückzahlen, senkt eure Ausgaben. Es kommt oft erst später an. Fehlt eine Erstattung, wähle in der Übersicht bei „Was war dieses Geld?“ „${esc(G("Gesundheit"))}“.</div></div>`;
  const kaufTitel = d => `Was war das bei ${[d.kaeufe.some(b => b.bestellung.length) && "Amazon", d.kaeufe.some(b => b.paypal) && "PayPal"].filter(Boolean).join(" und ")}?`;
  const kaufZeile = (b, d) => `<div class="fzZeile fzWas"><button class="n" data-was aria-expanded="false">${esc(b.kauf[0] || (b.paypal ? "PayPal" : "Amazon"))}<small>${tag(b.tag)}</small><small class="fzAuf">Ansehen</small></button><span class="b">${euro(b.cent)}</span><div class="fzDahinter" hidden><div>${details(b)}${bearbeiten(b, d)}</div></div></div>`;
  const gekauft = d => !d.kaeufe.length ? "" : `<div class="fzK"><h3>${kaufTitel(d)}</h3><div class="fzGrau">Öffne den Kauf und schreib kurz dazu, was es war.</div>${d.kaeufe.map(b => kaufZeile(b, d)).join("")}</div>`;
  // Gruppen verwalten: antippen, umbenennen oder löschen. Die Buchungen wandern dabei immer mit.
  function gruppen(d) {
    return `<div class="fzK"><h3>Deine Gruppen</h3><div class="fzGrau" style="margin-bottom:8px">Mit dem Stift änderst du den Namen, mit dem Eimer löschst du.</div><div id="fzGruppen"></div></div><div id="fzGeloescht">${geloescht(d)}</div>`;
  }
  const geloescht = d => `${d.gruppen_weg.length ? `<div class="fzK"><h3>Gelöscht</h3>${d.gruppen_weg.map(g => `<div class="fzZeile"><span class="n">${esc(g.name)}${g.nach ? `<small>Buchungen jetzt in „${esc(G(g.nach))}“</small>` : ""}</span><button data-gz="${esc(g.id)}" aria-label="${esc(g.name)} zurückholen" style="min-height:44px">Zurückholen</button></div>`).join("")}</div>` : ""}`;
  // Papierkorb: gelöschte Stände und eine Kopie pro Tag, 30 Tage lang
  const korbZeile = k => `<div class="fzZeile"><span class="n">${tag(k.tag)}<small>${k.uhr} Uhr, ${k.art === "geloescht" ? "gelöschter Stand" : "Tageskopie"}</small><small>${zahl(k.buchungen * 100)} ${k.buchungen === 1 ? "Buchung" : "Buchungen"}</small></span><button data-korb="${esc(k.id)}" aria-label="Stand vom ${tag(k.tag)}, ${k.uhr} Uhr zurückholen" style="min-height:44px">Zurückholen</button></div>`;
  const korb = d => !d.kopien.length ? "" : `<div class="fzK"><h3>Papierkorb</h3><p class="fzGrau">Was du löschst, liegt hier noch 30 Tage, verschlüsselt auf deinem Laptop. Dazu kommt eine Kopie pro Tag, an dem sich etwas ändert.</p>${d.kopien.slice(0, 3).map(korbZeile).join("")}${d.kopien.length > 3 ? klapp("korb", "Ältere zeigen", "", String(d.kopien.length - 3), d.kopien.slice(3).map(korbZeile).join("")) : ""}<button data-f="korbleer" class="fzWarn" style="width:100%;min-height:48px;margin-top:14px">Papierkorb leeren</button></div>`;
  function daten(d) {
    return `<div class="fzK"><h3>Wem gehören die Konten?</h3><div class="fzGrau">Trag dich und deinen Partner ein. Überweisungen zwischen euren eigenen Konten zählen dann weder als Einnahme noch als Ausgabe.</div><div class="fzKn" style="margin-top:10px">${[0, 1].map(i => `<input type="text" maxlength="60" data-haushalt value="${esc(d.haushalt[i] || "")}" placeholder="Vorname Nachname" aria-label="Kontoinhaber ${i + 1}" style="flex:1 1 180px">`).join("")}<button class="primary" data-f="haushalt" style="flex:1 1 100%">Speichern</button></div></div>
      <div class="fzK"><h3>Eingelesene Konten</h3>${d.konten.map(k => `<div class="fzZeile"><span class="n">${esc(k.name)}<small>${k.anzahl} Buchungen vom ${tag(k.von)} bis ${tag(k.bis)}</small></span><button data-kweg="${esc(k.id)}" data-kname="${esc(k.name)}" class="fzWarn" aria-label="${esc(k.name)} löschen">Löschen</button></div>`).join("")}</div>
      <div class="fzK"><h3>Einen Zeitraum löschen</h3><div class="fzKn"><label style="flex:1 1 130px">Von<br><input type="date" id="fzVon" value="${esc(d.von)}" style="width:100%"></label><label style="flex:1 1 130px">Bis<br><input type="date" id="fzBis" value="${esc(d.bis)}" style="width:100%"></label><button data-f="zeitweg" class="fzWarn" style="flex:1 1 100%">Diesen Zeitraum löschen</button></div></div>
      <div class="fzK"><h3>Neu anfangen</h3><p class="fzGrau">Deine Zuordnungen, Notizen, Budgets und Sparziele bleiben. Liest du dieselben Umsätze wieder ein, passt alles wieder.</p><button data-f="neuladen" class="fzWarn" style="width:100%;min-height:48px">Alle Umsätze löschen</button>
      <p class="fzGrau" style="margin-top:18px">Oder wirklich alles, auch Zuordnungen, Budgets, Sparziele und die Hypothek. Es liegt dann noch 30 Tage im Papierkorb. Dein Steuer-Tresor bleibt.</p><button data-f="loeschen" class="fzWarn" style="width:100%;min-height:48px">Alles aus Finanzen löschen</button></div>
      ${korb(d)}
      <div class="fzK"><h3>Was Watson sich gemerkt hat</h3>${d.gemerkt.map(g => `<div class="fzZeile"><span class="n">${esc(g.wer)}${g.zweck ? ` mit „${esc(g.zweck)}“` : ""}<small>${esc(G(g.kategorie))}</small></span><button data-gweg="${esc(g.id)}" aria-label="Zuordnung für ${esc(g.wer)} vergessen" style="min-width:44px;min-height:44px;padding:0">✕</button></div>`).join("") || '<div class="fzGrau">Noch nichts. Ordne eine Buchung zu, dann steht es hier.</div>'}</div>${anleitung}`;
  }
  const FELDER = [["rest", "Wie viel schuldet ihr noch?", "Restschuld in Euro", "decimal"], ["stand", "Ab wann gilt diese Zahl?", "", "date"], ["zins", "Zinssatz im Jahr", "Zum Beispiel 3,65", "decimal"], ["rate", "Rate im Monat", "Euro im Monat", "decimal"], ["bindung", "Bis wann bleibt der Zins gleich? (Zinsbindung)", "", "date"], ["wert", "Kaufpreis vom Haus", "Euro", "decimal"]];
  const zahl = c => (c / 100).toLocaleString("de-DE", {minimumFractionDigits: c % 100 ? 2 : 0});
  const heuteIso = () => { const x = new Date(); return `${x.getFullYear()}-${String(x.getMonth() + 1).padStart(2, "0")}-${String(x.getDate()).padStart(2, "0")}`; };
  const formular = (d, k) => ({id: k?.id || "", name: k?.name || "", rest: k ? zahl(k.rest) : "", stand: k && !k.gilt ? k.stand : heuteIso(), zins: k ? String(k.zins / 1000).replace(".", ",") : "", rate: k ? zahl(k.rate) : "", bindung: k?.bindung || "", wert: d.hypothek?.wert ? zahl(d.hypothek.wert) : "", stelle: {}});
  const dauer = n => [Math.floor(n / 12) && `${Math.floor(n / 12)} ${Math.floor(n / 12) === 1 ? "Jahr" : "Jahre"}`, n % 12 && `${n % 12} ${n % 12 === 1 ? "Monat" : "Monate"}`].filter(Boolean).join(" und ");
  const hausForm = f => `<div class="fzK"><h3>${f.id ? "Hypothek ändern" : "Hypothek eintragen"}</h3><div class="fzGrau" style="margin-bottom:10px">Wähle das PDF der Bank, zum Beispiel den Kreditvertrag. Watson sucht die Zahlen heraus. Oder tippe sie selbst ein.</div>
      <button data-f="hpdf" style="width:100%;min-height:50px;margin-bottom:14px">PDF der Bank auswählen</button>
      ${FELDER.map(([k, n, p, art]) => `<label class="fzFeld">${n}<input data-h="${k}" ${art === "date" ? 'type="date"' : `type="text" inputmode="${art}" placeholder="${p}"`} maxlength="20" value="${esc(f[k])}">${f.stelle[k] ? `<small>Gefunden: „${esc(f.stelle[k])}“</small>` : ""}</label>`).join("")}
      <label class="fzFeld">Name (freiwillig)<input data-h="name" type="text" maxlength="40" placeholder="Zum Beispiel Name der Bank" value="${esc(f.name)}"></label>
      <div class="fzKn"><button class="primary" data-f="hsichern" style="flex:1 1 160px;min-height:50px">Speichern</button><button data-f="habbrechen">Abbrechen</button></div>
      <p class="fzGrau" style="margin-bottom:0">🔒 Das PDF wird nur auf deinem Laptop gelesen. Keine KI im Internet bekommt es zu sehen.</p></div>`;
  function haus(d) {
    const x = d.hypothek, kauf = d.haus.buchungen.length ? klapp("haus", "🏡 Hauskauf und Nebenkosten", "", euro(d.haus.cent), `<div class="fzGrau">Zählt nicht zu den Monatsausgaben, damit euer Alltag vergleichbar bleibt.</div>${einzeln(d.haus.buchungen, d).replace(" hidden", "")}`) : "";
    if (Z.form || !x.kredite.length) return hausForm(Z.form || (Z.form = formular(d))) + kauf;
    const k = x.kredite.find(y => y.id === Z.kredit) || x.kredite[0], teil = x.eigen !== null ? Math.max(0, Math.round(100 * x.eigen / x.wert)) : null, m = k.mehr.find(y => y.plus === Z.plus) || k.mehr[0], viele = x.kredite.length > 1;
    const ende = x.kredite.every(y => y.ende) && x.kredite.map(y => y.ende).sort().pop();
    return `<div class="fzK fzHeld"><div class="klein">${x.ab ? `Hypothek, läuft ab ${tag(x.ab)}` : "Noch zu bezahlen"}</div><div class="gross">${euro(x.schuld)}</div>${ende ? `<div class="klein">Fertig bezahlt etwa im ${monat(ende)}, wenn Zins und Rate so bleiben.</div>` : ""}
        ${teil !== null ? `<div class="fzBalken" style="background:rgba(255,255,255,.28);margin:12px 0 6px"><i style="width:${teil}%;background:#fff"></i></div><div class="klein"><b>${teil} % vom Haus gehören euch schon.</b></div>` : ""}</div>
      ${x.eigen !== null ? `<div class="fzK"><h3>Euer Vermögen</h3>${zeile("Auf euren Konten", "", d.zusammen)}${vermoegen(d)}</div>` : x.ab && x.wert ? `<div class="fzK">Haus und Hypothek zählen ab ${tag(x.ab)} zu eurem Vermögen. Bis dahin liegt das Geld ja noch auf dem Konto.</div>` : ""}
      ${viele ? `<div class="fzChips">${x.kredite.map(y => `<button data-kredit="${esc(y.id)}" class="${y === k ? "an" : ""}">${esc(y.name)}</button>`).join("")}</div>` : ""}
      ${k.naechste ? `<div class="fzK"><h3>Von jeder Rate${viele ? `, ${esc(k.name)}` : ""}</h3><div class="fzTeil" role="img" aria-label="${euro(k.naechste.zins)} Zinsen, ${euro(k.naechste.tilgung)} Abzahlung"><i class="fzAus" style="width:${100 * k.naechste.zins / (k.naechste.zins + k.naechste.tilgung)}%"></i><i class="fzEin" style="flex:1"></i></div>
          <div class="fzZeile"><span class="n"><i class="fzPunkt fzAus"></i>Zinsen<small>bekommt die Bank</small></span><span class="b">${euro(k.naechste.zins)}</span></div><div class="fzZeile"><span class="n"><i class="fzPunkt fzEin"></i>Abzahlung<small>macht eure Schulden kleiner</small></span><span class="b">${euro(k.naechste.tilgung)}</span></div><div class="fzGrau">Der Zinsanteil wird jeden Monat etwas kleiner.</div></div>
        <div class="fzK"><h3>Was wäre, wenn ihr mehr zahlt?</h3><div class="fzChips">${k.mehr.map(y => `<button data-plus="${y.plus}" class="${y === m ? "an" : ""}" aria-pressed="${y === m}">+${zahl(y.plus)} €</button>`).join("")}</div>
          <div role="status"><b>${m.monate ? `${dauer(m.monate)} früher fertig` : "Gleich schnell fertig"}</b><br><span class="fzGut">${euro(m.gespart)} weniger Zinsen</span></div><div class="fzGrau" style="margin-top:8px">Jeden Monat ${euro(k.rate + m.plus)} statt ${euro(k.rate)}. Ob ihr extra zahlen dürft, steht in eurem Vertrag.</div></div>` : k.rest ? '<div class="fzK fzWarn">Mit dieser Rate wird die Schuld nicht kleiner, sie deckt nur die Zinsen. Bitte prüfe Rate und Zinssatz.</div>' : '<div class="fzK">🎉 Dieser Kredit ist bezahlt.</div>'}
      ${k.bindung && k.rest_bindung !== null ? `<div class="fzK"><h3>Zinsbindung</h3>Bis ${tag(k.bindung)} bleibt der Zins gleich. Dann sind noch etwa <b>${euro(k.rest_bindung)}</b> offen.<div class="fzGrau" style="margin-top:6px">Danach gilt ein neuer Zins. Alles, was später kommt, ist darum geschätzt.</div></div>` : ""}
      ${k.jahre.length ? klapp("jahre", "Jahr für Jahr", "Zinsen, Abzahlung und Rest", "", `<table><tr><th>Jahr</th><th>Zinsen</th><th>Abzahlung</th><th>Rest</th></tr>${k.jahre.map(j => `<tr><td>${j.jahr}</td>${[j.zins, j.tilgung, j.rest].map(c => `<td>${Math.round(c / 100).toLocaleString("de-DE")} €</td>`).join("")}</tr>`).join("")}</table>`) : ""}${kauf}
      <div class="fzK"><h3>Eingetragen</h3>${x.kredite.map(y => `<div class="fzEintrag"><button class="n" data-hstift="${esc(y.id)}">${esc(y.name)}<small>${String(y.zins / 1000).replace(".", ",")} % Zinsen, ${euro(y.rate)} im Monat</small></button><button data-hstift="${esc(y.id)}" aria-label="${esc(y.name)} ändern">${STIFT}</button><button data-eimer data-hweg="${esc(y.id)}" aria-label="${esc(y.name)} löschen">${EIMER}</button></div>`).join("")}<button data-f="hneu" style="width:100%;min-height:48px;margin-top:10px">Weiteren Kredit eintragen</button></div>`;
  }
  const papiere = (t, s) => t.papiere.map(p => `<div class="fzEintrag"><button class="n" data-psehen="${esc(p.id)}">${esc(p.name)}<small>abgelegt am ${tag(p.tag)}</small></button><button data-pstift="${esc(p.id)}" aria-label="${esc(p.name)} verschieben">${STIFT}</button><button data-eimer data-pweg="${esc(p.id)}" data-pname="${esc(p.name)}" aria-label="${esc(p.name)} löschen">${EIMER}</button></div>${Z.papier === p.id ? `<div class="fzKn" style="padding:8px 0 12px"><select data-pfach aria-label="Fach" style="flex:1 1 180px">${s.themen.map(y => `<option value="${y.id}" ${y.id === t.id ? "selected" : ""}>${esc(y.name)}</option>`).join("")}</select><select data-pjahr aria-label="Jahr" style="flex:1 1 90px">${[...new Set([...s.jahre, ...[1, 2, 3].map(n => String(s.jahr - n))])].sort().reverse().map(j => `<option ${j === s.jahr ? "selected" : ""}>${j}</option>`).join("")}</select><button class="primary" data-pdahin="${esc(p.id)}">Verschieben</button></div>` : ""}`).join("");
  function steuer(d) {
    const s = d.steuer, fach = t => `<div class="fzFach"><b>${esc(t.name)}</b><div>${esc(t.was)}</div>${t.hinweis ? `<div class="fzGrau">${esc(t.hinweis).replace(/ €/g, "\u00a0€")}</div>` : ""}<div class="fzGrau">${esc(t.woher)}</div>${papiere(t, s)}<div class="fzKn"><button data-ablegen="${t.id}" ${t.status === "fehlt" ? 'class="primary"' : ""}>${t.papiere.length ? "Noch eins ablegen" : "Hier ablegen"}</button>${t.status === "fehlt" || t.status === "vielleicht" && t.id !== "sonstiges" ? `<button data-egal="${t.id}">Brauche ich nicht</button>` : t.status === "egal" ? `<button data-egal="${t.id}" data-wieder>Doch nötig</button>` : ""}</div></div>`;
    const teil = x => s.themen.filter(t => t.status === x), karte = (titel, l, text) => l.length ? `<div class="fzK"><h3>${titel}</h3>${text ? `<div class="fzGrau">${text}</div>` : ""}${l.map(fach).join("")}</div>` : "";
    return `<div class="fzKopf"><select id="fzSteuerjahr" aria-label="Steuerjahr">${s.jahre.map(j => `<option value="${j}" ${j === s.jahr ? "selected" : ""}>Steuer für ${j}</option>`).join("")}</select></div>
      <div class="fzK fzHeld"><div class="klein">Steuer für ${s.jahr}${s.fehlt ? ": es fehlen noch" : ""}</div><div class="gross">${s.fehlt ? `${s.fehlt} ${s.fehlt === 1 ? "Papier" : "Papiere"}` : "Alles da"}</div><div class="klein">${s.anzahl ? `${s.anzahl} ${s.anzahl === 1 ? "Papier liegt" : "Papiere liegen"}` : `Für ${s.jahr} liegt noch nichts`} im Tresor. Wer abgeben muss und es selbst macht, hat meist bis Ende Juli ${s.frist} Zeit.</div></div>
      <div class="fzKn"><button class="primary" data-ablegen="" style="flex:1 1 200px;min-height:52px">PDF oder Foto ablegen</button><button data-f="mappe" style="flex:1 1 200px;min-height:52px" ${s.anzahl ? "" : "disabled"}>Steuer-Mappe speichern</button></div>
      <div class="fzGrau">Leg einfach alles ab. Watson erkennt viele PDFs selbst und sortiert sie ins richtige Fach.</div>
      ${karte("Das fehlt noch", teil("fehlt"))}${karte("Liegt im Tresor", teil("da"))}${karte("Vielleicht auch", teil("vielleicht"), "Nur, wenn du so etwas hattest.")}${teil("egal").length ? klapp("egal", "Brauche ich nicht", "", String(teil("egal").length), teil("egal").map(fach).join("")) : ""}
      <div class="fzK"><h3>So kommt es zum Finanzamt</h3><ol><li>Tippe auf <b>Steuer-Mappe speichern</b>. Du bekommst eine Datei mit allen Papieren, nach Fächern sortiert, und einer Übersicht.</li><li>Fülle damit die Steuererklärung aus, zum Beispiel bei <b>elster.de</b>, mit einem Steuerprogramm oder beim Lohnsteuerhilfeverein.</li><li>Papiere schickst du meist nur, wenn das Finanzamt danach fragt. Hebe die Originale auf.</li></ol>
      <p class="fzGrau">🔒 Der Tresor ist verschlüsselt und liegt nur auf deinem Laptop, nicht im Internet. Geht der Laptop kaputt, ist er weg. Speichere die Mappe darum auch auf einem USB-Stick. Die Mappe selbst ist nicht verschlüsselt.</p>
      <p class="fzGrau" style="margin-bottom:0">Watson sammelt und sortiert. Er gibt keine Steuerberatung und reicht nichts ein.</p></div>`;
  }
  function kalender(d) {
    if (!d.kommend.length) return "";
    const iso = x => `${x.getFullYear()}-${String(x.getMonth() + 1).padStart(2, "0")}-${String(x.getDate()).padStart(2, "0")}`, heute = iso(new Date());
    const t = new Date(); t.setHours(12, 0, 0, 0); t.setDate(t.getDate() - (t.getDay() + 6) % 7);
    let felder = "";
    for (let i = 0; i < 35; i++, t.setDate(t.getDate() + 1)) {
      const k = iso(t), da = d.kommend.filter(x => x.tag === k);
      felder += `<div class="${k < heute ? "vorbei" : k === heute ? "heute" : ""}" title="${esc(da.map(x => x.name + " " + euro(x.cent)).join(", "))}">${t.getDate()}<br>${da.some(x => x.cent > 0) ? '<i class="fzEin"></i>' : ""}${da.some(x => x.cent < 0) ? '<i class="fzAus"></i>' : ""}</div>`;
    }
    return `<div class="fzK"><h3>Was als Nächstes kommt</h3><div class="fzLeg"><span><i class="fzEin"></i>Eingang</span><span><i class="fzAus"></i>Abbuchung</span></div>
      <div class="fzKal">${["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"].map(x => `<span>${x}</span>`).join("")}${felder}</div>
      ${d.kommend.map(x => `<div class="fzZeile"><span class="n">${esc(x.name)}<small>etwa am ${tag(x.tag)}</small></span><span class="b ${x.cent > 0 ? "fzGut" : ""}">${euro(x.cent)}</span></div>`).join("")}</div>`;
  }
  function verlauf(d) {
    const v = (Z.jahr && d.verlauf_alle.filter(m => m.monat.startsWith(Z.jahr))) || d.verlauf, max = Math.max(1, ...v.flatMap(m => [m.ein, m.aus])), an = v.find(m => m.monat === Z.saeule) || v[v.length - 1];
    const jahre = [...new Set(d.monate.map(m => m.slice(0, 4)))].sort().reverse();
    const voll = v.filter(m => !m.teil), ein = voll.reduce((s, m) => s + m.ein, 0), quote = Z.jahr ? (ein ? Math.round(100 * (ein - voll.reduce((s, m) => s + m.aus, 0)) / ein) : null) : d.sparquote;
    return `${rueckblick(d)}${arzt(d)}${d.jahre.length > 1 ? `<select id="fzJahr" aria-label="Zeitraum"><option value="">Letzte 12 Monate</option>${d.jahre.map(j => `<option ${j.jahr === Z.jahr ? "selected" : ""}>${j.jahr}</option>`).join("")}</select>` : ""}<div class="fzK fzHeld">${quote === null ? '<div class="klein">Sobald ein ganzer Monat da ist, siehst du hier, wie viel übrig bleibt.</div>' : `<div class="klein">${quote < 0 ? "Mehr ausgegeben als eingenommen" : "Von deinen Einnahmen bleiben übrig"}</div><div class="gross">${Math.abs(quote)} %</div><div class="klein">Gerechnet über alle vollständigen Monate</div>`}</div>
      <div class="fzK"><h3>Einnahmen und Ausgaben</h3><div class="fzGrau">Als Einnahme zählen nur Gehalt, Kindergeld und Lohnersatz wie Arbeitslosengeld.</div><div class="fzLeg"><span><i class="fzEin"></i>Einnahmen</span><span><i class="fzAus"></i>Ausgaben</span></div>
      <div class="fzSaeulen">${v.map(m => `<button data-s="${m.monat}" class="${m === an ? "an" : ""}" aria-label="${monat(m.monat)}: Einnahmen ${euro(m.ein)}, Ausgaben ${euro(m.aus)}"><i class="fzEin" style="height:${m.ein / max * 94}%"></i><i class="fzAus" style="height:${Math.max(0, m.aus) / max * 94}%"></i></button>`).join("")}</div><div class="fzUnter">${v.map(m => `<span>${kurz(m.monat)}</span>`).join("")}</div>
      <div id="fzWert" role="status" style="margin-top:12px"><b>${monat(an.monat)}</b>${an.teil ? ' <span class="fzGrau">(nicht vollständig)</span>' : ""}<br>Einnahmen ${euro(an.ein)}, Ausgaben ${euro(an.aus)}<br>${an.ein - an.aus < 0 ? `<span class="fzWarn">${euro(an.aus - an.ein)} mehr ausgegeben</span>` : `<span class="fzGut">${euro(an.ein - an.aus)} übrig</span>`}${hauskosten(an.haus)}</div>
      <details style="margin-top:12px"><summary style="min-height:32px;cursor:pointer">Als Tabelle zeigen</summary><table><tr><th>Monat</th><th>Ein</th><th>Aus</th><th>Übrig</th></tr>${[...v].reverse().map(m => `<tr><td>${kurz(m.monat)} ${m.monat.slice(2, 4)}${m.teil ? "*" : ""}</td><td>${euro(m.ein)}</td><td>${euro(m.aus)}</td><td>${euro(m.ein - m.aus)}</td></tr>`).join("")}</table><div class="fzGrau">* nicht vollständig</div></details></div>
      ${d.jahre.length > 1 ? `<div class="fzK"><h3>Jahre im Vergleich</h3><table><tr><th>Jahr</th><th>Ein</th><th>Aus</th><th>Übrig</th></tr>${d.jahre.map(j => `<tr><td>${j.jahr}${j.monate < 12 ? "*" : ""}</td><td>${euro(j.ein)}</td><td>${euro(j.aus)}</td><td>${euro(j.ein - j.aus)}</td></tr>`).join("")}</table>${d.jahre.some(j => j.monate < 12) ? '<div class="fzGrau">* nicht alle Monate vorhanden</div>' : ""}${d.jahre.filter(j => j.haus > 0).map(j => `<div class="fzGrau">🏡 ${j.jahr} kamen ${euro(j.haus)} für „${esc(G("Hauskauf"))}“ dazu. Das war angespart und zählt hier nicht mit.</div>`).join("")}</div>` : ""}
      ${d.luecken.length ? `<div class="fzK"><h3>Hier fehlen noch Umsätze</h3>${d.luecken.map(l => `<div class="fzZeile"><span class="n">${esc(l)}</span></div>`).join("")}<div class="fzGrau">Lies für diese Zeit noch Kontoauszüge ein, dann stimmt auch der Vergleich.</div></div>` : ""}
      <div class="fzK"><h3>Spenden</h3>${d.spenden.map(s => `<div class="fzZeile"><span class="n"><b>${s.jahr}</b></span><span class="b">${euro(s.cent)}</span></div>${s.wer.map(w => `<div class="fzZeile"><span class="n">${esc(w.name)}<small>${w.anzahl} ${w.anzahl === 1 ? "Spende" : "Spenden"}</small></span><span class="b">${euro(w.cent)}</span></div>`).join("")}<div class="fzKn" style="margin:10px 0"><button data-x="spenden" data-j="${s.jahr}">Spenden ${s.jahr} als Liste</button></div>`).join("") || `<div class="fzGrau">Noch keine erkannt. Ordne Buchungen unter „Umsätze“ der Gruppe „${esc(G("Spenden & Gemeinde"))}“ zu.</div>`}
      <div class="fzGrau">Praktisch für die Steuer. Die Liste ersetzt keine Spendenbescheinigung.</div></div>
      <div class="fzK"><h3>Umsätze für Excel</h3><div class="fzKn">${jahre.map(j => `<button data-x="umsaetze" data-j="${j}">Alle Umsätze ${j}</button>`).join("")}</div><p class="fzGrau" style="margin-bottom:0">Die gespeicherte Datei ist nicht verschlüsselt. Bewahre sie gut auf.</p></div>`;
  }
  function vertraege(d) {
    if (Z.brief) return `<div class="fzK"><h3>Kündigung für ${esc(Z.brief.name)}</h3><p class="fzGrau">Ergänze die Stellen in eckigen Klammern. Watson schickt nichts ab, das machst du selbst.</p>
      <textarea id="fzBrief" aria-label="Kündigungsschreiben">${esc(Z.brief.text)}</textarea><div class="fzKn" style="margin-top:10px"><button class="primary" data-f="kopieren">Text kopieren</button><button data-f="briefzu">Zurück</button></div></div>`;
    const zeile = v => `<button class="fzZeile" data-v="${esc(v.id)}" aria-expanded="${Z.offen === v.id}"><span class="n">${esc(v.name)}<small>${esc(G(v.kategorie))} · ${esc(v.rhythmus)}${v.aktiv ? ` · nächste Abbuchung etwa ${tag(v.naechste)}` : " · keine neue Abbuchung"}</small>${v.vorher ? `<small class="fzWarn">Teurer geworden: vorher ${euro(v.vorher)}</small>` : ""}${v.frist ? `<small>Kündigen bis ${tag(v.frist)}</small>` : ""}</span><span class="b">${euro(v.cent)}</span></button>` +
      (Z.offen === v.id ? `<div class="fzMehr"><label>Kündigen bis spätestens<br><input type="date" id="fzFrist" value="${esc(v.frist)}"></label><div class="fzKn">
        <button data-f="frist">Frist speichern</button>${v.frist ? '<button data-f="erinnern">Im Kalender erinnern</button>' : ""}<button class="primary" data-f="kuendigen">Kündigung schreiben</button><button data-f="weg">Das ist kein Vertrag</button></div></div>` : "");
    const an = d.vertraege.filter(v => v.aktiv), aus = d.vertraege.filter(v => !v.aktiv);
    return `<div class="fzK fzHeld"><div class="klein">Feste Kosten im Monat, etwa</div><div class="gross">${euro(d.fix_pro_monat)}</div><div class="klein">${an.length} ${an.length === 1 ? "laufender Vertrag" : "laufende Verträge"}, im Jahr etwa ${euro(d.fix_pro_monat * 12)}</div></div>
      <div class="fzK"><h3>Laufende Verträge</h3>${an.map(zeile).join("") || '<div class="fzGrau">Noch keine erkannt. Für monatliche Verträge braucht Watson drei Abbuchungen, für jährliche zwei.</div>'}</div>
      ${aus.length ? `<div class="fzK"><h3>Vermutlich beendet</h3>${aus.map(zeile).join("")}</div>` : ""}${kalender(d)}`;
  }
  function sparziele(d) {
    return `<div class="fzK"><h3>Sparziele</h3>${d.ziele.map(z => `<button class="fzZeile" data-z="${esc(z.id)}" aria-expanded="${Z.offen === z.id}"><span class="n">${esc(z.name)}<small>${z.gespart >= z.ziel ? "🎉 Geschafft!" : z.pro_monat ? `${euro(z.pro_monat)} im Monat bis ${tag(z.bis)}` : `noch ${euro(z.ziel - z.gespart)}`}</small><span class="fzBalken" style="display:block"><i style="width:${Math.min(100, z.gespart / z.ziel * 100)}%"></i></span></span><span class="b">${euro(z.gespart)}<br><small class="fzGrau">von ${euro(z.ziel)}</small></span></button>` +
      (Z.offen === z.id ? `<div class="fzMehr"><div class="fzKn"><input id="fzPlus" inputmode="decimal" placeholder="Betrag in Euro" aria-label="Betrag in Euro" style="flex:1 1 120px"><button class="primary" data-f="zplus">Dazulegen</button><button data-f="zminus">Herausnehmen</button></div><div class="fzKn"><button data-f="zweg" class="fzWarn">Ziel löschen</button></div></div>` : "")).join("") || '<div class="fzGrau">Noch kein Ziel. Wofür möchtest du sparen?</div>'}</div>
      <div class="fzK"><h3>Neues Sparziel</h3><div class="fzKn"><input id="fzZn" type="text" maxlength="60" placeholder="Wofür? Zum Beispiel Urlaub" aria-label="Wofür" style="flex:1 1 100%"><input id="fzZb" inputmode="decimal" placeholder="Wie viel Euro" aria-label="Wie viel Euro" style="flex:1 1 120px"><label style="flex:1 1 150px">Bis wann (freiwillig)<br><input id="fzZd" type="date" style="width:100%"></label><button class="primary" data-f="ziel" style="flex:1 1 100%">Ziel anlegen</button></div>
      <p class="fzGrau" style="margin-bottom:0">Watson führt nur Buch. Dein Geld bleibt, wo es ist.</p></div>`;
  }
  function budgets(d) {
    return `<div class="fzK"><h3>Budgets im ${monat(d.monat)}</h3>${d.budgets.map(b => `<div class="fzZeile"><span class="n">${esc(G(b.kategorie))}<small class="${b.benutzt > b.grenze ? "fzWarn" : ""}">${b.benutzt > b.grenze ? euro(b.benutzt - b.grenze) + " zu viel" : euro(b.grenze - b.benutzt) + " übrig"}</small><span class="fzBalken" style="display:block"><i class="${b.benutzt > b.grenze ? "zuviel" : ""}" style="width:${Math.max(0, Math.min(100, b.benutzt / b.grenze * 100))}%"></i></span></span><span class="b">${euro(b.benutzt)}<br><small class="fzGrau">von ${euro(b.grenze)}</small></span><button data-bweg="${esc(b.kategorie)}" aria-label="Budget für ${esc(G(b.kategorie))} löschen" style="min-width:44px;min-height:44px;padding:0">✕</button></div>`).join("") || '<div class="fzGrau">Noch kein Budget. Leg fest, wie viel du im Monat höchstens ausgeben willst.</div>'}</div>
      <div class="fzK"><h3>Budget festlegen</h3><div class="fzKn"><select id="fzBk" aria-label="Kategorie" style="flex:1 1 180px">${d.budget_liste.map(k => `<option value="${esc(k)}">${esc(G(k))}</option>`).join("")}</select><input id="fzBb" inputmode="decimal" placeholder="Euro im Monat" aria-label="Euro im Monat" style="flex:1 1 130px"><button class="primary" data-f="budget">Speichern</button></div></div>${sparziele(d)}`;
  }
  function buchungen(d) {
    const s = Z.suche.toLowerCase(), l = d.buchungen.filter(b => (!Z.kat || b.kat === Z.kat) && (!s || (b.wer + " " + b.zweck + " " + b.kauf.join(" ") + " " + b.notiz).toLowerCase().includes(s)));
    return `<div class="fzK"><div class="fzKn"><input id="fzSuche" type="text" placeholder="Suchen" aria-label="Buchungen durchsuchen" value="${esc(Z.suche)}" style="flex:1 1 150px"><select id="fzKat" aria-label="Kategorie" style="flex:1 1 150px"><option value="">Alle Gruppen</option>${[...new Set(d.buchungen.map(b => b.kat))].sort().map(k => `<option value="${esc(k)}" ${k === Z.kat ? "selected" : ""}>${esc(G(k))}</option>`).join("")}</select></div>
      <div style="margin-top:8px">${l.map((b, i) => `<button class="fzZeile" data-b="${i}" aria-expanded="${Z.offen === "b" + i}"><span class="n">${esc(b.wer)}<small>${tag(b.tag)} · ${esc(G(b.kat))}${b.vermutet ? " (vermutet)" : ""}${b.notiz ? " · " + esc(b.notiz) : ""}${b.kauf.length ? " · " + esc(b.kauf[0].slice(0, 40)) + (b.kauf.length > 1 ? ` und ${b.kauf.length - 1} mehr` : "") : ""}</small></span><span class="b ${b.cent > 0 ? "fzGut" : ""}">${euro(b.cent)}</span></button>` +
        (Z.offen === "b" + i ? `<div class="fzMehr">${details(b)}${bearbeiten(b, d)}</div>` : "")).join("") || '<div class="fzGrau">Nichts gefunden.</div>'}</div></div>`;
  }

  // o: {ruf(was, daten), datei(File), ja(text), oeffnen(url), speichern(art, jahr) -> Meldung}
  window.finanzenZeigen = async (m, o) => {
    if (!document.getElementById("fzCss")) document.head.insertAdjacentHTML("beforeend", `<style id="fzCss">${css}</style>`);
    const neu = () => window.finanzenZeigen(m, o); sichtbar = {m, neu};
    try { sessionStorage.setItem("fzReiter", Z.reiter); } catch (e) { /* siehe oben */ }
    window.finanzenTief = () => Z.reiter !== "start";          // „Zurück“ führt erst zur Übersicht, dann ins Menü
    window.finanzenHoch = () => { Z.reiter = "start"; Z.offen = Z.kat = Z.suche = ""; Z.brief = null; neu(); };
    if (!o.sicher) { const roh = o.ruf; o.sicher = true; o.ruf = async (was, daten) => { try { return await roh(was, daten) || {error: NETZ}; } catch (x) { return {error: NETZ}; } }; }
    const d = await o.ruf("stand", {monat: Z.monat});
    if (d.error && m.querySelector(".fz")) { melde(d.error); return; }                       // die Seite bleibt stehen, statt zu verschwinden
    N = d.namen || {};
    if (d.error) { m.innerHTML = `<div class="fz"><div class="fzK fzWarn">${esc(d.error)}</div></div>`; return; }
    if (Z.meldung && !Z.karte) { melde(Z.meldung); Z.meldung = ""; } Z.karte = false;
    const info = Z.meldung || Z.liste ? `<div class="fzK" role="status">${esc(Z.meldung)}${(Z.liste || []).map(x => `<div class="fzZeile"><span class="n">${esc(x.name)}<small class="fzWarn">${esc(x.text)}</small></span></div>`).join("")}</div>` : ""; Z.meldung = ""; Z.liste = null;
    const wahl = '<input type="file" id="fzDatei" multiple accept=".csv,.pdf,.zip,application/zip,application/x-zip-compressed,application/pdf,text/csv,text/comma-separated-values,application/vnd.ms-excel,text/plain" style="display:none">';
    if (d.leer) m.innerHTML = `<div class="fz">${info}${korb(d)}${anleitung}${wahl}</div>`;
    else {
      Z.monat = d.monat; if (d.gruppen_weg.some(g => g.id === Z.kat && g.nach)) Z.kat = "";
      const alt = d.alt_tage > 14 ? `<div class="fzK">Deine letzte Buchung ist vom ${tag(d.bis)}. Lies eine neue Umsatz-Datei ein, damit alles stimmt.</div>` : "";
      if (Z.reiter === "steuer") { const s = await o.ruf("steuer", {jahr: Z.sjahr}); if (s.error) { Z.reiter = "start"; melde(s.error); } else { d.steuer = s; Z.sjahr = s.jahr; } }
      const R = {haus, steuer, gruppen, start, vertraege, budgets, verlauf, buchungen, daten};
      if (!R[Z.reiter]) Z.reiter = "start";
      m.innerHTML = `<div class="fz">${info}${alt}<div class="fzKopf"><select id="fzMonat" aria-label="Monat" ${["haus", "steuer"].includes(Z.reiter) ? "hidden" : ""}>${d.monate.map(x => `<option value="${x}" ${x === d.monat ? "selected" : ""}>${monat(x)}</option>`).join("")}</select><button data-f="datei" class="primary" style="min-height:44px">Dateien einlesen</button><button data-r="gruppen" class="${Z.reiter === "gruppen" ? "an" : ""}" style="min-height:44px">Gruppen</button><button data-r="daten" class="${Z.reiter === "daten" ? "an" : ""}" style="min-height:44px">Daten</button></div>
        <div class="fzReiter">${[["start", "Übersicht"], ["vertraege", "Verträge"], ["budgets", "Planen"], ["verlauf", "Verlauf"], ["buchungen", "Umsätze"]].map(([k, n]) => `<button data-r="${k}" class="${k === (["haus", "steuer"].includes(Z.reiter) ? "start" : Z.reiter) ? "an" : ""}">${n}</button>`).join("")}</div>
        ${R[Z.reiter](d)}<input type="file" id="fzPapier" multiple accept="application/pdf,image/*" style="display:none"><input type="file" id="fzHpdf" accept="application/pdf" style="display:none">${Z.reiter === "daten" ? "" : '<button data-r="daten" style="min-height:48px">Hilfe, Daten löschen oder neu laden</button>'}${wahl}</div>`;
    }
    const $ = s => m.querySelector(s), alle = (s, f) => m.querySelectorAll(s).forEach(f);
    const tun = async (was, daten, gut, feld) => {
      const r = await o.ruf(was, daten);
      if (r.error) {
        melde(r.error); alle("button:disabled", b => b.disabled = false);
        if (feld) { [...feld.options].forEach(x => x.selected = x.defaultSelected); feld.fzText?.(); }
        return null;
      }
      await neu(); melde(gut || "", r.zurueck && "Rückgängig", () => nimmZurueck(o.ruf, r.zurueck));
      return r;
    };
    alle('[data-f="datei"]', b => b.onclick = () => $("#fzDatei").click());
    $("#fzDatei").onchange = async e => {
      const dateien = [...e.target.files]; if (!dateien.length) return;
      const viele = dateien.length > 1, schlecht = []; let paypal = 0, ppasst = 0, amazon = 0, passt = 0, neue = 0, gut = 0, vorgemerkt = 0, unlesbar = 0, konto = "", hyp = null;
      for (const [i, f] of dateien.entries()) {
        alle('[data-f="datei"]', b => { b.disabled = true; b.textContent = viele ? `${i + 1} von ${dateien.length} …` : "Wird gelesen …"; });
        let r; try { r = f.size > 5e6 ? {error: "Die Datei ist größer als 5 MB."} : await o.datei(f); } catch (x) { r = {error: "Die Datei konnte nicht übertragen werden. Bitte noch einmal versuchen."}; }
        if (r.error) schlecht.push({name: f.name, text: r.error});
        else if (r.hypothek) { gut++; hyp = r.hypothek; }
        else { gut++; neue += r.neu; vorgemerkt += r.vorgemerkt; unlesbar += r.unlesbar; konto = r.konto; if (r.paypal != null) { paypal += r.paypal; ppasst = r.zugeordnet; } if (r.amazon != null) { amazon += r.amazon; passt = r.zugeordnet; } }
      }
      Z.meldung = !gut ? (viele ? "Keine Datei konnte gelesen werden:" : schlecht[0].text) :
        (viele ? `✓ ${gut} von ${dateien.length} Dateien gelesen. ` : "✓ ") + (amazon ? `${amazon} Amazon-Bestellungen gelesen, ${passt} ${passt === 1 ? "Buchung" : "Buchungen"} zugeordnet. ` : "") + (paypal ? `${paypal} ${paypal === 1 ? "PayPal-Kauf" : "PayPal-Käufe"} gelesen, ${ppasst} ${ppasst === 1 ? "Buchung" : "Buchungen"} zugeordnet. ` : "") + ((amazon || paypal) && !neue && gut === 1 ? "" : neue ? `${neue} neue Buchungen${viele ? "" : ` (${konto})`}.` : "Alles war schon da, keine neuen Buchungen.") + (vorgemerkt ? ` ${vorgemerkt} vorgemerkte kommen beim nächsten Mal dazu.` : "") + (unlesbar ? ` ${unlesbar} Zeilen konnte ich nicht lesen.` : "") + (schlecht.length ? " Nicht übernommen:" : "");
      if (hyp) { gefunden(hyp); if (gut === 1) Z.meldung = d.leer ? "Das ist deine Hypothek. Lies zuerst deine Umsätze ein, danach kannst du sie unter „Euer Haus“ speichern." : GEFUNDEN; }
      Z.liste = viele && schlecht.length ? schlecht : null; Z.karte = true;
      if (neue && !hyp) { Z.monat = ""; Z.reiter = "start"; }
      neu();
    };
    const GEFUNDEN = "Das ist deine Hypothek. Bitte vergleiche die Zahlen kurz und tippe auf Speichern.";
    const gefunden = h => { const f = Z.form || (Z.form = formular(d)); f.stelle = {}; Object.entries(h).forEach(([k, v]) => { f[k] = v.wert; f.stelle[k] = v.stelle; }); Z.reiter = "haus"; };
    const knopf = (n, f) => { const b = $(`[data-f="${n}"]`); if (b) b.onclick = f; };
    alle("[data-korb]", b => b.onclick = async () => { Z.monat = ""; Z.jahr = ""; const r = await o.ruf("kopie_holen", {id: b.dataset.korb}); if (!r.error) Z.reiter = "start"; Z.meldung = r.error || `✓ Zurückgeholt: ${zahl(r.anzahl * 100)} ${r.anzahl === 1 ? "Buchung" : "Buchungen"}.`; neu(); });
    knopf("korbleer", async () => { if (await o.ja("Den Papierkorb leeren? Diese Kopien sind dann endgültig weg. Was jetzt in Finanzen steht, bleibt.")) tun("kopien_leeren", {}, "✓ Papierkorb geleert."); });
    if (d.leer) return;
    $("#fzMonat").onchange = e => { Z.monat = e.target.value; Z.offen = ""; neu(); };
    const hoch = async () => { await neu(); for (let e = m; e; e = e.parentElement) e.scrollTop = 0; };       // eine neue Seite beginnt oben
    alle("[data-r]", b => b.onclick = () => { Z.reiter = b.dataset.r; Z.offen = ""; Z.brief = Z.form = Z.hdatei = null; Z.papier = Z.kat = Z.suche = ""; hoch(); });
    alle("[data-kat]", b => b.onclick = () => { Z.reiter = "buchungen"; Z.kat = b.dataset.kat; Z.suche = ""; hoch(); });
    alle("[data-klapp]", k => k.ontoggle = () => { Z.auf[k.open ? "add" : "delete"](k.dataset.klapp); merke(); });
    alle("[data-oeffne]", b => b.onclick = () => { const k = $(`[data-klapp="${b.dataset.oeffne}"]`); if (k) { k.open = true; k.scrollIntoView({block: "center", behavior: "smooth"}); } });
    alle("[data-spaeter]", b => b.onclick = () => { Z.spaeter.add(b.dataset.spaeter); neu(); });
    alle("[data-chip]", b => b.onclick = () => tun(b.dataset.cw, {wer: b.dataset.cn, kategorie: b.dataset.chip}, `✓ Gemerkt: ${G(b.dataset.chip)}.`).then(() => ruhe(m, 500)));
    knopf("wieder", () => { Z.spaeter.clear(); neu(); });
    knopf("alle", () => { Z.alle = true; merke(); neu(); }); knopf("einzeln", () => { Z.alle = false; merke(); neu(); });
    // Haus
    alle("[data-h]", i => i.oninput = () => { Z.form[i.dataset.h] = i.value; });
    alle("[data-plus]", b => b.onclick = () => { Z.plus = +b.dataset.plus; neu(); });
    alle("[data-kredit]", b => b.onclick = () => { Z.kredit = b.dataset.kredit; neu(); });
    alle("[data-hstift]", b => b.onclick = () => { Z.form = formular(d, d.hypothek.kredite.find(k => k.id === b.dataset.hstift)); hoch(); });
    alle("[data-hweg]", b => b.onclick = async () => { if (await o.ja("Diese Hypothek aus Watson löschen? Bei deiner Bank ändert sich nichts.")) tun("kredit_weg", {id: b.dataset.hweg}, "✓ Gelöscht."); });
    knopf("hneu", () => { Z.form = formular(d); hoch(); });
    knopf("habbrechen", () => { Z.form = null; if (!d.hypothek.kredite.length) Z.reiter = "start"; hoch(); });
    knopf("hpdf", () => $("#fzHpdf").click());
    if ($("#fzHpdf")) $("#fzHpdf").onchange = async e => {
      const f = e.target.files[0]; if (!f) return; const b = $('[data-f="hpdf"]'); b.disabled = true; b.textContent = "Wird gelesen …"; Z.hdatei = f;
      let r; try { r = f.size > 5e6 ? {} : await o.datei(f); } catch (x) { r = {error: NETZ}; }
      if (r.hypothek) { gefunden(r.hypothek); Z.meldung = GEFUNDEN; } else Z.meldung = r.error === NETZ ? NETZ : "In diesem PDF habe ich die Zahlen nicht gefunden. Bitte tippe sie unten ein.";
      neu();
    };
    knopf("hsichern", async () => {
      const b = $('[data-f="hsichern"]'); b.disabled = true; const {stelle, ...daten} = Z.form, r = await o.ruf("kredit", daten);
      if (r.error) { b.disabled = false; melde(r.error); return; }
      let text = "✓ Gespeichert."; if (Z.hdatei) { const p = await papierAblegen(Z.hdatei, String(new Date().getFullYear()), "haus"); if (!p.error) text = "✓ Gespeichert. Das PDF liegt jetzt im Steuer-Tresor unter „Haus“."; }
      Z.form = Z.hdatei = null; await hoch(); melde(text);
    });
    // Steuer-Tresor
    const papierAblegen = async (f, jahr, fach) => { if (f.size > 25e6) return {error: "Die Datei ist größer als 25 MB."}; try { return await o.papier(f, jahr, fach) || {error: NETZ}; } catch (x) { return {error: NETZ}; } };
    let fach = "";
    alle("[data-ablegen]", b => b.onclick = () => { fach = b.dataset.ablegen; $("#fzPapier").click(); });
    if ($("#fzPapier")) $("#fzPapier").onchange = async e => {
      const l = [...e.target.files]; if (!l.length) return; const schlecht = [], gut = [];
      alle("[data-ablegen]", b => b.disabled = true);
      for (const [i, f] of l.entries()) { const b = $(`[data-ablegen="${fach}"]`); if (b) b.textContent = l.length > 1 ? `${i + 1} von ${l.length} …` : "Wird abgelegt …"; const r = await papierAblegen(f, Z.sjahr, fach); r.error ? schlecht.push({name: f.name, text: r.error}) : gut.push(r); }
      const name = id => d.steuer.themen.find(t => t.id === id).name, r = gut[0]; await neu();
      if (schlecht.length) { Z.liste = l.length > 1 ? schlecht : null; Z.meldung = l.length > 1 ? `${gut.length} von ${l.length} abgelegt. Nicht abgelegt:` : schlecht[0].text; Z.karte = l.length > 1; neu(); }
      else melde(gut.length > 1 ? `✓ ${gut.length} Papiere abgelegt.` : r.schon_da ? `Das liegt schon im Tresor: ${name(r.thema)} ${r.jahr}.` : !fach && !r.erkannt ? "✓ Liegt unter „Sonstiges“. Mit dem Stift schiebst du es ins richtige Fach." : `✓ Abgelegt: ${name(r.thema)} ${r.jahr}.`);
    };
    if ($("#fzSteuerjahr")) $("#fzSteuerjahr").onchange = e => { Z.sjahr = e.target.value; Z.papier = ""; neu(); };
    alle("[data-egal]", b => b.onclick = () => tun("steuer_egal", {jahr: Z.sjahr, thema: b.dataset.egal, an: !("wieder" in b.dataset)}, "✓ Gemerkt."));
    alle("[data-pstift]", b => b.onclick = () => { Z.papier = Z.papier === b.dataset.pstift ? "" : b.dataset.pstift; neu(); });
    alle("[data-pdahin]", b => b.onclick = () => { const z = b.parentNode, j = z.querySelector("[data-pjahr]").value; Z.papier = ""; Z.sjahr = j; tun("steuer_fach", {id: b.dataset.pdahin, jahr: j, thema: z.querySelector("[data-pfach]").value}, "✓ Verschoben."); });
    alle("[data-pweg]", b => b.onclick = async () => { if (await o.ja(`„${b.dataset.pname}“ aus dem Tresor löschen? Das lässt sich nicht zurückholen.`)) tun("steuer_weg", {id: b.dataset.pweg}, "✓ Gelöscht."); });
    const heraus = async (b, id, jahr) => { b.disabled = true; let x; try { x = await o.herausgeben(id, jahr); } catch (y) { x = NETZ; } b.disabled = false; if (x) melde(x); };
    alle("[data-psehen]", b => b.onclick = () => heraus(b, b.dataset.psehen, ""));
    knopf("mappe", () => heraus($('[data-f="mappe"]'), "", Z.sjahr));
    alle("[data-v]", b => b.onclick = () => { Z.offen = Z.offen === b.dataset.v ? "" : b.dataset.v; neu(); });
    alle("[data-b]", b => b.onclick = () => { Z.offen = Z.offen === "b" + b.dataset.b ? "" : "b" + b.dataset.b; neu(); });
    alle("[data-was]", b => b.onclick = () => {
      const z = b.parentNode.querySelector(".fzDahinter"); z.hidden = !z.hidden;
      b.setAttribute("aria-expanded", String(!z.hidden)); b.querySelector(".fzAuf").textContent = z.hidden ? "Ansehen" : "Schließen";
    });
    alle("[data-neu]", s => s.onchange = () => { Z.offen = ""; if (s.value) tun("kategorie", {wer: s.dataset.neu, kategorie: s.value}, "✓ Gemerkt.", s); });
    const holen = () => alle("[data-gz]", b => b.onclick = () => tun("gruppe_zurueck", {id: b.dataset.gz}, "✓ Wieder in der Liste.")); holen();
    if ($("#fzGruppen")) liste($("#fzGruppen"), d, {ruf: o.ruf, ids: x => [...x.gruppen.map(g => g.id), ...x.eintraege.map(g => g.id)], danach: x => { if (!x) return; $("#fzGeloescht").innerHTML = geloescht(x); holen(); }});
    alle('[data-neu],[data-ein],[data-vg],[data-zukat],[data-gr]', s => { if (s.options.length > 1 || !("gr" in s.dataset)) wahlfeld(s, d, o.ruf, neu); });
    alle("[data-ein]:not([data-zukat])", s => s.onchange = () => { if (s.value) tun("eingang", {wer: s.dataset.ein, kategorie: s.value}, "✓ Gemerkt.", s); });
    knopf("haushalt", () => tun("haushalt", {namen: [...m.querySelectorAll("[data-haushalt]")].map(x => x.value)}, "✓ Gemerkt."));
    alle("[data-ja]", b => b.onclick = () => { b.disabled = true; tun("bestaetigen", {ids: b.dataset.ja.split(" ")}, "✓ Gemerkt, auch für später."); });
    alle("[data-vg]", s => s.onchange = () => tun("bestaetigen", {ids: [s.dataset.vg], kategorie: s.value}, "✓ Gemerkt, auch für später.", s));
    alle("[data-gr]", s => s.onchange = () => { if (s.value) tun("kategorie", {id: s.dataset.gr, umfang: s.dataset.um, kategorie: s.value}, "✓ Gemerkt.", s); });
    alle("[data-auf]", b => b.onclick = () => {
      const z = b.parentNode.querySelector(".fzDahinter") || b.closest(".fzTipp").nextElementSibling; z.hidden = !z.hidden;
      b.setAttribute("aria-expanded", String(!z.hidden)); b.textContent = z.hidden ? "Ansehen" : "Schließen";
    });
    alle("[data-url]", a => a.onclick = e => { e.preventDefault(); o.oeffnen(a.href); });
    alle("[data-nr]", b => b.onclick = async () => { let ok = true; try { await navigator.clipboard.writeText(b.dataset.nr); } catch (x) { const t = document.createElement("textarea"); t.value = b.dataset.nr; document.body.append(t); t.select(); ok = document.execCommand("copy"); t.remove(); } b.textContent = ok ? "✓ kopiert" : "Nummer gedrückt halten"; });
    alle("[data-merken]", k => k.onclick = async () => {
      const z = k.closest(".fzZu"), id = z.dataset.id, n = z.querySelector("[data-notiz]"), w = z.querySelector("[data-zukat]"), u = z.querySelector("[data-umfang]");
      k.disabled = true; let r = {};
      if (n.value !== n.defaultValue) r = await o.ruf("notiz", {id, text: n.value});
      const gewaehlt = w && (w.selectedIndex !== [...w.options].findIndex(x => x.defaultSelected) || u.selectedIndex !== Math.max(0, [...u.options].findIndex(x => x.defaultSelected)));
      if (!r.error && gewaehlt) r = await o.ruf("kategorie", {id, wer: z.dataset.wer, umfang: w.value ? u.value : "nur", kategorie: w.value});
      if (r.error) { melde(r.error); k.disabled = false; return; }
      Z.offen = ""; await neu(); melde("✓ Gemerkt.", r.zurueck && "Rückgängig", () => nimmZurueck(o.ruf, r.zurueck));
    });
    alle("[data-gweg]", b => b.onclick = () => tun("zuordnung_weg", {id: b.dataset.gweg}, "✓ Vergessen."));
    const umsatzWeg = async (text, daten) => { if (!await o.ja(text)) return; Z.monat = ""; Z.jahr = ""; const r = await o.ruf("loeschen", {umfang: "umsaetze", ...daten}); Z.meldung = r.error || `✓ ${r.anzahl} ${r.anzahl === 1 ? "Buchung" : "Buchungen"} gelöscht. Zurückholen kannst du sie 30 Tage lang unter „Daten“.`; neu(); };
    alle("[data-kweg]", b => b.onclick = () => umsatzWeg(`Alle Buchungen von „${b.dataset.kname}“ in Watson löschen? Dein Konto bei der Bank bleibt unverändert.`, {konto: b.dataset.kweg}));
    alle("[data-bweg]", b => b.onclick = () => tun("budget", {kategorie: b.dataset.bweg, betrag: ""}));
    if ($("#fzKat")) $("#fzKat").onchange = e => { Z.kat = e.target.value; Z.offen = ""; neu(); };
    if ($("#fzSuche")) $("#fzSuche").onchange = e => { Z.suche = e.target.value; Z.offen = ""; neu(); };
    alle("[data-ok]", b => b.onclick = () => tun("hinweis_ok", {id: b.dataset.ok}));
    if ($("#fzJahr")) $("#fzJahr").onchange = e => { Z.jahr = e.target.value; Z.saeule = ""; neu(); };
    alle("[data-s]", b => b.onclick = () => { Z.saeule = b.dataset.s; neu(); });
    alle("[data-z]", b => b.onclick = () => { Z.offen = Z.offen === b.dataset.z ? "" : b.dataset.z; neu(); });
    alle("[data-x]", b => b.onclick = async () => { b.disabled = true; try { Z.meldung = await o.speichern(b.dataset.x, b.dataset.j); } catch (x) { Z.meldung = "Speichern hat nicht geklappt. Bitte noch einmal versuchen."; } neu(); });
    knopf("budget", () => tun("budget", {kategorie: $("#fzBk").value, betrag: $("#fzBb").value}));
    knopf("ziel", async () => { const r = await o.ruf("ziel", {name: $("#fzZn").value, ziel: $("#fzZb").value, bis: $("#fzZd").value}); if (r.error) { let f = $("#fzZf"); if (!f) { $('[data-f="ziel"]').insertAdjacentHTML("afterend", '<div id="fzZf" class="fzWarn" role="alert"></div>'); f = $("#fzZf"); } f.textContent = r.error; } else { Z.meldung = "✓ Ziel angelegt."; neu(); } });
    knopf("zplus", () => tun("ziel_dazu", {id: Z.offen, betrag: $("#fzPlus").value}));
    knopf("zminus", () => tun("ziel_dazu", {id: Z.offen, betrag: "-" + $("#fzPlus").value.replace(/^\s*-/, "")}));
    knopf("zweg", async () => { if (await o.ja("Dieses Sparziel löschen?")) { const id = Z.offen; Z.offen = ""; tun("ziel_weg", {id}); } });
    knopf("frist", () => tun("vertrag", {id: Z.offen, frist: $("#fzFrist").value}, "✓ Frist gespeichert."));
    knopf("weg", () => tun("vertrag", {id: Z.offen, weg: true}, "✓ Wird nicht mehr als Vertrag gezeigt."));
    knopf("kuendigen", async () => { const r = await o.ruf("kuendigung", {id: Z.offen}); if (r.error) Z.meldung = r.error; else Z.brief = r; neu(); });
    knopf("erinnern", async () => { const r = await o.ruf("erinnerung", {id: Z.offen}); if (r.error) { Z.meldung = r.error; neu(); } else o.oeffnen(r.link); });
    knopf("briefzu", () => { Z.brief = null; neu(); });
    knopf("kopieren", async e => { const t = $("#fzBrief"); let ok = true; try { await navigator.clipboard.writeText(t.value); } catch (x) { t.select(); ok = document.execCommand("copy"); } e.target.textContent = ok ? "✓ kopiert" : "Bitte markieren und kopieren"; });
    knopf("zeitweg", () => { const von = $("#fzVon").value, bis = $("#fzBis").value; if (!von || !bis) { Z.meldung = "Bitte beide Tage wählen."; return neu(); } umsatzWeg(`Alle Buchungen vom ${tag(von)} bis ${tag(bis)} in Watson löschen? Bei der Bank bleibt alles unverändert.`, {von, bis}); });
    knopf("neuladen", () => umsatzWeg("Alle eingelesenen Umsätze löschen? Deine Zuordnungen, Budgets und Sparziele bleiben. Bei der Bank bleibt alles unverändert.", {}));
    knopf("loeschen", async () => { if (await o.ja("Wirklich alles aus Finanzen löschen: Umsätze, Zuordnungen, Notizen, Budgets, Sparziele und Fristen? Alles liegt noch 30 Tage im Papierkorb. Deine Konten bei der Bank bleiben unverändert.")) { Z.monat = ""; Z.reiter = "start"; Z.jahr = ""; tun("loeschen", {umfang: "alles"}, "✓ Alles gelöscht. Es liegt noch 30 Tage im Papierkorb."); } });
  };
})();

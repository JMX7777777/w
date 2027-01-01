// Seite „Prüfen“ für Laptop (app.html) und Handy (handy.html). Geprüft wird in pruefen.py, hier wird nur gezeigt.
(() => {
  const css = `
.pr{display:flex;flex-direction:column;gap:12px;max-width:760px}.pr *{box-sizing:border-box}
.prK{background:var(--panel);border:1px solid var(--line);border-radius:18px;padding:16px;min-width:0;overflow-wrap:anywhere}
.prK h3{margin:0 0 6px;font-size:17px}.prK p{margin:0 0 10px;line-height:1.5}
.prR{display:grid;grid-template-columns:repeat(3,1fr);gap:4px;background:var(--panel2);border-radius:16px;padding:4px}
.pr .prR button{border:0;background:transparent;border-radius:12px;min-height:48px;padding:8px 4px;font-size:14.5px;box-shadow:none;min-width:0}
.pr .prR button.an{background:var(--accent);color:#fff}
.pr textarea,.pr input[type=text],.pr select{width:100%;font-size:16px;min-height:48px;font-family:inherit}.pr textarea{min-height:130px;line-height:1.45}
.pr label.f{display:block;margin:0 0 10px;font-size:14px;color:var(--muted)}.pr label.f>*{margin-top:4px;color:var(--text)}
.pr label.h{display:flex;gap:10px;align-items:center;min-height:44px;margin-bottom:8px}.pr label.h input{width:22px;height:22px;flex:none}
.prKn{display:flex;flex-wrap:wrap;gap:8px}.prKn button{min-height:48px;padding:0 18px}.pr .prHaupt{background:var(--accent);color:#fff;border:0}
.prU{font-weight:700;font-size:17px;line-height:1.4}.prU.gut{color:var(--ok)}.prU.schlecht{color:var(--err)}
.prV{border-left:4px solid var(--accent);padding:2px 0 2px 12px;margin:12px 0}.prV b{display:block}.prV small,.pr .grau{color:var(--muted);font-size:13.5px}
.pr ul{margin:8px 0;padding-left:20px}.pr li{margin:9px 0;line-height:1.45}.pr li b{display:block}`;
  const e = s => String(s ?? "").replace(/[&<>"']/g, c => "&#" + c.charCodeAt(0) + ";");
  const TEILE = {
    geld: ["Geldfalle", "Ist das eine Geldfalle?", "Füge ein Versprechen, einen Kommentar oder eine Nachricht ein. Watson sucht nach typischen Warnzeichen.", "Hier einfügen …"],
    vers: ["Bibelvers", "Ist der Vers echt?", "Füge einen Vers ein. Watson vergleicht ihn mit drei ganzen Bibeln: Menge, Luther 1912 und Omega.", "Vers hier einfügen, gern mit Stelle …"],
    zettel: ["Wochen-Zettel", "Vers zum Mitnehmen", "Zehn kleine Karten auf einem Blatt, zum Ausdrucken und Ausschneiden."]};
  const vers = v => `<div class="prV"><b>${e(v.stelle)}</b>${e(v.text)}${v.uebersetzung ? `<br><small>${e(v.uebersetzung)}</small>` : ""}</div>`;

  function ergebnis(was, r) {
    if (was === "geld") return `<p class="prU ${r.stufe === "ruhig" ? "" : "schlecht"}">${r.stufe === "ruhig" ? "" : "⚠ "}${e(r.urteil)}</p>
      ${r.zeichen.length ? `<ul>${r.zeichen.map(z => `<li><b>${e(z.titel)}</b>Hier steht: „${e(z.fund)}“. ${e(z.warum)}</li>`).join("")}</ul>` : ""}
      ${r.verse.length ? `<h3>Das sagt die Bibel</h3>${r.verse.map(vers).join("")}` : ""}<h3>Was du tun kannst</h3><ul>${r.rat.map(x => `<li>${e(x)}</li>`).join("")}</ul>`;
    return `<p class="prU ${r.stand === "genau" && !r.andere_stelle ? "gut" : ["fast", "stelle"].includes(r.stand) ? "" : "schlecht"}">${r.stand === "genau" && !r.andere_stelle ? "✓ " : ""}${e(r.urteil)}</p>${r.text ? vers(r) : ""}
      ${r.fehlt.length ? `<p>In deinem Text fehlt: <b>${r.fehlt.map(e).join(", ")}</b></p>` : ""}${r.dazu.length && r.text ? `<p>Das steht dort nicht: <b>${r.dazu.map(e).join(", ")}</b></p>` : ""}`;
  }

  // tun: {ruf(was, daten), zettel(daten) -> Text für die Meldung}
  window.pruefenZeigen = (ziel, tun) => {
    if (!document.getElementById("prCss")) document.head.insertAdjacentHTML("beforeend", `<style id="prCss">${css}</style>`);
    const merk = window.pruefenMerk ||= {teil: "geld", text: {}};
    const gem = (() => { try { return localStorage.getItem("prGemeinde") || ""; } catch { return ""; } })();
    const zeige = () => {
      const t = TEILE[merk.teil];
      ziel.innerHTML = `<div class="pr"><div class="prR" role="tablist">${Object.entries(TEILE).map(([k, v]) => `<button role="tab" data-teil="${k}" aria-selected="${k === merk.teil}" class="${k === merk.teil ? "an" : ""}">${v[0]}</button>`).join("")}</div>
        <div class="prK"><h3>${t[1]}</h3><p class="grau">${t[2]}</p>${merk.teil === "zettel" ? `
          <label class="f">Bibelstelle<input type="text" data-stelle placeholder="z. B. Psalm 23,1" value="${e(merk.text.zettel)}"></label>
          <label class="f">Übersetzung<select data-ue><option value="menge">Menge 1939</option><option value="luther">Luther 1912</option><option value="walter">Omega-Bibel</option></select></label>
          <label class="f">Name der Gemeinde (wenn du magst)<input type="text" data-gemeinde maxlength="50" value="${e(gem)}"></label>
          <label class="h"><input type="checkbox" data-rueck checked><span>Rückseite mit drei Prüffragen</span></label>
          <div class="prKn"><button class="prHaupt" data-mach="pdf">PDF erstellen</button><button data-mach="docx">Word erstellen</button></div>
          <p class="grau" style="margin:12px 0 0">Beim Drucken: beidseitig, an der langen Kante drehen, Größe 100 %.</p>` : `
          <textarea data-text aria-label="${t[1]}" placeholder="${t[3]}">${e(merk.text[merk.teil])}</textarea>
          <div class="prKn" style="margin-top:10px"><button class="prHaupt" data-pruef>Prüfen</button><button data-leer>Leeren</button></div>`}
        </div><div class="prK" data-aus role="status" aria-live="polite" hidden></div></div>`;
      const q = s => ziel.querySelector(s), aus = q("[data-aus]");
      const sag = h => { aus.hidden = false; aus.innerHTML = h; };
      ziel.querySelectorAll("[data-teil]").forEach(k => k.onclick = () => { merk.teil = k.dataset.teil; zeige(); });
      const arbeite = async (text, was) => {
        const kn = ziel.querySelectorAll(".prKn button"); kn.forEach(k => k.disabled = true); sag(`<p class="grau">${text}</p>`);
        try { sag(await was()); } catch { sag('<p class="prU schlecht">Das hat nicht geklappt. Bitte noch einmal versuchen.</p>'); }
        kn.forEach(k => k.disabled = false); aus.scrollIntoView({block: "nearest"});
      };
      const fehler = r => `<p class="prU">${e(r.error)}</p>`;
      if (merk.teil !== "zettel") {
        const feld = q("[data-text]"), was = merk.teil; feld.oninput = () => { merk.text[was] = feld.value; };
        q("[data-leer]").onclick = () => { merk.text[was] = ""; zeige(); ziel.querySelector("[data-text]").focus(); };
        q("[data-pruef]").onclick = () => arbeite("Watson prüft …", async () => { const r = await tun.ruf(was, {text: feld.value}); return r.error ? fehler(r) : ergebnis(was, r); });
        return;
      }
      q("[data-stelle]").oninput = ev => { merk.text.zettel = ev.target.value; };
      ziel.querySelectorAll("[data-mach]").forEach(k => k.onclick = () => arbeite("Der Zettel wird erstellt …", async () => {
        const gemeinde = q("[data-gemeinde]").value.trim(); try { localStorage.setItem("prGemeinde", gemeinde); } catch {}
        const r = await tun.zettel({stelle: q("[data-stelle]").value, ue: q("[data-ue]").value, gemeinde, rueckseite: q("[data-rueck]").checked, art: k.dataset.mach});
        return r.error ? fehler(r) : `<p class="prU gut">✓ ${e(r.text)}</p>`;
      }));
    };
    zeige();
    Promise.resolve(tun.ruf("bereit", {})).catch(() => {});
  };
})();

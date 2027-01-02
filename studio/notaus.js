// Not-Aus für Handy und Laptop (notaus.py): Knöpfe mit [data-notaus], Hinweis unten mit „Weiter“.
// ruf("ziehen" | "weiter" | "stand") gibt den Zustand zurück: {an, knopf, gestoppt}
(() => {
  const css = `:root.ohneNotaus [data-notaus],:root.angehalten [data-notaus]{display:none!important}
[data-notaus]{color:var(--err)!important}
header [data-notaus]{width:44px!important;height:44px!important;border-color:var(--err)!important}
#notHinweis{position:fixed;left:0;right:0;bottom:0;z-index:60;display:none;gap:14px;align-items:center;padding:14px 16px calc(14px + env(safe-area-inset-bottom));background:#b3182d;color:#fff;box-shadow:0 -8px 30px rgba(0,0,0,.35);line-height:1.35}
:root.angehalten #notHinweis,#notHinweis.offen{display:flex}
#notHinweis div{flex:1;min-width:0}#notHinweis b{display:block;font-size:17px}#notHinweis span{display:block;font-size:14px;overflow-wrap:anywhere}
#notHinweis button{flex:0 0 auto;min-height:48px;padding:0 22px;border:0;border-radius:16px;background:#fff;color:#8c1021;font-size:16px;font-weight:700;cursor:pointer}
:root.angehalten #menuSeite,:root.angehalten #stimmeSeite,:root.angehalten #videoSeite,:root.angehalten #bibelSeite{bottom:var(--notH)}
:root.angehalten #app{padding-bottom:var(--notH);box-sizing:border-box}
#notHinweis button:focus-visible{outline:3px solid #ffd7dc;outline-offset:2px}`;
  let ruf = null, warten = [], dran = false;
  const wurzel = document.documentElement;
  window.notausAn = () => wurzel.classList.contains("angehalten");
  window.notausFall = () => new Promise(r => { warten = [r]; });       // löst sich, sobald angehalten wird
  window.notausZeigen = st => {
    if (!st || st.an === undefined) return;
    if (st.knopf !== undefined) wurzel.classList.toggle("ohneNotaus", !st.knopf);
    const neu = st.an && !notausAn();
    lage(false);
    wurzel.classList.toggle("angehalten", !!st.an);
    const h = document.getElementById("notHinweis"); if (!h) return;
    if (st.gestoppt || !st.an) h.querySelector("i").textContent = st.gestoppt && st.gestoppt.length ? "Abgebrochen: " + st.gestoppt.join(", ") : "";
    wurzel.style.setProperty("--notH", st.an ? h.offsetHeight + "px" : "0px");
    if (neu) { const w = warten; warten = []; w.forEach(r => r({error: "Watson ist angehalten. Diese Antwort wurde abgebrochen."})); }
  };
  // Kam der Stopp nicht an, darf hier niemals „angehalten“ stehen
  const lage = weg => {
    const h = document.getElementById("notHinweis"); if (!h) return;
    h.classList.toggle("offen", weg);
    h.querySelector("b").textContent = weg ? "Der Stopp kam nicht an" : "Watson ist angehalten";
    h.querySelector("span").textContent = weg ? "Der Laptop hat nicht geantwortet. Watson arbeitet vielleicht weiter." : "Er tut nichts, bis du auf „Weiter“ tippst.";
    h.querySelector("button").textContent = weg ? "Nochmal" : "Weiter";
  };
  const tun = async was => {
    if (dran) return; dran = true;
    const t = document.querySelector("#notHinweis em");
    try { const st = await ruf(was); if (!st || st.error || st.an === undefined) throw 0; t.textContent = ""; notausZeigen(st); }
    catch (e) { if (was === "ziehen") lage(true); else t.textContent = "Der Laptop hat nicht geantwortet. Bitte noch einmal tippen."; }
    finally { dran = false; }
  };
  window.notausStart = f => {
    ruf = f;
    const s = document.createElement("style"); s.textContent = css; document.head.append(s);
    const h = document.createElement("div"); h.id = "notHinweis"; h.setAttribute("role", "alert");
    h.innerHTML = '<div><b>Watson ist angehalten</b><span>Er tut nichts, bis du auf „Weiter“ tippst.</span><span><i style="font-style:normal"></i></span><span><em style="font-style:normal;font-weight:700"></em></span></div><button>Weiter</button>';
    document.body.append(h);
    h.querySelector("button").onclick = () => tun(h.classList.contains("offen") ? "ziehen" : "weiter");
    document.addEventListener("click", e => { if (e.target.closest && e.target.closest("[data-notaus]")) { e.preventDefault(); e.stopPropagation(); tun("ziehen"); } }, true);
  };
})();

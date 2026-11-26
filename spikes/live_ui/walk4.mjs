// Pane windows and the real timer on the REAL overlay: Expand workspace, text box (F8), stack (orb click), a real 10 s timer
// with +5 min. Every open webview target is captured (panes are CDP targets while open).
// usage: node walk3.mjs <outdir> <uiPort>
import * as L from "./live.mjs";
import { writeFileSync } from "node:fs";
const [OUT, PORT] = process.argv.slice(2); L.setOut(OUT);
const PID = await L.launch(); await L.connect();
const ev = L.ov.ev, log = [];
await ev(`(async () => { window.__shim = { emitted: [], emit() {}, inject(type, data = {}) {
  window.__ws.onmessage(new MessageEvent("message", { data: JSON.stringify({ v: 1, type, ts: Date.now(), data }) })); return true; } };
  await import("http://localhost:${PORT}/dev/scenarios.ts"); })()`);

async function click(sel, labels) {  // real click on an element found by selector (+ optional label list), retried
  for (let attempt = 0; attempt < 4; attempt++) {
    const r = JSON.parse(await ev(`JSON.stringify((() => { const e = [...document.querySelectorAll(${JSON.stringify(sel)})].find(b => { const q = b.getBoundingClientRect(); return q.width > 0 && (!${JSON.stringify(labels)} || ${JSON.stringify(labels)}.split("|").includes((b.getAttribute("aria-label") || b.textContent).trim())); }); if (!e) return null; const q = e.getBoundingClientRect(); return { x: q.x + q.width / 2, y: q.y + q.height / 2, dpr: devicePixelRatio, sx: screenX, sy: screenY }; })())`));
    if (!r) throw new Error(`nothing for ${sel} ${labels ?? ""}`);
    const rects = L.desk("rect", PID).split(";").map((s) => s.split(",").map(Number)).filter((w) => w[2] - w[0] > 300);
    const cands = rects.map((w) => [w[0] + r.x * r.dpr, w[1] + r.y * r.dpr]);
    cands.push([(r.sx + r.x) * r.dpr, (r.sy + r.y) * r.dpr], [r.sx + r.x, r.sy + r.y]);
    for (const [x, y] of cands.map(([a, b]) => [Math.round(a), Math.round(b)])) {
      if (x < 0 || y < 0 || x > 3840 || y > 2160) continue;
      L.desk("move", x, y); await L.sleep(500);
      if (Number(L.desk("pidat", x, y)) !== PID) continue;
      L.desk("click", x, y); return `${x},${y}`;
    }
  }
  throw new Error(`refused: no mapping of ${sel} ${labels ?? ""} lands on the test overlay`);
}

async function snapAll(name) {
  const ts = await L.targets(); const row = { name, targets: [] };
  for (const [i, t] of ts.entries()) {
    const ws = new WebSocket(t.webSocketDebuggerUrl); await new Promise((r, j) => { ws.onopen = r; ws.onerror = j; });
    const call = (method, params = {}) => new Promise((r) => { ws.onmessage = (m) => { const d = JSON.parse(m.data); if (d.id === 1) r(d); }; ws.send(JSON.stringify({ id: 1, method, params })); });
    const shot = await call("Page.captureScreenshot", { format: "jpeg", quality: 72 });
    const info = await call("Runtime.evaluate", { expression: `JSON.stringify({ url: location.href, w: innerWidth, h: innerHeight, text: document.body.innerText.replace(/\\s+/g," ").slice(0,300) })`, returnByValue: true });
    ws.close();
    const file = `${name}-t${i}.jpg`; writeFileSync(`${OUT}/${file}`, Buffer.from(shot.result.data, "base64"));
    row.targets.push({ file, ...JSON.parse(info.result.result.value) });
  }
  log.push(row); console.log(name, JSON.stringify(row.targets.map((t) => [t.file, t.url.replace(/^.*localhost:\d+/, ""), t.w + "x" + t.h, t.text.slice(0, 80)])));
}
const step = async (name, act, wait = 1200) => { let err; try { await act(); } catch (e) { err = e.message; console.log("  ERR", name, err); } await L.sleep(wait); await snapAll(name); if (err) log[log.length - 1].err = err; };

// Follow-up: does Expand fill its workspace window; does +5 min / Done on a real timer's Due card act?
const dump = async (name) => {
  const ts = await L.targets(); const out = [];
  for (const t of ts) {
    const ws = new WebSocket(t.webSocketDebuggerUrl); await new Promise((r, j) => { ws.onopen = r; ws.onerror = j; });
    const call = (method, params = {}) => new Promise((r) => { ws.onmessage = (m) => { const d = JSON.parse(m.data); if (d.id === 1) r(d); }; ws.send(JSON.stringify({ id: 1, method, params })); });
    const i = await call("Runtime.evaluate", { expression: `JSON.stringify({ w: innerWidth, h: innerHeight, kids: document.body.children.length, html: document.body.innerHTML.length, text: document.body.innerText.replace(/\s+/g," ").slice(0,120), vis: document.visibilityState })`, returnByValue: true });
    ws.close(); out.push(JSON.parse(i.result.result.value));
  }
  console.log(name, JSON.stringify(out));
};
const frames = async (n) => JSON.stringify(await L.framesSince(n));
await ev(`__design("answerLong")`); await L.sleep(1500);
await click("#card button", "Expand"); await L.sleep(1000); await dump("expand+1s"); await L.sleep(4000); await dump("expand+5s");
L.desk("key", "esc"); await L.sleep(1500); await dump("after-esc");
await L.frame("debug.ask", { text: "set a timer for 6 seconds" }); await L.sleep(9000);
console.log("due card:", (await L.look()).card?.text);
let n = (await L.look()).frames;
console.log("click +5:", await click("#card button", "+5 min")); await L.sleep(2500);
console.log("frames after +5 click:", await frames(n)); console.log("card:", (await L.look()).card?.text, "| orb:", await ev(`document.getElementById("capsule")?.innerText`));
n = (await L.look()).frames;
console.log("DOM click Done:"); await ev(`[...document.querySelectorAll("#card button")].find(b=>b.textContent.trim()==="Done")?.click()`); await L.sleep(2000);
console.log("frames after Done:", await frames(n)); console.log("card:", (await L.look()).card?.text);
L.quit(); process.exit(0);

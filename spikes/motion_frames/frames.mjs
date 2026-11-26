// Interaction pass (2026-11): samples a card's size, place and opacity every animation frame around a click, in headless
// Edge against the dev harness (port 1431), with and without reduced motion. Run: node frames.mjs <outfile.json>
import { spawn } from "node:child_process";
import { writeFileSync, mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const EDGE = "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe";
const PORT = 9333;
const profile = mkdtempSync(join(tmpdir(), "swift-frames-"));
const edge = spawn(EDGE, ["--headless=new", `--remote-debugging-port=${PORT}`, `--user-data-dir=${profile}`, "--window-size=1100,900", "about:blank"], { stdio: "ignore" });
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let ws, id = 0; const wait = new Map();
async function connect() {
  for (let i = 0; i < 40; i++) {
    try {
      const list = await (await fetch(`http://127.0.0.1:${PORT}/json`)).json();
      const page = list.find((t) => t.type === "page");
      if (page) { ws = new WebSocket(page.webSocketDebuggerUrl); await new Promise((r) => (ws.onopen = r)); break; }
    } catch { /* not up yet */ }
    await sleep(250);
  }
  ws.onmessage = (m) => { const d = JSON.parse(m.data); if (d.id && wait.has(d.id)) { wait.get(d.id)(d); wait.delete(d.id); } };
}
const send = (method, params = {}) => new Promise((res) => { const i = ++id; wait.set(i, res); ws.send(JSON.stringify({ id: i, method, params })); });
const run = async (expr) => { const r = await send("Runtime.evaluate", { expression: expr, awaitPromise: true, returnByValue: true }); if (r.result.exceptionDetails) throw new Error(JSON.stringify(r.result.exceptionDetails)); return r.result.result.value; };

// samples ``selector``'s box and opacity each frame for ``ms`` after ``action``.
const probe = (design, action, selector, ms, warmOpen = "") => `(async () => {
  await window.__design(${JSON.stringify(design)}); await new Promise(r => setTimeout(r, 900));
  // The harness has no pane windows: the first Expand finds that out and falls back to in place. Do it once, unmeasured.
  { const b = document.querySelector("#card .show-all"); if (b) { b.click(); await new Promise(r => setTimeout(r, 500)); if (document.querySelector("#card .show-all")?.getAttribute("aria-expanded") === "true") { document.querySelector("#card .show-all").click(); await new Promise(r => setTimeout(r, 700)); } } }
  ${warmOpen}
  const node = () => document.querySelector(${JSON.stringify(selector)});
  const out = []; const t0 = performance.now();
  ${action};
  await new Promise(res => { (function f() { const n = node(); if (n) { const r = n.getBoundingClientRect(); out.push([Math.round(performance.now() - t0), Math.round(r.left), Math.round(r.top), Math.round(r.width), Math.round(r.height), +getComputedStyle(n).opacity]); } if (performance.now() - t0 < ${ms}) requestAnimationFrame(f); else res(); })(); });
  return out; })()`;

const cases = [
  { name: "expand-in-place", design: "cardCapped", action: `document.querySelector("#card .show-all").click()`, sel: "#card", ms: 420 },
  { name: "minimize-in-place", design: "cardCapped", warm: `document.querySelector("#card .show-all").click(); await new Promise(r => setTimeout(r, 700));`, action: `document.querySelector("#card .show-all").click()`, sel: "#card", ms: 420 },
];
const results = {};
if (process.argv[2] === "--probe") { await connect(); await send("Page.navigate", { url: "http://localhost:1431/dev/harness.html" }); await sleep(2500); console.log(await run(process.argv[3])); edge.kill(); process.exit(0); }
try {
  await connect();
  await send("Page.enable");
  for (const reduced of [false, true]) {
    await send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-reduced-motion", value: reduced ? "reduce" : "no-preference" }] });
    await send("Page.navigate", { url: "http://localhost:1431/dev/harness.html" });
    await sleep(2500);
    for (const c of cases) { try { results[`${c.name}${reduced ? "@reduced" : ""}`] = await run(probe(c.design, c.action, c.sel, c.ms, c.warm)); } catch (e) { console.log("FAILED", c.name, reduced, String(e).slice(0, 160)); } }
  }
} finally { edge.kill(); }
writeFileSync(process.argv[2] ?? "frames.json", JSON.stringify(results));
for (const [k, v] of Object.entries(results)) {
  const widths = v.map((s) => s[3]); const heights = v.map((s) => s[4]);
  console.log(k, "frames", v.length, "w", Math.min(...widths), "→", Math.max(...widths), "h", Math.min(...heights), "→", Math.max(...heights), "distinct widths", new Set(widths).size);
}

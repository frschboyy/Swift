// Interactive checks on the REAL overlay window: B5 expand (Show all / Show less / Esc / OK while expanded),
// B14 timer due (+5 min), and which webview targets exist. Real mouse clicks through Windows hit-testing (as seq.mjs).
// usage: node walk2.mjs <outdir> <uiPort>
import * as L from "./live.mjs";
import { writeFileSync } from "node:fs";
const [OUT, PORT] = process.argv.slice(2); L.setOut(OUT);
const PID = await L.launch(); await L.connect();
const ev = L.ov.ev, log = [];
await ev(`(async () => { window.__shim = { emitted: [], emit() {}, inject(type, data = {}) {
  window.__ws.onmessage(new MessageEvent("message", { data: JSON.stringify({ v: 1, type, ts: Date.now(), data }) })); return true; } };
  await import("http://localhost:${PORT}/dev/scenarios.ts"); })()`);

async function realClick(labels) {
  const r = JSON.parse(await ev(`JSON.stringify((() => { const e = [...document.querySelectorAll("#card button, #rows button, #stack button")].find(b => { const q = b.getBoundingClientRect(); return q.width > 0 && ${JSON.stringify(labels)}.split("|").includes((b.getAttribute("aria-label") || b.textContent).trim()); }); if (!e) return null; const q = e.getBoundingClientRect(); return { x: q.x + q.width / 2, y: q.y + q.height / 2, dpr: devicePixelRatio, sx: screenX, sy: screenY }; })())`));
  if (!r) throw new Error(`no ${labels} on screen`);
  const rects = L.desk("rect", PID).split(";").map((s) => s.split(",").map(Number)).filter((w) => w[2] - w[0] > 300);
  const cands = rects.map((w) => [w[0] + r.x * r.dpr, w[1] + r.y * r.dpr]);
  cands.push([(r.sx + r.x) * r.dpr, (r.sy + r.y) * r.dpr], [r.sx + r.x, r.sy + r.y]);
  for (const [x, y] of cands.map(([a, b]) => [Math.round(a), Math.round(b)])) {
    if (x < 0 || y < 0 || x > 3840 || y > 2160) continue;
    L.desk("move", x, y); await L.sleep(450);
    if (Number(L.desk("pidat", x, y)) !== PID) continue;
    L.desk("click", x, y); return `${x},${y}`;
  }
  throw new Error(`refused: no mapping of ${labels} lands on the test overlay`);
}
const state = async (name) => {
  const l = await L.look();
  const btns = await ev(`JSON.stringify([...document.querySelectorAll("#card button")].filter(b=>b.getBoundingClientRect().width>0).map(b=>(b.getAttribute("aria-label")||b.textContent).trim()))`);
  const t = (await L.targets()).map((x) => x.url);
  const s = await L.ov.send("Page.captureScreenshot", { format: "jpeg", quality: 72 });
  writeFileSync(`${OUT}/${name}.jpg`, Buffer.from(s.result.data, "base64"));
  const row = { name, stage: l.stage, capsule: l.capsule, card: l.card && { text: l.card.text, rect: l.card.rect, inWindow: l.card.inWindow }, buttons: JSON.parse(btns), targets: t, errors: L.errors.splice(0) };
  log.push(row); console.log(JSON.stringify(row).slice(0, 400));
};
const step = async (name, act, wait = 900) => { let err; try { await act(); } catch (e) { err = e.message; } await L.sleep(wait); await state(name); if (err) { log[log.length - 1].err = err; console.log("  ERR", err); } };

await step("00-idle", async () => {});
// B5
await step("b5-1-capped", () => ev(`__design("answerLong")`), 1500);
await step("b5-2-show-all", () => realClick("Expand"), 1500);
await step("b5-3-ok-while-expanded", () => ev(`__shim.inject("state",{state:"confirm",run_id:"rx",agent:{id:"claude_code",name:"Claude"}}), __shim.inject("confirm.request",{request_id:"swift:9",run_id:"rx",title:"Send this email",detail:"To Priya",tool:"send_email",agent:null,artifact_kind:null,artifact:null}), __shim.inject("countdown",{request_id:"swift:9",left_s:120,running:true})`), 1500);
await step("b5-4-reset-expand-again", async () => { await ev(`__design("answerLong")`); await L.sleep(1200); await realClick("Expand"); }, 1500);
await step("b5-5-esc", () => L.desk("key", "esc"), 1200);
await step("b5-6-show-less", async () => { await realClick("Minimize|Show less"); }, 1200);
// B14
await step("b14-1-orb", () => ev(`__design("timerOrb")`), 1200);
await step("b14-2-due", () => ev(`__design("timerDue")`), 1500);
await step("b14-3-plus5", () => realClick("+5 min"), 1500);
await step("b14-4-done", async () => { await ev(`__design("timerDue")`); await L.sleep(1200); await realClick("Done"); }, 1500);
writeFileSync(`${OUT}/walk2.json`, JSON.stringify(log, null, 1));
L.quit(); process.exit(0);

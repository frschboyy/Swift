// Walk the harness's design states on the REAL overlay window (isolated test build), one capture each.
// usage: node walk.mjs <outdir> <uiPort> <tag> <state,state,...|all> [media: reduced|forced|gray|light]
// Frames come from overlay/dev/scenarios.ts, replayed into the real window's socket handler (no backend request).
import * as L from "./live.mjs";
import { writeFileSync } from "node:fs";

const [OUTDIR, PORT, TAG, STATES, MEDIA] = process.argv.slice(2);
L.setOut(OUTDIR);
await L.launch(); await L.connect();
const ev = L.ov.ev, send = L.ov.send;

await ev(`(async () => {
  window.__shim = { emitted: [], emit() {}, inject(type, data = {}) {
    window.__ws.onmessage(new MessageEvent("message", { data: JSON.stringify({ v: 1, type, ts: Date.now(), data }) })); return true; } };
  await import("http://localhost:${PORT}/dev/scenarios.ts"); })()`);
const names = STATES === "all" ? await ev("__design.list") : STATES.split(",");

const media = [];
if (MEDIA === "reduced") media.push({ name: "prefers-reduced-motion", value: "reduce" });
if (MEDIA === "forced") media.push({ name: "forced-colors", value: "active" });
if (MEDIA === "light") media.push({ name: "prefers-color-scheme", value: "light" });
if (media.length) await send("Emulation.setEmulatedMedia", { features: media });
if (MEDIA === "gray") await ev(`document.documentElement.style.filter = "grayscale(1)"`);

const out = [];
for (const n of names) {
  let err = null;
  try { await ev(`__design(${JSON.stringify(n)})`); } catch (e) { err = e.message; }
  await L.sleep(900);
  const l = await L.look();
  const dom = await ev(`JSON.stringify((() => { const c = document.getElementById("card"), r = c?.getBoundingClientRect();
    return { card: c && r.width ? { variant: c.dataset.variant ?? c.className, text: c.innerText.replace(/\\s+/g, " ").slice(0, 300), rect: [r.x, r.y, r.right, r.bottom].map(Math.round) } : null,
      capsule: document.getElementById("capsule")?.innerText.replace(/\\s+/g, " ").trim(), stage: document.getElementById("stage")?.dataset.state }; })())`);
  const shot = await send("Page.captureScreenshot", { format: "jpeg", quality: 72 });
  const file = `${TAG}-${n}.jpg`;
  writeFileSync(`${OUTDIR}/${file}`, Buffer.from(shot.result.data, "base64"));
  out.push({ n, file, err, ...JSON.parse(dom), cards: l.cards, rows: l.rows, errors: L.errors.splice(0) });
  console.log(err ? "ERR" : "ok ", n, err ?? "", JSON.parse(dom).card?.text?.slice(0, 70) ?? "no card");
}
writeFileSync(`${OUTDIR}/${TAG}.json`, JSON.stringify(out, null, 1));
L.quit(); process.exit(0);

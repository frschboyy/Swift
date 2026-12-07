// The text box's hotkey (docs/explorations/typing-usability.md): tests that run the real main.ts, with a stand-in page
// and shell, and reproduce open findings. Marked todo: they fail until fixed; drop the todo with the fix.
// Run: node --test tests/typing-usability.test.ts
import { strict as assert } from "node:assert";
import { test } from "node:test";
import { fileURLToPath } from "node:url";
import vm from "node:vm";

import { build } from "esbuild";

const bundle = (await build({
  entryPoints: [fileURLToPath(new URL("../src/main.ts", import.meta.url))],
  bundle: true, write: false, format: "iife", logLevel: "silent", platform: "browser", target: "es2022",
  external: ["@mermaid-js/tiny"],  // big, and only for diagrams
  loader: { ".svg": "text", ".png": "dataurl", ".css": "empty", ".woff2": "dataurl" },
})).outputFiles[0].text;

/** Any page element: every property is another one, every call gives one back. What was assigned is read back. */
function anything(values: Record<PropertyKey, unknown> = {}): unknown {
  const kept = new Map<PropertyKey, unknown>(Reflect.ownKeys(values).map((k) => [k, values[k as string]]));
  return new Proxy(function () {}, {
    get(_t, key) {
      if (key === Symbol.toPrimitive) return (hint: string) => (hint === "number" ? 0 : "");
      if (key === Symbol.iterator) return () => [][Symbol.iterator]();
      if (key === "then") return undefined;
      if (!kept.has(key)) kept.set(key, anything());
      return kept.get(key);
    },
    set(_t, key, value) { kept.set(key, value); return true; },
    apply: () => anything(),
    construct: () => anything() as object,
  });
}

const wait = (ms: number): Promise<void> => new Promise((r) => setTimeout(r, ms));

/** The overlay, running: press keys, speak for the text box's window, and see what the shell was asked. */
async function overlay({ buildMs = 0, connected = true, takenFor = 0, hello = false } = {}) {
  const callbacks = new Map<number, (e: unknown) => void>();
  const listeners = new Map<string, number[]>();
  const shell: string[] = [];
  const views: { draft: string; notice?: string }[] = [];
  const sent: string[] = [];
  const registered: string[] = [];
  const windows = new Set<string>();  // the pane windows there now, as pane_labels lists them
  let next = 1;
  const invoke = async (cmd: string, a: Record<string, never> = {}): Promise<unknown> => {
    if (cmd === "open_pane") { shell.push(`open ${a.label}`); await wait(buildMs); windows.add(a.label); return null; }
    if (cmd === "close_pane") { shell.push(`close ${a.label}`); windows.delete(a.label); }
    if (cmd === "plugin:event|listen") listeners.set(a.event, [...(listeners.get(a.event) ?? []), a.handler]);
    if (cmd === "plugin:event|emit_to" && a.event === "pane") views.push((a.payload as { view: { draft: string } }).view);
    if (cmd === "backend_info") return { port: 1, token: "" };
    if (cmd === "register_hotkeys") {
      const spec = (a.hotkeys as Record<string, string>).type ?? "";
      registered.push(spec);
      // Another app has the key for the first `takenFor` tries.
      return spec && registered.length <= takenFor ? [{ name: "type", spec, reason: "in_use", detail: "taken" }] : [];
    }
    if (cmd === "pane_labels") return [...windows];
    if (cmd === "get_prefs") return { anchor: "bottom-center", smart: true };
    if (cmd === "get_placement") return { anchor: "bottom-center", flipped: false };
    if (cmd === "overlay_ready") return { startup_ms: 1, backend_ms: 1 };
    return null;
  };
  class Socket {
    static OPEN = 1;
    readyState = connected ? 1 : 3;
    onopen: (() => void) | null = null;
    onmessage: ((ev: { data: string }) => void) | null = null;
    constructor() {
      if (hello) setTimeout(() => this.onmessage?.({ data: JSON.stringify({ v: 1, type: "hello.ok", ts: 0, data: { version: "t", debug: false, hotkeys: { push_to_talk: "Ctrl+Shift+Space", type: "Ctrl+Alt+T" } } }) }), 5);
    }
    send(raw: string): void { const m = JSON.parse(raw); if (m.type === "text") sent.push(m.data.text); }
  }
  const byId = new Map<string, unknown>();
  const element = { querySelectorAll: () => [], getAttribute: () => null, hasAttribute: () => false };
  const page: Record<string, unknown> = {
    console: { ...console, warn() {} }, performance, Math, JSON, Date, Promise, Map, Set, URL, URLSearchParams, AbortController,
    // The overlay's minute for retrying a taken key is 250 ms here.
    setTimeout: (f: () => void, ms?: number) => setTimeout(f, ms === 60_000 ? 250 : ms).unref(), clearTimeout,
    setInterval: () => 0, clearInterval() {}, requestAnimationFrame: () => 0, cancelAnimationFrame() {}, queueMicrotask,
    WebSocket: Socket, ResizeObserver: anything(), MutationObserver: anything(), IntersectionObserver: anything(),
    localStorage: { getItem: () => null, setItem() {}, removeItem() {} }, sessionStorage: { getItem: () => null, setItem() {} },
    location: { pathname: "/", search: "", hash: "" }, navigator: { clipboard: anything() }, screen: { availHeight: 1000, availWidth: 1900 },
    document: anything({ ...element, getElementById: (id: string) => byId.get(id) ?? byId.set(id, anything({ ...element, dataset: {}, classList: { contains: () => false, add() {}, remove() {}, toggle() {} } })).get(id) }),
    matchMedia: () => ({ matches: false, addEventListener() {} }), CSS: { escape: String }, addEventListener() {}, removeEventListener() {},
    innerWidth: 560, innerHeight: 700, screenX: 0, screenY: 0, prompt: () => null, getComputedStyle: () => anything(), dispatchEvent() {},
    Node: class {}, Element: class {}, HTMLElement: class {}, SVGElement: class {}, Event: class {},
    __TAURI_INTERNALS__: {
      metadata: { currentWindow: { label: "overlay" }, currentWebview: { label: "overlay", windowLabel: "overlay" } },
      transformCallback(cb: (e: unknown) => void) { callbacks.set(next, cb); return next++; }, unregisterCallback() {}, invoke,
    },
  };
  page.window = page.globalThis = page.self = page;
  vm.runInNewContext(bundle, page);
  await wait(30);
  const emit = (event: string, payload: unknown): void => (listeners.get(event) ?? []).forEach((id) => callbacks.get(id)!({ event, payload }));
  return {
    shell, views, sent, registered,
    tray: (): void => emit("tray-open", null),
    /** What the orb says now (its presence name). */
    capsule: (): string => (byId.get("capsule") as { dataset: { p: string } }).dataset.p,
    press: (name = "type"): void => { emit("hotkey", { name, state: "down" }); emit("hotkey", { name, state: "up" }); },
    /** What the text box's window says to the overlay. */
    box: (action: string, text: string): void => emit("pane-action", { label: "pane-type", action, text }),
    /** A pane window goes without telling anyone (Alt+F4 with no blur, or a crash that takes the window). */
    die: (label: string): void => void windows.delete(label),
  };
}

test("the stand-in drives the real overlay: a press opens the box, Enter sends, the next press opens it empty", async () => {
  const o = await overlay();
  o.press();
  await wait(20);
  assert.deepEqual(o.shell, ["open pane-type"]);
  o.box("type-send", "what time is it");
  await wait(20);
  assert.deepEqual(o.sent, ["what time is it"]);
  assert.deepEqual(o.shell, ["open pane-type", "close pane-type"]);
  o.press();
  await wait(20);
  assert.equal(o.views.at(-1)!.draft, "");
});

const open = "open finding";

test("TYPE-02: pressing again while the box is still opening doesn't close it", async () => {
  // The window takes a moment and nothing shows meanwhile, so the owner presses again: the box came up and went.
  const o = await overlay({ buildMs: 150 });
  o.press();
  await wait(60);
  o.press();
  await wait(250);
  assert.deepEqual(o.shell, ["open pane-type"], "the box was closed the moment it opened");
});

test("TYPE-11: presses while the window exists but nothing is drawn yet don't close the box", async () => {
  // open_pane has answered, the page hasn't said "ready": the owner sees nothing and presses again, and again.
  const o = await overlay();
  o.press();
  await wait(20);
  o.press();
  await wait(20);
  o.press();
  await wait(20);
  assert.ok(!o.shell.includes("close pane-type"), "the box was closed before it was ever on screen");
  o.box("ready", "");
  o.press();
  await wait(20);
  assert.equal(o.shell.at(-1), "close pane-type", "a drawn box with the keyboard still closes on a press");
});

test("TYPE-03: words already sent don't come back in the box", async () => {
  // Enter closes the window; the window loses the keyboard as it goes, and reports its words as unsent.
  const o = await overlay();
  o.press();
  await wait(20);
  o.box("type-send", "what time is it");
  o.box("type-close", "what time is it");  // its blur (pane.ts)
  await wait(20);
  o.press();
  await wait(20);
  assert.equal(o.views.at(-1)!.draft, "", "the sent words are in the box again, and Enter sends them again");
});

test("TYPE-04: words typed while Swift is reconnecting are kept", async () => {
  const o = await overlay({ connected: false });
  o.press();
  await wait(20);
  o.box("type-send", "remind me to call mum");
  await wait(20);
  assert.deepEqual(o.sent, []);
  o.press();
  await wait(20);
  assert.equal(o.views.at(-1)!.draft, "remind me to call mum", "the words are gone, and nothing said so");
});

test("TYPE-05: Enter pressed twice sends once", async () => {
  const o = await overlay();
  o.press();
  await wait(20);
  o.box("type-send", "hello");
  o.box("type-send", "hello");  // the window is still there for a moment
  await wait(20);
  assert.deepEqual(o.sent, ["hello"]);
});

test("HA-UI-06: a box whose window went away opens on the next press", async () => {
  // The window was closed outside PaneSync (pane_labels lists none), and no blur came: the press only "closes" it.
  const o = await overlay();
  o.press();
  await wait(20);
  o.press();
  await wait(20);
  assert.equal(o.shell.at(-1), "open pane-type", "this press did nothing the owner can see");
});

test("TYPE-03: unsent words survive a close by the hotkey when the window never reports", async () => {
  const o = await overlay();
  o.press();
  await wait(20);
  o.box("type-focus", "");
  o.box("type-draft", "abc");  // the box tells its words as they change; its blur never comes
  o.press();
  await wait(20);
  o.press();
  await wait(20);
  assert.equal(o.views.at(-1)!.draft, "abc");
});

test("TYPE-04: a send that can't go keeps the box open with its words and says so", async () => {
  const o = await overlay({ connected: false });
  o.press();
  await wait(20);
  o.box("type-send", "remind me to call mum");
  await wait(20);
  assert.deepEqual(o.shell, ["open pane-type"], "the box closed");
  assert.match(String((o.views.at(-1) as { notice?: string }).notice), /words are kept/);
});

test("the orb says Type… the moment the key arrives, before the window answers", async () => {
  const o = await overlay({ buildMs: 300 });
  assert.notEqual(o.capsule(), "typing");
  o.press();
  await wait(20);
  assert.equal(o.capsule(), "typing", "the orb didn't change while the window was being built");
  assert.deepEqual(o.shell, ["open pane-type"]);
  o.box("type-close", "");
  await wait(20);
  assert.notEqual(o.capsule(), "typing");
});

test("TYPE-07: a press on a box that lacks the keyboard asks for it; with the keyboard, a press closes", async () => {
  const o = await overlay();
  o.press();
  await wait(20);
  o.press();  // no "type-focus" came: Windows may have refused the keyboard
  await wait(20);
  assert.deepEqual(o.shell, ["open pane-type", "open pane-type"], "the press closed a box that never had the keyboard");
  o.box("type-focus", "");
  o.press();
  await wait(20);
  assert.equal(o.shell.at(-1), "close pane-type");
});

test("TYPE-09: a typing key another app holds stays in the tray menu and is tried again each minute", async () => {
  const o = await overlay({ hello: true, takenFor: 1 });
  await wait(30);
  assert.deepEqual(o.registered, ["Ctrl+Alt+T"]);
  o.tray();
  await wait(30);
  const taken = o.views.at(-1) as unknown as { kind: string; typeKey: string; typeTaken: boolean };
  assert.equal(taken.kind, "tray");
  assert.deepEqual([taken.typeKey, taken.typeTaken], ["Ctrl+Alt+T", true], "the key was dropped from the menu");
  await wait(300);  // the retry: the other app let go
  assert.deepEqual(o.registered, ["Ctrl+Alt+T", "Ctrl+Alt+T"]);
  assert.equal((o.views.at(-1) as unknown as { typeTaken: boolean }).typeTaken, false);
  await wait(300);
  assert.equal(o.registered.length, 2, "kept trying after it worked");
});

// Review of claude/typing-fixes-ed9469 (2026-11-26). Todo until fixed: drop the todo with the fix.
// REV-TYPE-02 did not reproduce (the re-ask goes through paneHost.open, which sets typeOpening): kept as a guard.

test("REV-TYPE-01: a box that had the keyboard and whose window died unreported opens on the next press", async () => {
  // HA-UI-06's own case (Alt+F4 or a crash on the focused box): it said type-focus, then went without a blur.
  const o = await overlay();
  o.press();
  await wait(20);
  o.box("type-focus", "");
  o.die("pane-type");
  o.press();
  await wait(20);
  assert.equal(o.shell.at(-1), "open pane-type", "this press only closed a box that is not there");
});

test("REV-TYPE-02: a press while the keyboard is being asked for is the same press, not close", async () => {
  // The re-ask calls open_pane outside PaneSync and without typeOpening. On a stale entry Rust builds a new,
  // focused window; a press meanwhile closes the box, and the window comes up after it, unwanted.
  const o = await overlay({ buildMs: 150 });
  o.press();
  await wait(200);
  o.press();  // no type-focus: asks for the keyboard (a window is being built again)
  await wait(30);
  o.press();
  await wait(200);
  assert.deepEqual(o.shell, ["open pane-type", "open pane-type"], "the box was closed while its window was being built");
});

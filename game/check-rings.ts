// Every ring must hang in the open: no rock inside it, and a clear straight way through along its axis.
import { tmpdir } from "os";
const url = process.argv[2] ?? `file://${import.meta.dir}/game.html`, port = 9500 + Math.floor(Math.random() * 400);
const chrome = Bun.spawn(["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "--headless=new", `--remote-debugging-port=${port}`, `--user-data-dir=${tmpdir()}/rings-${port}`, "--window-size=1280,720", "about:blank"], { stdout: "ignore", stderr: "ignore" });
let failed = 0;
try {
    let t: any; for (let i = 0; i < 60 && !t; i++) { await Bun.sleep(250); t = await fetch(`http://127.0.0.1:${port}/json`).then(r => r.json()).then((l: any) => l.find((x: any) => x.type === "page")).catch(() => null); }
    const ws = new WebSocket(t.webSocketDebuggerUrl); await new Promise(r => ws.onopen = r); let id = 0; const wait = new Map<number, any>();
    ws.onmessage = e => { const m = JSON.parse(String(e.data)); wait.get(m.id)?.(m); };
    const cdp = (method: string, params = {}) => new Promise<any>(r => { wait.set(++id, r); ws.send(JSON.stringify({ id, method, params })); });
    const js = async (expression: string) => { const m = await cdp("Runtime.evaluate", { expression, returnByValue: true, awaitPromise: true }); if (m.result?.exceptionDetails) throw new Error(JSON.stringify(m.result.exceptionDetails).slice(0, 400)); return m.result?.result?.value; };
    await cdp("Page.navigate", { url });
    for (let i = 0; i < 240 && !(await js(`document.getElementById("go")?.matches(":enabled")`)); i++) await Bun.sleep(250);
    await js(`document.getElementById("go").click()`); await Bun.sleep(500);
    const rows = await js(`game.ringRoom()`);
    for (const r of rows) { const ok = r.ring >= .2 && r.way >= 1; if (!ok) failed++; console.log(ok ? "ok  " : "BAD ", JSON.stringify(r)); }
    if (process.env.FIND) console.log(await js(process.env.FIND));
    if (process.argv[3]) for (const i of process.argv[3].split(",").map(Number)) {
        const r = rows[i]; await js(`game.mode="fly";game.pos.set(${r.x}-Math.sin(${r.yaw})*13,${r.y},${r.z}-Math.cos(${r.yaw})*13);game.yaw=game.camYaw=${r.yaw};game.camPitch=.2;game.speed=10;game.pitch=0;game.turn=0;1`);
        await Bun.sleep(500); const s = await cdp("Page.captureScreenshot", { format: "png" }); await Bun.write(`/tmp/ring-${i}.png`, Buffer.from(s.result.data, "base64")); const before = await js("game.got"); await Bun.sleep(1500); console.log("fly", i, "got", before, "->", await js("game.got"));
    }
} finally { chrome.kill(); }
if (failed) { console.log(failed, "bad"); process.exit(1); }

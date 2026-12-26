// Plays the game with real key events in headless Chrome and prints what happened
const dir = import.meta.dir, port = 9378;
const chrome = Bun.spawn(["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "--headless=new", `--remote-debugging-port=${port}`, "--user-data-dir=/tmp/chr-game", "--use-angle=metal", "--window-size=960,640", "about:blank"], { stderr: "ignore", stdout: "ignore" });
try {
    let tabs: any; for (let i = 0; i < 50 && !tabs; i++) { await Bun.sleep(200); tabs = await fetch(`http://127.0.0.1:${port}/json`).then(r => r.json()).catch(() => null); }
    const ws = new WebSocket(tabs.find((t: any) => t.type === "page").webSocketDebuggerUrl); await new Promise(r => ws.onopen = r);
    let id = 0, n = 0; const wait = new Map<number, any>();
    ws.onmessage = e => { const m = JSON.parse(String(e.data)); if (m.id) wait.get(m.id)?.(m.result ?? m.error); else if (/exceptionThrown|consoleAPICalled/.test(m.method)) console.log("page:", JSON.stringify(m.params).slice(0, 500)); };
    const cdp = (method: string, params = {}) => new Promise<any>(r => { wait.set(++id, r); ws.send(JSON.stringify({ id, method, params })); });
    const js = async (e: string) => { const r = await cdp("Runtime.evaluate", { expression: e, returnByValue: true }); if (r.exceptionDetails) console.log("ERR", JSON.stringify(r.exceptionDetails).slice(0, 400)); return r.result?.value; };
    const key = (type: string, code: string) => cdp("Input.dispatchKeyEvent", { type, code, key: code });
    const hold = async (codes: string[], s: number) => { for (const c of codes) await key("keyDown", c); await Bun.sleep(s * 1000); for (const c of codes) await key("keyUp", c); };
    const state = async (l: string) => { console.log(l, await js(`JSON.stringify({mode:game.mode,p:game.pos.toArray().map(x=>+x.toFixed(1)),f:+game.floor(game.pos.x,game.pos.z).toFixed(1),sp:+game.speed.toFixed(1),man:game.man.toArray().map(x=>+x.toFixed(1)),got:game.got,fr:game.frames})`)); const s = await cdp("Page.captureScreenshot", { format: "png" }); await Bun.write(`/tmp/game-${n++}.png`, Buffer.from(s.data, "base64")); };
    const put = (x: number, y: number, z: number, yaw: number) => js(`game.mode="fly";game.pos.set(${x},${y},${z});game.yaw=game.camYaw=${yaw};game.speed=10;game.pitch=0;game.turn=0;1`);
    await cdp("Runtime.enable"); await cdp("Page.enable"); await cdp("Page.navigate", { url: `file://${dir}/game.html` });
    for (let i = 0; i < 60 && !(await js(`document.getElementById("go")?.matches(":enabled")`)); i++) await Bun.sleep(250);
    await Bun.sleep(500); await state("menu"); 
    for (const [n, width, height, touch] of [["desktop", 1440, 860, false], ["small", 960, 500, false], ["ipad", 1180, 820, true], ["phone", 844, 390, true], ["tall", 390, 844, true]] as const) {
        await cdp("Emulation.setDeviceMetricsOverride", { width, height, deviceScaleFactor: 1, mobile: touch }); await cdp("Emulation.setTouchEmulationEnabled", { enabled: touch }); await Bun.sleep(900);
        console.log(n, await js(`(()=>{const m=document.getElementById("menu"),r=document.querySelector(".card").getBoundingClientRect(),b=document.getElementById("go").getBoundingClientRect();return JSON.stringify({card:[r.width,r.height].map(Math.round),goBottom:Math.round(b.bottom),screen:innerHeight,scroll:m.scrollHeight>m.clientHeight,wide:m.scrollWidth>m.clientWidth})})()`));
        await Bun.write(`/tmp/menu-${n}.png`, Buffer.from((await cdp("Page.captureScreenshot")).data, "base64"));
    }
} finally { chrome.kill(); }

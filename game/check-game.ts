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
    await Bun.sleep(500); await state("menu"); await js(`document.getElementById("go").click()`);
    await hold(["Space"], 1.5); await state("takeoff"); await hold(["ArrowLeft"], 1.2); await state("left"); await hold(["ArrowUp", "KeyD"], 1.5); await state("up+right");
    await put(-14, 5, -2, Math.PI / 2); await Bun.sleep(1600); await state("into the house"); await Bun.sleep(1500); await state("after the bump");
    await put(6, 9.6, -3.5, 0); await js("game.speed=4.5"); await hold(["ShiftLeft"], 1.5); await state("landing on the roof");
    await put(-20, 4, 12, 1.6); await hold(["ShiftLeft"], 4); await state("landing"); await key("keyDown", "KeyE"); await key("keyUp", "KeyE"); await Bun.sleep(450); await state("getting off"); await Bun.sleep(900);
    await hold(["KeyW", "ShiftLeft"], 1.2); await state("running"); await hold(["KeyS"], .3); await js("game.man.copy(game.pos);game.man.x+=1.5;game.man.y=0;1"); await key("keyDown", "KeyE"); await key("keyUp", "KeyE"); await Bun.sleep(1300); await state("back on");
    await put(46 - Math.sin(.6) * 16, 4, -34 - Math.cos(.6) * 16, .6); await Bun.sleep(700); await state("before the arch"); await Bun.sleep(700); await state("in the arch"); await Bun.sleep(500); await state("in the arch 2"); await Bun.sleep(500); await state("through the arch");
    const a = await js("game.frames"); await Bun.sleep(2000); console.log("info", await js("JSON.stringify(game.info())")); console.log("fps", ((await js("game.frames")) - a) / 2);
} finally { chrome.kill(); }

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
    await cdp("Runtime.enable"); await cdp("Page.enable"); await cdp("Page.navigate", { url: Bun.argv[2] ?? `file://${dir}/game.html` });
    for (let i = 0; i < 100 && !(await js("!!document.getElementById('go') && !document.getElementById('go').disabled")); i++) await Bun.sleep(300);
    const st = async (n: string) => console.log(n, await js("JSON.stringify({paused:game.music.paused,t:+game.music.currentTime.toFixed(1),dur:game.music.duration,err:game.music.error&&game.music.error.message,btn:document.getElementById('sound').textContent,mode:game.mode,mix:game.mix()})"));
    await st("menu"); const p = JSON.parse(await js("(()=>{const r=document.getElementById('go').getBoundingClientRect();return JSON.stringify([r.x+r.width/2,r.y+r.height/2])})()"));
    const click = async (x: number, y: number) => { for (const type of ["mousePressed", "mouseReleased"]) await cdp("Input.dispatchMouseEvent", { type, x, y, button: "left", clickCount: 1 }); };
    await click(p[0], p[1]); await Bun.sleep(2500); await st("playing");
    await key("keyDown", "KeyM"); await key("keyUp", "KeyM"); await Bun.sleep(300); await st("M off");
    const m = JSON.parse(await js("(()=>{const r=document.getElementById('sound').getBoundingClientRect();return JSON.stringify([r.x+r.width/2,r.y+r.height/2])})()"));
    await click(m[0], m[1]); await Bun.sleep(1000); await st("button on"); await hold(["Space"], 1); await st("space flies");
    for (const y of [2, 15, 31, 45, 2]) { await js(`window.__h&&clearInterval(__h);window.__h=setInterval(()=>{game.mode="fly";game.pos.set(-40,${y},60);},15);1`); await Bun.sleep(2600); await st("height " + y); }
    await js("clearInterval(__h);1");
    await js("game.music.currentTime=game.music.duration-1;1"); await Bun.sleep(2500); await st("looped");
    await Bun.write("/tmp/game-music.png", Buffer.from((await cdp("Page.captureScreenshot")).data, "base64"));
} finally { chrome.kill(); }

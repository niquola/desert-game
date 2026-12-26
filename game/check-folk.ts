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
    await Bun.sleep(1200); console.log(await js(`JSON.stringify(game.folk.map(f=>[f.name,+f.x.toFixed(1),+f.y.toFixed(1),+f.z.toFixed(1)]))`));
    const view = async (name: string, p: number[], t: number[]) => { const u = await js(`(()=>{const {renderer:r,scene:s,camera:c}=game.dev;c.position.set(${p});c.lookAt(${t});c.fov=45;c.updateProjectionMatrix();r.render(s,c);return r.domElement.toDataURL("image/png")})()`); await Bun.write(`/tmp/folk-${name}.png`, Buffer.from(String(u).split(",")[1]!, "base64")); };
    const at = async (name: string, who: string, side: number, up: number, d: number, h: number) => { const f = JSON.parse(await js(`JSON.stringify((f=>[f.x,f.y,f.z,f.yaw])(game.folk.find(f=>f.name==="${who}")))`)); const a = f[3] + side; await view(name, [f[0] + Math.sin(a) * d, f[1] + up, f[2] + Math.cos(a) * d], [f[0], f[1] + h, f[2]]); };
    await view("garage", [10.2, 1.9, 6.5], [10.4, 1.1, -1]); await view("garage-side", [7.6, 1.8, 3.2], [10.6, .9, -1.2]);
    await view("trio", [14.6, 2, 9.5], [15, 1.1, 2.8]); await at("violet", "violet", -.3, 1.5, 3, 1); await at("terrace", "terrace-man", 0, 1.7, 3.6, 1.1);
    await view("roof", [6.2, 8.8, 5], [6.2, 7.8, -.7]); await view("beasts", [-3, 1.8, 8.5], [-.8, .4, 3.6]); await view("runners", [-1.6, 1, 7.6], [.2, .3, 5.1]);
    await view("all", [-13, 4, 8], [0, 2.2, -3]);
    console.log(await js(`(()=>{const {renderer:r,scene:s,camera:c}=game.dev,m=v=>{game.folk.forEach(f=>f.group.visible=v);r.render(s,c);return {...game.info()}};return JSON.stringify({without:m(false),with:m(true)})})()`));
} finally { chrome.kill(); }

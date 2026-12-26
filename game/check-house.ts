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
    const go = async (name: string, pts: number[][]) => {           // walks through points (Blender x, y) with the real walk code: aims the camera, holds W
        for (const [x, y] of pts) {
            await key("keyDown", "KeyW"); let ok = false;
            for (let i = 0; i < 80; i++) { const d = await js(`(()=>{const dx=${x}-game.man.x,dz=${-y!}-game.man.z;game.camYaw=Math.atan2(dx,dz);return Math.hypot(dx,dz)})()`); if (d < .22) { ok = true; break; } await Bun.sleep(50); }
            await key("keyUp", "KeyW"); if (!ok) console.log("STUCK before", x, y);
        }
        await Bun.sleep(400); await state(name);
    };
    await js(`game.mode="walk";game.man.set(5,0,3);game.manYaw=game.camYaw=Math.PI;game.camPitch=.15;1`); await Bun.sleep(600); await state("outside");
    await go("door", [[5, -.3]]); await go("ground floor", [[5, 1.4]]); await go("before stairs", [[4.3, 2.6], [4.3, 3.62]]);
    await go("stairs 1", [[6, 3.62]]); await go("upstairs", [[7.38, 3.62], [7.38, 2.5], [5.6, 2.2]]); await go("loggia", [[4, 1.7], [2, 1.7]]);
    await go("back in", [[4, 1.7], [4.3, 2.6], [4.3, 3.62]]); await go("stairs 2", [[6.2, 3.62]]); await go("roof", [[7.6, 3.62]]); await go("rear roof", [[7.75, 2.5], [5.2, 1.4]]);
    await go("terrace", [[4.2, 2.2], [2.9, 2.2], [2.8, 1.4]]); await go("down again", [[2.9, 2.2], [4.2, 2.2], [5.4, 2.4], [7.6, 2.6], [7.6, 3.62], [5.2, 3.62], [4.3, 3.62], [4.3, 2.6]]);
    for (const n of [1, 2, 3]) { const u = await js(`(()=>{const {renderer:r,scene:s,camera:c}=game.dev,p=game.parrot();c.position.set(p.x+${[3, -3, 0][n - 1]},p.y+${[.5, 0, -1.5][n - 1]},p.z+${[2.5, 2.5, 4][n - 1]});c.lookAt(p.x,p.y-.2,p.z);c.fov=45;c.updateProjectionMatrix();r.render(s,c);return r.domElement.toDataURL("image/png")})()`); await Bun.write(`/tmp/parrot-${n}.png`, Buffer.from(String(u).split(",")[1]!, "base64")); await Bun.sleep(700); }
} finally { chrome.kill(); }

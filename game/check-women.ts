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
    await Bun.sleep(500); await state("menu"); if (Bun.argv[2]) await js(`document.querySelector("#tracks [value=${Bun.argv[2]}]").click()`); await Bun.write("/tmp/menu.png", Buffer.from((await cdp("Page.captureScreenshot")).data, "base64")); const at: number[] = JSON.parse(await js(`(()=>{const r=document.getElementById("go").getBoundingClientRect();return JSON.stringify([r.x+r.width/2,r.y+r.height/2])})()`)); for (const type of ["mousePressed", "mouseReleased"]) await cdp("Input.dispatchMouseEvent", { type, x: at[0], y: at[1], button: "left", clickCount: 1 });   // a real click, or Chrome keeps the music silent
    const go = async (name: string, pts: number[][]) => {           // walks through points (Blender x, y) with the real walk code: aims the camera, holds W
        for (const [x, y] of pts) {
            await key("keyDown", "KeyW"); let ok = false;
            for (let i = 0; i < 80; i++) { const d = await js(`(()=>{const dx=${x}-game.man.x,dz=${-y!}-game.man.z;game.camYaw=Math.atan2(dx,dz);return Math.hypot(dx,dz)})()`); if (d < .22) { ok = true; break; } await Bun.sleep(50); }
            await key("keyUp", "KeyW"); if (!ok) console.log("STUCK before", x, y);
        }
        await Bun.sleep(400); await state(name);
    };
    await Bun.sleep(1500);
    // how far the dancers are from the beat of the music, in beats
    const off: number[] = []; for (let i = 0; i < 20; i++) { off.push(await js(`(()=>{const d=(game.music.currentTime-game.song().first)/game.song().beat-game.count;return Math.abs(d-Math.round(d))})()`)); await Bun.sleep(90); }
    console.log("off the beat, max", Math.max(...off).toFixed(3), "playing", await js("!game.music.paused"));
    const log = new Set<string>();
    for (const n of ["charmaine", "egland", "azaelle", "wergan", "violet", "woman", "cowboy", "stripes"]) for (let i = 0; i < 6; i++) {
        const u = await js(`(()=>{const {renderer:r,scene:s,camera:c}=game.dev,f=game.folk.find(f=>f.name==="${n}");game.folk.forEach(o=>o.group.visible=o===f);const d=3.4;c.near=1.9;c.position.set(f.x+Math.sin(f.yaw+.35)*d,f.y+1.35,f.z+Math.cos(f.yaw+.35)*d);c.lookAt(f.x,f.y+f.h*.5,f.z);c.fov=46;c.updateProjectionMatrix();f.dance&&f.dance(.03);r.render(s,c);return r.domElement.toDataURL("image/png")})()`);
        await Bun.write(`/tmp/w-${n}-${i}.png`, Buffer.from(String(u).split(",")[1]!, "base64")); await Bun.sleep(i === 2 ? 21000 / 3 : 450);
    }
    const a = await js("game.frames"); await Bun.sleep(2000); console.log("fps", ((await js("game.frames")) - a) / 2);
} finally { chrome.kill(); }

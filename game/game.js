// Fly the white bird over the desert, land anywhere, get off and walk. World: world.js
import DANCES from "./dances.json";
import { T, B, clamp, ease, $, renderer, scene, camera, sun, toSun, toon, part, rnd, loadModel, unpack } from "./world.js";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
const V = (x, y, z) => new T.Vector3(x, y, z), UP = V(0, 1, 0), mix = (a, b, k) => a.clone().lerp(b, k);
const near = (a, b, rate, dt) => a + (b - a) * (1 - Math.exp(-rate * dt)), wrap = a => Math.atan2(Math.sin(a), Math.cos(a));
const STAND = 1.02, LIMIT = 135, TOP = 48;

// Height maps: the highest surface in every cell (for flying), and only what is below 2 m (for walking under roofs)
const CELL = .3, N = 1000, HALF = N * CELL / 2, high = new Float32Array(N * N), low = new Float32Array(N * N);
const cell = (x, z) => { const i = Math.floor((x + HALF) / CELL), j = Math.floor((z + HALF) / CELL); return i < 0 || j < 0 || i >= N || j >= N ? -1 : j * N + i; };
function rasterize(mesh) {
    const p = mesh.geometry.attributes.position, ix = mesh.geometry.index, n = ix ? ix.count : p.count, a = V(), b = V(), c = V();
    const get = (v, k) => v.fromBufferAttribute(p, ix ? ix.getX(k) : k).applyMatrix4(mesh.matrixWorld);
    for (let k = 0; k < n; k += 3) {
        get(a, k); get(b, k + 1); get(c, k + 2);
        const m = Math.ceil(Math.max(a.distanceTo(b), b.distanceTo(c), c.distanceTo(a)) / (CELL * .7)) || 1;
        for (let i = 0; i <= m; i++) for (let j = 0; j <= m - i; j++) {
            const u = i / m, v = j / m, w = 1 - u - v, q = cell(a.x * w + b.x * u + c.x * v, a.z * w + b.z * u + c.z * v), y = a.y * w + b.y * u + c.y * v;
            if (q < 0) continue; if (y > high[q]) high[q] = y; if (y < 2 && y > low[q]) low[q] = y;
        }
    }
}
const at = (map, x, z) => { const q = cell(x, z); return q < 0 ? 0 : map[q]; };
function floor(map, x, z, r) { let h = at(map, x, z); for (let i = 0; i < 8; i++) h = Math.max(h, at(map, x + Math.cos(i * .785) * r, z + Math.sin(i * .785) * r)); return h; }

// Everything that never moves becomes a few big meshes, one per material: hundreds of draw calls less
const land = new T.Group();
function weld() {
    land.updateMatrixWorld(true); const groups = new Map();
    land.traverse(o => {
        if (!o.isMesh) return; const m = o.material, map = m.map ?? null, key = [m.type, m.color.getHexString(), m.side, map?.uuid, o.castShadow, o.receiveShadow].join();
        const c = o.geometry.clone().applyMatrix4(o.matrixWorld); if (!c.index) c.setIndex([...Array(c.attributes.position.count).keys()]); if (!c.attributes.normal) c.computeVertexNormals();
        for (const n of Object.keys(c.attributes)) if (n !== "position" && n !== "normal" && !(map && n === "uv")) c.deleteAttribute(n); c.morphAttributes = {};
        if (!groups.has(key)) groups.set(key, { o, list: [] }); groups.get(key).list.push(c);
    });
    for (const { o, list } of groups.values()) { const merged = mergeGeometries(list); if (!merged) throw new Error("weld"); const m = new T.Mesh(merged, o.material); m.castShadow = o.castShadow; m.receiveShadow = o.receiveShadow; scene.add(m); }
    land.removeFromParent();
}

// Rocks and arches out in the desert
const arches = [];
function mesa(x, z, w, h, color) {
    const g = new T.LatheGeometry([[w, -.5], [w * .86, h * .45], [w * .92, h * .55], [w * .74, h * .93], [w * .6, h], [0, h * 1.01]].map(p => new T.Vector2(...p)), 36);
    const p = g.attributes.position, s = rnd(0, 6); for (let i = 0; i < p.count; i++) { const a = Math.atan2(p.getZ(i), p.getX(i)), k = 1 + .1 * Math.sin(3 * a + s) + .06 * Math.sin(7 * a + s * 2); p.setX(i, p.getX(i) * k); p.setZ(i, p.getZ(i) * k); }
    g.computeVertexNormals(); const m = part(g, toon(color), .09, land); m.position.set(x, 0, z); m.updateMatrixWorld(true); rasterize(m);
}
function arch(x, z, yaw, R, r, color) {
    const g = new T.TorusGeometry(R, r, 14, 40, Math.PI), p = g.attributes.position;
    for (let i = 0; i < p.count; i++) p.setZ(i, p.getZ(i) * (1 + .15 * Math.sin(p.getX(i) * 1.3)));
    g.computeVertexNormals(); const m = part(g, toon(color), .09, land); m.position.set(x, -.3, z); m.rotation.y = yaw; arches.push({ x, z, yaw, R, r });
}
function archHit(p, pad) {                                    // a push away from the arch, or null
    for (const a of arches) {
        const dx = p.x - a.x, dz = p.z - a.z, c = Math.cos(a.yaw), s = Math.sin(a.yaw), lx = dx * c - dz * s, lz = dx * s + dz * c, ly = Math.max(0, p.y + .3);
        const d = Math.hypot(lx, ly) || 1, e = d - a.R, dist = Math.hypot(e, lz);
        if (dist < a.r + pad) { const nx = lx / d * e / dist, ny = ly / d * e / dist, nz = lz / dist; return V(nx * c + nz * s, ny, -nx * s + nz * c); }
    }
    return null;
}
const ARCH = [[46, -34, .6, 9, 2.2, "#eeb9a4"], [-52, 18, 1.4, 8, 2, "#d9a7c4"], [18, 62, -.3, 10, 2.4, "#f0c9a0"], [-30, -58, 2.4, 7.5, 1.8, "#c9a6d6"]];
const MESA = [[70, 20, 9, 22, "#e6a89a"], [84, 34, 6, 14, "#d99aa8"], [-78, -26, 10, 26, "#c79ac0"], [-66, -40, 5, 12, "#e6a89a"], [44, 92, 8, 17, "#efbf9c"], [-40, 78, 11, 20, "#d99aa8"], [-28, 66, 4, 9, "#efbf9c"], [30, -92, 10, 28, "#c79ac0"], [46, -82, 5, 13, "#e6a89a"], [-6, -74, 3.5, 11, "#efbf9c"], [100, -50, 9, 16, "#d99aa8"], [-104, 40, 9, 18, "#e6a89a"]];

// Rings: x, y, z, yaw of the axis
const RINGS = [...ARCH.map(([x, z, yaw, R, r]) => [x, Math.min(R * .45, (R - r - .3) / 2), z, yaw]), [-9, 3.2, 12, 1.2], [4, 5, -8.6, 1.57], [4, 14, -2, 1.2], [70, 27, 20, 0], [77.5, 8, 28, 2.4], [-34, 12, 67, 1], [39, 9, -85, 2.8], [2, 36, 8, 0]];
// Free room round each ring, for check-rings.ts: ring — the hoop itself, way — the straight flight 12 m before and after it
function ringRoom(list = RINGS) {
    const room = (x, y, z) => { let m = Math.min(9, y - at(high, x, z)); for (const a of arches) { const dx = x - a.x, dz = z - a.z, c = Math.cos(a.yaw), s = Math.sin(a.yaw); m = Math.min(m, Math.hypot(Math.hypot(dx * c - dz * s, Math.max(0, y + .3)) - a.R, dx * s + dz * c) - a.r); } return +m.toFixed(2); };
    return list.map(([x, y, z, yaw], i) => {
        let ring = 9, way = 9; const c = Math.cos(yaw), s = Math.sin(yaw);
        for (let k = 0; k < 48; k++) { const a = k * Math.PI / 24, u = Math.cos(a) * 2.46; ring = Math.min(ring, room(x + u * c, y + Math.sin(a) * 2.46, z - u * s)); }
        for (let d = -12; d <= 12; d += .5) way = Math.min(way, room(x + s * d, y - .6, z + c * d));
        return { i, x, y, z, yaw, ring, way };
    });
}
const rings = [], gold = toon("#ffc93c");
function placeRings() {
    rings.splice(0).forEach(r => r.removeFromParent());
    for (const [x, y, z, yaw] of RINGS) { const m = part(new T.TorusGeometry(2.3, .16, 10, 44), gold, .05); m.position.set(x, y, z); m.rotation.y = yaw; rings.push(m); }
}
let audio; function chime(all) {
    if (!soundOn) return;
    try {
        audio ??= new AudioContext();
        (all ? [523, 659, 784, 1047] : [784, 1175]).forEach((f, i) => { const o = audio.createOscillator(), g = audio.createGain(), t0 = audio.currentTime + i * .1; o.frequency.value = f; o.type = "triangle"; g.gain.setValueAtTime(.16, t0); g.gain.exponentialRampToValueAtTime(.001, t0 + .5); o.connect(g).connect(audio.destination); o.start(t0); o.stop(t0 + .5); });
    } catch { /* no sound is fine */ }
}

// Sound: the higher you are, the quieter the music and the louder the wind. All levels go through Web Audio, iPad ignores audio.volume
const bytes = n => Uint8Array.from(atob($(n + "-data").textContent), c => c.charCodeAt(0));
const music = new Audio(); music.loop = true; let soundOn = true, levels = null;
// The track is chosen on the start screen; beat is the length of one beat, first is the time of the first one, in seconds
const TRACKS = { reka: { beat: 60 / 90.01, first: .54 }, flight: { beat: 60 / 84.05, first: .154 } }; let song;
function pickTrack(n) { song = TRACKS[n]; URL.revokeObjectURL(music.src); music.src = URL.createObjectURL(new Blob([bytes(n)], { type: "audio/mp4" })); }
pickTrack(document.querySelector("#tracks :checked").value); $("tracks").onchange = e => pickTrack(e.target.value);
async function windLoop(n, gain) {
    const src = await audio.decodeAudioData(bytes(n).buffer), rate = src.sampleRate, d = src.getChannelData(0), cut = Math.round(rate * .1), fade = Math.round(rate * 1.5);
    const len = d.length - cut * 2 - fade, buf = audio.createBuffer(1, len, rate), o = buf.getChannelData(0);
    for (let i = 0; i < len; i++) { const k = i / fade; o[i] = k < 1 ? d[cut + i] * Math.sqrt(k) + d[cut + len + i] * Math.sqrt(1 - k) : d[cut + i]; }   // the tail melts into the start, no seam
    const s = audio.createBufferSource(); s.buffer = buf; s.loop = true; s.connect(gain); s.start();
}
function startSound() {
    if (levels) return; audio ??= new AudioContext();
    const gain = v => { const n = audio.createGain(); n.gain.value = v; n.connect(audio.destination); return n; };
    levels = { music: gain(1), wind: gain(0), desert: gain(0) }; audio.createMediaElementSource(music).connect(levels.music);
    for (const n of ["wind", "desert"]) windLoop(n, levels[n]).catch(e => console.warn(n, e.message));
}
function mixSound() {
    if (!levels) return; const y = g.mode === "walk" || g.mode === "off" ? g.man.y : g.pos.y - STAND, k = g.height = clamp(y / 30);
    for (const [n, v] of [["music", 1 - .85 * k], ["wind", Math.pow(k, .8)], ["desert", 1 - .7 * k]]) levels[n].gain.setTargetAtTime(v, audio.currentTime, .4);
}
function playSound() {
    $("sound").textContent = soundOn ? "Sound: on" : "Sound: off"; $("sound").setAttribute("aria-pressed", soundOn);
    if (soundOn && g.playing && !document.hidden) { startSound(); audio.resume(); music.play().catch(e => console.warn("music", e.message)); } else { music.pause(); audio?.suspend(); }
}
function toggleSound() { soundOn = !soundOn; playSound(); }
addEventListener("visibilitychange", playSound); $("sound").onclick = () => { toggleSound(); $("sound").blur(); };

// Input by key position, so the Russian layout works too
const keys = new Set(), on = (...c) => c.some(k => keys.has(k)); let tapE = false, tapSpace = false, drag = null, dragged = 0, dragId = null;
addEventListener("keydown", e => {
    if (e.metaKey || e.ctrlKey || e.altKey || !g.playing) return;
    if (/^(Arrow|Space|Key[WASDERM]|Shift)/.test(e.code)) e.preventDefault(); else return;
    if (!e.repeat) press(e.code); touch = false;
});
function press(c) { if (c === "KeyE") tapE = true; if (c === "Space") tapSpace = true; if (c === "KeyR" && g.playing) reset(); if (c === "KeyM" && g.playing) toggleSound(); keys.add(c); }

// Touch: a stick on the left, buttons on the right (they press the same keys), a finger anywhere else turns the camera
const TOUCH = navigator.maxTouchPoints > 0, stick = { x: 0, y: 0 }; let touch = TOUCH;
const right = () => clamp((on("ArrowRight", "KeyD") ? 1 : 0) - (on("ArrowLeft", "KeyA") ? 1 : 0) + stick.x, -1, 1), up = () => clamp((on("ArrowUp", "KeyW") ? 1 : 0) - (on("ArrowDown", "KeyS") ? 1 : 0) + stick.y, -1, 1);
{
    const base = $("stick"), knob = base.firstElementChild; let id = null;
    const move = e => {
        const r = base.getBoundingClientRect(), R = r.width / 2; let x = (e.clientX - r.left - R) / (R * .8), y = -(e.clientY - r.top - R) / (R * .8); const d = Math.hypot(x, y); if (d > 1) { x /= d; y /= d; }
        knob.style.translate = `${x * R * .6}px ${-y * R * .6}px`; const dead = v => Math.abs(v) < .15 ? 0 : Math.sign(v) * (Math.abs(v) - .15) / .85; stick.x = dead(x); stick.y = dead(y);
    };
    const free = () => { id = null; stick.x = stick.y = 0; knob.style.translate = "0 0"; };
    base.addEventListener("pointerdown", e => { if (id !== null) return; id = e.pointerId; base.setPointerCapture(id); touch = true; move(e); });
    base.addEventListener("pointermove", e => { if (e.pointerId === id) move(e); });
    for (const n of ["pointerup", "pointercancel", "lostpointercapture"]) base.addEventListener(n, e => { if (e.pointerId === id) free(); });
    addEventListener("blur", free);
    for (const b of document.querySelectorAll("#pad button,#again")) {
        b.addEventListener("pointerdown", e => { b.setPointerCapture(e.pointerId); touch = true; press(b.dataset.key); });
        for (const n of ["pointerup", "pointercancel", "lostpointercapture"]) b.addEventListener(n, () => keys.delete(b.dataset.key));
    }
    for (const n of ["contextmenu", "gesturestart", "dblclick"]) addEventListener(n, e => e.preventDefault(), { passive: false });
}
function buttons() {
    const show = TOUCH && g.playing; for (const n of ["stick", "pad", "again"]) $(n).hidden = !show; if (!show) return;
    const set = (n, text) => { const b = $(n); if (b.textContent !== text) b.textContent = text; if (b.hidden !== !text) { b.hidden = !text; if (!text) keys.delete(b.dataset.key); } };
    const near_ = g.mode === "walk" && g.man.distanceTo(g.pos) < 3.6;
    set("b-main", g.mode === "fly" ? "Faster" : g.mode === "stand" ? "Take off" : g.mode === "walk" ? "Jump" : "");
    set("b-slow", g.mode === "fly" ? "Land" : ""); set("b-e", g.mode === "stand" ? "Get off" : near_ ? "Get on" : "");
}
addEventListener("keyup", e => keys.delete(e.code)); addEventListener("blur", () => keys.clear());
const el = renderer.domElement;
el.addEventListener("pointerdown", e => { if (drag) return; dragId = e.pointerId; drag = [e.clientX, e.clientY]; el.setPointerCapture(e.pointerId); });
el.addEventListener("pointermove", e => { if (!drag || e.pointerId !== dragId) return; g.camYaw -= (e.clientX - drag[0]) * .006; g.camPitch = clamp(g.camPitch + (e.clientY - drag[1]) * .005, -.35, 1.2); drag = [e.clientX, e.clientY]; dragged = 1.2; });
for (const n of ["pointerup", "pointercancel"]) el.addEventListener(n, e => { if (e.pointerId === dragId) drag = null; });

const g = window.game = { ringRoom, playing: false, mode: "stand", pos: V(), yaw: 0, pitch: 0, bank: 0, turn: 0, speed: 0, power: 0, beat: 0, fold: 1, down: 1, phase: 0, camYaw: 0, camPitch: .22, camDist: 8, time: 0, got: 0, k: 0, man: V(), manYaw: 0, vy: 0, walk: 0, step: 0, air: false, note: "", noteT: 0 };
let bird, legs = [], puffs = [], rider, arrow;
function reset() {
    Object.assign(g, { mode: "stand", yaw: Math.PI / 2 + .1, pitch: 0, bank: 0, turn: 0, speed: 0, power: 0, fold: 1, down: 1, time: 0, got: 0, noteT: 0 });
    const p = B(-15, -11, 0); g.pos.set(p.x, floor(high, p.x, p.z, .5) + STAND, p.z); g.camYaw = g.yaw; g.camPitch = .22; placeRings();
}
const say = (s, t = 2.5) => { g.note = s; g.noteT = t; };
const fwd = () => V(Math.sin(g.yaw), 0, Math.cos(g.yaw)), left = () => V(Math.cos(g.yaw), 0, -Math.sin(g.yaw));
function puff(p) { puffs.forEach((m, i) => { const a = i / puffs.length * 6.283; m.userData = { t: 0, a, p: p.clone() }; }); }

function fly(dt) {
    const ix = -right(), iy = up();
    const fast = on("Space"), slow = on("ShiftLeft", "ShiftRight"); g.power = Math.max(0, g.power - dt);
    let want = ix * (slow ? 1.9 : 1.45);
    if (Math.hypot(g.pos.x, g.pos.z) > LIMIT) { const home = wrap(Math.atan2(-g.pos.x, -g.pos.z) - g.yaw); if (Math.abs(home) > .5) want = Math.sign(home) * 1.6; say("Nothing but desert out there, the bird turns back"); }
    g.turn = near(g.turn, want, 3.5, dt); g.yaw += g.turn * dt;
    let climb = g.power > 0 ? .5 : iy * .7; if (slow && iy <= 0) climb = -.3; if (g.pos.y > TOP) climb = Math.min(climb, -.1);
    g.pitch = near(g.pitch, climb, 2.8, dt); g.speed = near(g.speed, (slow ? 4.5 : fast ? 18 : 10) - g.pitch * 5, slow ? 2 : 1.3, dt);
    const next = g.pos.clone().addScaledVector(fwd(), Math.cos(g.pitch) * g.speed * dt); next.y += Math.sin(g.pitch) * g.speed * dt;
    const hit = archHit(next, .8), h = floor(high, next.x, next.z, .55) + STAND;
    if (hit) bump(hit, dt);
    else if (next.y < h) {
        if (h - g.pos.y < .9) {                                 // touched from above
            next.y = h; g.pos.copy(next);
            if (slow || iy < 0 || g.speed < 6) { g.mode = "stand"; g.speed = Math.min(g.speed, 5); puff(g.pos); } else g.pitch = Math.max(g.pitch, .08);
        } else {                                                // a wall: turn along the free side
            const away = V(); for (let i = 0; i < 16; i++) { const a = i * .3927, f = at(high, g.pos.x + Math.cos(a) * 1.6, g.pos.z + Math.sin(a) * 1.6) + STAND; if (f < g.pos.y) away.add(V(Math.cos(a), 0, Math.sin(a))); }
            if (away.lengthSq() < .01) away.copy(fwd()).negate(); bump(away.normalize(), dt);
        }
    } else g.pos.copy(next);
    g.bank = near(g.bank, -g.turn * .42, 5, dt);
}
function bump(n, dt) {
    if (g.speed > 6) puff(g.pos);
    g.speed = Math.max(3.5, g.speed * Math.exp(-6 * dt)); const f = V(n.x, 0, n.z);
    if (f.lengthSq() > .05) g.yaw += wrap(Math.atan2(f.x, f.z) - g.yaw) * (1 - Math.exp(-5 * dt));
    const p = g.pos.clone().addScaledVector(n, 5 * dt); p.y += 2.5 * dt;
    if (p.y >= floor(high, p.x, p.z, .4) + STAND) g.pos.copy(p); else g.pos.y += 5 * dt;
}
function stand(dt) {
    const ix = -right(); g.yaw += ix * 1.8 * dt; g.turn = 0;
    g.speed *= Math.exp(-4 * dt); const n = g.pos.clone().addScaledVector(fwd(), g.speed * dt), h = floor(high, n.x, n.z, .4) + STAND;
    if (h - g.pos.y < .5) { g.pos.x = n.x; g.pos.z = n.z; } else g.speed = 0;
    g.pos.y = near(g.pos.y, floor(high, g.pos.x, g.pos.z, .4) + STAND, 12, dt); g.pitch = near(g.pitch, 0, 8, dt); g.bank = near(g.bank, 0, 8, dt);
    if (tapSpace || on("ArrowUp", "KeyW")) { g.mode = "fly"; g.speed = 6; g.power = .9; g.pos.y += .1; puff(g.pos); }
    else if (tapE) {
        const spot = [1, -1].map(s => g.pos.clone().addScaledVector(left(), s * 1.25).addScaledVector(fwd(), .4)).find(p => { p.y = manFloor(p.x, p.z, g.pos.y - STAND); return Math.abs(p.y - (g.pos.y - STAND)) < .8; });
        if (spot) { g.mode = "off"; g.k = 0; g.man.copy(spot); g.manYaw = g.yaw; g.vy = 0; } else say("No room to get off here");
    }
}
// Inside the house (same numbers as "inside" in house.py; here y is Blender's y = -z). Places to stand: x0, x1, y0, y1, height at x0, height at x1
const FLOORS = [[4.42, 5.5, -.75, .8, .06, .06], [4.1, 7.2, .7, 2.95, .04, .04], [4.1, 4.5, 2.9, 3.95, .04, .04], [4.45, 7.5, 3.3, 3.95, .06, 3.6],
    [4.1, 7.2, .7, 2.95, 3.6, 3.6], [4.1, 4.5, 2.9, 3.95, 3.6, 3.6], [7.2, 7.55, 2.2, 3.95, 3.6, 3.6], [4.45, 7.6, 3.3, 3.95, 3.6, 7.65],
    [2.6, 4.15, 1.42, 1.98, 3.75, 3.6], [.75, 2.75, .65, 3.7, 3.75, 3.75], [7.3, 7.9, 2.85, 4.2, 7.65, 7.65], [2.65, 4.0, 1.95, 2.45, 7.2, 7.65],
    [3.75, 7.95, .2, 3.0, 7.65, 7.65], [.55, 3.05, .55, 4.0, 7.2, 7.2]];                                              // rear roof, terrace under the canopy
const THINGS = [[6.16, 7.08, .72, 2.58, .04], [5.7, 6.5, .4, 1.05, .04], [4.6, 6.45, .4, 1.3, 3.6], [1.6, 2.6, 2.15, 3.15, 7.2], [5.6, 6.9, .3, 1.1, 7.65], [3.75, 4.3, .2, .8, 7.65], [4.7, 5.3, .2, .75, 7.65]];                      // counter, stool, bed, tea table, people and pots on the roof
const AIR = [[4.15, 7.3, .65, 4.0, .15, 3.2], [4.1, 7.3, .65, 3.05, 3.75, 7.1], [7.2, 7.6, 2.15, 3.2, 3.75, 7.1], [4.5, 7.6, 3.1, 4.05, .1, 9], [3.95, 4.5, 3.05, 4.05, 3.7, 7.2], [4.25, 5.65, -.5, .6, .1, 3.1], [3, 4, 1.3, 2.1, 3.8, 5.8], [-.5, 3, .5, 3.85, 3.85, 6.7]];   // where the camera may be
const inHouse = (x, y) => x > 0 && x < 8.1 && y > 0 && y < 4.55, indoors = p => inHouse(p.x, -p.z) && p.y < 6.9;
function manFloor(x, z, h) {
    const y = -z; let best = -1;
    for (const [x0, x1, y0, y1, a, b] of FLOORS) { if (x < x0 || x > x1 || y < y0 || y > y1) continue; const f = a + (b - a) * (x - x0) / (x1 - x0); if (f < h + .45 && f > best) best = f; }
    if (h > 6.9 && best < h - 1.5) best = -1;                          // on the roof: the rooms below do not count
    if (best >= 0) {
        if (THINGS.some(t => x > t[0] && x < t[1] && y > t[2] && y < t[3] && Math.abs(t[4] - best) < .3)) return Infinity;
        return folk.some(f => Math.abs(f.y - best) < .6 && inHouse(f.x, -f.z) && Math.hypot(f.x - x, f.z - z) < .42) ? Infinity : best;
    }
    if (inHouse(x, y) && h < 6.9) return Infinity;                      // a wall
    return floor(h > 1.9 ? high : low, x, z, .22);
}
const wall = p => p.x > -.7 && p.x < 8.1 && -p.z > -.7 && -p.z < 5.3 && p.y > 8 && p.y < 9.4 ? false : inHouse(p.x, -p.z) && p.y < 7.3 ? !AIR.some(a => p.x > a[0] && p.x < a[1] && -p.z > a[2] && -p.z < a[3] && p.y > a[4] && p.y < a[5]) : at(high, p.x, p.z) > p.y - .2;
function walk(dt) {
    const ix = right(), iy = up();
    const go = ix || iy, want = g.camYaw - Math.atan2(ix, iy || 0), push = Math.hypot(stick.x, stick.y), v = !go ? 0 : on("ShiftLeft", "ShiftRight") || push > .9 ? 6.5 : push ? Math.max(1.2, push * 3.4) : 2.7; g.walk = near(g.walk, v, 10, dt);
    if (go) { g.manYaw += wrap(want - g.manYaw) * (1 - Math.exp(-10 * dt)); if (iy >= 0 && dragged <= 0) g.camYaw += wrap(g.manYaw - g.camYaw) * (1 - Math.exp(-1.1 * dt)); }
    const d = g.walk * dt, free = (x, z) => manFloor(x, z, g.man.y) - g.man.y < .45 && Math.hypot(x, z) < LIMIT + 8 && !archHit(V(x, g.man.y + 1, z), .3);
    const x = g.man.x + Math.sin(g.manYaw) * d, z = g.man.z + Math.cos(g.manYaw) * d;
    if (free(x, z)) { g.man.x = x; g.man.z = z; } else if (free(x, g.man.z)) g.man.x = x; else if (free(g.man.x, z)) g.man.z = z; else g.walk = 0;
    g.step += d; let h = manFloor(g.man.x, g.man.z, g.man.y); if (h === Infinity) h = g.man.y;
    if (tapSpace && !g.air) { g.vy = 5; g.air = true; }
    g.vy -= 13 * dt; g.man.y += g.vy * dt; if (g.man.y <= h) { g.man.y = h; g.vy = 0; g.air = false; } else if (g.man.y - h > .3) g.air = true; else if (g.vy <= 0) { g.man.y = h; g.vy = 0; g.air = false; }
    if (tapE) { if (g.man.distanceTo(g.pos) < 3.6) { g.mode = "on"; g.k = 1; } else say("The bird is too far, walk up to it"); }
}

// Characters from Meshy: toon colours plus an ink outline that follows the bones
const outline = w => { const m = new T.MeshBasicMaterial({ color: "#15101f", side: T.BackSide }); m.onBeforeCompile = s => { s.vertexShader = s.vertexShader.replace("#include <project_vertex>", `#include <project_vertex>\n
#ifdef USE_SKINNING
vec3 inkN = transformedNormal;
#else
vec3 inkN = -(normalMatrix * normal);   // three flips transformedNormal for back faces, so do we
#endif
mvPosition.xyz -= normalize(inkN) * ${w.toFixed(4)}; gl_Position = projectionMatrix * mvPosition;`); }; m.customProgramCacheKey = () => "ink" + w; return m; };
function dress(root, w) {
    const list = []; root.traverse(o => { if (o.isMesh) list.push(o); });
    for (const o of list) {
        o.material = toon("#ffffff", o.material.map); o.castShadow = o.receiveShadow = true; o.frustumCulled = false;
        const h = o.isSkinnedMesh ? new T.SkinnedMesh(o.geometry, outline(w)) : new T.Mesh(o.geometry, outline(w));
        h.position.copy(o.position); h.quaternion.copy(o.quaternion); h.scale.copy(o.scale); h.frustumCulled = false; if (o.isSkinnedMesh) h.bind(o.skeleton, o.bindMatrix); o.parent.add(h);
    }
    return root;
}
// Turns a bone by angles given in the model's own axes, starting from its rest pose
function joints(root, names) {
    root.updateMatrixWorld(true); const top = root.getWorldQuaternion(new T.Quaternion()).invert(), out = {};
    for (const n of names) { const b = root.getObjectByName(n), q0 = b.quaternion.clone(), p = top.clone().multiply(b.parent.getWorldQuaternion(new T.Quaternion())), pi = p.clone().invert(), e = new T.Euler(), q = new T.Quaternion();
        out[n] = (x, y, z, order = "YZX") => { b.quaternion.copy(pi).multiply(q.setFromEuler(e.set(x, y, z, order))).multiply(p).multiply(q0); }; }
    return out;
}
const SIZE = 3.4; let wing, cape;
function makeBird(model) {
    bird = new T.Group(); model.scale.setScalar(SIZE); wing = joints(model, ["wing1L", "wing2L", "wing3L", "wing1R", "wing2R", "wing3R", "neck"]); bird.add(dress(model, .022)); scene.add(bird); makeReins(model);
}
// Reins: a strap round the beak and one long rein from it through both hands; with nobody in the saddle it lies on the neck
const STRAP = 1.5, RP = 60, RS = 7; let reins;
function makeReins(model) {
    bird.updateMatrixWorld(true); const neck = model.getObjectByName("neck"), leather = toon("#7a4a2c"), v = V(), box = new T.Box3(); let skin;
    model.traverse(o => { if (o.isSkinnedMesh && !skin) skin = o; }); const p = skin.geometry.attributes.position;
    for (let i = 0; i < p.count; i++) { skin.getVertexPosition(i, v); bird.worldToLocal(v.applyMatrix4(skin.matrixWorld)); if (Math.abs(v.z - STRAP) < .1 && Math.abs(v.x) < .5) box.expandByPoint(v); }
    const c = box.getCenter(V()).setZ(STRAP), r = box.getSize(V()).multiplyScalar(.5), oval = new T.CatmullRomCurve3(Array.from({ length: 20 }, (_, i) => V(Math.cos(i * .31416) * (r.x + .012), Math.sin(i * .31416) * (r.y + .012), 0)), true);
    const strap = part(new T.TubeGeometry(oval, 40, .024, 7, true), leather, .012, bird); strap.position.copy(c);
    const ends = [1, -1].map(k => { const m = part(new T.SphereGeometry(.045, 12, 8), gold, .012, bird); m.position.set(c.x + k * (r.x + .03), c.y, c.z); return m; });
    bird.updateMatrixWorld(true); for (const m of [strap, ...ends]) neck.attach(m);
    const line = part(new T.TubeGeometry(new T.LineCurve3(V(), V(0, 0, 1)), RP, .02, RS), leather, .012, bird); line.frustumCulled = line.children[0].frustumCulled = false;
    reins = { ends, line, hands: null };
}
function poseReins() {
    if (!reins.hands) reins.hands = ["Left", "Right"].map(k => scene.getObjectByName(`mixamorig${k}HandMiddle1`));
    scene.updateMatrixWorld(true);
    const free = g.mode === "walk" ? 1 : g.mode === "off" || g.mode === "on" ? ease(0, .35, g.k) : 0, local = o => bird.worldToLocal(o.getWorldPosition(V()));
    const [a, d] = reins.ends.map(local), [b, c] = reins.hands.map((h, i) => local(h).lerp(V(i ? -.2 : .2, .5, .5), free)), pts = [], sag = .05 + .1 * free;
    const run = (p, q, n, drop) => { for (let i = 0; i < n; i++) { const u = i / n, m = mix(p, q, u); m.y -= Math.sin(Math.PI * u) * drop; pts.push(m); } };
    run(a, b, 22, sag); run(b, c, 16, .16 * (1 - free)); run(c, d, 22, sag); pts.push(d);
    const t = V(), n = V(), m = V(), e = V();
    for (const [mesh, r] of [[reins.line, .02], [reins.line.children[0], .029]]) {
        const { position, normal } = mesh.geometry.attributes;
        for (let i = 0; i <= RP; i++) {
            t.subVectors(pts[Math.min(RP, i + 1)], pts[Math.max(0, i - 1)]).normalize(); n.crossVectors(Math.abs(t.y) > .9 ? V(1, 0, 0) : UP, t).normalize(); m.crossVectors(t, n);
            for (let j = 0; j <= RS; j++) { const w = j / RS * 6.2832, k = i * (RS + 1) + j; e.copy(n).multiplyScalar(-Math.cos(w)).addScaledVector(m, Math.sin(w)); normal.setXYZ(k, e.x, e.y, e.z); position.setXYZ(k, pts[i].x + e.x * r, pts[i].y + e.y * r, pts[i].z + e.z * r); }
        }
        position.needsUpdate = normal.needsUpdate = true;
    }
}
function poseBird(dt) {
    const air = g.mode === "fly", slow = on("ShiftLeft", "ShiftRight"), low_ = air && g.pos.y - floor(high, g.pos.x, g.pos.z, .4) < 4 && (slow || g.pitch < -.1);
    g.fold = near(g.fold, air ? 0 : g.speed > 1 ? .2 : 1, air ? 9 : 3, dt); g.down = near(g.down, !air || low_ ? 1 : 0, 5, dt);
    g.beat = near(g.beat, !air ? 0 : on("Space") || g.power > 0 || slow ? 1 : .25 + clamp(g.pitch * 1.5), 4, dt); g.phase += dt * (4.5 + 6 * g.beat);
    const flap = Math.sin(g.phase), late = Math.sin(g.phase - .7), later = Math.sin(g.phase - 1.3), t = performance.now() / 1000, F = g.fold, a = (.1 + .5 * g.beat) * (1 - F);
    bird.position.copy(g.pos); bird.position.y += -flap * .13 * g.beat; bird.rotation.set(-g.pitch * .85 - (slow && air ? .25 : 0), g.yaw + (air ? 0 : Math.sin(t * 1.7) * .03), g.bank, "YXZ");
    for (const [k, s] of [["L", 1], ["R", -1]]) {
        wing["wing1" + k](-F * 1.0, s * F * 1.3, s * ((.1 + flap * a) * (1 - F) - F * .12)); wing["wing2" + k](0, s * F * .12, s * (late * a * .75 - .06 * (1 - F))); wing["wing3" + k](0, s * F * .1, s * (later * a * .6 - .05 * (1 - F)));
    }
    wing.neck(g.pitch * .35 + (air ? 0 : Math.sin(t * .9) * .05), g.turn * .16 + (air ? 0 : Math.sin(t * .53) * .22), 0);
    legs.forEach(l => { l.rotation.x = 1.45 * (1 - g.down) - bird.rotation.x * g.down; l.scale.y = .35 + .65 * g.down; });
    puffs.forEach((m, i) => { const u = m.userData; m.visible = !!u.p && u.t < 1; if (!m.visible) return; u.t += dt / .9; const r = .5 + 2 * Math.sqrt(u.t); m.position.set(u.p.x + Math.cos(u.a) * r, u.p.y - STAND + .15 + .3 * u.t, u.p.z + Math.sin(u.a) * r); m.scale.setScalar((.13 + .06 * (i % 3)) * Math.sin(Math.PI * clamp(u.t)) + .001); });
}
const SEAT = V(0, -.34, .02);                                   // where the rider's feet level is while his hips are in the saddle
function makeRider({ scene: model, animations }) {
    const man = new T.Group(); cape = joints(model, ["cape1", "cape2", "cape3"]); man.add(dress(model, .011)); scene.add(man); man.name = "hero";
    const mixer = new T.AnimationMixer(model), act = {}, w = { ride: 1, idle: 0, walking: 0, running: 0 }; let wind = 0;
    for (const n of Object.keys(w)) { act[n] = mixer.clipAction(animations.find(c => c.name === n)); act[n].play(); }
    return dt => {
        const k = g.mode === "walk" ? 1 : g.mode === "off" || g.mode === "on" ? ease(0, 1, g.k) : 0; bird.updateMatrixWorld(true);
        const seat = SEAT.clone().applyMatrix4(bird.matrixWorld), q = new T.Quaternion().setFromAxisAngle(UP, g.manYaw), v = g.mode === "walk" ? g.walk : 0;
        man.position.copy(seat).lerp(g.man, k); man.position.y += Math.sin(k * Math.PI) * .75; man.quaternion.copy(bird.quaternion).slerp(q, k);
        const go = clamp(v / 1.2), run = clamp((v - 3.2) / 1.6), aim = { ride: 1 - k, idle: k * (1 - go), walking: k * go * (1 - run), running: k * go * run }; let sum = 0;
        for (const n in w) { w[n] = near(w[n], aim[n], 12, dt); sum += w[n]; } for (const n in w) act[n].setEffectiveWeight(w[n] / sum);
        act.walking.setEffectiveTimeScale(g.air ? .15 : v / 1.55); act.running.setEffectiveTimeScale(g.air ? .15 : v / 4.6); mixer.update(dt);
        const t = performance.now() / 1000, speed = g.mode === "fly" ? g.speed : v; wind = near(wind, clamp(speed / 13), 3, dt);
        const wave = n => Math.sin(t * (2 + 7 * wind) - n * 1.1) * (.03 + .13 * wind), sit = .5 * (1 - k);
        cape.cape1(sit + wind * .75 + wave(0), 0, 0); cape.cape2(sit * .7 + wind * .25 + wave(1), 0, wave(2) * .3); cape.cape3(sit * .3 + wave(2) * 1.4, 0, 0);
    };
}
// The people of the house, from Meshy. Places come from house.py (models/spots.json): name, x, y, z, facing, old height
const TALL = { woman: 1.85, boy: 1.4, khaki: 2.1, seller: 1.85, pink: 2.5, horseman: 1.85, horse: 2.1, horse2: 2.1, horse3: 2.2, cowboy: 1.95, purple: 2.1, hooded: 2.1, beast: 1.35, traveller: 2.15, "roof-hood": 2.2, "roof-hood2": 2.5 };
const FILE = { pink: "pink-v2", horse2: "horse", horse3: "horse", "roof-hood2": "roof-hood", runner2: "runner" }, COAT = { horse2: [95, 160, 190], horse3: [250, 246, 246] }, LONG = /horse\d?$|beast|runner|car/, folk = [];
function repaint(map, [r, g, b], all) {                               // another coat for the pink horse; the dark saddle and bridle stay
    const i = map.image, c = document.createElement("canvas"); c.width = i.width; c.height = i.height; const x = c.getContext("2d"); x.drawImage(i, 0, 0);
    const d = x.getImageData(0, 0, c.width, c.height), p = d.data;
    for (let k = 0; k < p.length; k += 4) if (all || p[k] > 150 && p[k] - p[k + 1] > 22) { const l = all ? Math.min(1.05, Math.max(p[k], p[k + 1], p[k + 2]) / 150) : Math.min(1.1, p[k] / 235); p[k] = r * l; p[k + 1] = g * l; p[k + 2] = b * l; }
    x.putImageData(d, 0, 0); const t = map.clone(); t.source = new T.TextureSource(c); t.needsUpdate = true; return t;
}
function block(x, z, yaw, long, wide, top) {                     // makes a figure solid in the height maps
    for (let a = -long; a <= long; a += .15) for (let b = -wide; b <= wide; b += .15) {
        const q = cell(x + Math.sin(yaw) * a + Math.cos(yaw) * b, z + Math.cos(yaw) * a - Math.sin(yaw) * b); if (q < 0) continue;
        high[q] = Math.max(high[q], top); if (top < 3) low[q] = Math.max(low[q], Math.min(top, 1.99));
    }
}
async function makeFolk() {
    const spots = JSON.parse($("spots").textContent), models = {};
    for (const [name, x, y, z, yaw, tall] of spots) {
        if (DANCES[name]) {
            const { scene: root, animations } = await unpack(name + "-model"), box = new T.Box3().setFromObject(root, true), inner = new T.Group();
            inner.scale.setScalar(1 / (box.max.y - box.min.y)); inner.position.y = -box.min.y * inner.scale.y; inner.add(root); const holder = new T.Group(); holder.add(inner);   // one unit tall, feet at zero
            const f = { name, root: holder, bones: null, yaw, h: TALL[name] ?? tall, x, y: z, z: -y, t: 0, turn: 0 }; folk.push(f); makeDancer(f, animations); continue;
        }
        const file = FILE[name] ?? name, twin = name === "roof-hood2" || name === "runner2", model = twin ? (await unpack(file + "-model")).scene : (models[file] ??= (await unpack(file + "-model", file === "roof-hood" || file === "runner")).scene), h = TALL[name] ?? tall, root = !twin && LONG.test(name) && models[file + "used"] ? model.clone() : model; models[file + "used"] = true;
        const names = []; root.traverse(o => { if (o.isBone) names.push(o.name); }); const bones = names.length ? joints(root, names) : null;
        folk.push({ name, root, bones, yaw, h, x, y: z, z: -y, t: folk.length * 1.7, turn: 0 });
    }
    for (const f of folk) {
        if (COAT[f.name]) f.root.traverse(o => { if (o.isMesh) { o.material = o.material.clone(); o.material.map = repaint(o.material.map, COAT[f.name]); } });
    }
    for (const f of folk) if (f.name === "runner2") f.root.traverse(o => { if (o.isMesh) { o.material = o.material.clone(); o.material.map = repaint(o.material.map, [245, 155, 176], true); } });
    for (const f of folk) {
        const g_ = new T.Group(); f.root.scale.multiplyScalar(f.h); g_.add(dress(f.root, .011)); g_.position.set(f.x, f.y, f.z); g_.rotation.y = f.yaw; f.group = g_; scene.add(g_);
        if (f.name === "horseman") { g_.position.y += SADDLE[1]; g_.position.x += Math.sin(f.yaw) * SADDLE[0]; g_.position.z += Math.cos(f.yaw) * SADDLE[0]; block(f.x, f.z, f.yaw, .3, .3, 2.8); }
        else if (f.name === "car") block(f.x, f.z, f.yaw + Math.PI / 2, 2.1, .85, 1.6);
        else if (/runner/.test(f.name)) continue;
        else if (LONG.test(f.name)) block(f.x, f.z, f.yaw, f.h * .6, .3, f.h * .85); else block(f.x, f.z, f.yaw, .25, .25, f.y + f.h);
    }
}
const SADDLE = [-.1, .8];
// Everybody moves to the music: the beat comes from the chosen track. With the sound off the count goes on by itself
let count = 0;
function keepTime(dt) {
    count += dt / song.beat; if (!music.paused) { const d = (music.currentTime - song.first) / song.beat - count; count += (d - Math.round(d)) * (1 - Math.exp(-20 * dt)); }
    g.count = count;
}
// The women dance: a Meshy skeleton with two clips each, played by the beat of the music and swapped every 32 beats
function makeDancer(f, clips) {
    const mixer = new T.AnimationMixer(f.root), own = folk.indexOf(f) * 7 % 32;
    const acts = DANCES[f.name].map(d => { const c = clips.find(c => c.name === d.name), a = mixer.clipAction(c); a.play(); return { ...d, a, secs: c.duration, w: 0 }; });
    let first = true;
    f.dance = dt => {
        const now = Math.floor((count + own) / 32) & 1;
        acts.forEach((d, i) => { d.w = first ? +(i === now) : near(d.w, +(i === now), 4, dt); d.a.setEffectiveWeight(d.w); const u = (count + d.first) / d.beats; d.a.time = (u - Math.floor(u)) * d.secs; });
        first = false; mixer.update(0);
    };
}
function poseFolk(dt) {
    keepTime(dt);
    const who = g.mode === "fly" || g.mode === "stand" ? g.pos : g.man;
    const c = camera.position, look = camera.getWorldDirection(V());
    for (const f of folk) {
        const cx = f.x - c.x, cy = f.y - c.y, cz = f.z - c.z, away = Math.hypot(cx, cy, cz);   // figures out of the picture are not drawn
        f.group.visible = away < 14 || away < 95 && cx * look.x + cy * look.y + cz * look.z > away * .35; if (!f.group.visible) continue;
        const t = f.t += dt; 
        if (f.name === "pink") { f.group.rotation.z = Math.sin(t * 1.3) * .035; f.group.scale.y = 1 + Math.sin(t * 2.1) * .012; continue; }
        if (f.name === "car") continue;
        if (f.name === "worm") { f.group.rotation.z = Math.sin(t * 2.3) * .06; f.group.scale.y = 1 + Math.sin(t * 3.1) * .03; continue; }
        if (/runner/.test(f.name)) continue;
        if (f.dance) { f.dance(dt); continue; }
        if (!f.bones) { f.group.scale.y = 1 + Math.sin(t * 1.6) * .006; continue; }
        const dx = who.x - f.x, dz = who.z - f.z, to = wrap(Math.atan2(dx, dz) - f.yaw), close = Math.hypot(dx, dz) < 9 && Math.abs(to) < 1.9;
        f.turn = near(f.turn, close ? Math.max(-1, Math.min(1, to)) : Math.sin(t * .37) * .35, 3, dt);
        const breath = Math.sin(t * 1.5), b = f.bones, ride = f.name === "horseman" ? .3 : 1;
        b.spine(breath * .012, f.turn * .18, Math.sin(t * .6) * .018); b.head(.02 + Math.cos(count * Math.PI * 2) * .07, f.turn * .75, Math.sin(count * Math.PI) * .05);   // the men only nod to the beat
       
        for (const [k, s] of [["L", 1], ["R", -1]]) { b["arm" + k](Math.sin(t * .9 + s) * .05 * ride, 0, s * (.02 + breath * .015)); b["fore" + k](-.05 * ride + Math.sin(t * .7 + s) * .05 * ride, 0, 0); }
        if (f.name === "seller") { b.armR(-1.9 + Math.sin(t * 1.1) * .15, 0, -.25); b.foreR(-.5 + Math.sin(t * 4) * .22 * clamp(Math.sin(t * .5) * 3), 0, 0); }   // calls the customers
    }
}
// The dogs gallop round the house. The track is the smoothest free loop in the height map, found once at the start
let track;
function makeTrack() {
    const A = 160, R = 80, at_ = (a, r) => { const u = a / A * 6.28319, d = 7 + r * .3; return V(5.5 + Math.cos(u) * d * 1.2, 0, -1.5 + Math.sin(u) * d); };
    const open = p => floor(low, p.x, p.z, .55) < .3 && !inHouse(p.x, -p.z), wide = p => open(p) && floor(low, p.x, p.z, .85) < .3, ok = Array.from({ length: A }, (_, a) => Array.from({ length: R }, (_, r) => wide(at_(a, r))));
    let cost = Array(R).fill(0); const from = [];
    for (let s = 0; s < A * 3; s++) {
        const a = s % A, b = (s + 1) % A, next = Array(R).fill(1e9), prev = Array(R).fill(0);
        for (let r = 0; r < R; r++) if (ok[b][r]) for (let d = -3; d <= 3; d++) {
            const q = r + d; if (q < 0 || q >= R || !ok[a][q] || cost[q] >= 1e9 || !open(mix(at_(a, q), at_(b, r), .5))) continue;
            const c = cost[q] + d * d + r * .05; if (c < next[r]) { next[r] = c; prev[r] = q; }
        }
        from.push(prev); cost = next;
    }
    let r = cost.indexOf(Math.min(...cost)); if (cost[r] >= 1e9) return console.warn("dogs: no free way round the house");
    const rs = []; for (let s = A * 3 - 1; s >= A; s--) { if (s < A * 2) rs.unshift(r); r = from[s][r]; }
    let d = rs.map(r => r); for (let n = 0; n < 4; n++) d = d.map((v, i) => { const w = (d[(i + A - 1) % A] + v * 2 + d[(i + 1) % A]) / 4; return wide(at_(i + 1, w)) ? w : v; });
    track = new T.CatmullRomCurve3(d.map((v, i) => at_(i + 1, v)), true); track.arcLengthDivisions = 600; track.len = track.getLength(); g.track = { len: track.len, blocked: track.getSpacedPoints(400).filter(p => !open(p)).length };
}
const DOG = { runner: { lead: 0, pace: 7.4 }, runner2: { lead: 3.2, pace: 9.5 } };
function poseDogs(dt) {
    if (!track) return; g.run = (g.run ?? 0) + dt * 6.4;
    for (const f of folk) {
        const k = DOG[f.name]; if (!k) continue; const s = g.run - k.lead - Math.sin(g.run * .06) * k.lead * .35, u = ((s / track.len) % 1 + 1) % 1, p = track.getPointAt(u), q = track.getPointAt((u + .4 / track.len) % 1);
        f.dodge ??= V(); const push = V();                                 // round the rider and the bird
        for (const [o, r] of [[g.mode === "walk" ? g.man : g.pos, g.mode === "walk" ? 1.6 : 2.6]]) { const dx = p.x - o.x, dz = p.z - o.z, d = Math.hypot(dx, dz) || 1; if (o.y < 2 && d < r + 1) push.set(dx / d, 0, dz / d).multiplyScalar(Math.max(0, r + .4 - d)); }
        f.dodge.lerp(push, 1 - Math.exp(-6 * dt)); f.x = p.x + f.dodge.x; f.z = p.z + f.dodge.z;
        const yaw = Math.atan2(q.x - p.x, q.z - p.z); f.lean = near(f.lean ?? 0, clamp(wrap(yaw - f.yaw) / Math.max(dt, .001) * .12, -.3, .3), 5, dt); f.yaw = yaw;
        if (!f.group.visible) continue;
        const b = f.bones, w = g.run / 6.4 * k.pace * 1.35 + k.lead, swing = o => .5 - .5 * Math.cos(w + o), fold = o => Math.max(0, Math.sin(w + o)), bend = swing(0);
        b.chest(.2 * bend, 0, 0); b.hips(-.32 * bend, 0, 0); b.neck(-.15 * bend, 0, 0); b.head(-.05 - .1 * bend, 0, 0); b.tail(.15 + .25 * Math.sin(w), Math.sin(w * .5) * .15, 0); b.tip(.2 * Math.sin(w - .8), 0, 0);
        for (const [s_, o] of [["L", 0], ["R", -.45]]) {
            b["fore" + s_](.1 + 1.5 * swing(o), 0, 0); b["foreLow" + s_](1.5 * fold(o + Math.PI) + .15 * swing(o), 0, 0);
            b["hind" + s_](-1.45 * swing(o + .3), 0, 0); b["hindLow" + s_](1.2 * fold(o + .3), 0, 0);
        }
        f.ends ??= ["foreEndL", "foreEndR", "hindEndL", "hindEndR"].map(n => f.root.getObjectByName(n));
        f.group.position.set(f.x, 0, f.z); f.group.rotation.set(0, f.yaw, -f.lean, "YXZ"); f.group.updateMatrixWorld(true);
        const lowest = Math.min(...f.ends.map(e => e.getWorldPosition(push).y)); f.group.position.y = -lowest + .02 + f.h * .22 * (1 - bend) ** 2;
    }
}
// The robot parrot circles the house, flaps in bursts and trails its two rods
let parrot;
async function makeParrot() {
    const root = (await unpack("parrot-model")).scene, names = []; root.traverse(o => { if (o.isBone) names.push(o.name); });
    const bones = joints(root, names), group = new T.Group(); root.scale.multiplyScalar(2.2); root.position.y -= 1.2; group.add(dress(root, .014)); scene.add(group); parrot = { group, bones, t: 0, beat: 0, flap: 1 };
}
const parrotAt = t => V(4 + Math.cos(t) * (12.5 + Math.sin(t * 2.3)), 8.2 + Math.sin(t * 1.7) * 1.8, -2.2 + Math.sin(t) * (10 + Math.sin(t * 1.9)));
function poseParrot(dt) {
    const p = parrot, b = p.bones; p.t += dt * .42; const a = parrotAt(p.t), d = parrotAt(p.t + .02).sub(a);
    p.group.position.copy(a); p.group.rotation.set(-Math.atan2(d.y, Math.hypot(d.x, d.z)) * .7 + .25, Math.atan2(d.x, d.z), .28, "YXZ");
    p.flap = near(p.flap, d.y > 0 || Math.sin(p.t * 5) > .2 ? 1 : .15, 3, dt); p.beat += dt * (6 + 8 * p.flap);
    const w = Math.sin(p.beat) * (.15 + .6 * p.flap), v = Math.sin(p.beat - .9) * (.1 + .4 * p.flap);
    b.wing1L(0, 0, w); b.wing1R(0, 0, -w); b.wing2L(0, 0, v); b.wing2R(0, 0, -v);
    b.head(-.2, Math.sin(p.t * 3.1) * .5, Math.sin(p.t * 7) * .12);
    const sway = Math.sin(p.beat * .5) * .06; b.rodL(1.1 + sway, 0, 0); b.rodR(1.1 - sway, 0, 0);
}
const look = V(); let fov = 55;
function film(dt, snap) {
    const onFoot = g.mode === "walk" || g.mode === "off", goal = onFoot ? g.man.clone().setY(g.man.y + 1.3) : g.pos.clone().setY(g.pos.y + 1.1); dragged = Math.max(0, drag ? 1.2 : dragged - dt);
    if (!onFoot && !dragged) { g.camYaw += wrap(g.yaw - g.camYaw) * (1 - Math.exp(-2.6 * dt)); g.camPitch = near(g.camPitch, .22 - g.pitch * .45, 2, dt); }
    look.lerp(goal, snap ? 1 : 1 - Math.exp(-14 * dt));
    const back = V(-Math.sin(g.camYaw) * Math.cos(g.camPitch), Math.sin(g.camPitch), -Math.cos(g.camYaw) * Math.cos(g.camPitch)); const home = onFoot && indoors(g.man); let far = home ? 3.2 : onFoot ? 5 : 8.5; const full = far, min = home ? .2 : onFoot ? 1.4 : 2.6;
    for (let d = min; d < far; d += home ? .1 : .3) { const p = look.clone().addScaledVector(back, d); if ((onFoot ? wall(p) : at(high, p.x, p.z) > p.y - .2) || archHit(p, .5)) { far = Math.max(min, d - (home ? .2 : .3)); break; } }
    const clear = far; if (home) far = full;                          // indoors the camera stays back and the wall in front of it is cut away
    g.camDist = snap ? far : near(g.camDist, far, far < g.camDist ? 14 : 2.5, dt); camera.position.copy(look).addScaledVector(back, g.camDist); g.clear = clear; camera.near = home && clear < g.camDist ? Math.max(.1, g.camDist - clamp(clear, .6, 1.1)) : .1; camera.position.y = Math.max(.35, camera.position.y); camera.lookAt(look);
    fov = near(fov, (home ? 68 : 52) + clamp((g.speed - 9) / 9) * 14, 3, dt); camera.fov = fov; camera.updateProjectionMatrix();
    const s = onFoot ? g.man : g.pos, q = 2; sun.target.position.set(Math.round(s.x / q) * q, 0, Math.round(s.z / q) * q); sun.position.copy(toSun).multiplyScalar(60).add(sun.target.position); sun.target.updateMatrixWorld();
}
const clock = t => `${Math.floor(t / 60)}:${String(Math.floor(t % 60)).padStart(2, "0")}`, put = (id, s) => { if ($(id).textContent !== s) $(id).textContent = s; };
function goals(dt) {
    if (g.got < RINGS.length) g.time += dt; let best = null, bd = 1e9; const me = g.mode === "walk" ? g.man : g.pos;
    for (const r of rings) {
        if (!r.visible) continue; if (r.userData.t) { r.userData.t += dt; r.scale.setScalar(1 + r.userData.t * 1.5); r.rotation.y += dt * 9; if (r.userData.t > .45) r.visible = false; continue; }
        const d = r.position.distanceTo(me); if (d < 2.5) { r.userData.t = .001; g.got++; chime(g.got === RINGS.length); if (g.got === RINGS.length) say(`All rings collected in ${clock(g.time)}! Fly as long as you like${touch ? "" : ", R to start again"}`, 12); } else if (d < bd) { bd = d; best = r; }
    }
    arrow.visible = !!best && g.mode !== "walk" && bd > 9; if (arrow.visible) { arrow.position.copy(g.pos).add(V(0, 2.9, 0)); arrow.quaternion.setFromUnitVectors(UP, best.position.clone().sub(arrow.position).normalize()); }
    put("score", `Rings ${g.got} of ${RINGS.length} · ${clock(g.time)}`); g.noteT -= dt;
    put("hint", g.noteT > 0 ? g.note : touch ? (g.time > 25 ? "" : g.mode === "fly" ? "Stick: fly · drag the screen: look around" : g.mode === "walk" ? "Stick: walk, push to the edge to run" : "") : g.mode === "stand" ? "Space: take off · E: get off" : g.mode === "walk" ? (g.man.distanceTo(g.pos) < 3.6 ? "E: get on the bird" : "Arrows: walk · Shift: run · Space: jump") : g.time < 25 ? "Arrows: fly · Space: faster · Shift: land" : "");
    $("hint").hidden = !$("hint").textContent;
}
function step(dt) {
    if (g.playing) {
        if (g.mode === "fly") fly(dt); else if (g.mode === "stand") stand(dt); else if (g.mode === "walk") walk(dt);
        else { g.k += (g.mode === "off" ? dt : -dt) / .9; if (g.k >= 1 && g.mode === "off") { g.mode = "walk"; g.walk = 0; g.air = false; } if (g.k <= 0 && g.mode === "on") { g.mode = "stand"; g.speed = 0; } }
        goals(dt); mixSound();
    }
    tapE = tapSpace = false; buttons(); poseBird(dt); rider(dt); poseReins(); poseFolk(dt); poseDogs(dt); poseParrot(dt); film(dt);
}
if (TOUCH) { renderer.setPixelRatio(Math.min(devicePixelRatio, 1.5)); sun.shadow.mapSize.set(2048, 2048); }   // a tablet has less power
function size() { renderer.setSize(innerWidth, innerHeight); camera.aspect = innerWidth / innerHeight; } addEventListener("resize", size); size();
let last = 0; function tick(now) { const dt = Math.min(.05, (now - last) / 1000 || 0); last = now; g.frames = (g.frames ?? 0) + 1; step(dt); renderer.render(scene, camera); requestAnimationFrame(tick); }

async function start() {
    const root = await loadModel(); scene.add(root); root.updateMatrixWorld(true); root.getObjectByName("bird").removeFromParent();
    const box = new T.Box3();
    root.traverse(o => { if (!o.isMesh || o.material.side === T.BackSide || o.material.name === "ink") return; box.setFromObject(o); const w = box.max.x - box.min.x; if (w > 40 || (box.min.y > 4 && box.max.x < -.9 && w < 3)) return; rasterize(o); });   // not the ground, not the kite
    makeBird((await unpack("bird-model")).scene); rider = makeRider(await unpack("rider-model"));
    const orange = toon("#f0a03c");
    for (const s of [-1, 1]) {
        const l = new T.Group(); l.position.set(s * .24, -.38, -.15); bird.add(l); legs.push(l); const c = new T.CylinderGeometry(.045, .04, .62, 10); c.translate(0, -.31, 0); part(c, orange, .018, l);
        for (const a of [-.5, 0, .5]) { const f = new T.CapsuleGeometry(.035, .26, 4, 8); f.rotateX(Math.PI / 2); f.translate(0, -.6, .14); f.rotateY(a); part(f, orange, .016, l); }
    }
    for (let i = 0; i < 12; i++) { const m = part(new T.SphereGeometry(1, 14, 10), new T.MeshBasicMaterial({ color: "#fff4f2", transparent: true, opacity: .8 }), 0); m.castShadow = false; puffs.push(m); }
    MESA.forEach(m => mesa(...m)); ARCH.forEach(a => arch(...a));
    for (let i = 0; i < 260; i++) { const a = rnd(0, 6.283), d = rnd(30, 135), s = rnd(.12, .6), m = part(new T.SphereGeometry(s, 12, 8), toon(["#f7e6e6", "#e6b8b8", "#b9c0dc"][i % 3]), .025, land); m.position.set(Math.cos(a) * d, 0, Math.sin(a) * d); m.scale.y = .7; }
    await makeFolk(); makeTrack(); await makeParrot(); land.add(root); weld();
    arrow = part(new T.ConeGeometry(.16, .6, 12), gold, .025); arrow.castShadow = false;
    Object.assign(sun.shadow.camera, { left: -38, right: 38, top: 38, bottom: -38, far: 140 }); sun.shadow.camera.updateProjectionMatrix();
    reset(); poseBird(.01); film(0, true); $("go").disabled = false; $("go").textContent = "Fly"; requestAnimationFrame(tick);
    $("go").onclick = () => { $("menu").hidden = true; $("score").hidden = $("hint").hidden = false; g.playing = true; $("sound").hidden = false; try { playSound(); } catch (e) { console.warn("sound", e.message); } keys.clear(); $("go").blur(); window.focus(); };
}
g.dev = { renderer, sun, step, scene, camera };
g.info = () => ({ calls: renderer.info.render.calls, tris: renderer.info.render.triangles });
g.folk = folk; g.parrot = () => parrot.group.position; g.music = music; g.song = () => song; g.mix = () => levels && { ctx: audio.state, height: +g.height.toFixed(2), music: +levels.music.gain.value.toFixed(2), wind: +levels.wind.gain.value.toFixed(2), desert: +levels.desert.gain.value.toFixed(2) };
g.low = (x, z, r = 0) => floor(low, x, z, r); g.floor = (x, z) => floor(high, x, z, 0);
start().catch(e => { $("go").textContent = "Could not start: " + e.message; console.error(e); });

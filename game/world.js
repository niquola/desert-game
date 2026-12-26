// The shared world: renderer, light, sky, toon materials and the model. Model: ../house.glb (Blender z-up -> three y-up).
import * as T from "three";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import { MeshoptDecoder } from "three/examples/jsm/libs/meshopt_decoder.module.js";

const B = (x, y, z) => new T.Vector3(x, z, -y);              // Blender coordinates -> three
const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const ease = (a, b, x) => { x = clamp((x - a) / (b - a)); return x * x * (3 - 2 * x); };
const $ = id => document.getElementById(id);

const renderer = new T.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
renderer.shadowMap.enabled = true; renderer.shadowMap.type = T.BasicShadowMap;
document.body.prepend(renderer.domElement);
const scene = new T.Scene(), camera = new T.PerspectiveCamera(42, 1, .1, 1500);

// Two flat tones: full light gives the colour itself, shadow gives it times a blue-violet tint.
const tint = [.45, .52, .8];
scene.add(new T.AmbientLight(new T.Color(...tint), Math.PI));
const sun = new T.DirectionalLight(new T.Color(...tint.map(c => 1 - c)), Math.PI);
const toSun = B(.58 - .12, -.815 - .087, .85);
sun.target.position.set(3, 0, 0); sun.position.copy(toSun).multiplyScalar(45).add(sun.target.position);
sun.castShadow = true; sun.shadow.mapSize.set(4096, 4096); sun.shadow.bias = -.0006; sun.shadow.normalBias = .04;
Object.assign(sun.shadow.camera, { left: -26, right: 26, top: 26, bottom: -26, near: 1, far: 110 });
scene.add(sun, sun.target);
const steps = new T.DataTexture(new Uint8Array([0, 0, 0, 255, 0, 0, 0, 255, 255, 255, 255, 255, 255, 255, 255, 255]), 4, 1);
steps.minFilter = steps.magFilter = T.NearestFilter; steps.needsUpdate = true;
const toon = (color, map) => new T.MeshToonMaterial({ color, map: map ?? null, gradientMap: steps, side: T.DoubleSide });
const INK = new T.MeshBasicMaterial({ color: "#15101f" }), HULL = new T.MeshBasicMaterial({ color: "#15101f", side: T.BackSide });
function part(geo, mat, line = .03, parent = scene) {
    const m = new T.Mesh(geo, mat); m.castShadow = m.receiveShadow = true;
    if (line) {
        const g = geo.clone(), p = g.attributes.position, n = g.attributes.normal;
        for (let i = 0; i < p.count; i++) p.setXYZ(i, p.getX(i) + n.getX(i) * line, p.getY(i) + n.getY(i) * line, p.getZ(i) + n.getZ(i) * line);
        m.add(new T.Mesh(g, HULL));
    }
    parent.add(m); return m;
}

// Sky, hills and clouds
const sky = new T.Mesh(new T.SphereGeometry(900, 32, 24), new T.ShaderMaterial({
    side: T.BackSide, depthWrite: false,
    vertexShader: "varying float h; void main(){ h = normalize(position).y; gl_Position = projectionMatrix*modelViewMatrix*vec4(position,1.); }",
    fragmentShader: "varying float h; void main(){ vec3 a=vec3(.79,.945,.945), b=vec3(.56,.89,.94), c=vec3(.37,.80,.92); float t=clamp(h/.55,0.,1.); gl_FragColor=vec4(t<.35?mix(a,b,t/.35):mix(b,c,(t-.35)/.65),1.); }",
}));
scene.add(sky);
const far = new T.Mesh(new T.CircleGeometry(700, 64), toon("#f4d8dc")); far.rotation.x = -Math.PI / 2; far.position.y = -.09; scene.add(far);
let seed = 7; const rnd = (a, b) => { seed = (seed * 16807) % 2147483647; return a + (b - a) * seed / 2147483647; };
const flat = c => new T.MeshBasicMaterial({ color: c });
for (let i = 0; i < 60; i++) {
    const a = i / 60 * Math.PI * 2, d = rnd(330, 400), m = new T.Mesh(new T.SphereGeometry(1, 24, 12), flat(["#8a86c4", "#c79ac0", "#6f7fbe"][i % 3]));
    m.position.set(Math.cos(a) * d, 0, Math.sin(a) * d); m.scale.set(12, rnd(4, 9), rnd(30, 55)); m.rotation.y = -a; scene.add(m);
}
const clouds = new T.Group(); scene.add(clouds);
for (const [az, el, s] of [[-.05, 58, 1.25], [.95, 70, 1], [2.1, 62, 1.2], [3.2, 75, .9], [4.1, 60, 1.1], [5.2, 72, 1]]) {
    const g = new T.Group(), d = 300; g.position.set(Math.cos(az) * d, el, Math.sin(az) * d); g.scale.setScalar(s); g.rotation.y = -az + Math.PI / 2;
    const balls = [[-26, 0, 9], [-14, 4, 13], [-3, 12, 15], [10, 7, 15], [22, 3, 12], [33, -1, 8], [3, 0, 12]];
    for (const [x, y, r] of balls) { const h = new T.Mesh(new T.SphereGeometry(r + .5, 32, 20), HULL); h.position.set(x, y, 0); g.add(h); }
    for (const [x, y, r] of balls) { const w = new T.Mesh(new T.SphereGeometry(r, 32, 20), flat("#fffdff")); w.position.set(x, y, 0); g.add(w); }
    const strip = new T.Mesh(new T.SphereGeometry(1, 32, 12), flat("#f3d3e6")); strip.scale.set(52, 1.6, 5); strip.position.y = -15; g.add(strip); clouds.add(g);
}

// A gzipped glb kept as base64 text in <script id=...>
async function unpack(id, keep) {
    const raw = Uint8Array.from(atob($(id).textContent.trim()), c => c.charCodeAt(0)); if (!keep) $(id).remove();
    const glb = await new Response(new Blob([raw]).stream().pipeThrough(new DecompressionStream("gzip"))).arrayBuffer();
    return new GLTFLoader().setMeshoptDecoder(MeshoptDecoder).parseAsync(glb, "");
}
// Packed files keep numbers as small integers; geometry we transform ourselves needs plain floats
function floats(geo) {
    for (const [n, a] of Object.entries(geo.attributes)) {
        if (a.array instanceof Float32Array && !a.isInterleavedBufferAttribute) continue;
        const f = new Float32Array(a.count * a.itemSize); for (let i = 0; i < a.count; i++) for (let k = 0; k < a.itemSize; k++) f[i * a.itemSize + k] = a.getComponent(i, k);
        geo.setAttribute(n, new T.BufferAttribute(f, a.itemSize));
    }
}
async function loadModel() {
    const { scene: root } = await unpack("model");
    root.traverse(o => { if (o.isMesh) floats(o.geometry); });
    const cache = new Map();
    root.traverse(o => {
        if (!o.isMesh) return;
        const m = o.material, ink = /^ink/.test(m.name) || m.name === "c15101f";
        const cloth = /^c(aeb2cc|fff3e6|fbeec2|fff6d8|f6dca0|e9b04a)/.test(m.name);   // one-sided sheets: flat colour, no shading
        if (!cache.has(m)) cache.set(m, ink ? INK : cloth ? new T.MeshBasicMaterial({ color: m.color, side: T.DoubleSide }) : toon(m.color, m.map));
        o.material = cache.get(m); o.castShadow = !ink; o.receiveShadow = !ink;
    });
    return root;
}
export { T, B, clamp, ease, $, renderer, scene, camera, sun, toSun, toon, part, flat, rnd, clouds, loadModel, unpack };

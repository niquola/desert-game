// bun build.ts -> game.html: three.js, the game code, models and sound in one file, no network needed
const dir = import.meta.dir;
const name = "game";
const out = await Bun.build({ entrypoints: [`${dir}/${name}.js`], minify: true, target: "browser" });
if (!out.success) throw new Error(out.logs.join("\n"));
const js = (await out.outputs[0]!.text()).replaceAll("</script", "<\\/script");
const pack = async (f: string) => Buffer.from(Bun.gzipSync(await Bun.file(`${dir}/${f}`).bytes(), { level: 9 })).toString("base64");
const CROWD = ["woman", "boy", "seller", "pink-v2", "cowboy", "horseman", "horse", "hooded", "purple", "khaki", "traveller", "beast", "car", "redhead", "stripes", "bluebald", "worm", "terrace-man", "violet", "roof-hood", "beast-lying", "runner", "arzak", "xing", "joansson", "ettom", "kimorg", "ark", "domyo", "karmel", "azaelle", "wergan", "egland", "charmaine", "parrot"];
const model = await pack("pack/house-cast.glb");
const more = (await Promise.all(["bird", "rider", ...CROWD.map(n => `crowd/${n}`)].map(async n => `<script id="${n.replace("crowd/", "")}-model" type="text/plain">${await pack(`pack/${n}.glb`)}</script>`))).join("\n") + `<script id="spots" type="application/json">${await Bun.file(`${dir}/../models/spots.json`).text()}</script>` + (await Promise.all(["reka", "flight", "wind", "desert"].map(async n => `<script id="${n}-data" type="text/plain">${Buffer.from(await Bun.file(`${dir}/pack/${n}.m4a`).bytes()).toString("base64")}</script>`))).join("");
const page = (await Bun.file(`${dir}/game.tpl.html`).text()).replace("%MODEL%", () => model).replace("%MORE%", () => more).replace("%JS%", () => js);
await Bun.write(`${dir}/game.html`, page); console.log((page.length / 1e6).toFixed(1), "MB");

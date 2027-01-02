// The moving 3D scene on the first screen: one budget, printed like a bundle of notes, cut into the app's own plan for the sunscreen example.
// Width is money. Height is the views expected. Rebuild with the command in hero/README.md.
import { WebGLRenderer, Scene, PerspectiveCamera, Mesh, BoxGeometry, PlaneGeometry, MeshStandardMaterial, MeshBasicMaterial, ShadowMaterial, CanvasTexture, DirectionalLight, HemisphereLight, Group, PCFShadowMap, SRGBColorSpace } from "three";

// name, colour, money and views at ₹10 lakh, money and views at ₹6 lakh. hold is money kept back until a trial post reports
const PLAN = [["#b4bffb", 240000, 649, 120000, 325], ["#f2bcd9", 36000, 95, 36000, 95], ["#f2bcd9", 12000, 63, 12000, 63], ["hold", 12000, 0, 12000, 0], ["#f2bcd9", 240000, 389, 120000, 195], ["#f2bcd9", 15000, 22, 15000, 22], ["#d8c6fb", 240000, 332, 120000, 166], ["#b4bffb", 120000, 132, 120000, 132], ["#d8c6fb", 36000, 37, 36000, 37], ["#d8c6fb", 36000, 35, 0, 0], ["#b4bffb", 10000, 7.4, 5000, 3.7]];
const UNIT = 6.2 / 1e6, DEEP = 2.5, THICK = .46, GAP = .13, TALL = 2.5 / 649, SUM = PLAN.reduce((a, r) => a + r[1], 0);
const inr = n => "₹" + n.toLocaleString("en-IN"), ease = t => t < .5 ? 4 * t ** 3 : 1 - (-2 * t + 2) ** 3 / 2, clamp = t => Math.min(1, Math.max(0, t));

function paint(w, h, draw) { const c = document.createElement("canvas"); c.width = w; c.height = h; draw(c.getContext("2d"), w, h); const t = new CanvasTexture(c); t.colorSpace = SRGBColorSpace; t.anisotropy = 8; return t; }
// banknote engraving: waves that cross each other, like the pattern printed on money
function engrave(g, w, h, ink) {
  g.strokeStyle = ink; g.lineWidth = Math.max(1, h / 420); const cx = w * .5, cy = h * .5;
  for (let k = 0; k < 22; k++) { g.beginPath(); for (let x = 0; x <= w; x += 6) { const y = cy + (h * .40) * Math.sin(x / w * Math.PI * 9 + k * .285) * Math.cos(k / 22 * Math.PI); x ? g.lineTo(x, y) : g.moveTo(x, y); } g.stroke(); }
  for (let k = 0; k < 26; k++) { g.beginPath(); for (let i = 0; i <= 240; i++) { const t = i / 120 * Math.PI, r = h * (.27 + .12 * Math.sin(10 * t + k * Math.PI / 13) * Math.cos(k * Math.PI / 13)); const x = cx + r * 1.5 * Math.cos(t), y = cy + r * Math.sin(t); i ? g.lineTo(x, y) : g.moveTo(x, y); } g.stroke(); }
}
const type = (g, text, x, y, size, color) => { g.fillStyle = color; g.font = `700 ${size}px Anek, sans-serif`; g.textAlign = "center"; g.textBaseline = "middle"; g.fillText(text, x, y + size * .06); };

export async function mount(canvas, { still = null, onbeat = () => {} } = {}) {
  await document.fonts.load("700 80px Anek");
  const gl = new WebGLRenderer({ canvas, alpha: true, antialias: true, powerPreference: "low-power", preserveDrawingBuffer: still !== null });
  gl.shadowMap.enabled = true; gl.shadowMap.type = PCFShadowMap;
  const scene = new Scene(), cam = new PerspectiveCamera(27, 1, .1, 60), all = new Group(); scene.add(all);
  scene.add(new HemisphereLight("#ffffff", "#5a55b8", 1.55)); const sun = new DirectionalLight("#fff6ea", 2.1); sun.position.set(-4.5, 8.5, -2.2); sun.castShadow = true; sun.shadow.mapSize.set(1024, 1024); sun.shadow.radius = 6; sun.shadow.normalBias = .02; Object.assign(sun.shadow.camera, { left: -6, right: 6, top: 6, bottom: -6 }); scene.add(sun); const fill = new DirectionalLight("#ffffff", 1.5); fill.position.set(1.5, 3, 9); scene.add(fill);
  const floor = new Mesh(new PlaneGeometry(40, 40), new ShadowMaterial({ color: "#0b0830", opacity: .62 })); floor.rotation.x = -Math.PI / 2; floor.receiveShadow = true; scene.add(floor);

  const whole = paint(2048, 826, (g, w, h) => { g.fillStyle = "#eef0ff"; g.fillRect(0, 0, w, h); engrave(g, w, h, "#8f96e6"); g.strokeStyle = "#4b46a8"; g.lineWidth = 7; g.strokeRect(30, 30, w - 60, h - 60); g.fillStyle = "#eef0ffdd"; g.fillRect(w / 2 - 500, h / 2 - 120, 1000, 240); type(g, inr(1000000), w / 2, h / 2, 250, "#2f2a7d"); });
  const sheets = paint(8, 128, (g, w, h) => { g.fillStyle = "#fff"; g.fillRect(0, 0, w, h); for (let y = 0; y < h; y += 5) { g.fillStyle = y % 15 ? "#cfd2ea" : "#aeb2d8"; g.fillRect(0, y, w, 1.6); } });
  const face = (hue, money, wide) => paint(Math.max(32, Math.round(wide * 300)), 750, (g, w, h) => {
    if (hue === "hold") { g.fillStyle = "#fff0c2"; g.fillRect(0, 0, w, h); g.strokeStyle = "#f3b61f"; g.lineWidth = 16; for (let y = -w; y < h + w; y += 38) { g.beginPath(); g.moveTo(0, y + w); g.lineTo(w, y); g.stroke(); } return; }
    g.fillStyle = hue; g.fillRect(0, 0, w, h); g.globalAlpha = .34; if (w > 60) engrave(g, w, h, "#4b46a8"); g.globalAlpha = 1; const clear = (x, y, cw, ch) => { g.fillStyle = hue; g.filter = "blur(14px)"; g.fillRect(x - cw / 2, y - ch / 2, cw, ch); g.filter = "none"; };
    if (w < 110) return; if (w > 300) { clear(w / 2, h / 2, w * .96, 130); type(g, inr(money), w / 2, h / 2, 96, "#1a1840"); } else { g.translate(w / 2, h / 2); g.rotate(-Math.PI / 2); clear(0, 0, 440, 120); type(g, inr(money), 0, 0, 104, "#1a1840"); } });
  const tag = (k, wide) => paint(wide ? 560 : 300, 110, (g, w, h) => type(g, k >= 100 ? k + (wide ? "K views" : "K") : "", w / 2, h / 2, 100, "#0f0c3a"));
  const box = new BoxGeometry(1, 1, 1), flat = new PlaneGeometry(1, 1), teal = new MeshStandardMaterial({ color: "#2fc4b7", roughness: .55 });
  let run = 0;
  const S = PLAN.map(([hue, m1, v1, m2, v2]) => {
    const g = new Group(), edge = new MeshStandardMaterial({ color: hue === "hold" ? "#ffdf8a" : hue, map: sheets, roughness: .85 }), pad = new Mesh(box, edge), post = new Mesh(box, teal); pad.castShadow = pad.receiveShadow = post.castShadow = post.receiveShadow = true;
    const top = map => { const m = new Mesh(flat, new MeshStandardMaterial({ map, transparent: true, roughness: .8 })); m.rotation.x = -Math.PI / 2; m.receiveShadow = true; g.add(m); return m; };
    const cut = new CanvasTexture(whole.image); cut.colorSpace = SRGBColorSpace; cut.anisotropy = 8; cut.repeat.x = m1 / SUM; cut.offset.x = run / SUM; run += m1;
    const tops = [top(cut), top(face(hue, m1, m1 * UNIT)), top(face(hue, m2, Math.max(.1, m2 * UNIT)))];
    const tags = [[v1, m1], [v2, m2]].map(([v, m]) => [v, m > 2e5]).map(([v, wide]) => { const m = new Mesh(flat, new MeshBasicMaterial({ map: tag(v, wide), transparent: true })); m.userData.w = wide ? 1.3 : .7; g.add(m); return m; });
    g.add(pad, post); all.add(g); return { g, pad, post, tops, tags, m1, m2, v1, v2 };
  });
  // the four moments. Each gives a slice its width, height and the gap beside it
  const beat = [s => [s.m1, 0, 0], s => [s.m1, 0, GAP], s => [s.m1, s.v1, GAP], s => [s.m2, s.v2, s.m2 ? GAP : 0]];
  function pose(from, to, t) {
    let x = 0; const got = S.map((s, i) => { const k = ease(clamp(t * 1.7 - i / S.length * .7)), a = beat[from](s), b = beat[to](s); return [...a.map((v, j) => v + (b[j] - v) * k), k]; });
    const total = got.reduce((a, [m, , gap]) => a + m * UNIT + gap, 0) - GAP * (from || to ? 1 : 0); x = -total / 2;
    S.forEach((s, i) => {
      const [m, v, gap, k] = got[i], w = Math.max(.001, m * UNIT), h = v * TALL, mix = n => (from === n ? 1 - k : 0) + (to === n ? k : 0); s.g.visible = m > 400; s.g.position.x = x + w / 2; x += w + gap;
      s.pad.scale.set(w, THICK, DEEP); s.pad.position.y = h + THICK / 2; s.post.visible = h > .004; s.post.scale.set(Math.max(.001, w - .012), Math.max(.001, h), DEEP - .012); s.post.position.y = h / 2;
      const show = [mix(0), 1, mix(3)]; s.tops.forEach((p, j) => { p.scale.set(w, DEEP, 1); p.position.y = h + THICK + .002 + (j === 1 ? 0 : .002); p.material.opacity = show[j]; p.visible = show[j] > .01; });
      s.tags.forEach((p, j) => { const o = mix(j + 2); p.visible = o > .02 && h > .3; p.material.opacity = o; p.scale.set(p.userData.w, .256, 1); p.position.set(0, h - .2, DEEP / 2 + .004); });
    });
  }
  const HOLD = [2.2, 2.4, 3.8, 3.8], MOVE = 1.6; let at = 0, next = 0, clock = 0, last = 0, raf = 0, on = true, paused = false, px = 0, py = 0, sx = 0, sy = 0, age = 0;
  function size() { const w = canvas.clientWidth, h = canvas.clientHeight; if (!w || !h) return; gl.setPixelRatio(Math.min(devicePixelRatio, 2)); gl.setSize(w, h, false); cam.aspect = w / h; cam.zoom = Math.min(1.2, w / h / 1.28); cam.updateProjectionMatrix(); }
  function look() { const a = .42 + Math.sin(age * .28) * .1 + sx * .16, r = 13.6; cam.position.set(Math.sin(a) * r, 6.7 - sy * .9, Math.cos(a) * r); cam.lookAt(0, .9, 0); }
  function draw() { look(); gl.render(scene, cam); }
  function step(now) {
    raf = 0; if (!on) return; const d = Math.min(.05, (now - last) / 1000 || 0); last = now; age += paused ? 0 : d; sx += (px - sx) * .06; sy += (py - sy) * .06;
    if (next !== at) { clock += d; pose(at, next, clamp(clock / MOVE)); if (clock >= MOVE) { at = next; clock = 0; } }
    else if (!paused) { clock += d; if (clock > HOLD[at]) go((at + 1) % 4); }
    draw(); raf = requestAnimationFrame(step);
  }
  function go(n) { if (n === at && next === at) { clock = 0; return; } if (next !== at) { at = next; } next = n; clock = 0; onbeat(n); }
  const wake = v => { on = v; if (v && !raf && still === null) { last = performance.now(); raf = requestAnimationFrame(step); } };
  size(); pose(still ?? 0, still ?? 0, 1); draw(); if (still !== null) return {};
  new ResizeObserver(() => { size(); draw(); }).observe(canvas); let seen = true; const check = () => wake(seen && !document.hidden); new IntersectionObserver(e => { seen = e.at(-1).isIntersecting; check(); }).observe(canvas); document.addEventListener("visibilitychange", check);
  if (matchMedia("(hover:hover)").matches) addEventListener("pointermove", e => { px = e.clientX / innerWidth * 2 - 1; py = e.clientY / innerHeight * 2 - 1; }, { passive: true });
  canvas.addEventListener("webglcontextlost", e => { e.preventDefault(); on = false; canvas.hidden = true; });
  wake(true); return { go, pause(v) { paused = v; } };
}

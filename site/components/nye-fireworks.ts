// Canvas fireworks. Time only advances while frames are drawn, so a hidden tab pauses the show.
import type { createSound } from "./nye-audio"
import { addLight, clearLights } from "./nye-light"

type Kind = "peony" | "chrys" | "willow" | "palm" | "ring" | "crackle" | "glitter" | "cross" | "paw" | "heart"
type P = { x: number; y: number; vx: number; vy: number; life: number; max: number; c: string; c2?: string; w: number; drag: number; g: number; fx?: "twinkle" | "crackle" | "split" | "tail"; end?: () => void }

const GOLD = "#ffc45c", WHITE = "#fff6e0"
const COLOURS = ["#ff3b5c", "#ff8a2a", GOLD, "#7dff6a", "#2affd5", "#3ea8ff", "#8a6bff", "#ff4fd8", WHITE]
const pick = () => COLOURS[Math.floor(Math.random() * COLOURS.length)]
const rand = (a: number, b: number) => a + Math.random() * (b - a)

export const STAGES: { name: string; secs: number; every: number; kinds: Kind[]; group: number }[] = [
  { name: "First light", secs: 14, every: 1.7, group: 1, kinds: ["peony", "chrys"] },
  { name: "Every colour", secs: 18, every: 0.8, group: 2, kinds: ["peony", "ring", "palm", "chrys"] },
  { name: "Glimmer", secs: 14, every: 0.9, group: 2, kinds: ["glitter", "glitter", "palm"] },
  { name: "Crackle", secs: 14, every: 0.8, group: 2, kinds: ["crackle", "cross", "crackle"] },
  { name: "For the Den", secs: 12, every: 0.9, group: 2, kinds: ["paw", "heart", "ring"] },
  { name: "Golden rain", secs: 12, every: 0.8, group: 2, kinds: ["willow"] },
  { name: "Grand finale", secs: 18, every: 0.32, group: 3, kinds: ["peony", "chrys", "willow", "palm", "ring", "crackle", "glitter", "cross", "paw", "heart"] },
]

export function createFireworks(canvas: HTMLCanvasElement, sound: ReturnType<typeof createSound>) {
  const ctx = canvas.getContext("2d")!
  let parts: P[] = [], flashes: { x: number; y: number; c: string; a: number }[] = [], queue: { at: number; fn: () => void }[] = []
  let clock = 0, last = 0, frame = 0, w = 0, h = 0, scale = 1
  let run: { start: number; total: number; progress: (f: number, stage: string) => void; done: () => void } | null = null

  // Glows are drawn once per colour and reused, instead of building a gradient every frame
  const sprites = new Map<string, HTMLCanvasElement>()
  const glow = (c: string) => {
    let s = sprites.get(c)
    if (!s) {
      s = document.createElement("canvas"); s.width = s.height = 64
      const x = s.getContext("2d")!, g = x.createRadialGradient(32, 32, 0, 32, 32, 32)
      g.addColorStop(0, c); g.addColorStop(1, "transparent"); x.fillStyle = g; x.fillRect(0, 0, 64, 64)
      sprites.set(c, s)
    }
    return s
  }
  let quiet = 0

  const resize = () => {
    // Trails are soft anyway, so cap the pixels: about one per CSS pixel, and never more than 2 megapixels
    const d = Math.min(window.devicePixelRatio || 1, 1.25, Math.sqrt(2e6 / (window.innerWidth * window.innerHeight)))
    w = window.innerWidth; h = window.innerHeight; scale = Math.min(1.25, Math.max(0.55, w / 1000))
    canvas.width = w * d; canvas.height = h * d; ctx.setTransform(d, 0, 0, d, 0, 0)
  }
  const later = (s: number, fn: () => void) => {
    if (document.hidden) return
    queue.push({ at: clock + s, fn })
  }
  const add = (p: Partial<P> & { x: number; y: number }) => {
    if (parts.length < 4500) parts.push({ vx: 0, vy: 0, life: 1, c: WHITE, w: 2, drag: 1.6, g: 70, ...p, max: p.life ?? 1 })
  }
  // Stars thrown evenly over a sphere, then seen side on: dense at the rim, like a real shell
  function sphere(n: number, speed: number, make: (vx: number, vy: number) => void) {
    for (let i = 0; i < n; i++) {
      const z = rand(-1, 1), a = rand(0, 6.283), r = Math.sqrt(1 - z * z), s = speed * rand(0.9, 1.05)
      make(Math.cos(a) * r * s, Math.sin(a) * r * s)
    }
  }

  function burst(x: number, y: number, kind: Kind, size: number, loud: boolean) {
    const c = pick(), c2 = pick(), v = 300 * size * scale, pan = (x / w) * 1.6 - 0.8
    const star = (vx: number, vy: number, o: Partial<P> = {}) => add({ x, y, vx, vy, c, life: rand(1.4, 1.9), ...o })
    // How this shell happens to be turned: a little tilted, and seen slightly from the side
    const roll = rand(-0.3, 0.3), yaw = rand(0.75, 1)
    const fling = (px: number, py: number, o: Partial<P> = {}) => {
      const s = v * rand(0.88, 1.08), ex = (px + rand(-0.035, 0.035)) * yaw, ey = py + rand(-0.035, 0.035)
      star((ex * Math.cos(roll) - ey * Math.sin(roll)) * s, (ex * Math.sin(roll) + ey * Math.cos(roll)) * s, { c2, ...o })
    }
    flashes.push({ x, y, c, a: 0.16 })
    addLight(x / w, c, Math.min(1, size))
    if (loud) sound.boom(pan, Math.min(1, size))
    if (kind === "peony") { sphere(170, v, (a, b) => star(a, b, { c2 })); sphere(60, v * 0.5, (a, b) => star(a, b, { c: c2 })) }
    else if (kind === "chrys") sphere(130, v, (a, b) => star(a, b, { fx: "tail", life: rand(1.7, 2.2), c2: WHITE }))
    else if (kind === "willow") sphere(120, v * 0.8, (a, b) => star(a, b, { c: GOLD, fx: "tail", life: rand(3, 4), g: 55, drag: 1.2, w: 1.4 }))
    else if (kind === "palm") for (let i = 0; i < 11; i++) { const a = (i / 11) * 6.283 + rand(-0.15, 0.15); for (let j = 0; j < 4; j++) star(Math.cos(a) * v * (0.85 + j * 0.05), Math.sin(a) * v * (0.85 + j * 0.05), { fx: "tail", w: 3, g: 90 }) }
    else if (kind === "ring") { for (let i = 0; i < 90; i++) { const a = (i / 90) * 6.283; fling(Math.cos(a), Math.sin(a) * 0.45); if (i % 2) fling(Math.cos(a) * 0.5, Math.sin(a) * 0.5, { c: c2 }) } }
    else if (kind === "crackle") { sphere(110, v * 0.8, (a, b) => star(a, b, { c: GOLD, fx: "crackle", life: rand(0.8, 1.7) })); if (loud) sound.crackle(pan) }
    else if (kind === "glitter") { sphere(200, v, (a, b) => star(a, b, { fx: "twinkle", life: rand(2, 3.2), drag: 2, g: 35 })); if (loud) sound.glimmer(pan) }
    else if (kind === "cross") sphere(36, v * 0.8, (a, b) => star(a, b, { fx: "split", life: rand(0.7, 0.9), w: 3 }))
    else {
      // Shapes are shells too: each one opens at its own angle, and no two stars fly quite alike
      const shape = outline(kind)
      for (let i = 0; i < 150; i++) { const [px, py] = shape(i / 150, i); fling(px, py, i % 9 ? {} : { fx: "tail" }) }
      sphere(24, v * 0.35, (a, b) => star(a, b, { c: c2, fx: "twinkle" }))
    }
  }

  function outline(kind: Kind): (f: number, i: number) => number[] {
    if (kind === "heart") return (f) => { const t = f * 6.283; return [Math.sin(t) ** 3, -(13 * Math.cos(t) - 5 * Math.cos(2 * t) - 2 * Math.cos(3 * t) - Math.cos(4 * t)) / 16] }
    return (_, i) => {
      const [cx, cy, r] = [[0, 0.35, 0.45], [-0.75, -0.25, 0.2], [-0.28, -0.7, 0.22], [0.28, -0.7, 0.22], [0.75, -0.25, 0.2]][i < 80 ? 0 : 1 + (i % 4)]
      const a = rand(0, 6.283), k = Math.sqrt(Math.random()) * r
      return [cx + Math.cos(a) * k, cy + Math.sin(a) * k]
    }
  }

  function rocket(kind: Kind, size = 1, loud = true, x = w * rand(0.08, 0.92)) {
    const top = h * rand(0.12, 0.42), t = rand(0.9, 1.15), g = 260, vx = rand(-30, 30)
    if (loud) sound.launch((x / w) * 1.6 - 0.8, Math.random() < 0.25)
    add({ x, y: h, vx, vy: -(h - top) / t - (g * t) / 2, g, drag: 0, life: t, c: GOLD, fx: "tail", end() { burst(this.x!, this.y!, kind, size, loud) } } as P)
  }

  // Ground fountain for the opening and the finale
  function fountain(x: number, secs: number) {
    const c = pick()
    for (let t = 0; t < secs; t += 0.04) later(t, () => { for (let i = 0; i < 4; i++) add({ x, y: h, vx: rand(-70, 70), vy: rand(-520, -300) * scale, g: 380, drag: 0.6, life: rand(0.8, 1.4), c: Math.random() < 0.6 ? c : WHITE, fx: "twinkle", w: 1.6 }) })
  }

  function tick(t: number) {
    frame = requestAnimationFrame(tick)
    if (t - last < 15) return // 60fps is plenty, even on 120Hz screens
    const dt = Math.min((t - last) / 1000 || 0, 0.05); last = t; clock += dt
    const due = queue.filter((q) => q.at <= clock); queue = queue.filter((q) => q.at > clock)
    for (const q of due) q.fn()
    // An empty sky costs nothing once the last trail has faded
    quiet = parts.length || flashes.length || run ? 0 : quiet + dt
    if (quiet > 1.5) { ctx.clearRect(0, 0, w, h); return }
    ctx.globalCompositeOperation = "destination-out"; ctx.globalAlpha = 1
    ctx.fillStyle = "rgba(0,0,0,0.22)"; ctx.fillRect(0, 0, w, h)
    ctx.globalCompositeOperation = "lighter"
    // Each shell briefly lights the sky around it
    flashes = flashes.filter((f) => {
      const r = 260 * scale
      ctx.globalAlpha = f.a; ctx.drawImage(glow(f.c), f.x - r, f.y - r, r * 2, r * 2)
      return (f.a -= dt * 0.45) > 0
    })
    ctx.lineCap = "round"
    const live = parts; parts = []
    // Stars that look alike are drawn together in one stroke
    const batches = new Map<string, { c: string; w: number; a: number; path: Path2D }>()
    for (const p of live) {
      p.life -= dt
      if (p.life <= 0) {
        p.end?.()
        if (p.fx === "crackle") for (let i = 0; i < 5; i++) add({ x: p.x + rand(-9, 9), y: p.y + rand(-9, 9), life: rand(0.05, 0.3), w: 2.4, c: Math.random() < 0.5 ? WHITE : GOLD, fx: "twinkle" })
        if (p.fx === "split") for (let i = 0; i < 4; i++) { const a = i * 1.571 + 0.785; add({ x: p.x, y: p.y, vx: Math.cos(a) * 150, vy: Math.sin(a) * 150, c: p.c, life: 0.8, fx: "tail" }) }
        continue
      }
      const f = Math.exp(-p.drag * dt), ox = p.x, oy = p.y, age = 1 - p.life / p.max
      p.vx *= f; p.vy = p.vy * f + p.g * dt; p.x += p.vx * dt; p.y += p.vy * dt
      parts.push(p)
      if (p.fx === "tail" && Math.random() < 0.3) add({ x: p.x, y: p.y, vx: rand(-12, 12), vy: rand(-12, 12), life: rand(0.2, 0.7), c: GOLD, w: 1, g: 40, fx: "twinkle" })
      if (p.fx === "twinkle" && age > 0.3 && Math.random() < 0.5) continue
      const a = Math.ceil(Math.min(1, (1 - age) * 2.5) * 5) / 5, c = age < 0.08 ? WHITE : p.c2 && age > 0.55 ? p.c2 : p.c, key = c + p.w + ":" + a
      let b = batches.get(key)
      if (!b) batches.set(key, (b = { c, w: p.w, a, path: new Path2D() }))
      b.path.moveTo(ox, oy); b.path.lineTo(p.x + 0.1, p.y)
    }
    for (const b of batches.values()) { ctx.globalAlpha = b.a; ctx.strokeStyle = b.c; ctx.lineWidth = b.w; ctx.stroke(b.path) }
    if (run) {
      let s = clock - run.start, i = 0
      run.progress(Math.min(1, s / run.total), (() => { while (i < STAGES.length - 1 && s > STAGES[i].secs) s -= STAGES[i++].secs; return STAGES[i].name })())
      if (clock - run.start >= run.total) { const { done } = run; run = null; done() }
    }
  }

  resize(); window.addEventListener("resize", resize); frame = requestAnimationFrame(tick)

  return {
    volley(n: number, size = 1, loud = true) { for (let i = 0; i < n; i++) later(i * 0.3, () => rocket((["peony", "chrys", "glitter", "paw"] as Kind[])[i % 4], size, loud)) },
    finale(progress: (f: number, stage: string) => void, done: () => void) {
      let at = 0
      for (const s of STAGES) {
        // A short breath before each new stage, except in the last
        const end = at + s.secs - (s.group < 3 ? 2 : 4)
        for (let t = at, n = 0; t < end; t += s.every, n++) later(t, () => { for (let i = 0; i < s.group; i++) rocket(s.kinds[(n + i) % s.kinds.length], rand(0.8, 1.15)) })
        at += s.secs
      }
      const total = at
      fountain(w * 0.15, 6); fountain(w * 0.85, 6)
      later(total - 18, () => { fountain(w * 0.08, 14); fountain(w * 0.5, 14); fountain(w * 0.92, 14) })
      // The last wall of gold across the whole sky
      later(total - 5, () => { for (let i = 0; i < 9; i++) rocket(i % 2 ? "willow" : "glitter", 1.3, i % 3 === 0, w * (0.06 + i * 0.11)) })
      run = { start: clock, total, progress, done }
    },
    stop() { queue = []; parts = []; flashes = []; run = null; clearLights(); sound.hush() },
    destroy() { cancelAnimationFrame(frame); window.removeEventListener("resize", resize) },
  }
}

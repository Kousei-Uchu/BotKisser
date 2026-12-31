// Canvas fireworks. Time only advances while frames are drawn, so a hidden tab pauses the show.
type P = { x: number; y: number; vx: number; vy: number; life: number; max: number; c: string; drag: number; g: number; boom?: () => void }
const COLOURS = ["#ffd77a", "#bcf28b", "#c1a8ff", "#ff9ec4", "#8fd8ff", "#fff4d6"]
const pick = () => COLOURS[Math.floor(Math.random() * COLOURS.length)]
// A paw print: one main pad and four toes, in unit coordinates
const PAW = [[0, 0.35, 0.45], [-0.75, -0.25, 0.2], [-0.28, -0.7, 0.22], [0.28, -0.7, 0.22], [0.75, -0.25, 0.2]]

export function createFireworks(canvas: HTMLCanvasElement) {
  const ctx = canvas.getContext("2d")!
  let parts: P[] = [], queue: { at: number; fn: () => void }[] = [], clock = 0, last = 0, frame = 0, w = 0, h = 0

  const resize = () => {
    const d = Math.min(window.devicePixelRatio || 1, 2)
    w = window.innerWidth; h = window.innerHeight
    canvas.width = w * d; canvas.height = h * d
    ctx.setTransform(d, 0, 0, d, 0, 0)
  }

  const spark = (x: number, y: number, vx: number, vy: number, c: string, max: number, g = 60, drag = 1.6) =>
    parts.push({ x, y, vx, vy, c, max, life: max, g, drag })

  function burst(x: number, y: number, size: number) {
    const kind = Math.random(), c = pick(), c2 = pick(), v = 230 * size
    if (kind < 0.2) {
      for (const [px, py, r] of PAW) for (let i = 0; i < 90 * r; i++) {
        const a = Math.random() * 7, k = Math.sqrt(Math.random()) * r
        spark(x, y, (px + Math.cos(a) * k) * v, (py + Math.sin(a) * k) * v, c, 1.9, 25)
      }
    } else if (kind < 0.4) {
      for (let i = 0; i < 110; i++) { const a = Math.random() * 7, k = Math.random() * v * 0.8; spark(x, y, Math.cos(a) * k, Math.sin(a) * k, "#ffd77a", 2.6, 75, 1.1) }
    } else {
      for (let i = 0; i < 70; i++) { const a = (i / 70) * Math.PI * 2; spark(x, y, Math.cos(a) * v, Math.sin(a) * v, c, 1.6) }
      for (let i = 0; i < 40; i++) { const a = Math.random() * 7, k = Math.random() * v * 0.6; spark(x, y, Math.cos(a) * k, Math.sin(a) * k, c2, 1.3) }
    }
  }

  function rocket(size = 1) {
    const x = w * (0.1 + Math.random() * 0.8), top = h * (0.12 + Math.random() * 0.35), t = 0.9
    const s = size * Math.min(1, Math.max(0.55, w / 900))
    parts.push({ x, y: h, vx: (Math.random() - 0.5) * 50, vy: -(h - top) / t, life: t, max: t, c: "#fff4d6", g: 0, drag: 0, boom() { burst(this.x, this.y, s) } })
  }

  function tick(t: number) {
    const dt = Math.min((t - last) / 1000 || 0, 0.05); last = t; clock += dt
    queue = queue.filter((q) => (q.at > clock ? true : (q.fn(), false)))
    ctx.globalCompositeOperation = "destination-out"
    ctx.fillStyle = "rgba(0,0,0,0.2)"; ctx.fillRect(0, 0, w, h)
    ctx.globalCompositeOperation = "lighter"
    const live = parts; parts = []
    for (const p of live) {
      p.life -= dt
      if (p.life <= 0) { p.boom?.(); continue }
      const f = Math.exp(-p.drag * dt)
      p.vx *= f; p.vy = p.vy * f + p.g * dt; p.x += p.vx * dt; p.y += p.vy * dt
      ctx.globalAlpha = Math.min(1, (p.life / p.max) * 2); ctx.fillStyle = p.c
      ctx.beginPath(); ctx.arc(p.x, p.y, 2, 0, 7); ctx.fill()
      parts.push(p)
    }
    ctx.globalAlpha = 1
    frame = requestAnimationFrame(tick)
  }

  resize(); window.addEventListener("resize", resize); frame = requestAnimationFrame(tick)
  const later = (s: number, fn: () => void) => queue.push({ at: clock + s, fn })

  return {
    volley(n: number, size = 1) { for (let i = 0; i < n; i++) later(i * 0.3, () => rocket(size)) },
    // The viewer's own midnight: builds for `seconds`, ends on a wall of bursts
    finale(seconds: number, done: () => void) {
      for (let t = 0; t < seconds - 8; t += 0.75 - 0.4 * (t / seconds)) later(t, () => rocket(1.15))
      for (let i = 0; i < 45; i++) later(seconds - 7 + i * 0.1, () => rocket(1.3))
      later(seconds, done)
    },
    stop() { queue = []; parts = [] },
    destroy() { cancelAnimationFrame(frame); window.removeEventListener("resize", resize) },
  }
}

// Every sound is synthesised, so there are no audio files. Browsers keep it silent until a tap or key press.
import { createMix } from "./nye-mix"

const MUSIC = 0.5
type Name = "thump" | "boom" | "crackle" | "sizzle" | "whistle" | "hiss"

const rand = (a: number, b: number) => a + Math.random() * (b - a)
const white = () => Math.random() * 2 - 1
// One-pole low-pass: feed it samples, get the dull part back
const lowpass = (rate: number, hz: number) => {
  const k = 1 - Math.exp((-2 * Math.PI * hz) / rate)
  let y = 0
  return (x: number) => (y += k * (x - y))
}

function render(ctx: BaseAudioContext, secs: number, fill: (d: Float32Array, rate: number) => void, peak = 0.9) {
  const b = ctx.createBuffer(1, Math.ceil(ctx.sampleRate * secs), ctx.sampleRate), d = b.getChannelData(0)
  fill(d, ctx.sampleRate)
  let max = 0
  for (let i = 0; i < d.length; i++) max = Math.max(max, Math.abs(d[i]))
  // Level every variant, and fade the very end so nothing clicks off
  const fade = ctx.sampleRate * 0.05
  for (let i = 0; i < d.length; i++) d[i] *= (peak / (max || 1)) * Math.min(1, (d.length - i) / fade)
  return b
}

// A distant shell: a sharp crack, a chest-thumping body, then echoes rolling back off the hills
function boom(ctx: BaseAudioContext) {
  return render(ctx, 3.5, (d, rate) => {
    const dry = new Float32Array(Math.floor(rate * 0.9))
    const body = lowpass(rate, rand(240, 420)), body2 = lowpass(rate, 600), f0 = rand(62, 85)
    let phase = 0
    for (let i = 0; i < dry.length; i++) {
      const t = i / rate
      phase += (2 * Math.PI * (32 + f0 * Math.exp(-t * 14))) / rate
      const crack = white() * Math.exp(-t / 0.006) * 1.4
      const blast = body2(body(white())) * Math.exp(-t / 0.16) * 9
      const thud = Math.sin(phase) * Math.exp(-t / 0.22) * 1.1
      dry[i] = Math.tanh((crack + blast + thud) * 1.3) * Math.min(1, t / 0.0015)
    }
    d.set(dry)
    // Each echo arrives later, quieter and duller
    let at = 0
    for (let e = 0; e < 9; e++) {
      at += rand(0.09, 0.32)
      const start = Math.floor(at * rate), vol = 0.5 * Math.exp(-at / 0.9) * rand(0.6, 1.2), dull = lowpass(rate, 1400 * Math.exp(-at) + 180)
      for (let i = 0; i < dry.length && start + i < d.length; i++) d[start + i] += dull(dry[i]) * vol
    }
    const r1 = lowpass(rate, 160), r2 = lowpass(rate, 160), swell = lowpass(rate, 7)
    for (let i = 0; i < d.length; i++) {
      const t = i / rate
      d[i] += r2(r1(white())) * Math.exp(-t / 1.1) * Math.min(1, t / 0.08) * (1.6 + swell(white()) * 14)
    }
  })
}

// Lots of tiny separate snaps, bunched up at first and thinning out
function snaps(ctx: BaseAudioContext, secs: number, count: number, spread: number, soft: number) {
  return render(ctx, secs, (d, rate) => {
    for (let n = 0; n < count; n++) {
      const at = Math.min(secs - 0.1, -Math.log(1 - Math.random() * 0.97) * spread + Math.random() * 0.15)
      const start = Math.floor(at * rate), length = Math.floor(rate * rand(0.002, 0.009))
      const vol = Math.pow(Math.random(), soft) * Math.exp(-at / (spread * 2.5)), dull = lowpass(rate, rand(2500, 9000))
      let low = 0
      for (let i = 0; i < length * 4 && start + i < d.length; i++) {
        const x = dull(white()) * Math.exp(-i / length)
        low += 0.08 * (x - low)
        d[start + i] += (x - low) * vol
      }
    }
  }, 0.8)
}

// The mortar leaving its tube
function thump(ctx: BaseAudioContext) {
  return render(ctx, 0.5, (d, rate) => {
    const dull = lowpass(rate, rand(300, 500))
    let phase = 0
    for (let i = 0; i < d.length; i++) {
      const t = i / rate
      phase += (2 * Math.PI * (50 + 90 * Math.exp(-t * 25))) / rate
      d[i] = (Math.sin(phase) * Math.exp(-t / 0.06) + dull(white()) * Math.exp(-t / 0.045) * 4) * Math.min(1, t / 0.002)
    }
  })
}

// The rocket's tail: a breathy, spitting rush that fades as it climbs
function hiss(ctx: BaseAudioContext) {
  return render(ctx, 1.1, (d, rate) => {
    const top = lowpass(rate, 3500), bottom = lowpass(rate, 900)
    let spit = 0
    for (let i = 0; i < d.length; i++) {
      const t = i / rate
      if (Math.random() < 90 / rate) spit = 1
      spit *= 0.995
      const x = top(white())
      d[i] = (x - bottom(x)) * (0.4 + spit) * Math.min(1, t / 0.15) * Math.exp(-t / 0.45)
    }
  }, 0.7)
}

function whistle(ctx: BaseAudioContext) {
  return render(ctx, 1, (d, rate) => {
    const from = rand(2300, 2900), wobble = rand(28, 45)
    let phase = 0
    for (let i = 0; i < d.length; i++) {
      const t = i / rate
      phase += (2 * Math.PI * (from - 900 * t + 60 * Math.sin(2 * Math.PI * wobble * t))) / rate
      d[i] = (Math.sin(phase) + 0.25 * Math.sin(2 * phase) + white() * 0.2) * Math.min(1, t / 0.12) * Math.min(1, (1 - t) / 0.35)
    }
  }, 0.6)
}

export function createSound() {
  let ctx: AudioContext | null = null, out: GainNode, master: GainNode, muted = false
  let music: { mix: ReturnType<typeof createMix>; gain: GainNode } | null = null
  const bank: Record<Name, AudioBuffer[]> = { thump: [], boom: [], crackle: [], sizzle: [], whistle: [], hiss: [] }

  const connect = () => {
    master = ctx!.createGain(); master.gain.value = muted ? 0 : 1
    const limit = ctx!.createDynamicsCompressor()
    limit.threshold.value = -10; limit.ratio.value = 8; limit.attack.value = 0.004; limit.release.value = 0.3
    limit.connect(master); master.connect(ctx!.destination)
    out = ctx!.createGain(); out.gain.value = 0.8; out.connect(limit)
    return limit
  }
  let limiter: DynamicsCompressorNode
  // hush() drops whatever is still ringing by swapping the fireworks' channel
  const fresh = () => { out.disconnect(); out = ctx!.createGain(); out.gain.value = 0.8; out.connect(limiter) }
  const stopMusic = () => {
    if (!music) return
    const { mix, gain } = music
    music = null
    mix.stop(); gain.gain.setTargetAtTime(0, ctx!.currentTime, 0.25)
    setTimeout(() => gain.disconnect(), 1500)
  }
  // Build one variant per tick, so the tap that starts the show never freezes the animation
  const fill = (c: AudioContext) => {
    const jobs: [Name, number, () => AudioBuffer][] = [
      ["thump", 3, () => thump(c)], ["boom", 5, () => boom(c)], ["hiss", 3, () => hiss(c)], ["whistle", 3, () => whistle(c)],
      ["crackle", 3, () => snaps(c, 2, 420, 0.4, 2.2)], ["sizzle", 3, () => snaps(c, 3, 650, 0.9, 4)],
    ]
    const queue = [0, 1, 2, 3, 4].flatMap((i) => jobs.filter(([, n]) => i < n))
    const next = () => {
      const job = queue.shift()
      if (!job || ctx !== c) return
      bank[job[0]].push(job[2]())
      setTimeout(next, 0)
    }
    next()
  }
  const unlock = () => {
    // iPhones mute WebAudio while the silent switch is on, unless the page says it is playing media (iOS 16.4+)
    const session = (navigator as Navigator & { audioSession?: { type: string } }).audioSession
    if (session) session.type = "playback"
    if (!ctx) { ctx = new AudioContext(); limiter = connect(); fill(ctx) }
    ctx.resume()
  }
  const live = () => ctx?.state === "running" && !muted

  // No two shells sound alike: pick a variant and nudge its pitch. `cutoff` muffles with distance.
  function play(name: Name, delay: number, vol: number, pan: number, cutoff = 16000) {
    const set = bank[name]
    if (!set.length) return
    const src = ctx!.createBufferSource(), f = ctx!.createBiquadFilter(), g = ctx!.createGain(), p = ctx!.createStereoPanner()
    src.buffer = set[Math.floor(Math.random() * set.length)]; src.playbackRate.value = rand(0.85, 1.15)
    f.type = "lowpass"; f.frequency.value = cutoff; g.gain.value = vol; p.pan.value = Math.max(-1, Math.min(1, pan))
    src.connect(f); f.connect(g); g.connect(p); p.connect(out)
    src.start(ctx!.currentTime + delay)
  }

  return {
    unlock, running: () => ctx?.state === "running",
    launch(pan: number, whistling: boolean) {
      if (!live()) return
      play("thump", 0, 0.3, pan, 2500)
      play("hiss", 0.05, 0.08, pan)
      if (whistling) play("whistle", 0.1, 0.07, pan, 6000)
    },
    // Sound reaches you a moment after the light does, and far shells arrive later and duller
    boom(pan: number, size: number) {
      if (!live()) return
      const far = Math.random()
      play("boom", 0.15 + far * 0.35, (0.85 - far * 0.4) * size, pan, 9000 - far * 7500)
    },
    crackle(pan: number) {
      if (live()) play("crackle", rand(0.8, 1.1), 0.5, pan)
    },
    glimmer(pan: number) {
      if (live()) play("sizzle", rand(0.6, 0.9), 0.22, pan, 11000)
    },
    // The soundtrack sits under the fireworks, so it has its own, quieter channel
    party() {
      if (!ctx || music) return
      const gain = ctx.createGain(), mix = createMix()
      gain.gain.value = 0; gain.gain.setTargetAtTime(MUSIC, ctx.currentTime, 0.6); gain.connect(master)
      mix.init(ctx, gain)
      mix.S.look = 1.1 // scheduled far enough ahead to survive a throttled background tab
      mix.party()
      music = { mix, gain }
    },
    stage(i: number) { music?.mix.section(i) },
    cheer() { music?.mix.cheer() },
    mute(m: boolean) { muted = m; if (ctx) master.gain.value = m ? 0 : 1 },
    hush() { if (ctx) { stopMusic(); fresh() } },
    close() { stopMusic(); ctx?.close(); ctx = null },
  }
}

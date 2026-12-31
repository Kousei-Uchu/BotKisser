// Every sound is synthesised, so there are no audio files. Browsers keep it silent until a tap or key press.
export function createSound() {
  let ctx: AudioContext | null = null, out: GainNode, noise: AudioBuffer, muted = false

  const connect = () => {
    out = ctx!.createGain(); out.gain.value = muted ? 0 : 0.7
    const limit = ctx!.createDynamicsCompressor()
    out.connect(limit); limit.connect(ctx!.destination)
  }
  const unlock = () => {
    if (!ctx) {
      ctx = new AudioContext(); connect()
      noise = ctx.createBuffer(1, ctx.sampleRate * 2, ctx.sampleRate)
      const d = noise.getChannelData(0)
      for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1
    }
    ctx.resume()
  }
  const live = () => ctx?.state === "running" && !muted

  // A shaped slice of noise: the basis of booms, crackles and hiss
  function hit(delay: number, length: number, vol: number, type: BiquadFilterType, freq: number, pan = 0) {
    const t = ctx!.currentTime + delay, src = ctx!.createBufferSource(), f = ctx!.createBiquadFilter(), g = ctx!.createGain(), p = ctx!.createStereoPanner()
    src.buffer = noise; f.type = type; f.frequency.value = freq; p.pan.value = pan
    g.gain.setValueAtTime(vol, t); g.gain.exponentialRampToValueAtTime(0.001, t + length)
    src.connect(f); f.connect(g); g.connect(p); p.connect(out)
    src.start(t, Math.random(), length)
  }
  function tone(delay: number, from: number, to: number, length: number, vol: number, pan = 0) {
    const t = ctx!.currentTime + delay, o = ctx!.createOscillator(), g = ctx!.createGain(), p = ctx!.createStereoPanner()
    o.frequency.setValueAtTime(from, t); o.frequency.exponentialRampToValueAtTime(to, t + length); p.pan.value = pan
    g.gain.setValueAtTime(0.001, t); g.gain.exponentialRampToValueAtTime(vol, t + 0.02); g.gain.exponentialRampToValueAtTime(0.001, t + length)
    o.connect(g); g.connect(p); p.connect(out); o.start(t); o.stop(t + length)
  }

  return {
    unlock, running: () => ctx?.state === "running",
    launch(pan: number, whistle: boolean) {
      if (!live()) return
      tone(0, 140, 50, 0.18, 0.25, pan); hit(0, 0.5, 0.08, "bandpass", 900, pan)
      if (whistle) tone(0.05, 900 + Math.random() * 300, 2200, 0.8, 0.04, pan)
    },
    // Sound reaches you a moment after the light does
    boom(pan: number, size: number) {
      if (!live()) return
      tone(0.12, 110, 32, 0.7, 0.55 * size, pan); hit(0.12, 1.3, 0.6 * size, "lowpass", 700, pan); hit(0.12, 0.08, 0.35, "highpass", 1500, pan)
    },
    crackle(pan: number) {
      if (!live()) return
      for (let i = 0; i < 28; i++) hit(0.5 + Math.random() * 1.1, 0.025, 0.1 + Math.random() * 0.25, "highpass", 2500 + Math.random() * 3000, pan)
    },
    glimmer(pan: number) {
      if (!live()) return
      for (let i = 0; i < 22; i++) { const f = 3000 + Math.random() * 4000; tone(0.3 + Math.random() * 1.8, f, f * 0.98, 0.12, 0.025, pan) }
    },
    mute(m: boolean) { muted = m; if (ctx) out.gain.value = m ? 0 : 0.7 },
    hush() { if (ctx) { out.disconnect(); connect() } },
    close() { ctx?.close(); ctx = null },
  }
}

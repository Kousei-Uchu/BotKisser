// An original harbour-broadcast soundtrack: strings, brass, a pop beat and a crowd, one section per show stage.
// All synthesised. No samples and no borrowed tunes.
type Section = { chords: number[]; beat: 0 | 1 | 2; brass: boolean; tune: boolean; bells: boolean }

const BPM = 124, STEP = 60 / BPM / 4
// Chords of D major, as [bass note, three upper notes]
const CHORDS = [[38, 62, 66, 69], [45, 61, 64, 69], [47, 62, 66, 71], [43, 62, 67, 71]] // D A Bm G
const POP = [0, 1, 2, 3], LIFT = [3, 0, 1, 2], WARM = [0, 2, 3, 1]
// One per stage in STAGES, then the outro under the closing message
const SECTIONS: Section[] = [
  { chords: WARM, beat: 0, brass: false, tune: true, bells: false },
  { chords: POP, beat: 2, brass: true, tune: false, bells: false },
  { chords: LIFT, beat: 1, brass: false, tune: true, bells: true },
  { chords: POP, beat: 2, brass: true, tune: false, bells: false },
  { chords: LIFT, beat: 1, brass: false, tune: true, bells: false },
  { chords: WARM, beat: 0, brass: true, tune: true, bells: true },
  { chords: POP, beat: 2, brass: true, tune: true, bells: true },
  { chords: WARM, beat: 0, brass: false, tune: true, bells: true },
]
// Four bars of melody: [step, note, length in steps]
const TUNE = [
  [[0, 74, 6], [6, 76, 2], [8, 78, 8]],
  [[0, 81, 6], [6, 78, 2], [8, 76, 8]],
  [[0, 78, 4], [4, 79, 4], [8, 81, 4], [12, 83, 4]],
  [[0, 81, 12], [12, 76, 4]],
]
const hz = (m: number) => 440 * 2 ** ((m - 69) / 12)

export function createScore(ctx: AudioContext, dest: AudioNode) {
  const out = ctx.createGain(); out.gain.value = 0.5; out.connect(dest)
  // A big open-air echo
  const verb = ctx.createConvolver(), wet = ctx.createGain()
  const ir = ctx.createBuffer(2, ctx.sampleRate * 2.2, ctx.sampleRate)
  for (let c = 0; c < 2; c++) { const d = ir.getChannelData(c); for (let i = 0; i < d.length; i++) d[i] = (Math.random() * 2 - 1) * (1 - i / d.length) ** 3 }
  verb.buffer = ir; wet.gain.value = 0.22; verb.connect(wet); wet.connect(out)
  const noise = ctx.createBuffer(1, ctx.sampleRate * 2, ctx.sampleRate)
  noise.getChannelData(0).forEach((_, i, d) => { d[i] = Math.random() * 2 - 1 })

  function env(t: number, attack: number, len: number, vol: number, echo = true) {
    const g = ctx.createGain()
    g.gain.setValueAtTime(0.0001, t)
    g.gain.linearRampToValueAtTime(vol, t + attack)
    g.gain.setValueAtTime(vol, t + Math.max(attack, len * 0.7))
    g.gain.exponentialRampToValueAtTime(0.0001, t + len + 0.1)
    g.connect(out); if (echo) g.connect(verb)
    return g
  }
  function tone(t: number, m: number, len: number, vol: number, type: OscillatorType, attack: number, bright: number, detune = 0) {
    const f = ctx.createBiquadFilter(), g = env(t, attack, len, vol)
    f.type = "lowpass"; f.frequency.setValueAtTime(bright * 0.3, t); f.frequency.linearRampToValueAtTime(bright, t + attack + 0.03); f.connect(g)
    for (const d of detune ? [-detune, detune] : [0]) {
      const o = ctx.createOscillator(); o.type = type; o.frequency.value = hz(m); o.detune.value = d
      o.connect(f); o.start(t); o.stop(t + len + 0.15)
    }
  }
  function hit(t: number, len: number, vol: number, type: BiquadFilterType, freq: number, attack = 0.003) {
    const s = ctx.createBufferSource(), f = ctx.createBiquadFilter()
    s.buffer = noise; s.loop = true; f.type = type; f.frequency.value = freq
    s.connect(f); f.connect(env(t, attack, len, vol, len > 0.1)); s.start(t, Math.random()); s.stop(t + len + 0.15)
  }
  // Kick drum, or a timpani when tuned low and long
  function drum(t: number, from: number, to: number, len: number, vol: number) {
    const o = ctx.createOscillator(), g = env(t, 0.004, len, vol, len > 0.5)
    o.frequency.setValueAtTime(from, t); o.frequency.exponentialRampToValueAtTime(to, t + 0.12)
    o.connect(g); o.start(t); o.stop(t + len + 0.15)
  }

  let next = ctx.currentTime + 0.1, step = 0, wanted = 0, current = -1, bar = 0
  function play(t: number) {
    const s = step % 16
    if (s === 0 && wanted !== current) {
      current = wanted; bar = 0
      // Every new section lands with a cymbal and timpani
      hit(t, 2, 0.12, "highpass", 5000); drum(t, 120, 73, 1.6, 0.35)
    }
    const sec = SECTIONS[current], [bass, ...notes] = CHORDS[sec.chords[bar % 4]]
    if (s === 0) notes.forEach((m) => tone(t, m, STEP * 16, 0.035, "sawtooth", 0.25, 2200, 9))
    if (sec.beat ? s % 2 === 0 : s === 0) tone(t, sec.beat && s % 4 === 2 ? bass + 12 : bass, STEP * (sec.beat ? 1.7 : 15), 0.13, "triangle", 0.01, 900)
    if (sec.beat) {
      if (s % (sec.beat === 2 ? 4 : 8) === 0) drum(t, 160, 48, 0.3, 0.5)
      if (s === 4 || s === 12) hit(t, 0.14, 0.16, "bandpass", 1600) // the crowd clapping along
      if (s % 4 === 2) hit(t, 0.07, 0.07, "highpass", 7500)
    }
    if (sec.brass && [0, 3, 6, 10].includes(s)) notes.forEach((m) => tone(t, m, STEP * (s === 10 ? 4 : 2), 0.028, "sawtooth", 0.035, 3600, 6))
    if (sec.tune) for (const [at, m, len] of TUNE[bar % 4]) if (at === s) {
      tone(t, m, STEP * len, 0.07, "sawtooth", 0.07, 2800, 7); tone(t, m - 12, STEP * len, 0.045, "square", 0.05, 1400)
    }
    if (sec.bells && s % 2 === 0) tone(t, notes[(s / 2) % 3] + 24, 0.3, 0.018, "sine", 0.005, 9000)
    // Snare roll into the next four bars
    if (sec.beat && bar % 4 === 3 && s >= 8) hit(t, 0.08, 0.03 + (s - 8) * 0.014, "bandpass", 2400)
    if (++step % 16 === 0) bar++
  }
  // Scheduled well ahead, to survive a throttled background tab
  const timer = setInterval(() => {
    if (next < ctx.currentTime) next = ctx.currentTime + 0.05
    while (next < ctx.currentTime + 1.1) { play(next); next += STEP }
  }, 25)

  // The crowd on the foreshore: a steady murmur that can swell
  const murmur = ctx.createBufferSource(), band = ctx.createBiquadFilter(), crowd = ctx.createGain()
  murmur.buffer = noise; murmur.loop = true; band.type = "bandpass"; band.frequency.value = 900; band.Q.value = 0.6
  crowd.gain.value = 0.035; murmur.connect(band); band.connect(crowd); crowd.connect(out); murmur.start()

  return {
    section(i: number) { wanted = Math.max(0, Math.min(SECTIONS.length - 1, i)) },
    cheer() {
      const t = ctx.currentTime
      wanted = SECTIONS.length - 1
      crowd.gain.setTargetAtTime(0.16, t, 0.3); crowd.gain.setTargetAtTime(0.035, t + 4, 1.5)
      // Ferry horns answering across the water
      for (const [at, m] of [[0.3, 43], [1.9, 50]]) { tone(t + at, m, 1.6, 0.09, "sawtooth", 0.15, 700); tone(t + at, m + 4, 1.6, 0.06, "sawtooth", 0.15, 700) }
    },
    stop() { clearInterval(timer); murmur.stop() },
  }
}

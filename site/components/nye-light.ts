// Light thrown by shells onto the landscape. The fireworks write it, the sky canvas reads it.
type Light = { x: number; c: string; a: number; at: number }
let lights: Light[] = []

export const addLight = (x: number, c: string, a: number) => {
  lights.push({ x, c, a, at: performance.now() })
  if (lights.length > 12) lights.shift()
}
export const clearLights = () => { lights = [] }
// Quick rise and slow fall, so a busy finale glows instead of strobing
export const liveLights = () => {
  const now = performance.now()
  lights = lights.filter((l) => now - l.at < 2500)
  return lights.map((l) => ({ x: l.x, c: l.c, k: l.a * Math.min(1, (now - l.at) / 120) * Math.exp(-(now - l.at) / 800) }))
}

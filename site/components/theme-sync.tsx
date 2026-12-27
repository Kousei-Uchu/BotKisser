"use client"

import { useEffect } from "react"
import { getServerIconUrl, getTheme } from "@/lib/site-content"

const VARS: Record<string, [number, number]> = {
  "--primary": [74, 74],
  "--ring": [74, 74],
  "--mint": [74, 74],
  "--mint-deep": [53, 45],
  "--sidebar-primary": [74, 74],
}

function applyHue(hue: number | null) {
  const root = document.documentElement
  for (const [name, [s, l]] of Object.entries(VARS)) {
    if (hue === null) root.style.removeProperty(name)
    else root.style.setProperty(name, `hsl(${hue} ${s}% ${l}%)`)
  }
}

function dominantHue(img: HTMLImageElement): number | null {
  const c = document.createElement("canvas")
  c.width = c.height = 48
  const x = c.getContext("2d", { willReadFrequently: true })
  if (!x) return null
  x.drawImage(img, 0, 0, 48, 48)
  const d = x.getImageData(0, 0, 48, 48).data
  const bins = Array.from({ length: 24 }, () => ({ w: 0, x: 0, y: 0 }))
  for (let i = 0; i < d.length; i += 4) {
    const [r, g, b] = [d[i] / 255, d[i + 1] / 255, d[i + 2] / 255]
    const max = Math.max(r, g, b), min = Math.min(r, g, b), span = max - min
    if (d[i + 3] < 200 || span < 0.15 || max < 0.2) continue
    let h = max === r ? (g - b) / span : max === g ? 2 + (b - r) / span : 4 + (r - g) / span
    h = (h * 60 + 360) % 360
    const bin = bins[Math.floor(h / 15)]
    const w = span * span
    bin.w += w
    bin.x += w * Math.cos((h * Math.PI) / 180)
    bin.y += w * Math.sin((h * Math.PI) / 180)
  }
  const best = bins.reduce((a, b) => (b.w > a.w ? b : a))
  return best.w > 2 ? Math.round(((Math.atan2(best.y, best.x) * 180) / Math.PI + 360) % 360) : null
}

export function ThemeSync() {
  useEffect(() => {
    const theme = getTheme() as any
    if (theme?.mode === "fixed" && typeof theme?.accentHue === "number") {
      applyHue(theme.accentHue)
      return
    }
    const iconUrl = getServerIconUrl()
    if (!iconUrl) {
      if (typeof theme?.accentHue === "number") applyHue(theme.accentHue)
      return
    }
    const img = new Image()
    img.crossOrigin = "anonymous"
    img.onload = () => {
      try { applyHue(dominantHue(img)) } catch { applyHue(typeof theme?.accentHue === "number" ? theme.accentHue : null) }
    }
    img.onerror = () => { if (typeof theme?.accentHue === "number") applyHue(theme.accentHue) }
    img.src = iconUrl
  }, [])
  return null
}

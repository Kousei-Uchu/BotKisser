"use client"

import { useEffect, useRef } from "react"
import { createSky } from "./nye-sky.js"

export function NyeSky() {
  const canvas = useRef<HTMLCanvasElement>(null)
  useEffect(() => createSky(canvas.current!), [])
  return <canvas ref={canvas} className="nye-sky" aria-hidden />
}

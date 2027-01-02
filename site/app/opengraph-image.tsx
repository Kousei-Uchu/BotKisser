import { ImageResponse } from "next/og"
import { Mark } from "@/lib/share-image"

export const alt = "The Den, a cozy furry community"
export const size = { width: 1200, height: 630 }
export const contentType = "image/png"

export default function Image() {
  return new ImageResponse(
    <div style={{ width: "100%", height: "100%", display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", background: "#0f1219", color: "#f4efe9" }}>
      <Mark size={220} />
      <div style={{ fontSize: 96, marginTop: 36 }}>The Den</div>
      <div style={{ fontSize: 40, marginTop: 8, color: "#b9b2aa" }}>A cozy furry community</div>
    </div>,
    size,
  )
}

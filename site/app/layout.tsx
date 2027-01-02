import type React from "react"
import type { Metadata } from "next"
import { Analytics } from "@vercel/analytics/next"
import "./globals.css"
import { ThemeSync } from "@/components/theme-sync"
import { siteUrl } from "@/lib/site-url"

export const metadata: Metadata = {
  title: "The Den",
  description: "A cozy furry community. Chat, chill, and make friends.",
  metadataBase: new URL(siteUrl),
  openGraph: { siteName: "The Den", type: "website", title: "The Den", description: "A cozy furry community. Chat, chill, and make friends." },
  twitter: { card: "summary_large_image" },
}

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode
}>) {
  return (
    <html lang="en" className="dark">
      <body className="font-sans antialiased">
        <ThemeSync />
        {children}
        <Analytics />
      </body>
    </html>
  )
}

"use client"

import { useState } from "react"
import Link from "next/link"
import { Menu, X } from "lucide-react"
import { Button } from "@/components/ui/button"
import { getServerIconUrl } from "@/lib/site-content"

export function Navigation() {
  const [isOpen, setIsOpen] = useState(false)
  const iconUrl = getServerIconUrl()

  return (
    <nav className="sticky top-0 z-50 bg-background/85 backdrop-blur-xl border-b border-border">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="flex items-center justify-between min-h-16 py-3">
          <Link href="/" className="flex items-center gap-3 group">
            {iconUrl ? (
              // eslint-disable-next-line @next/next/no-img-element
              <img src={iconUrl} alt="The Den" className="w-10 h-10 rounded-xl border border-primary/30 object-cover shadow-[0_6px_24px_rgba(188,242,139,0.12)]" />
            ) : (
              <div className="grid w-10 h-10 place-content-center border border-primary/30 rounded-xl bg-primary text-primary-foreground text-xl font-extrabold tracking-[-2px] shadow-[0_6px_24px_rgba(188,242,139,0.18)] transition-transform group-hover:scale-[1.02]">
                <span>D<span style={{ color: "#7153a5" }}>n</span></span>
              </div>
            )}
            <div className="leading-none">
              <span className="block text-lg font-bold tracking-[-0.5px]">The Den</span>
              <span className="mt-1 block text-[11px] font-semibold tracking-[1.2px] text-muted-foreground uppercase">Community hub</span>
            </div>
          </Link>

          {/* Desktop Navigation */}
          <div className="hidden md:flex items-center gap-7">
            <Link href="/#about" className="text-sm font-medium text-muted-foreground hover:text-primary transition-colors">About</Link>
            <Link href="/#features" className="text-sm font-medium text-muted-foreground hover:text-primary transition-colors">Features</Link>
            <Link href="/#rules" className="text-sm font-medium text-muted-foreground hover:text-primary transition-colors">Rules</Link>
            <Link href="/verify" className="text-sm font-medium text-muted-foreground hover:text-primary transition-colors">Apply</Link>
            <Link href="/wiki" className="text-sm font-medium text-muted-foreground hover:text-primary transition-colors">Wiki</Link>
            <Link href="/arcade" className="text-sm font-medium text-muted-foreground hover:text-primary transition-colors">Arcade</Link>
            <Link href="/time" className="text-sm font-medium text-muted-foreground hover:text-primary transition-colors">Member Times</Link>
            <Button asChild size="sm" className="rounded-lg">
              <Link href="/#join">Join Us</Link>
            </Button>
          </div>

          {/* Mobile menu button */}
          <button
            onClick={() => setIsOpen(!isOpen)}
            className="md:hidden p-2 rounded-lg hover:bg-muted transition-colors"
            aria-label="Toggle menu"
          >
            {isOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
          </button>
        </div>

        {/* Mobile Navigation */}
        {isOpen && (
          <div className="md:hidden py-4 space-y-2 border-t border-border">
            <Link href="/#about" className="block px-3 py-2 rounded-lg text-sm font-medium text-muted-foreground hover:text-primary hover:bg-muted transition-colors" onClick={() => setIsOpen(false)}>About</Link>
            <Link href="/#features" className="block px-3 py-2 rounded-lg text-sm font-medium text-muted-foreground hover:text-primary hover:bg-muted transition-colors" onClick={() => setIsOpen(false)}>Features</Link>
            <Link href="/#rules" className="block px-3 py-2 rounded-lg text-sm font-medium text-muted-foreground hover:text-primary hover:bg-muted transition-colors" onClick={() => setIsOpen(false)}>Rules</Link>
            <Link href="/verify" className="block px-3 py-2 rounded-lg text-sm font-medium text-muted-foreground hover:text-primary hover:bg-muted transition-colors" onClick={() => setIsOpen(false)}>Apply</Link>
            <Link href="/wiki" className="block px-3 py-2 rounded-lg text-sm font-medium text-muted-foreground hover:text-primary hover:bg-muted transition-colors" onClick={() => setIsOpen(false)}>Wiki</Link>
            <Link href="/arcade" className="block px-3 py-2 rounded-lg text-sm font-medium text-muted-foreground hover:text-primary hover:bg-muted transition-colors" onClick={() => setIsOpen(false)}>Arcade</Link>
            <Link href="/time" className="block px-3 py-2 rounded-lg text-sm font-medium text-muted-foreground hover:text-primary hover:bg-muted transition-colors" onClick={() => setIsOpen(false)}>Member Times</Link>
            <Button asChild className="w-full rounded-lg" onClick={() => setIsOpen(false)}>
              <Link href="/#join">Join Us</Link>
            </Button>
          </div>
        )}
      </div>
    </nav>
  )
}

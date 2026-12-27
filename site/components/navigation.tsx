"use client"

import { useState } from "react"
import Link from "next/link"
import { Menu, X } from "lucide-react"
import { Button } from "@/components/ui/button"

export function Navigation() {
  const [isOpen, setIsOpen] = useState(false)

  return (
    <nav className="sticky top-0 z-50 bg-card/80 backdrop-blur-xl border-b border-border shadow-sm">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="flex items-center justify-between h-16">
          <Link href="/" className="flex items-center gap-2 group">
            <div className="text-3xl transition-transform group-hover:scale-110">🐾</div>
            <span className="text-xl font-bold" style={{ fontFamily: "var(--font-display)" }}>
              <span className="gradient-text">The Den</span>
            </span>
          </Link>

          {/* Desktop Navigation */}
          <div className="hidden md:flex items-center gap-8">
            <Link
              href="#about"
              className="text-sm font-medium text-muted-foreground hover:text-primary transition-colors"
            >
              About
            </Link>
            <Link
              href="#features"
              className="text-sm font-medium text-muted-foreground hover:text-primary transition-colors"
            >
              Features
            </Link>
            <Link
              href="#rules"
              className="text-sm font-medium text-muted-foreground hover:text-primary transition-colors"
            >
              Rules
            </Link>
            <Link
              href="/time"
              className="text-sm font-medium text-muted-foreground hover:text-accent transition-colors"
            >
              Member Times
            </Link>
            <Button asChild size="sm" className="rounded-full">
              <Link href="#join">Join Us</Link>
            </Button>
          </div>

          {/* Mobile menu button */}
          <button
            onClick={() => setIsOpen(!isOpen)}
            className="md:hidden p-2 rounded-lg hover:bg-muted transition-colors"
          >
            {isOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
          </button>
        </div>

        {/* Mobile Navigation */}
        {isOpen && (
          <div className="md:hidden py-4 space-y-2">
            <Link
              href="#about"
              className="block px-3 py-2 rounded-lg text-sm font-medium text-muted-foreground hover:text-primary hover:bg-muted transition-colors"
              onClick={() => setIsOpen(false)}
            >
              About
            </Link>
            <Link
              href="#features"
              className="block px-3 py-2 rounded-lg text-sm font-medium text-muted-foreground hover:text-primary hover:bg-muted transition-colors"
              onClick={() => setIsOpen(false)}
            >
              Features
            </Link>
            <Link
              href="#rules"
              className="block px-3 py-2 rounded-lg text-sm font-medium text-muted-foreground hover:text-primary hover:bg-muted transition-colors"
              onClick={() => setIsOpen(false)}
            >
              Rules
            </Link>
            <Link
              href="/time"
              className="block px-3 py-2 rounded-lg text-sm font-medium text-muted-foreground hover:text-accent hover:bg-muted transition-colors"
              onClick={() => setIsOpen(false)}
            >
              Member Times
            </Link>
            <Button asChild className="w-full rounded-full" onClick={() => setIsOpen(false)}>
              <Link href="#join">Join Us</Link>
            </Button>
          </div>
        )}
      </div>
    </nav>
  )
}

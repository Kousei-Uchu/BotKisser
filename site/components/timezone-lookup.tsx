"use client"

import { useState, useEffect } from "react"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Button } from "@/components/ui/button"
import { Clock, Search, User, CalendarDays } from "lucide-react"
import { TimezoneSetup } from "@/components/timezone-setup"
import Image from "next/image"

interface UserTimezone {
  uuid: string
  discordUsername: string
  discordDisplayName?: string
  discordId: string
  avatarUrl?: string
  timezone: string
  updatedAt: string
}

export function TimezoneLookup() {
  const [searchQuery, setSearchQuery] = useState("")
  const [searchResult, setSearchResult] = useState<UserTimezone | null>(null)
  const [isSearching, setIsSearching] = useState(false)
  const [error, setError] = useState("")
  const [currentTime, setCurrentTime] = useState("")

  // Get username from URL if present (e.g., /time?@username or /time/@username)
  useEffect(() => {
    if (typeof window !== "undefined") {
      const params = new URLSearchParams(window.location.search)
      const usernameParam = params.get("@") || params.get("username")

      // Also check pathname for /time/@username format
      const pathname = window.location.pathname
      const match = pathname.match(/\/time\/@(.+)/)

      const username = usernameParam || (match ? match[1] : null)

      if (username) {
        setSearchQuery(username)
        handleSearch(username)
      }
    }
  }, [])

  // Update current time for the user every second
  useEffect(() => {
    if (!searchResult) {
      setCurrentTime("")
      return
    }

    const updateTime = () => {
      try {
        const now = new Date()
        const formatter = new Intl.DateTimeFormat("en-US", {
          timeZone: searchResult.timezone,
          hour: "2-digit",
          minute: "2-digit",
          second: "2-digit",
          hour12: true,
          weekday: "long",
          year: "numeric",
          month: "long",
          day: "numeric",
        })
        setCurrentTime(formatter.format(now))
      } catch (err) {
        setCurrentTime("Invalid timezone")
      }
    }

    updateTime()
    const interval = setInterval(updateTime, 1000)
    return () => clearInterval(interval)
  }, [searchResult])

  const handleSearch = async (query?: string) => {
    const searchTerm = query || searchQuery
    if (!searchTerm.trim()) return

    setIsSearching(true)
    setError("")
    setSearchResult(null)

    try {
      const response = await fetch(`/api/timezone/lookup?username=${encodeURIComponent(searchTerm.trim())}`)

      if (!response.ok) {
        if (response.status === 404) {
          setError("User not found. They may not have set up their timezone yet.")
        } else if (response.status === 401) {
          setError("You must sign in with Discord to search for members.")
        } else if (response.status === 403) {
          setError("You must be a member of The Den server to search for other members.")
        } else {
          setError("Failed to search for user. Please try again.")
        }
        return
      }

      const data = await response.json()
      setSearchResult(data)
    } catch (err) {
      setError("An error occurred while searching. Please try again.")
    } finally {
      setIsSearching(false)
    }
  }

  return (
    <section className="py-20 paw-pattern min-h-screen">
      <div className="max-w-5xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="text-center mb-12 space-y-4">
          <div className="flex items-center justify-center gap-3 mb-4">
            <Clock className="w-12 h-12 text-primary" />
          </div>
          <h1 className="text-4xl md:text-5xl font-bold" style={{ fontFamily: "var(--font-display)" }}>
            <span className="gradient-text">Member Timezones</span>
          </h1>
          <p className="text-xl text-muted-foreground max-w-2xl mx-auto leading-relaxed text-balance">
            See what time it is for other community members around the world! 🌍
          </p>
        </div>

        <div className="grid gap-8">
          {/* Search Section */}
          <Card className="border-2 shadow-xl">
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Search className="w-5 h-5" />
                Search Member
              </CardTitle>
              <CardDescription>
                Enter a Discord username or display name to see their current local time
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="flex gap-2">
                <Input
                  placeholder="Enter Discord username or display name..."
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  onKeyDown={(e) => e.key === "Enter" && handleSearch()}
                  className="flex-1"
                />
                <Button onClick={() => handleSearch()} disabled={isSearching}>
                  {isSearching ? "Searching..." : "Search"}
                </Button>
              </div>

              {error && (
                <div className="p-4 bg-destructive/10 border border-destructive/20 rounded-lg text-destructive text-sm">
                  {error}
                </div>
              )}

              {searchResult && currentTime && (
                <div className="p-6 bg-gradient-to-br from-primary/10 via-secondary/10 to-accent/10 rounded-xl border-2 border-primary/20 space-y-4">
                  <div className="flex items-center gap-3">
                    <div className="relative w-16 h-16 rounded-full overflow-hidden border-2 border-primary/30">
                      {searchResult.avatarUrl ? (
                        <Image
                          src={searchResult.avatarUrl || "/placeholder.svg"}
                          alt={`${searchResult.discordDisplayName || searchResult.discordUsername}'s avatar`}
                          fill
                          className="object-cover"
                        />
                      ) : (
                        <div className="w-full h-full bg-primary/20 flex items-center justify-center">
                          <User className="w-8 h-8 text-primary" />
                        </div>
                      )}
                    </div>
                    <div>
                      <h3 className="text-2xl font-bold" style={{ fontFamily: "var(--font-display)" }}>
                        {searchResult.discordDisplayName || searchResult.discordUsername}
                      </h3>
                      {searchResult.discordDisplayName && (
                        <p className="text-sm text-muted-foreground">@{searchResult.discordUsername}</p>
                      )}
                    </div>
                  </div>

                  <div className="p-4 bg-card rounded-lg">
                    <div className="flex items-center gap-2 mb-2">
                      <CalendarDays className="w-5 h-5 text-primary" />
                      <span className="font-semibold">Current Local Time:</span>
                    </div>
                    <p className="text-3xl font-bold" style={{ fontFamily: "var(--font-display)" }}>
                      {currentTime}
                    </p>
                  </div>
                </div>
              )}
            </CardContent>
          </Card>

          {/* Setup Section */}
          <TimezoneSetup />
        </div>
      </div>
    </section>
  )
}

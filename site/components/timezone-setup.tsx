"use client"

import { useState, useEffect } from "react"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { LogIn, Save } from "lucide-react"
import Image from "next/image"

const COMMON_TIMEZONES = [
  "America/New_York",
  "America/Chicago",
  "America/Denver",
  "America/Los_Angeles",
  "America/Anchorage",
  "Pacific/Honolulu",
  "Europe/London",
  "Europe/Paris",
  "Europe/Berlin",
  "Europe/Moscow",
  "Asia/Dubai",
  "Asia/Kolkata",
  "Asia/Shanghai",
  "Asia/Tokyo",
  "Asia/Seoul",
  "Australia/Sydney",
  "Australia/Melbourne",
  "Pacific/Auckland",
]

export function TimezoneSetup() {
  const [selectedTimezone, setSelectedTimezone] = useState("")
  const [isSaving, setIsSaving] = useState(false)
  const [message, setMessage] = useState<{ type: "success" | "error"; text: string } | null>(null)
  const [isAuthenticated, setIsAuthenticated] = useState(false)
  const [userInfo, setUserInfo] = useState<{
    username: string
    displayName?: string
    avatarUrl?: string
    id: string
  } | null>(null)

  useEffect(() => {
    // Check if user is authenticated
    checkAuth()

    // Check for auth errors in URL
    if (typeof window !== "undefined") {
      const params = new URLSearchParams(window.location.search)
      if (params.get("error") === "not_in_server") {
        setMessage({ type: "error", text: "You must be a member of The Den server to use this feature." })
      }
    }

    // Auto-detect timezone
    const detected = Intl.DateTimeFormat().resolvedOptions().timeZone
    if (detected) {
      setSelectedTimezone(detected)
    }
  }, [])

  const checkAuth = async () => {
    try {
      const response = await fetch("/api/auth/user")
      if (response.ok) {
        const data = await response.json()
        setIsAuthenticated(true)
        setUserInfo(data)
      }
    } catch (err) {
      // User not authenticated
    }
  }

  const handleDiscordLogin = () => {
    window.location.href = "/api/auth/discord?next=/time"
  }

  const handleSave = async () => {
    if (!selectedTimezone) {
      setMessage({ type: "error", text: "Please select a timezone" })
      return
    }

    setIsSaving(true)
    setMessage(null)

    try {
      const response = await fetch("/api/timezone/update", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          timezone: selectedTimezone,
        }),
      })

      if (!response.ok) {
        if (response.status === 403) {
          throw new Error("You must be a member of The Den server to use this feature.")
        }
        throw new Error("Failed to save timezone")
      }

      setMessage({ type: "success", text: "Timezone saved successfully! Others can now look up your time." })
    } catch (err) {
      setMessage({
        type: "error",
        text: err instanceof Error ? err.message : "Failed to save timezone. Please try again.",
      })
    } finally {
      setIsSaving(false)
    }
  }

  return (
    <Card className="border-2 shadow-xl">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Save className="w-5 h-5" />
          Set Up Your Timezone
        </CardTitle>
        <CardDescription>
          Sign in with Discord and set your timezone so others can see your current time
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {!isAuthenticated ? (
          <div className="text-center p-8 space-y-4">
            <p className="text-muted-foreground">Sign in with Discord to set up your timezone</p>
            <Button size="lg" onClick={handleDiscordLogin} className="rounded-full bg-[#5865F2] hover:bg-[#4752C4]">
              <LogIn className="w-5 h-5 mr-2" />
              Sign in with Discord
            </Button>
          </div>
        ) : (
          <>
            <div className="p-4 bg-primary/10 border border-primary/20 rounded-lg flex items-center gap-3">
              {userInfo?.avatarUrl && (
                <div className="relative w-10 h-10 rounded-full overflow-hidden border-2 border-primary/30">
                  <Image
                    src={userInfo.avatarUrl || "/placeholder.svg"}
                    alt={`${userInfo.displayName || userInfo.username}'s avatar`}
                    fill
                    className="object-cover"
                  />
                </div>
              )}
              <div>
                <p className="text-sm font-bold">{userInfo?.displayName || userInfo?.username}</p>
                {userInfo?.displayName && <p className="text-xs text-muted-foreground">@{userInfo?.username}</p>}
              </div>
            </div>

            <div className="space-y-2">
              <label className="text-sm font-medium">Select Your Timezone</label>
              <Select value={selectedTimezone} onValueChange={setSelectedTimezone}>
                <SelectTrigger>
                  <SelectValue placeholder="Choose your timezone" />
                </SelectTrigger>
                <SelectContent>
                  {COMMON_TIMEZONES.map((tz) => (
                    <SelectItem key={tz} value={tz}>
                      {tz}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
              <p className="text-xs text-muted-foreground">
                Auto-detected: {Intl.DateTimeFormat().resolvedOptions().timeZone}
              </p>
            </div>

            <Button onClick={handleSave} disabled={isSaving} className="w-full">
              {isSaving ? "Saving..." : "Save Timezone"}
            </Button>

            {message && (
              <div
                className={`p-4 rounded-lg text-sm ${
                  message.type === "success"
                    ? "bg-chart-2/10 border border-chart-2/20 text-chart-2"
                    : "bg-destructive/10 border border-destructive/20 text-destructive"
                }`}
              >
                {message.text}
              </div>
            )}
          </>
        )}
      </CardContent>
    </Card>
  )
}

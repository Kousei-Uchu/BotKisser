import { type NextRequest, NextResponse } from "next/server"
import { cookies } from "next/headers"

const REQUIRED_SERVER_ID = "1071601574616498248"

export async function GET(request: NextRequest) {
  try {
    const searchParams = request.nextUrl.searchParams
    const username = searchParams.get("username")

    if (!username) {
      return NextResponse.json({ error: "Username is required" }, { status: 400 })
    }

    const cookieStore = await cookies()
    const userSession = cookieStore.get("user_session")

    if (!userSession) {
      return NextResponse.json({ error: "You must be signed in to search for members" }, { status: 401 })
    }

    const user = JSON.parse(userSession.value)

    // Verify searcher is in the required server
    const guildsResponse = await fetch("https://discord.com/api/users/@me/guilds", {
      headers: {
        Authorization: `Bearer ${user.accessToken}`,
      },
    })

    if (guildsResponse.ok) {
      const guilds = await guildsResponse.json()
      const isInServer = guilds.some((guild: any) => guild.id === REQUIRED_SERVER_ID)

      if (!isInServer) {
        return NextResponse.json({ error: "You must be in the server to search for members" }, { status: 403 })
      }
    }

    const githubToken = process.env.GITHUB_TOKEN
    const githubRepo = process.env.GITHUB_REPO

    if (!githubToken || !githubRepo) {
      return NextResponse.json({ error: "GitHub integration not configured" }, { status: 500 })
    }

    const [owner, repo] = githubRepo.split("/")

    // List all timezone files
    const response = await fetch(`https://api.github.com/repos/${owner}/${repo}/contents/timezones`, {
      headers: {
        Authorization: `token ${githubToken}`,
        Accept: "application/vnd.github.v3+json",
      },
    })

    if (!response.ok) {
      throw new Error("Failed to fetch from GitHub")
    }

    const files = await response.json()

    for (const file of files) {
      if (file.type === "file" && file.name.endsWith(".json")) {
        const fileResponse = await fetch(file.download_url)
        const userData = await fileResponse.json()

        const usernameMatch = userData.discordUsername.toLowerCase() === username.toLowerCase()
        const displayNameMatch =
          userData.discordDisplayName && userData.discordDisplayName.toLowerCase() === username.toLowerCase()

        if (usernameMatch || displayNameMatch) {
          return NextResponse.json(userData)
        }
      }
    }

    return NextResponse.json({ error: "User not found" }, { status: 404 })
  } catch (error) {
    console.error("Timezone lookup error:", error)
    return NextResponse.json({ error: "Failed to lookup timezone" }, { status: 500 })
  }
}

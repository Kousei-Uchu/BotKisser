import { type NextRequest, NextResponse } from "next/server"
import { getWikiUser } from "@/lib/wiki-auth"
import { Buffer } from "buffer"

export async function POST(request: NextRequest) {
  try {
    const user = await getWikiUser()
    if (!user) return NextResponse.json({ error: "Not authenticated" }, { status: 401 })
    if (!user.guildMember) return NextResponse.json({ error: "You must be in the server to use this feature" }, { status: 403 })

    const { timezone } = await request.json()
    try {
      new Intl.DateTimeFormat("en", { timeZone: String(timezone || "-") })
    } catch {
      return NextResponse.json({ error: "Pick a valid timezone" }, { status: 400 })
    }

    // Generate UUID for user (use Discord ID as UUID for simplicity)
    const uuid = user.id

    const userData = {
      uuid,
      discordUsername: user.username,
      discordDisplayName: user.globalName || undefined,
      discordId: user.id,
      avatarUrl: user.avatar ? `https://cdn.discordapp.com/avatars/${user.id}/${user.avatar}.png?size=128` : undefined,
      timezone,
      updatedAt: new Date().toISOString(),
    }

    // Store in GitHub repo
    const githubToken = process.env.GITHUB_TOKEN
    const githubRepo = process.env.GITHUB_REPO // format: "owner/repo"

    if (!githubToken || !githubRepo) {
      return NextResponse.json(
        { error: "GitHub integration not configured. Please add GITHUB_TOKEN and GITHUB_REPO environment variables." },
        { status: 500 },
      )
    }

    // Create or update file in GitHub
    const filePath = `timezones/${uuid}.json`
    const [owner, repo] = githubRepo.split("/")

    // Check if file exists
    let sha: string | undefined
    try {
      const existingFile = await fetch(`https://api.github.com/repos/${owner}/${repo}/contents/${filePath}`, {
        headers: {
          Authorization: `token ${githubToken}`,
          Accept: "application/vnd.github.v3+json",
        },
      })

      if (existingFile.ok) {
        const data = await existingFile.json()
        sha = data.sha
      }
    } catch (err) {
      // File doesn't exist, that's okay
    }

    // Update or create file
    const response = await fetch(`https://api.github.com/repos/${owner}/${repo}/contents/${filePath}`, {
      method: "PUT",
      headers: {
        Authorization: `token ${githubToken}`,
        Accept: "application/vnd.github.v3+json",
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        message: `Update timezone for ${user.username}`,
        content: Buffer.from(JSON.stringify(userData, null, 2)).toString("base64"),
        ...(sha && { sha }),
      }),
    })

    if (!response.ok) {
      throw new Error("Failed to update GitHub")
    }

    return NextResponse.json({ success: true, data: userData })
  } catch (error) {
    console.error("Timezone update error:", error)
    return NextResponse.json({ error: "Failed to update timezone" }, { status: 500 })
  }
}

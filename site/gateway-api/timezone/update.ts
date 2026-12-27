import { json, readSession, isInRequiredServer } from "../_lib"

export async function POST(request: Request): Promise<Response> {
  try {
    const user = readSession(request)
    if (!user) return json({ error: "Not authenticated" }, 401)

    const { timezone } = await request.json()
    if (!timezone) return json({ error: "Timezone is required" }, 400)

    if ((await isInRequiredServer(user.accessToken)) === false) {
      return json({ error: "You must be in the server to use this feature" }, 403)
    }

    const uuid = user.id
    const userData = {
      uuid,
      discordUsername: user.username,
      discordDisplayName: user.displayName,
      discordId: user.id,
      avatarUrl: user.avatarUrl,
      timezone,
      updatedAt: new Date().toISOString(),
    }

    const githubToken = process.env.GITHUB_TOKEN
    const githubRepo = process.env.GITHUB_REPO
    if (!githubToken || !githubRepo) {
      return json(
        { error: "GitHub integration not configured. Please add GITHUB_TOKEN and GITHUB_REPO environment variables." },
        500,
      )
    }

    const filePath = `timezones/${uuid}.json`
    const [owner, repo] = githubRepo.split("/")
    const headers = { Authorization: `token ${githubToken}`, Accept: "application/vnd.github.v3+json" }

    let sha: string | undefined
    try {
      const existing = await fetch(`https://api.github.com/repos/${owner}/${repo}/contents/${filePath}`, { headers })
      if (existing.ok) sha = (await existing.json()).sha
    } catch {}

    const response = await fetch(`https://api.github.com/repos/${owner}/${repo}/contents/${filePath}`, {
      method: "PUT",
      headers: { ...headers, "Content-Type": "application/json" },
      body: JSON.stringify({
        message: `Update timezone for ${user.username}`,
        content: Buffer.from(JSON.stringify(userData, null, 2)).toString("base64"),
        ...(sha && { sha }),
      }),
    })
    if (!response.ok) throw new Error("Failed to update GitHub")

    return json({ success: true, data: userData })
  } catch (error) {
    console.error("Timezone update error:", error)
    return json({ error: "Failed to update timezone" }, 500)
  }
}

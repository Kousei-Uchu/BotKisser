import { json, readSession, isInRequiredServer } from "../_lib"

export async function GET(request: Request): Promise<Response> {
  try {
    const username = new URL(request.url).searchParams.get("username")
    if (!username) return json({ error: "Username is required" }, 400)

    const user = readSession(request)
    if (!user) return json({ error: "You must be signed in to search for members" }, 401)

    if ((await isInRequiredServer(user.accessToken)) === false) {
      return json({ error: "You must be in the server to search for members" }, 403)
    }

    const githubToken = process.env.GITHUB_TOKEN
    const githubRepo = process.env.GITHUB_REPO
    if (!githubToken || !githubRepo) return json({ error: "GitHub integration not configured" }, 500)

    const [owner, repo] = githubRepo.split("/")
    const response = await fetch(`https://api.github.com/repos/${owner}/${repo}/contents/timezones`, {
      headers: { Authorization: `token ${githubToken}`, Accept: "application/vnd.github.v3+json" },
    })
    if (!response.ok) throw new Error("Failed to fetch from GitHub")
    const files = await response.json()

    for (const file of files) {
      if (file.type === "file" && file.name.endsWith(".json")) {
        const userData = await (await fetch(file.download_url)).json()
        const usernameMatch = userData.discordUsername.toLowerCase() === username.toLowerCase()
        const displayNameMatch =
          userData.discordDisplayName && userData.discordDisplayName.toLowerCase() === username.toLowerCase()
        if (usernameMatch || displayNameMatch) return json(userData)
      }
    }

    return json({ error: "User not found" }, 404)
  } catch (error) {
    console.error("Timezone lookup error:", error)
    return json({ error: "Failed to lookup timezone" }, 500)
  }
}

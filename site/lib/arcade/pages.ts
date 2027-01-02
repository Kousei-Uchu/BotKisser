// The Activity's front page and game pages. games/ is copied next to the site when it deploys;
// in a checkout it sits one folder up.
import { existsSync, readFileSync } from "fs"
import path from "path"

const games = () => [path.join(process.cwd(), "games"), path.join(process.cwd(), "../games")].find(existsSync)!
const read = (file: string) => (existsSync(file) ? readFileSync(file, "utf8") : "")
const html = (body: string) => new Response(body, { headers: { "Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store" } })

export function shell() {
  const fill = (page: string, mark: string, value: string) => page.split(mark).join(value)
  let page = read(path.join(process.cwd(), "activity/shell.html"))
  page = fill(page, "__ID__", process.env.DISCORD_APP_ID || "")
  page = fill(page, "__MASCOT__", read(path.join(games(), "mascot.b64")))
  // the arcade soundtrack engine, inlined so it's one page
  return html(fill(page, "__MUSIC__", read(path.join(games(), "arcademix.js"))))
}

// A game with its own colours and layout, and the moving background every game shares
export function gamePage(slug: string) {
  const dir = games(), skin = read(path.join(dir, `${slug}.css`)), ambient = read(path.join(dir, "ambient.js"))
  return html(read(path.join(dir, `${slug}.html`)) + (skin && `<style>${skin}</style>`) + (ambient && `<script>${ambient}</script>`))
}

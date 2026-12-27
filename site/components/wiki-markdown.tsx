import React from "react"

function escapeHtml(s: string) {
  return s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
}

function inline(text: string) {
  // links [text](url)
  const parts: React.ReactNode[] = []
  let rest = text
  let key = 0
  const re = /\[([^\]]+)\]\(([^)]+)\)/g
  let last = 0
  let m: RegExpExecArray | null
  while ((m = re.exec(rest))) {
    if (m.index > last) parts.push(rest.slice(last, m.index))
    parts.push(<a key={key++} href={m[2]} className="text-primary hover:underline">{m[1]}</a>)
    last = m.index + m[0].length
  }
  if (last < rest.length) parts.push(rest.slice(last))
  return parts.length ? parts : text
}

export function WikiMarkdown({ body }: { body: string }) {
  if (body.startsWith("[[EMBED:") && body.endsWith("]]")) {
    const src = body.slice(8, -2)
    return <iframe src={src} title="Wiki content" className="w-full border border-border rounded-xl bg-[#0c100e]" style={{ minHeight: "75vh" }} />
  }
  const lines = body.split(/\r?\n/)
  const blocks: React.ReactNode[] = []
  let list: string[] = []
  let key = 0
  const flushList = () => {
    if (!list.length) return
    blocks.push(<ul key={key++} className="list-disc pl-6 space-y-1 text-muted-foreground">{list.map((item, i) => <li key={i}>{inline(item)}</li>)}</ul>)
    list = []
  }
  for (const raw of lines) {
    const line = raw.trimEnd()
    if (/^\s*[-*]\s+/.test(line)) { list.push(line.replace(/^\s*[-*]\s+/, "")); continue }
    flushList()
    if (!line.trim()) continue
    if (line.startsWith("# ")) blocks.push(<h1 key={key++} className="text-3xl font-bold tracking-[-0.5px] mt-2 mb-4">{inline(line.slice(2))}</h1>)
    else if (line.startsWith("## ")) blocks.push(<h2 key={key++} className="text-xl font-semibold mt-8 mb-3">{inline(line.slice(3))}</h2>)
    else if (line.startsWith("### ")) blocks.push(<h3 key={key++} className="text-lg font-semibold mt-6 mb-2">{inline(line.slice(4))}</h3>)
    else blocks.push(<p key={key++} className="text-muted-foreground leading-relaxed my-3">{inline(line)}</p>)
  }
  flushList()
  return <div>{blocks}</div>
}

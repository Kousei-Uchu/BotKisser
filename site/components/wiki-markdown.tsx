import React from "react"

// Wiki text is written by members: only ordinary web, mail and same-site addresses become links
function safeUrl(url: string) {
  const u = url.trim()
  return /^(https?:\/\/|mailto:|#|\/(?![\/\\]))/i.test(u) ? u : null
}
// pictures load by themselves, so another host would see every reader's IP address
const imageAllowed = (url: string) => /^(\/(?![\/\\])|https:\/\/(cdn|media)\.discordapp\.(com|net)\/)/i.test(url.trim())
const isWord = (c: string | undefined) => !!c && /[A-Za-z0-9]/.test(c)

function inlineNodes(text: string): React.ReactNode[] {
  const out: React.ReactNode[] = []
  let i = 0
  let key = 0
  const pushText = (t: string) => { if (t) out.push(t) }
  while (i < text.length) {
    // image ![alt](src)
    if (text[i] === "!" && text[i + 1] === "[") {
      const endAlt = text.indexOf("](", i + 2)
      if (endAlt !== -1) {
        const endSrc = text.indexOf(")", endAlt + 2)
        if (endSrc !== -1 && imageAllowed(text.slice(endAlt + 2, endSrc))) {
          const alt = text.slice(i + 2, endAlt)
          const src = text.slice(endAlt + 2, endSrc)
          out.push(<img key={key++} src={src} alt={alt} className="my-4 max-w-full rounded-lg border border-border" />)
          i = endSrc + 1
          continue
        }
      }
    }
    // link [text](url)
    if (text[i] === "[") {
      const endText = text.indexOf("](", i + 1)
      if (endText !== -1) {
        const endUrl = text.indexOf(")", endText + 2)
        if (endUrl !== -1 && safeUrl(text.slice(endText + 2, endUrl))) {
          const label = text.slice(i + 1, endText)
          const href = text.slice(endText + 2, endUrl)
          const ext = /^https?:\/\//.test(href)
          out.push(<a key={key++} href={href} className="text-primary hover:underline" target={ext ? "_blank" : undefined} rel={ext ? "noreferrer" : undefined}>{inlineNodes(label)}</a>)
          i = endUrl + 1
          continue
        }
      }
    }
    // inline code
    if (text[i] === "`") {
      const end = text.indexOf("`", i + 1)
      if (end !== -1) {
        out.push(<code key={key++} className="px-1.5 py-0.5 rounded bg-muted text-foreground text-[0.9em] font-mono">{text.slice(i + 1, end)}</code>)
        i = end + 1
        continue
      }
    }
    // bold **text** or __text__
    if (text.startsWith("**", i) || (text.startsWith("__", i) && !isWord(text[i - 1]))) {
      const delim = text.slice(i, i + 2)
      const end = text.indexOf(delim, i + 2)
      if (end !== -1) {
        out.push(<strong key={key++} className="text-foreground font-semibold">{inlineNodes(text.slice(i + 2, end))}</strong>)
        i = end + 2
        continue
      }
    }
    // italic *text* or _text_
    if ((text[i] === "*" || (text[i] === "_" && !isWord(text[i - 1]))) && text[i + 1] !== text[i]) {
      const delim = text[i]
      const end = text.indexOf(delim, i + 1)
      if (end > i + 1 && (delim === "*" || !isWord(text[end + 1]))) {
        out.push(<em key={key++}>{inlineNodes(text.slice(i + 1, end))}</em>)
        i = end + 1
        continue
      }
    }
    // plain text up to next special char
    let j = i + 1
    while (j < text.length && !"![`*_".includes(text[j])) j++
    pushText(text.slice(i, j))
    i = j
  }
  return out.length ? out : [text]
}

type Block =
  | { t: "h"; level: number; text: string }
  | { t: "p"; text: string }
  | { t: "ul"; items: string[] }
  | { t: "ol"; items: string[] }
  | { t: "quote"; lines: string[] }
  | { t: "hr" }
  | { t: "code"; lang: string; text: string }
  | { t: "table"; header: string[]; rows: string[][] }
  | { t: "details"; summary: string; body: string }

export const headingId = (t: string) => t.toLowerCase().replace(/[*`]/g, "").replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "")

function parseTable(lines: string[], start: number): { block: Block; next: number } | null {
  const row = (l: string) => l.trim().replace(/^\|/, "").replace(/\|$/, "").split("|").map((c) => c.trim())
  if (!lines[start].trim().startsWith("|")) return null
  if (start + 1 >= lines.length) return null
  const sep = lines[start + 1].trim()
  if (!/^\|?[\s:-]+\|[\s|:-]*$/.test(sep)) return null
  const header = row(lines[start])
  const rows: string[][] = []
  let i = start + 2
  while (i < lines.length && lines[i].trim().startsWith("|")) {
    rows.push(row(lines[i]))
    i++
  }
  return { block: { t: "table", header, rows }, next: i }
}

function parseBlocks(body: string): Block[] {
  const lines = body.replace(/\r\n?/g, "\n").split("\n")
  const blocks: Block[] = []
  let i = 0
  while (i < lines.length) {
    const line = lines[i]
    const trim = line.trim()
    if (!trim) { i++; continue }

    if (trim.startsWith("```")) {
      const lang = trim.slice(3).trim()
      i++
      const code: string[] = []
      while (i < lines.length && !lines[i].trim().startsWith("```")) { code.push(lines[i]); i++ }
      if (i < lines.length) i++
      blocks.push({ t: "code", lang, text: code.join("\n") })
      continue
    }

    if (trim.toLowerCase().startsWith(":::details")) {
      const summary = trim.slice(":::details".length).trim() || "Details"
      i++
      const inner: string[] = []
      while (i < lines.length && lines[i].trim() !== ":::") { inner.push(lines[i]); i++ }
      if (i < lines.length) i++
      blocks.push({ t: "details", summary, body: inner.join("\n").trim() })
      continue
    }

    const table = parseTable(lines, i)
    if (table) { blocks.push(table.block); i = table.next; continue }

    if (/^(-{3,}|\*{3,}|_{3,})$/.test(trim)) { blocks.push({ t: "hr" }); i++; continue }

    const hm = trim.match(/^(#{1,6})\s+(.*)$/)
    if (hm) { blocks.push({ t: "h", level: hm[1].length, text: hm[2] }); i++; continue }

    if (trim.startsWith("> ")) {
      const q: string[] = []
      while (i < lines.length && lines[i].trim().startsWith("> ")) { q.push(lines[i].trim().slice(2)); i++ }
      blocks.push({ t: "quote", lines: q })
      continue
    }

    if (/^[-*+]\s+/.test(trim)) {
      const items: string[] = []
      while (i < lines.length && /^\s*[-*+]\s+/.test(lines[i])) { items.push(lines[i].replace(/^\s*[-*+]\s+/, "")); i++ }
      blocks.push({ t: "ul", items })
      continue
    }

    if (/^\d+\.\s+/.test(trim)) {
      const items: string[] = []
      while (i < lines.length && /^\s*\d+\.\s+/.test(lines[i])) { items.push(lines[i].replace(/^\s*\d+\.\s+/, "")); i++ }
      blocks.push({ t: "ol", items })
      continue
    }

    const p: string[] = [trim]
    i++
    while (i < lines.length) {
      const t2 = lines[i].trim()
      if (!t2) break
      if (t2.startsWith("```") || t2.startsWith("#") || t2.startsWith("> ") || /^[-*+]\s+/.test(t2) || /^\d+\.\s+/.test(t2) || /^(-{3,}|\*{3,}|_{3,})$/.test(t2)) break
      if (t2.startsWith("|") && i + 1 < lines.length && /^\|?[\s:-]+\|[\s|:-]*$/.test(lines[i + 1].trim())) break
      p.push(t2); i++
    }
    blocks.push({ t: "p", text: p.join(" ") })
  }
  return blocks
}

export function WikiMarkdown({ body }: { body: string }) {
  const embed = body.match(/^\[\[EMBED:(.+)\]\]$/)
  if (embed) {
    const src = safeUrl(embed[1]) || "/wiki"
    return (
      <div className="border border-border rounded-xl bg-card/40 p-6">
        <p className="text-muted-foreground">This page used to be an embedded archive.</p>
        <a href={src} className="mt-3 inline-flex text-primary hover:underline" target="_blank" rel="noreferrer">Open archive →</a>
      </div>
    )
  }

  const blocks = parseBlocks(body)
  return (
    <div className="wiki-markdown">
      {blocks.map((b, idx) => {
        if (b.t === "h") {
          const Tag = (`h${Math.min(6, b.level)}`) as "h1" | "h2" | "h3" | "h4" | "h5" | "h6"
          const cls = b.level === 1
            ? "text-3xl font-bold tracking-[-0.5px] mt-2 mb-4 text-foreground"
            : b.level === 2
            ? "text-xl font-semibold mt-8 mb-3 text-foreground"
            : b.level === 3
            ? "text-lg font-semibold mt-6 mb-2 text-foreground"
            : "text-base font-semibold mt-4 mb-2 text-foreground"
          return <Tag key={idx} id={headingId(b.text)} className={`${cls} scroll-mt-24`}>{inlineNodes(b.text)}</Tag>
        }
        if (b.t === "p") return <p key={idx} className="text-muted-foreground leading-relaxed my-3">{inlineNodes(b.text)}</p>
        if (b.t === "ul") return <ul key={idx} className="list-disc pl-6 space-y-1 my-3 text-muted-foreground">{b.items.map((it, i) => <li key={i}>{inlineNodes(it)}</li>)}</ul>
        if (b.t === "ol") return <ol key={idx} className="list-decimal pl-6 space-y-1 my-3 text-muted-foreground">{b.items.map((it, i) => <li key={i}>{inlineNodes(it)}</li>)}</ol>
        if (b.t === "quote") return <blockquote key={idx} className="border-l-2 border-primary/50 pl-4 my-4 text-muted-foreground italic">{b.lines.map((l, i) => <p key={i} className="my-1">{inlineNodes(l)}</p>)}</blockquote>
        if (b.t === "hr") return <hr key={idx} className="my-6 border-border" />
        if (b.t === "details") return (
          <details key={idx} className="my-4 rounded-lg border border-border bg-card/50 p-4">
            <summary className="cursor-pointer font-medium text-foreground">{inlineNodes(b.summary)}</summary>
            <div className="mt-3">
              <WikiMarkdown body={b.body} />
            </div>
          </details>
        )
        if (b.t === "code") return (
          <pre key={idx} className="my-4 overflow-x-auto rounded-lg border border-border bg-[#0c100e] p-4 text-sm">
            <code className="font-mono text-foreground/90">{b.text}</code>
          </pre>
        )
        if (b.t === "table") return (
          <div key={idx} className="my-4 overflow-x-auto">
            <table className="w-full text-sm border-collapse">
              <thead>
                <tr className="border-b border-border">{b.header.map((h, i) => <th key={i} className="text-left py-2 px-3 font-semibold text-foreground">{inlineNodes(h)}</th>)}</tr>
              </thead>
              <tbody>
                {b.rows.map((row, ri) => (
                  <tr key={ri} className="border-b border-border/60">{row.map((c, ci) => <td key={ci} className="py-2 px-3 text-muted-foreground align-top">{inlineNodes(c)}</td>)}</tr>
                ))}
              </tbody>
            </table>
          </div>
        )
        return null
      })}
    </div>
  )
}

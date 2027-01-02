// Line diffs, three-way merge and blame.
export type DiffLine = { op: "same" | "add" | "del"; text: string }
type Hunk = { start: number; end: number; lines: string[] }

const split = (s: string) => s.replace(/\r\n?/g, "\n").split("\n")

export function diffLines(a: string[], b: string[]): DiffLine[] {
  let head = 0
  while (head < a.length && head < b.length && a[head] === b[head]) head++
  let tail = 0
  while (tail < a.length - head && tail < b.length - head && a[a.length - 1 - tail] === b[b.length - 1 - tail]) tail++
  const x = a.slice(head, a.length - tail), y = b.slice(head, b.length - tail)
  const out: DiffLine[] = a.slice(0, head).map((text) => ({ op: "same", text }))
  if (x.length * y.length > 4_000_000) {
    // too big to compare line by line: show it as replaced
    out.push(...x.map((text) => ({ op: "del" as const, text })), ...y.map((text) => ({ op: "add" as const, text })))
  } else {
    const t = Array.from({ length: x.length + 1 }, () => new Uint32Array(y.length + 1))
    for (let i = x.length - 1; i >= 0; i--)
      for (let j = y.length - 1; j >= 0; j--) t[i][j] = x[i] === y[j] ? t[i + 1][j + 1] + 1 : Math.max(t[i + 1][j], t[i][j + 1])
    let i = 0, j = 0
    while (i < x.length || j < y.length) {
      if (i < x.length && j < y.length && x[i] === y[j]) { out.push({ op: "same", text: x[i] }); i++; j++ }
      else if (i < x.length && (j >= y.length || t[i + 1][j] >= t[i][j + 1])) out.push({ op: "del", text: x[i++] })
      else out.push({ op: "add", text: y[j++] })
    }
  }
  return out.concat(a.slice(a.length - tail).map((text) => ({ op: "same", text })))
}

export const diffText = (a: string, b: string) => diffLines(split(a), split(b))

function hunks(base: string[], next: string[]): Hunk[] {
  const out: Hunk[] = []
  let at = 0, open: Hunk | null = null
  for (const line of diffLines(base, next)) {
    if (line.op === "same") { if (open) out.push(open); open = null; at++; continue }
    open ||= { start: at, end: at, lines: [] }
    if (line.op === "del") open.end = ++at
    else open.lines.push(line.text)
  }
  if (open) out.push(open)
  return out
}

/** Combines two edits of the same text. Returns null when they touch the same lines. */
export function merge3(base: string, ours: string, theirs: string): string | null {
  if (ours === base || ours === theirs) return theirs
  if (theirs === base) return ours
  const b = split(base)
  const all = [...hunks(b, split(ours)), ...hunks(b, split(theirs))].sort((p, q) => p.start - q.start || p.end - q.end)
  const out: string[] = []
  let at = 0, last: Hunk | null = null
  for (const h of all) {
    if (last && h.start <= last.end) {
      if (h.start === last.start && h.end === last.end && h.lines.join("\n") === last.lines.join("\n")) continue
      return null
    }
    out.push(...b.slice(at, h.start), ...h.lines)
    at = h.end
    last = h
  }
  return out.concat(b.slice(at)).join("\n")
}

/** Attributes every line of the newest version to the version that introduced it. Versions run oldest first. */
export function blame<T>(versions: { content: string; meta: T }[]): { text: string; meta: T }[] {
  let lines: { text: string; meta: T }[] = []
  for (const v of versions) {
    let i = 0
    const next: { text: string; meta: T }[] = []
    for (const d of diffLines(lines.map((l) => l.text), split(v.content))) {
      if (d.op === "same") next.push(lines[i++])
      else if (d.op === "del") i++
      else next.push({ text: d.text, meta: v.meta })
    }
    lines = next
  }
  return lines
}

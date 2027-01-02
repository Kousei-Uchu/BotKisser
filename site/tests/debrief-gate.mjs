// Debrief gate, countdown and progress checks against a built site, with Redis faked in a file.
// From site/: npx next build && node tests/debrief-gate.mjs
import { spawn } from "node:child_process"
import assert from "node:assert/strict"
import fs from "node:fs"
import os from "node:os"
import path from "node:path"

const dir = fs.mkdtempSync(path.join(os.tmpdir(), "gate-")), KV = path.join(dir, "kv.json"), FAKE = path.join(dir, "fake.mjs")
fs.writeFileSync(KV, "{}")
fs.writeFileSync(FAKE, `
import fs from "node:fs"
const real = globalThis.fetch
globalThis.fetch = async (u, o = {}) => {
  if (!String(u).startsWith("http://redis.fake")) return real(u, o)
  const [c, k, v] = JSON.parse(o.body), kv = JSON.parse(fs.readFileSync(process.env.KV, "utf8"))
  let result = null
  if (c === "SET") { kv[k] = v; fs.writeFileSync(process.env.KV, JSON.stringify(kv)); result = "OK" }
  if (c === "GET") result = kv[k] ?? null
  if (c === "EXPIRE") result = +(k in kv)
  return Response.json({ result })
}
`)
const server = spawn("node", ["node_modules/next/dist/bin/next", "start", "-p", "3120"], { stdio: "ignore",
  env: { ...process.env, KV, NODE_OPTIONS: `--import ${FAKE}`, UPSTASH_REDIS_REST_URL: "http://redis.fake", UPSTASH_REDIS_REST_TOKEN: "x" } })
process.on("exit", () => server.kill())
for (let i = 0; ; i++) {
  try { await fetch("http://localhost:3120/api/countdown", { method: "POST" }); break }
  catch (e) { if (i > 100) throw e; await new Promise((r) => setTimeout(r, 200)) }
}
const set = async (k, v) => fs.writeFileSync(KV, JSON.stringify({ ...JSON.parse(fs.readFileSync(KV, "utf8")), [k]: JSON.stringify(v) }))
const call = async (path, body = {}) => {
  const r = await fetch("http://localhost:3120/api/" + path, { method: "POST", body: JSON.stringify(body) })
  return r.ok ? r.json() : r.status
}
const d = (session, go) => call("debrief", { session, go })
const REC = { pages: {}, base: "rxyz", release: "2099-01-01T00:00:00", winter: true, debug_ids: ["9"], debug_key: "k3y" }
const rec = (patch = {}) => set("arc:debrief", Object.assign(REC, patch))
await rec()
for (const [k, uid, mode] of [["s1", "1", "debrief"], ["dbg", "9", "debug"], ["other", "2", "debug"], ["v_ok", "9", "view:2"], ["v_no", "1", "view:2"], ["v_none", "9", "view:7"], ["v_bad", "9", "view:x"]])
  await set("sess:" + k, { uid, mode })
let r = await d("s1"); assert(r.winter && !("release" in r))
r = await d("s1", "countdown"); assert(r.winter && !r.teaser)
await set("ws:p:1", { done: true })
assert((await d("s1")).winter)
r = await d("s1", "countdown"); assert(r.teaser && r.release)
assert((await d("dbg")).winter); assert((await d("dbg", "countdown")).teaser); assert((await d("other", "countdown")).winter)
r = await d("dbg", "debrief"); assert(r.url && !("release" in r))
for (const s of ["s1", "other"]) assert.equal((await d(s, "debrief")).url, "/winter")
assert.equal(await d("nope"), 401)
assert.equal(await call("countdown"), 403); assert.equal(await call("countdown", { debug: "wrong" }), 403)
assert.equal((await call("countdown", { debug: "k3y" })).url, "/debrief")
await rec({ pages: { 2: "tok2" } })
r = await d("v_ok"); assert(r.url.startsWith("/debrief/rxyz/u/tok2") && !r.winter)
assert.equal(await d("v_no"), 403); assert.equal((await d("v_none")).url, "/debrief/no-debrief"); assert((await d("v_bad")).winter)
await rec({ release: "2020-01-01T00:00:00", pages: { 1: "member-page" } })
assert((await d("other", "countdown")).winter)
r = await d("s1", "countdown"); assert(!r.teaser && r.url === "/debrief/rxyz/u/member-page?guided")
await rec({ winter: false }); assert((await d("other")).url)
assert.equal((await call("countdown")).url, "/debrief")
await rec({ release: "2099-01-01T00:00:00" }); assert((await d("other")).teaser); assert((await call("countdown")).release)
const page = { page: "member-page", year: 2026, view: "server", slide: 4, total: 58 }
assert.deepEqual(await call("debrief/progress", page), { ok: true })
for (const bad of [null, "", "made-up", 5]) assert.equal(await call("debrief/progress", { ...page, page: bad }), 401)
assert.equal(await call("debrief/progress", { ...page, slide: 59 }), 400)
assert.equal(await call("debrief/progress", { ...page, slide: true }), 400)
console.log("all gate checks passed")
process.exit(0)

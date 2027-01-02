// Core wiki logic: merging two people's edits, blame, and who may read or publish what.
// Run with: node --experimental-strip-types --test tests/wiki-lib.mjs
import test from "node:test"
import assert from "node:assert/strict"
import { merge3, blame, diffText } from "../lib/wiki-diff.ts"
import { canSee, canEdit, canPublish, levelFromUser } from "../lib/wiki-permissions.ts"

const base = "one\ntwo\nthree\nfour\nfive"

test("merge keeps edits to different lines", () => {
  assert.equal(merge3(base, base.replace("one", "ONE"), base.replace("five", "FIVE")), "ONE\ntwo\nthree\nfour\nFIVE")
})
test("merge refuses two different edits to one line", () => {
  assert.equal(merge3(base, base.replace("two", "A"), base.replace("two", "B")), null)
})
test("merge accepts the same edit made twice", () => {
  const same = base.replace("two", "A")
  assert.equal(merge3(base, same, same), same)
})
test("blame credits each line to the version that wrote it", () => {
  const lines = blame([{ content: "a\nb", meta: 1 }, { content: "a\nc\nb", meta: 2 }])
  assert.deepEqual(lines.map((l) => l.meta), [1, 2, 1])
})
test("diff ignores Windows line endings", () => {
  assert.ok(diffText("a\r\nb", "a\nb").every((l) => l.op === "same"))
})

const page = (slug, group, access = "member") => ({ slug: slug.split("/"), group, access })
test("people outside the server are public", () => {
  assert.equal(levelFromUser(null), "public")
  assert.equal(levelFromUser({ guildMember: false, permissionLevel: "Admin" }), "public")
})
test("members publish ordinary pages but only suggest changes to core ones", () => {
  assert.ok(canPublish(page("community/x", "Community"), "member"))
  const core = page("the-den/rules", "The Den", "public")
  assert.ok(canEdit(core, "member"))
  assert.ok(!canPublish(core, "member"))
  assert.ok(canPublish(core, "staff"))
})
test("restricted pages stay restricted", () => {
  assert.ok(!canSee("staff", "member"))
  assert.ok(!canSee("admin", "staff"))
  assert.ok(!canSee("nonsense", "admin"))
  assert.ok(!canEdit(page("the-den/about", "The Den", "public"), "public"))
})

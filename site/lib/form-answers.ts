// Checks answers against the form's own questions, so leaving a field out can't skip its rules.
export function checkAnswers(form: any, raw: Record<string, unknown>): { answers: Record<string, string>; error?: string } {
  const answers: Record<string, string> = {}
  for (const q of form.questions || []) {
    const given = raw[q.id]
    const value = ["string", "number", "boolean"].includes(typeof given) ? String(given).trim().slice(0, Math.min(Number(q.maxLength) || 2000, 2000)) : ""
    const fail = (error: string) => ({ answers, error: `${q.label}: ${error}` })
    if (!value) {
      if (q.required) return fail("this is required")
      continue
    }
    if (q.validation === "age" || q.id === "age") {
      if (!/^\d{1,3}$/.test(value)) return fail("enter a number")
      if (Number(value) < 13) return fail("you need to be at least 13 to join")
    }
    if (q.validation === "reddit" && !value.includes("u/")) return fail("include u/")
    if (q.validation === "url" && !value.startsWith("https://")) return fail("use a https:// link")
    if (q.validation === "birthday" && !/^\d{2}\/\d{2}\/\d{4}$/.test(value)) return fail("use DD/MM/YYYY")
    if (q.type === "select" && q.options?.length && !q.options.includes(value)) return fail("choose one of the options")
    answers[q.id] = value
  }
  return { answers }
}

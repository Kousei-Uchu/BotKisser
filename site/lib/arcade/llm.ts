// Gemini, through its OpenAI-style endpoint. Replies are always a JSON object.
export async function llm(system: string, user: string, judge = false, strict = true): Promise<any> {
  const res = await fetch("https://generativelanguage.googleapis.com/v1beta/openai/chat/completions", {
    method: "POST", cache: "no-store", signal: AbortSignal.timeout(judge ? 20_000 : 45_000),
    headers: { Authorization: `Bearer ${process.env.GEMINI_API_KEY}`, "Content-Type": "application/json" },
    body: JSON.stringify({ model: process.env.GEMINI_MODEL || "gemini-2.5-flash",
      messages: [{ role: "system", content: system }, { role: "user", content: user }],
      // judging also gets no randomness and no thinking delay
      ...(strict && { response_format: { type: "json_object" }, ...(judge && { temperature: 0, reasoning_effort: "none" }) }) }),
  })
  if (res.status === 400 && strict) return llm(system, user, judge, false)
  if (!res.ok) throw new Error(`Model ${res.status}`)
  const text: string = (await res.json()).choices[0].message.content
  return JSON.parse(text.slice(text.indexOf("{"), text.lastIndexOf("}") + 1))
}

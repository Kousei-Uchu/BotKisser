import { NextResponse } from "next/server"

const UPSTASH_URL = process.env.UPSTASH_REDIS_REST_URL || process.env.KV_REST_API_URL
const UPSTASH_TOKEN = process.env.UPSTASH_REDIS_REST_TOKEN || process.env.KV_REST_API_TOKEN

const DEFAULT = {
  forms: [
    {
      id: "den-application",
      name: "Den Application",
      enabled: true,
      description: "Main Den application / verification form.",
      questions: [
        { id:"preferredName", type:"text", label:"What's your preferred name?", required:true },
        { id:"pronouns", type:"text", label:"What pronouns do you feel comfortable with?", required:true },
        { id:"redditUsername", type:"text", label:"What is your Reddit username? Include 'u/' (optional)", required:false, placeholder:"u/yourname", validation:"reddit" },
        { id:"pronounsPage", type:"text", label:"Please link your pronouns page (optional)", required:false, placeholder:"https://...", validation:"url" },
        { id:"about", type:"textarea", label:"Tell me about you! (max 1024 chars)", required:true, maxLength:1024 },
        { id:"age", type:"text", label:"How old are you?", required:true, validation:"age" },
        { id:"birthday", type:"text", label:"Birthday? Format DD/MM/YYYY (optional)", required:false, placeholder:"DD/MM/YYYY", validation:"birthday" },
        { id:"favouriteQuote", type:"text", label:"Favourite quote (optional)", required:false },
        { id:"fursonaName", type:"text", label:"Fursona's name?", required:true },
        { id:"fursonaSpecies", type:"text", label:"Fursona species?", required:true },
        { id:"aboutFursona", type:"textarea", label:"About your fursona? (max 1024 chars)", required:true, maxLength:1024 },
        { id:"joinGoals", type:"textarea", label:"What are you hoping to get out of joining?", required:true, maxLength:1024 },
        { id:"discoverySource", type:"text", label:"Where did you find out about us? (optional)", required:false },
        { id:"timezone", type:"timezone", label:"What timezone are you in? (optional)", required:false },
      ],
    }
  ]
}

export async function GET() {
  if (!UPSTASH_URL || !UPSTASH_TOKEN) return NextResponse.json(DEFAULT)
  try {
    const res = await fetch(UPSTASH_URL, {
      method: "POST",
      headers: { Authorization: `Bearer ${UPSTASH_TOKEN}`, "Content-Type": "application/json" },
      body: JSON.stringify(["GET", "site:forms"]),
      cache: "no-store",
    })
    const data = await res.json() as any
    if (data?.result) {
      const parsed = JSON.parse(data.result)
      if (parsed && Array.isArray(parsed.forms)) return NextResponse.json(parsed)
    }
  } catch {}
  return NextResponse.json(DEFAULT)
}

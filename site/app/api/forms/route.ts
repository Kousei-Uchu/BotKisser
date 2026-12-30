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
        { id:"preferredName", type:"text", label:"What's your preferred name?", published:true, required:true },
        { id:"pronouns", type:"text", label:"What pronouns do you feel comfortable with?", published:true, required:true },
        { id:"redditUsername", type:"text", label:"What is your Reddit username? Include 'u/' (optional)", published:true, required:false, placeholder:"u/yourname", validation:"reddit" },
        { id:"pronounsPage", type:"text", label:"Please link your pronouns page (optional)", published:true, required:false, placeholder:"https://...", validation:"url" },
        { id:"about", type:"textarea", label:"Tell me about you! (max 1024 chars)", published:true, required:true, maxLength:1024 },
        { id:"age", type:"text", label:"How old are you?", published:false, required:true, validation:"age" },
        { id:"birthday", type:"text", label:"Birthday? Format DD/MM/YYYY (optional)", published:false, required:false, placeholder:"DD/MM/YYYY", validation:"birthday" },
        { id:"favouriteQuote", type:"text", label:"Favourite quote (optional)", published:true, required:false },
        { id:"fursonaName", type:"text", label:"Fursona's name?", published:true, required:true },
        { id:"fursonaSpecies", type:"text", label:"Fursona species?", published:true, required:true },
        { id:"aboutFursona", type:"textarea", label:"About your fursona? (max 1024 chars)", published:true, required:true, maxLength:1024 },
        { id:"joinGoals", type:"textarea", label:"What are you hoping to get out of joining?", published:false, required:true, maxLength:1024 },
        { id:"discoverySource", type:"text", label:"Where did you find out about us? (optional)", published:false, required:false },
        { id:"timezone", type:"timezone", label:"What timezone are you in? (optional)", published:true, required:false },
      ],
    },
    {
      id: "ban-appeal",
      name: "Ban Appeal",
      enabled: true,
      description: "Appeal a ban from The Den. Requires Discord sign-in.",
      questions: [
        { id:"preferredName", type:"text", label:"What's your preferred name?", required:true, description:"The name you'd like us to use.", published:false },
        { id:"banReason", type:"text", label:"Why were you banned? (if you know)", required:false, description:"If you're not sure, that's okay.", published:false },
        { id:"whatHappened", type:"textarea", label:"What happened?", required:true, maxLength:2000, description:"Explain what happened from your perspective.", published:false },
        { id:"whyReturn", type:"textarea", label:"Why do you want to return / what will be different?", required:true, maxLength:2000, description:"Help us understand what will be different if you're unbanned.", published:false },
        { id:"anythingElse", type:"textarea", label:"Anything else staff should know? (optional)", required:false, maxLength:2000, description:"Optional.", published:false },
      ],
    },
    {
      id: "moderator-application",
      name: "Moderator Application",
      enabled: true,
      description: "Apply to help moderate The Den.",
      questions: [
        { id:"preferredName", type:"text", label:"Preferred name", required:true, description:"What should we call you?", published:false },
        { id:"age", type:"number", label:"How old are you?", required:true, validation:"age", description:"Required.", published:false, min:13, max:120 },
        { id:"timezone", type:"timezone", label:"What timezone are you in?", required:true, description:"Used to understand availability.", published:false },
        { id:"availability", type:"textarea", label:"Availability", required:true, maxLength:1000, description:"When are you usually around? (days/times, timezone context welcome)", published:false },
        { id:"experience", type:"textarea", label:"Moderation / community experience", required:true, maxLength:2000, description:"Tell us about any relevant experience (Discord or elsewhere).", published:false },
        { id:"why", type:"textarea", label:"Why do you want to moderate The Den?", required:true, maxLength:2000, description:"What motivates you?", published:false },
        { id:"conflict", type:"textarea", label:"How would you handle a conflict between members?", required:true, maxLength:2000, description:"Give an example or describe your approach.", published:false },
        { id:"notes", type:"textarea", label:"Anything else? (optional)", required:false, maxLength:2000, description:"Optional.", published:false },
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
      if (parsed && Array.isArray(parsed.forms)) {
        // Merge in any missing default forms (e.g. newly added ban-appeal/mod apps)
        const ids = new Set(parsed.forms.map((f: any) => f.id))
        for (const df of DEFAULT.forms) {
          if (!ids.has(df.id)) parsed.forms.push(df)
        }
        return NextResponse.json(parsed)
      }
    }
  } catch {}
  return NextResponse.json(DEFAULT)
}

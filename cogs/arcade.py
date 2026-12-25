import io, os, json, time, random, secrets, asyncio, datetime as dt
from pathlib import Path
from zoneinfo import ZoneInfo
import discord, aiohttp
from aiohttp import web
from discord import app_commands as ac
from discord.ext import commands, tasks

from utils.config_manager import ConfigManager
from utils.arcade.store import Expiring, lock, cmd
from utils.arcade import wordgame, party
from utils.arcade.brain import GAMES, norm, load, save, bank, everything, lookup, judge, verdict, record, refill
TZ = ZoneInfo(os.getenv("GAME_TZ", "UTC"))
SHELL = """<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1,viewport-fit=cover">
<style>
*{box-sizing:border-box}html,body{margin:0;height:100%;overflow:hidden;overscroll-behavior:none;background:#06202f;color:#fff;font:700 16px ui-rounded,"Nunito",system-ui,sans-serif}
main{background:radial-gradient(#fff2 1.5px,transparent 2px) 0 0/26px 26px}
h1{text-align:center;text-shadow:0 4px #d387ca}h3{color:#28cbaa}.mascot{display:block;margin:auto;max-width:140px;max-height:140px}.empty{width:120px;height:120px;border:3px dashed #28cbaa;border-radius:24px;display:grid;place-items:center;color:#28cbaa}
body{display:flex;flex-direction:column;padding-top:max(env(safe-area-inset-top),var(--discord-safe-area-inset-top,0px));padding-bottom:max(env(safe-area-inset-bottom),var(--discord-safe-area-inset-bottom,0px))}
button{font:inherit;color:#fff;background:#14506b;border:0;border-radius:10px;padding:8px 12px;cursor:pointer}button.on{background:#d387ca;color:#06202f}
nav{display:flex;gap:6px;padding:6px;align-items:center;flex-wrap:wrap}nav b{flex:1}
body{position:fixed;inset:0;width:100%}iframe{flex:1;width:100%;border:0;min-height:0;display:block}main{flex:1;overflow:auto;padding:16px;width:100%;max-width:640px;margin:auto}
#cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:12px}#cards button{padding:18px;text-align:left}small{display:block;color:#aab3d0}
p{margin:6px 0}.faces{display:flex;flex-wrap:wrap;gap:3px;margin-top:8px;min-height:26px}.faces i{position:relative;width:26px;height:26px;border-radius:50%;background:#3f5d72;display:grid;place-items:center;font-style:normal;overflow:hidden}.faces img{position:absolute;inset:0;width:100%}
[hidden]{display:none!important}
.top{display:flex;justify-content:flex-end}#music{margin-left:auto}
</style>
<body><main>Connecting…</main>
<script>__MUSIC__</script>
<script type=module>
import {DiscordSDK} from "/npm/@discord/embedded-app-sdk@2.0.0/+esm";
const id="__ID__", sdk=new DiscordSDK(id);
const HELP={
deepdive:["Press start to get a prompt.","Type an answer and press Enter before time runs out.","Rarer answers take you deeper and score more."],
words:["Guess the hidden word in six tries.","Green: right letter, right spot. Yellow: in the word, wrong spot.","Practice lets you pick the word length."],
shoals:["Sixteen words hide four groups of four.","Tap four that belong together, then Submit.","Four mistakes ends the game."],
anchor:["You have 90 seconds, starting when the game opens.","Make words of three letters or more from the letters shown.","Every word must use the anchor letter."],
ladder:["Turn the first word into the goal word.","Change exactly one letter each step.","Fewer steps score more."],
echo:["Answer the prompt once.","Score a point for every player who says the same, so think like the group."],
fathom:["Guess the number. You get one try.","The closer you are, the higher your score."]};
const post=async(u,b)=>{const r=await fetch(u,{method:"POST",body:JSON.stringify(b)});if(!r.ok)throw Error(await r.text());return r.json()};
// each game gets a tune [mood, style]; Deep Dive gets the underwater version. The lobby page owns the sound, so it carries on across screens.
const MOOD={deepdive:["cool","deep"],words:["quiz"],shoals:["float"],anchor:["wist"],ladder:["cool"],echo:["cheeky"],fathom:["wist"]};
const mus=window.ArcadeMusic||{mood(){},pause(){},button:()=>document.createTextNode("")};
const ACCENT={deepdive:"#ffcf5c",words:"#12b886",shoals:"#5fe0d0",anchor:"#7fb2ff",ladder:"#ff9d66",echo:"#e69bff",fathom:"#7ff0df"};
const el=(tag,text,props={})=>Object.assign(document.createElement(tag),{textContent:text,...props});
const title=s=>s[0].toUpperCase()+s.slice(1);
let busy=false;
const run=fn=>async()=>{if(busy)return;busy=true;try{await fn()}catch(e){fail(e,fn)}busy=false};
const btn=(text,fn,cls="")=>el("button",text,{onclick:run(fn),className:cls});
function fail(e,retry){const m=el("main","Something went wrong: "+e.message+" ");m.append(btn("Retry",retry),btn("Lobby",lobby));document.body.replaceChildren(m)}
function faces(who){const row=el("span","",{className:"faces"});
 for(const p of who.slice(0,8)){const dot=el("i",p.name[0],{title:p.name});
  if(p.avatar){const img=el("img","",{src:"https://cdn.discordapp.com/avatars/"+p.avatar+".png?size=64",alt:p.name,onerror:()=>img.remove()});dot.append(img)}
  row.append(dot)}
 if(who.length>8)row.append("+"+(who.length-8));return row}
async function archive(g){await api("open",{slug:g.slug});const {days}=await api("archive"),m=el("main","");
 m.append(btn("← Back",()=>open(g,"daily")),el("h2",title(g.slug)+" archive"),el("p",days.length?"Unranked. Pick a day you missed.":"Nothing to catch up on."),...days.map(d=>btn(d,()=>open(g,"daily",d))));
 document.body.replaceChildren(m)}
const sections=r=>r.sections.flatMap(([h,lines])=>[el("h3",h),...lines.map(x=>el("p",x))]);
async function champions(){const m=el("main","");m.append(btn("← Lobby",lobby),...sections(await api("champions")));document.body.replaceChildren(m)}
async function lobby(){
 mus.mood("bounce");
 const {games}=await api("lobby"),m=el("main",""),cards=el("div","",{id:"cards"}),top=el("div","",{className:"top"});top.append(mus.button());
 for(const g of games){const c=btn(title(g.slug),()=>open(g,"daily"));c.style.borderTop="6px solid "+(ACCENT[g.slug]||"#fff");c.append(el("small",g.played?"Played today ✓":"Not played yet"),el("small","Your streak: "+g.streak),el("small","Server streak: "+g.server),faces(g.who));cards.append(c)}
 const data="__MASCOT__",spot=data.length>20?el("img","",{src:"data:image/png;base64,"+data,alt:"Mascot",className:"mascot"}):el("div","MASCOT",{className:"mascot empty"});
 m.append(top,spot,el("h1","BOTKISSER ARCADE"),cards,el("p",""),btn("🏆 Leaderboards",champions));document.body.replaceChildren(m)}
async function open(g,mode,day){
 await api("open",{slug:g.slug,mode,day});
 const [tune,style]=MOOD[g.slug]||["cool"];mus.mood(tune,style);
 const nav=el("nav",""),frame=el("iframe",""),panel=el("main","",{hidden:true});
 const start=()=>{if(!frame.src)frame.src="/game/"+g.slug};  // timers wait for the tutorial
 const show=(nodes,label="Close")=>{panel.replaceChildren(...nodes,btn(label,async()=>{panel.hidden=true;frame.hidden=false;start()}));panel.hidden=false;frame.hidden=true};
 const tutorial=label=>show([el("h2","How to play "+title(g.slug)),...(HELP[g.slug]||[]).map((x,i)=>el("p",(i+1)+". "+x))],label);
 nav.append(btn("←",lobby),el("b",title(g.slug)+(day?" · "+day:"")));
 if(!g.dailyOnly)nav.append(btn("Daily",()=>open(g,"daily"),mode=="daily"&&!day?"on":""),btn("Practice",()=>open(g,"solo"),mode=="solo"?"on":""));
 nav.append(btn("?",async()=>tutorial()),btn("Stats",async()=>show(sections(await api("board")))));
 if(g.archive)nav.append(btn("Archive",()=>archive(g),day?"on":""));
 if(mode=="daily"&&!day)nav.append(btn("Share",async()=>show([el("p",(await api("share")).message)])));
 nav.append(mus.button());
 document.body.replaceChildren(nav,frame,panel);
 let seen=false;try{seen=localStorage.getItem("seen-"+g.slug);localStorage.setItem("seen-"+g.slug,1)}catch{}
 seen?start():tutorial("Let’s play")}
let dframe=null;
// Before the release, show Hearthwild until members finish it, then use the server-controlled countdown.
addEventListener("message",async e=>{if(!dframe||e.source!==dframe.contentWindow||e.origin!==location.origin)return;
 try{if(e.data==="countdown?")dframe.contentWindow.postMessage(await api("debrief",{go:"countdown"}),location.origin);
  else if(e.data&&e.data.winter)await debrief(e.data.winter)}catch{}});
let watching=false,lastGo;
function watchReload(){
 if(watching)return;watching=true;
 const check=async()=>{
  try{const d=await api("debrief/reload",{seen:window.RELOAD,soft:1});
   if(d.reload!==window.RELOAD){await new Promise(r=>setTimeout(r,Math.random()*5000));await debrief(lastGo);window.RELOAD=d.reload}}catch{}
  setTimeout(check,30000)};
 setTimeout(check,30000)}
let begun=false;
const begin=()=>new Promise(done=>{
 const b=el("button","Click to begin 🎵",{onclick:()=>{
  const C=window.AudioContext||window.webkitAudioContext;
  if(C){const a=window.denAC=new C();a.resume();const s=a.createBufferSource();s.buffer=a.createBuffer(1,1,22050);s.connect(a.destination);s.start()}
  begun=true;done()}});
 b.style.cssText="flex:1;width:100%;border-radius:0;font-size:22px";
 document.body.replaceChildren(b)});
async function debrief(go){
 watchReload();
 lastGo=go;
 if(!begun)await begin();
 mus.pause();  // the debrief and Hearthwild bring their own music
 const r=await api("debrief",go?{go}:{}),src=r.winter?r.url+"?s="+encodeURIComponent(window.SESS):r.url;
 dframe=el("iframe","",{src,allow:"autoplay"});
 document.body.replaceChildren(dframe)}
async function start(){
 await sdk.ready();
 const {code}=await sdk.commands.authorize({client_id:id,response_type:"code",prompt:"none",scope:["identify","guilds"]});
 const s=await post("/api/login",{code,guild:sdk.guildId,channel:sdk.channelId});
 await sdk.commands.authenticate({access_token:s.access_token});
 window.SESS=s.session;window.RELOAD=s.reload||"";window.api=(action,body={})=>post("/api/"+action,{...body,session:s.session});
 if(s.game==="debrief")return debrief();
 if(!s.game)return lobby();
 const {games}=await api("lobby");await open(games.find(g=>g.slug==s.game),s.mode)}
start().catch(e=>{document.body.textContent="Could not start: "+e.message});
</script>"""

today = lambda: dt.datetime.now(TZ).date()
games = lambda: sorted(p.stem for p in GAMES.glob("*.html"))
total = lambda r: sum(r["scores"])
grid = lambda r: r.get("grid") or "".join("🟨" if s >= 70 else "🟦" if s >= 30 else "⬜" if s else "⬛" for s in r["scores"])

def space(h, guild):
    return h.setdefault(str(guild), {"days": {}, "solo": {}, "used": [], "msg": {}})

def streak(g, uid):
    d, n = today(), 0
    if not g["days"].get(str(d), {}).get(uid, {}).get("won", g["days"].get(str(d), {}).get(uid, {}).get("done")):
        d -= dt.timedelta(1)
    while (r := g["days"].get(str(d), {}).get(uid, {})).get("won", r.get("done")):
        d, n = d - dt.timedelta(1), n + 1
    return n

def table(runs):
    rows = sorted(((u, r) for u, r in runs.items() if r["done"]), key=lambda x: -total(x[1]))
    return "\n".join(f"{'👑' if i == 0 else f'{i+1}.'} <@{u}> **{total(r)}** {grid(r)}" for i, (u, r) in enumerate(rows[:20]))

def standings(guild, days):
    """(user, points, wins). Each game each day: one point, plus one per player beaten."""
    points, wins = {}, {}
    for slug in games():
        g = space(load(slug), guild)
        for d in days if days is not None else g["days"]:
            scores = {u: total(r) for u, r in g["days"].get(d, {}).items() if r.get("done")}
            for u, v in scores.items():
                points[u] = points.get(u, 0) + 1 + sum(x < v for x in scores.values())
                wins[u] = wins.get(u, 0) + (v == max(scores.values()) and len(scores) > 1)
    return sorted(((u, p, wins[u]) for u, p in points.items()), key=lambda x: (-x[1], -x[2]))

def streaks(guild):
    best = {}
    for slug in games():
        g = space(load(slug), guild)
        for u in {u for runs in g["days"].values() for u in runs}:
            best[u] = max(best.get(u, 0), streak(g, u))
    return sorted(((u, n) for u, n in best.items() if n), key=lambda x: -x[1])

def server_streak(g):
    """Days in a row on which anyone finished this game's daily."""
    played = lambda d: any(r.get("done") for r in g["days"].get(str(d), {}).values())
    d, n = today(), 0
    if not played(d):
        d -= dt.timedelta(1)
    while played(d):
        d, n = d - dt.timedelta(1), n + 1
    return n

def archive_space(h, guild):  # past dailies are kept apart, so they never rank
    g = space(h, guild)
    return {**g, "days": g.setdefault("archive", {})}

def past_days(slug, g, uid):
    """The last 14 days that had a puzzle this player never finished."""
    if slug == "echo":  # scored against other players, so no replays
        return []
    sets = load(f"{slug}.sets")
    key = (lambda d: d) if slug == "words" else (lambda d: f"day:{d}") if slug in party.GAMES else (lambda d: f"daily:{d}")
    days = [str(today() - dt.timedelta(i)) for i in range(1, 15)]
    return [d for d in days if key(d) in sets
            and not g["days"].get(d, {}).get(uid, {}).get("done")
            and not g.get("archive", {}).get(d, {}).get(uid, {}).get("done")]

def view(slug):
    v = discord.ui.View(timeout=None)
    v.add_item(discord.ui.Button(label="Play", style=discord.ButtonStyle.primary, custom_id=f"arcade:{slug}"))
    return v

class Arcade(commands.Cog):
    def __init__(self, bot):
        self.posting = asyncio.Lock()
        self.bot, self.pending, self.sessions = bot, Expiring("pending", 900), Expiring("sess", 86400)
        config = ConfigManager("config.json").load_config().get("arcade", {})
        self.command_configs = {c: {"enabled": True, "required_roles": ["@everyone"]} for c in ("play", "stats")}
        for cmd, cfg in config.get("commands", {}).items():
            if cmd in self.command_configs:
                self.command_configs[cmd].update(cfg)

    async def check_command_permissions(self, interaction, command_name):
        cfg = self.command_configs[command_name]
        roles = cfg.get("required_roles", [])
        allowed = not roles or "@everyone" in roles or any(str(r.id) in roles for r in interaction.user.roles)
        if not (cfg.get("enabled", True) and allowed):
            await interaction.response.send_message("❌ You can't use this command.", ephemeral=True)
            return False
        return True

    async def cog_load(self):
        self.queue.start()
        self.recap.start()
        self.midnight.start()
        self.nightly.start()

    async def cog_unload(self):
        for task in (self.queue, self.recap, self.nightly, self.midnight):
            task.cancel()

    @tasks.loop(seconds=30)
    async def queue(self):
        failed = []
        try:
            while item := cmd("LPOP", "queue"):
                job = json.loads(item)
                if job["slug"] in games():
                    async with lock(job["slug"]):
                        send = self.share if job.get("kind") == "share" else self.announce
                        if not await send(job, job["slug"]):
                            failed.append(job)
        except Exception as e:
            print("Arcade queue failed:", e)
        for job in failed:  # retried on the next pass, up to 10 times
            job["tries"] = job.get("tries", 0) + 1
            if job["tries"] <= 10:
                cmd("RPUSH", "queue", json.dumps(job))

    @queue.before_loop
    async def alive(self):
        await self.bot.wait_until_ready()
        save("heartbeat", time.time())

    async def shell(self, req):
        music = Path("games/arcademix.js")  # the arcade soundtrack engine, inlined so it's one page
        return web.Response(text=SHELL.replace("__ID__", str(self.bot.application_id)).replace(
            "__MASCOT__", Path("games/mascot.b64").read_text() if Path("games/mascot.b64").exists() else "").replace(
            "__MUSIC__", music.read_text(encoding="utf-8") if music.exists() else ""), content_type="text/html")

    async def page(self, req):
        slug = req.match_info["slug"]
        if slug not in games():
            raise web.HTTPNotFound()
        return web.FileResponse(GAMES / f"{slug}.html", headers={"Cache-Control": "no-store"})

    async def login(self, req):
        b = await req.json()
        async with aiohttp.ClientSession() as s:
            async with s.post("https://discord.com/api/oauth2/token", data={
                    "client_id": self.bot.application_id, "client_secret": os.environ["CLIENT_SECRET"],
                    "grant_type": "authorization_code", "code": b["code"]}) as r:
                token = (await r.json()).get("access_token")
            async with s.get("https://discord.com/api/users/@me", headers={"Authorization": f"Bearer {token}"}) as r:
                if r.status != 200:
                    raise web.HTTPUnauthorized(text="Discord sign-in failed")
                uid = (await r.json())["id"]
        guild = self.bot.get_guild(int(b.get("guild") or 0))
        if not guild:
            raise web.HTTPForbidden(text="Open this inside a server with the bot")
        try:
            await guild.fetch_member(int(uid))
        except discord.NotFound:
            raise web.HTTPForbidden(text="Not a member")
        slug, mode = self.pending.get(uid) or ((games() or [""])[0], "daily")
        if slug not in games():
            raise web.HTTPNotFound(text="No games installed")
        key = secrets.token_urlsafe(24)
        self.sessions[key] = dict(uid=uid, guild=guild.id, channel=int(b["channel"]), slug=slug, mode=mode)
        return web.json_response({"session": key, "access_token": token, "game": slug})

    def run(self, s, h, q):
        g, uid, size = space(h, s["guild"]), s["uid"], (q or {}).get("rounds", 7)
        def shared(key):  # one schedule for every server; no question is ever reused
            if not q:
                return []
            sets = load(f"{s['slug']}.sets")
            if key not in sets:
                used = {x for ids in sets.values() for x in ids}
                fresh = [x["id"] for x in q["questions"] if x["id"] not in used]
                if len(fresh) < size:
                    raise web.HTTPConflict(text="Out of new questions. Ask an admin to add more.")
                sets[key] = random.sample(fresh, size)
                save(f"{s['slug']}.sets", sets)
            return sets[key]
        new = lambda ids: dict(ids=ids, scores=[], started=None, done=False)
        if s["mode"] == "solo":
            runs = g["solo"].setdefault(uid, [])
            if s.pop("again", False) and "run" in s and runs[s["run"]]["done"]:
                del s["run"]
            if "run" not in s:
                if not runs or runs[-1]["done"]:
                    runs.append(new(shared(f"solo:{len(runs)}")))
                s["run"] = len(runs) - 1
            return g, runs[s["run"]]
        day = s.setdefault("day", str(today()))
        runs = (g.setdefault("archive", {}) if s.get("archive") else g["days"]).setdefault(day, {})
        if uid not in runs:
            runs[uid] = new(shared(f"daily:{day}"))
        return g, runs[uid]

    async def prepare(self, s, b, action):
        """Ask the model about an unlisted answer before the slug lock is taken, so nobody waits behind it."""
        if action != "answer" or s["slug"] == "words" or s["slug"] in party.GAMES:
            return None
        qid, q = b.get("qid"), bank(s["slug"], s["mode"])
        question = next((x for x in q["questions"] if x["id"] == qid), None) if q and qid else None
        v = await verdict(question, str(b.get("text", ""))) if question else None
        return (qid, v) if v is not None else None

    def hub(self, s, action, b):
        uid = s["uid"]
        if action == "lobby":
            found, names, avatars = [], load("names"), load("avatars")
            for slug in games():
                g = space(load(slug), s["guild"])
                r = g["days"].get(str(today()), {}).get(uid, {})
                found.append(dict(slug=slug, played=bool(r.get("done")), streak=streak(g, uid),
                                  dailyOnly=slug in party.DAILY_ONLY, server=server_streak(g), archive=slug != "echo",
                                  who=[dict(name=names.get(u, "Player"), avatar=f"{u}/{avatars[u]}" if avatars.get(u) else "")
                                       for u, x in g["days"].get(str(today()), {}).items() if x.get("done")]))
            return {"games": found}
        if action == "open":
            if b.get("slug") not in games():
                raise web.HTTPNotFound(text="That game isn't installed")
            for key in set(s) - {"uid", "guild", "channel"}:
                del s[key]
            mode = "solo" if b.get("mode") == "solo" and b["slug"] not in party.DAILY_ONLY else "daily"
            s.update(slug=b["slug"], mode=mode)
            if b.get("day"):
                if b["day"] not in past_days(b["slug"], space(load(b["slug"]), s["guild"]), uid):
                    raise web.HTTPNotFound(text="That day isn't available")
                s.update(mode="daily", day=b["day"], archive=True)
            return {}
        names = load("names")
        def ranked(rows):
            return [f"{n}. {names.get(u, 'Player')}: {v}" for n, (u, v) in enumerate(rows[:10], 1)] or ["No results yet."]
        if action == "champions":
            monday = today() - dt.timedelta(today().weekday())
            week = standings(s["guild"], [str(monday + dt.timedelta(i)) for i in range(7)])
            ever = standings(s["guild"], None)
            return {"sections": [["This week", ranked([(u, f"{p} pts, {w} wins") for u, p, w in week])],
                                 ["All time", ranked([(u, f"{p} pts, {w} wins") for u, p, w in ever])],
                                 ["Longest streaks now", ranked([(u, f"{n} days") for u, n in streaks(s["guild"])])]]}
        g = space(load(s["slug"]), s["guild"])
        if action == "archive":
            return {"days": past_days(s["slug"], g, uid)}
        day = str(today())
        if action == "share":
            if not g["days"].get(day, {}).get(uid, {}).get("done"):
                return {"message": "Finish today’s game first."}
            key, sent = f"{s['guild']}:{s['slug']}:{uid}", load("shared")
            if sent.get(key) == day:
                return {"message": "You already shared this one today."}
            sent[key] = day
            save("shared", sent)
            cmd("RPUSH", "queue", json.dumps(dict(kind="share", uid=uid, day=day, slug=s["slug"],
                                                  guild=s["guild"], channel=s["channel"])))
            return {"message": "Shared! It will appear in chat within a minute."}
        totals, mine = {}, {}
        for d, runs in g["days"].items():
            for u, r in runs.items():
                if r.get("done"):
                    totals[u] = totals.get(u, 0) + total(r)
                    if u == uid:
                        mine[d] = total(r)
        best, run, last = 0, 0, None
        for d in sorted(dt.date.fromisoformat(x) for x in mine):
            run = run + 1 if last and (d - last).days == 1 else 1
            best, last = max(best, run), d
        now = {u: total(r) for u, r in g["days"].get(day, {}).items() if r.get("done")}
        order = lambda x: sorted(x.items(), key=lambda v: -v[1])
        you = [f"Played: {len(mine)}", f"Best score: {max(mine.values(), default=0)}",
               f"Average: {round(sum(mine.values()) / len(mine)) if mine else 0}",
               f"Streak: {streak(g, uid)}", f"Longest run of days played: {best}"]
        return {"sections": [["Your stats", you], ["Today", ranked(order(now))], ["All time points", ranked(order(totals))]]}

    async def api(self, req):
        b, action = await req.json(), req.match_info["action"]
        s = self.sessions.get(b.get("session"))
        if not s:
            raise web.HTTPUnauthorized(text="Reopen the Activity")
        if action in ("lobby", "open", "board", "share", "champions", "archive"):
            return web.json_response(self.hub(s, action, b))
        if s["slug"] == "words":
            out, finished = await wordgame.handle(s, action, b, archive_space if s.get("archive") else space, str(today()))
            out["streak"] = streak(space(load("words"), s["guild"]), s["uid"])
            if finished:
                await self.announce(s, "words")
            return web.json_response(out)
        if (name := s["slug"]) in party.GAMES:
            try:
                out, finished = await party.handle(name, s, action, b, archive_space if s.get("archive") else space, str(today()))
            except Exception as e:
                print(name, "failed:", e)
                raise web.HTTPInternalServerError(text=str(e))
            if finished:
                await self.announce(s, name)
            return web.json_response(out)
        slug, arrived, ruling = s["slug"], getattr(req, "arrived", None) or time.time(), getattr(req, "ruling", None)
        q = bank(slug, s["mode"])
        asked, judged, h = None, True, load(slug)
        fixed = ""
        if q and action == "answer":
            _, r = self.run(s, h, q)
            if r["started"] and not r["done"] and arrived <= r["started"] + q.get("seconds", 25) + 1:
                asked = len(r["scores"])
                qid = r["ids"][asked]
                if ruling and ruling[0] == qid:
                    v = ruling[1]
                else:
                    v = await verdict(questions(slug, q, r["ids"])[qid], str(b.get("text", "")))
                    if v is not None:
                        h = load(slug)
                if isinstance(v, dict) and v["valid"]:
                    fixed = v.get("fix", "")
                if v is False:
                    judged = False
                elif v is not None:
                    record(slug, qid, v)
                    q = bank(slug, s["mode"])
        s["again"] = action == "next"
        g, r = self.run(s, h, q)
        was, out = r["done"], {}
        if q:
            qs = questions(slug, q, r["ids"])
            if asked not in (None, len(r["scores"])):
                action = "stale"
            limit, i = q.get("seconds", 25), len(r["scores"])
            if not r["done"] and r["started"] and arrived > r["started"] + limit + 1:
                r["scores"].append(0)
                r["started"] = None
            elif not r["done"] and r["started"] and action == "answer":
                question, text = qs[r["ids"][i]], str(b.get("text", ""))
                pts = out["points"] = lookup(question, text)
                if pts is not None:
                    if fixed:
                        out["fixed"] = fixed
                    r["scores"].append(pts)
                    r["started"] = None
                    picks = load(f"{slug}.picks")
                    said = picks.setdefault(question["prompt"], {})
                    said[norm(text)] = said.get(norm(text), 0) + 1
                    save(f"{slug}.picks", picks)
                else:
                    r["started"] += time.time() - arrived  # judging time is free
                    out["error"] = not judged
            r["done"] = len(r["scores"]) >= len(r["ids"])
            if action == "next" and not r["done"]:
                r["started"] = r["started"] or time.time()
                out |= prompt_info(qs, r, limit)
        elif action == "finish" and not r["done"]:  # self-scored games (no JSON bank)
            r.update(scores=[int(b["score"])], grid=str(b.get("grid", ""))[:60].replace("@", ""), done=True)
        out |= dict(scores=r["scores"], done=r["done"], mode=s["mode"], streak=streak(g, s["uid"]))
        save(slug, h)
        if s["mode"] == "solo":
            asyncio.create_task(refill(slug, "solo"))
        if r["done"] and not was and s["mode"] == "daily":
            await self.announce(s, slug)
        return web.json_response(out)

    async def name(self, guild, uid):
        try:
            m = guild.get_member(int(uid)) or await guild.fetch_member(int(uid))
        except discord.NotFound:
            m = await self.bot.fetch_user(int(uid))
        return m.display_name

    async def announce(self, s, slug):
        """Post or update the day's score image. False means try again later."""
        ch, day = self.bot.get_channel(s["channel"]), s["day"]
        if not ch or ch.guild.id != s["guild"]:
            return True
        try:
            from utils.arcade.card import render  # Pi only: Vercel has no Pillow
            g = space(load(slug), s["guild"])
            runs = sorted(((u, r) for u, r in g["days"][day].items() if r["done"]), key=lambda x: -total(x[1]))
            rows = [(await self.name(ch.guild, u), total(r), grid(r)) for u, r in runs]
            png = await asyncio.to_thread(render, slug.title(), f"{day}  ·  Server streak: {server_streak(g)}", rows)
            file = discord.File(png, filename=f"{slug}-{day}.png")
            old = g["msg"].get(day)
            if old:
                try:
                    c = self.bot.get_channel(old[0]) or await self.bot.fetch_channel(old[0])
                    await c.get_partial_message(old[1]).edit(content=None, attachments=[file])
                    return True
                except discord.NotFound:  # message was deleted: post a new one
                    file = discord.File(io.BytesIO(png.getvalue()), filename=file.filename)
            m = await ch.send(file=file, view=view(slug))
            h = load(slug)
            space(h, s["guild"])["msg"][day] = [ch.id, m.id]
            save(slug, h)
            return True
        except Exception as e:
            print("Could not post results:", repr(e))
            return False

    async def stock(self):
        for slug in games():
            for pool in ("daily", "solo"):
                await refill(slug, pool)

    @tasks.loop(time=dt.time(0, 5, tzinfo=TZ))
    async def nightly(self):
        await self.stock()

    @nightly.before_loop
    async def first_stock(self):
        await self.bot.wait_until_ready()
        await self.stock()

    async def share(self, job, slug):
        ch = self.bot.get_channel(job["channel"])
        if not ch or ch.guild.id != job["guild"]:
            return True
        try:
            from utils.arcade.card import render
            r = space(load(slug), job["guild"])["days"][job["day"]][job["uid"]]
            name = await self.name(ch.guild, job["uid"])
            png = render(slug.title(), job["day"], [(name, total(r), grid(r))])
            await ch.send(f"<@{job['uid']}> shared their result.", file=discord.File(png, filename=f"{slug}-share.png"),
                          view=view(slug), allowed_mentions=discord.AllowedMentions.none())
            return True
        except Exception as e:
            print("Could not share:", repr(e))
            return False

    async def post_week(self):
        """Last week's champions (Monday to Sunday), posted once per server."""
        from utils.arcade.card import render, stack
        sunday = today() - dt.timedelta(today().weekday() + 1)
        days = [str(sunday - dt.timedelta(i)) for i in range(7)]
        done = load("weekly")
        channels = {}
        for slug in games():
            for gid, g in load(slug).items():
                for d in days:
                    if d in g["msg"]:
                        channels[gid] = g["msg"][d][0]
        for gid, channel in channels.items():
            if done.get(gid) == str(sunday):
                continue
            try:
                ch = self.bot.get_channel(channel) or await self.bot.fetch_channel(channel)
                top = [(await self.name(ch.guild, u), p, f"{w} wins") for u, p, w in standings(gid, days)[:10]]
                images = [render("Weekly Champions", f"{days[-1]} to {days[0]}", top)]
                runs = [(await self.name(ch.guild, u), n, "days in a row") for u, n in streaks(gid)[:3]]
                if runs:
                    images.append(render("Longest streaks", "Still going", runs))
                await ch.send(file=discord.File(stack(images), filename=f"champions-{sunday}.png"))
                done[gid] = str(sunday)
                save("weekly", done)
            except Exception as e:
                print("Could not post weekly champions:", repr(e))

    async def post_day(self):
        """One image of yesterday's leaderboards per server, posted once."""
        async with self.posting:
            await self.queue()  # include scores still waiting
            from utils.arcade.card import render, stack
            y = str(today() - dt.timedelta(1))
            servers = {}
            for slug in games():
                for gid, g in load(slug).items():
                    servers.setdefault(gid, {})[slug] = g
            for gid, found in servers.items():
                if any(g.get("recapped") == y for g in found.values()):
                    continue
                played = {k: g for k, g in found.items() if y in g["msg"]}
                if not played:  # nobody played: no post
                    continue
                try:
                    channel = next(iter(played.values()))["msg"][y][0]
                    ch = self.bot.get_channel(channel) or await self.bot.fetch_channel(channel)
                    images = []
                    for slug, g in played.items():
                        runs = sorted(((u, r) for u, r in g["days"][y].items() if r["done"]), key=lambda x: -total(x[1]))
                        rows = [(await self.name(ch.guild, u), total(r), grid(r)) for u, r in runs]
                        images.append(render(slug.title(), f"{y}  ·  Server streak: {server_streak(g)}", rows))
                    buttons = discord.ui.View(timeout=None)
                    for slug in games():
                        buttons.add_item(discord.ui.Button(label=slug.title(), custom_id=f"arcade:{slug}"))
                    await ch.send("Yesterday's results are in, and today's rounds are open.",
                                  file=discord.File(stack(images), filename=f"arcade-{y}.png"), view=buttons)
                    for slug in found:
                        async with lock(slug):
                            h = load(slug)
                            space(h, gid)["recapped"] = y
                            save(slug, h)
                except Exception as e:
                    print("Could not post the daily results:", repr(e))
            await self.post_week()

    @tasks.loop(time=dt.time(0, 0, tzinfo=TZ))
    async def midnight(self):
        await self.post_day()

    @midnight.before_loop
    async def awake(self):
        await self.bot.wait_until_ready()

    @tasks.loop(minutes=10)
    async def recap(self):  # also catches up if the Pi was off at midnight
        for slug in games():
            await refill(slug, "solo")
        await self.post_day()

    @recap.before_loop
    async def ready(self):
        await self.bot.wait_until_ready()

    async def launch(self, i, slug, mode="daily"):
        if not await self.check_command_permissions(i, "play"):
            return
        if slug and slug not in games():
            return await i.response.send_message("That game isn't installed.", ephemeral=True)
        self.pending[str(i.user.id)] = (slug, mode)
        await i.response.launch_activity()

    async def choices(self, i, cur):
        return [ac.Choice(name=n, value=n) for n in games() if cur.lower() in n][:25]

    @ac.command(description="Play a game")
    @ac.guild_only()
    @ac.autocomplete(game=choices)
    @ac.choices(mode=[ac.Choice(name="Daily (ranked)", value="daily"), ac.Choice(name="Solo practice", value="solo")])
    async def play(self, i: discord.Interaction, game: str = "", mode: str = "daily"):
        await self.launch(i, game, mode)

    @ac.command(description="Leaderboard and your stats")
    @ac.guild_only()
    @ac.autocomplete(game=choices)
    async def stats(self, i: discord.Interaction, game: str):
        if not await self.check_command_permissions(i, "stats"):
            return
        if game not in games():
            return await i.response.send_message("That game isn't installed.", ephemeral=True)
        g, uid = space(load(game), i.guild_id), str(i.user.id)
        totals, mine = {}, []
        for runs in g["days"].values():
            for u, r in runs.items():
                if r["done"]:
                    totals[u] = totals.get(u, 0) + total(r)
                    if u == uid:
                        mine.append(total(r))
        top = "\n".join(f"{n}. <@{u}> {p}" for n, (u, p) in enumerate(sorted(totals.items(), key=lambda x: -x[1])[:10], 1))
        you = f"You: {len(mine)} played, best {max(mine, default=0)}, streak {streak(g, uid)}"
        await i.response.send_message(f"**All-time {game}**\n{top or 'No results yet.'}\n{you}",
                                      allowed_mentions=discord.AllowedMentions.none())

    @commands.Cog.listener()
    async def on_interaction(self, i):
        cid = (i.data or {}).get("custom_id", "")
        if cid.startswith("arcade:"):
            await self.launch(i, cid[7:])

def questions(slug, q, ids):
    qs = {x["id"]: x for x in q["questions"]}
    return qs if all(i in qs for i in ids) else everything(slug)

def prompt_info(qs, r, limit):
    i = len(r["scores"])
    return dict(qid=r["ids"][i], prompt=qs[r["ids"][i]]["prompt"], round=i + 1, rounds=len(r["ids"]),
                left=max(0, r["started"] + limit - time.time()))

async def setup(bot):
    await bot.add_cog(Arcade(bot))

import { Card, CardContent } from "@/components/ui/card"
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar"
import { getSiteContent } from "@/lib/site-content"
import { getStaffMembers, type StaffMember } from "@/lib/staff"

const ROLE_STYLES: Record<string, string> = {
  "Organiser": "text-pink-400 bg-pink-500/10 border-pink-500/20",
  "Administrator": "text-red-400 bg-red-500/10 border-red-500/20",
  "Moderator": "text-blue-400 bg-blue-500/10 border-blue-500/20",
  "Assistant Moderator": "text-cyan-400 bg-cyan-500/10 border-cyan-500/20",
  "Helper": "text-green-400 bg-green-500/10 border-green-500/20",
}

function roleStyle(role: string) {
  return ROLE_STYLES[role] || "text-primary bg-primary/10 border-primary/20"
}

function MemberCard({ member, bio }: { member: StaffMember; bio: string }) {
  return (
    <Card className="bg-card/80 border-border hover:border-primary/25 transition-all duration-200">
      <CardContent className="p-7 flex flex-col items-center text-center gap-4">
        <Avatar className="w-24 h-24 border border-border">
          <AvatarImage src={member.avatar || "/placeholder.svg"} alt={member.name} />
          <AvatarFallback className="text-lg">{(member.name || "?")[0]}</AvatarFallback>
        </Avatar>
        <div className="space-y-2">
          <h3 className="text-xl font-semibold tracking-[-0.3px]">{member.name}</h3>
          <span className={`inline-flex items-center rounded-full border px-3 py-1 text-xs font-semibold ${roleStyle(member.role)}`}>
            {member.role}
          </span>
        </div>
        {bio ? <p className="text-sm text-muted-foreground leading-relaxed">{bio}</p> : null}
      </CardContent>
    </Card>
  )
}

const FALLBACK_STAFF: StaffMember[] = [
  { id: "887499302744772688", name: "Kousei", username: "kousei", avatar: "https://cdn.discordapp.com/avatars/887499302744772688/777125f13e55b426727207b7ba8d8368.webp?size=256", role: "Organiser", roleId: "", order: 0 },
  { id: "1206411622374047807", name: "Howl", username: "howl", avatar: "https://cdn.discordapp.com/avatars/1206411622374047807/a_bfc3dbc94bacbf472ae6f7085873aaaa.webp?size=256", role: "Administrator", roleId: "", order: 1 },
  { id: "740626533349064816", name: "Kumik", username: "kumik", avatar: "https://cdn.discordapp.com/avatars/740626533349064816/996e2c5a6cbbbe1e6c43bf55ebaf2abe.webp?size=256", role: "Moderator & Recruiter", roleId: "", order: 2 },
  { id: "695349603519954945", name: "Gavin", username: "gavin", avatar: "https://cdn.discordapp.com/avatars/695349603519954945/a39fd1be58352aec3916a3a76592ad4b.webp?size=256", role: "Moderator", roleId: "", order: 3 },
  { id: "1294534867203133460", name: "Chase", username: "chase", avatar: "https://cdn.discordapp.com/avatars/1294534867203133460/e0083cbd96d12ccbf2bc96f603af2b82.webp?size=256", role: "Moderator", roleId: "", order: 3 },
  { id: "975410918030733312", name: "McGrain", username: "mcgrain", avatar: "https://cdn.discordapp.com/avatars/975410918030733312/2e8727f6111e2ade9680ded539f1a45e.webp?size=256", role: "Moderator", roleId: "", order: 3 },
  { id: "284521617281908738", name: "Nomi", username: "nomi", avatar: "https://cdn.discordapp.com/avatars/284521617281908738/2504792f8217449d9752bb4851382942.webp?size=256", role: "Moderator", roleId: "", order: 3 },
  { id: "752315088333045930", name: "Octavious", username: "octavious", avatar: "https://cdn.discordapp.com/guilds/1071601574616498248/users/752315088333045930/avatars/f3a4634c3035f783b0cb63ee1a4e055a.webp?size=256", role: "Assistant Moderator", roleId: "", order: 4 },
  { id: "616354877299490838", name: "Imp", username: "imp", avatar: "https://cdn.discordapp.com/avatars/616354877299490838/21aab465b3d73dd983d50dbf69603fbc.webp?size=256", role: "Helper", roleId: "", order: 5 },
  { id: "746170451520258130", name: "Phoenix", username: "phoenix", avatar: "https://cdn.discordapp.com/avatars/746170451520258130/728467f0780ed2ceb525dd3d2fc40ab5.webp?size=256", role: "Helper", roleId: "", order: 5 },
  { id: "1200598480951971870", name: "Taz", username: "taz", avatar: "https://cdn.discordapp.com/avatars/1200598480951971870/d96d642f4f752979fa30ed55a5fdab93.webp?size=256", role: "Helper", roleId: "", order: 5 },
  { id: "1310120406174142539", name: "Mint", username: "mint", avatar: "https://cdn.discordapp.com/avatars/1310120406174142539/135cb025832679358b9761db6f26fac3.webp?size=256", role: "Helper", roleId: "", order: 5 },
]

export async function Staff() {
  const { staff } = getSiteContent() as any
  const bios = (staff?.bios || {}) as Record<string, string>
  const live = await getStaffMembers()
  const members = live.length > 0 ? live : FALLBACK_STAFF

  return (
    <section id="staff" className="py-20 border-b border-border">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
        <div className="mb-14 space-y-4 max-w-3xl">
          <p className="text-xs font-semibold tracking-[1.4px] text-primary uppercase">{staff?.eyebrow || "The team"}</p>
          <h2 className="text-4xl md:text-5xl font-bold tracking-[-1px]">{staff?.title || "Meet the staff"}</h2>
          {staff?.subtitle ? <p className="text-lg text-muted-foreground leading-relaxed">{staff.subtitle}</p> : null}
        </div>

        {members.length > 0 ? (
          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-6">
            {members.map((member) => (
              <MemberCard key={member.id} member={member} bio={bios[member.id] || ""} />
            ))}
          </div>
        ) : (
          <div className="text-sm text-muted-foreground">Staff list is loading from Discord. If it stays empty, check the bot token and staff role config.</div>
        )}
      </div>
    </section>
  )
}

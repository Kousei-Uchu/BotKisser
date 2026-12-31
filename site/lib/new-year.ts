// The year being celebrated: this one for the first week of January, otherwise the next one
export function targetYear(now: number) {
  const d = new Date(now)
  return d.getUTCMonth() === 0 && d.getUTCDate() <= 7 ? d.getUTCFullYear() : d.getUTCFullYear() + 1
}

// The instant 1 January of `year` begins in a time zone, using that date's daylight saving offset
export function midnightIn(zone: string, year: number) {
  const format = new Intl.DateTimeFormat("en-US", { timeZone: zone, hourCycle: "h23", year: "numeric", month: "numeric", day: "numeric", hour: "numeric", minute: "numeric", second: "numeric" })
  const offsetAt = (t: number) => {
    const p = Object.fromEntries(format.formatToParts(t).map((x) => [x.type, Number(x.value)]))
    return Date.UTC(p.year, p.month - 1, p.day, p.hour, p.minute, p.second) - t
  }
  const wall = Date.UTC(year, 0, 1)
  return wall - offsetAt(wall - offsetAt(wall))
}

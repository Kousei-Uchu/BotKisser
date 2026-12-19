"""Where in the world the Den is, for the globe slide. No names ever leave this module: only counts per spot.

Each member is placed by their timezone from the sheet (override, then evidence, then inferred):
  * a named zone (Europe/Zagreb) puts a dot at that zone's reference city, rounded to a whole degree
  * a bare UTC offset ("UTC-5", from the activity guess) can't say where, so it becomes a faint north-south
    band at that longitude instead of a made-up dot
  * anyone not in the sheet is counted as "unplaced", not guessed
Needs den_geo.json next to this file (zone coordinates, country names and a dotted land map).
"""
import json
import math
import re
from collections import Counter
from pathlib import Path

GEO = Path(__file__).resolve().parent / "den_geo.json"


def load_geo(path=GEO):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _vec(la, lo):
    """Latitude and longitude in degrees to a point on the unit sphere."""
    la, lo = math.radians(la), math.radians(lo)
    return math.cos(la) * math.cos(lo), math.cos(la) * math.sin(lo), math.sin(la)


def _cluster(pts, reach=11.0):
    """Merge spots within ~11 degrees of arc so one number covers a region and labels don't pile up.

    Distance is measured on the sphere, so it works across the date line (Fiji and Tonga are neighbours,
    not opposite ends of the map) and does not shrink towards the poles (London and Berlin merge, as
    Sydney and Melbourne do).
    """
    out = []  # [x*n, y*n, z*n, n]: weighted sum of unit vectors
    for (la, lo), n in sorted(pts.items(), key=lambda kv: -kv[1]):
        v = _vec(la, lo)
        for c in out:
            m = math.sqrt(c[0] ** 2 + c[1] ** 2 + c[2] ** 2) or 1.0
            cos = (c[0] * v[0] + c[1] * v[1] + c[2] * v[2]) / m
            if math.degrees(math.acos(max(-1.0, min(1.0, cos)))) <= reach:
                c[0] += v[0] * n
                c[1] += v[1] * n
                c[2] += v[2] * n
                c[3] += n
                break
        else:
            out.append([v[0] * n, v[1] * n, v[2] * n, n])
    res = []
    for x, y, z, n in out:
        m = math.sqrt(x * x + y * y + z * z) or 1.0
        res.append([round(math.degrees(math.asin(max(-1.0, min(1.0, z / m)))), 1),
                    round(math.degrees(math.atan2(y, x)), 1), n])
    return res


# Zone names that are really just an offset. The sheet can say "GMT" or "UTC", or Etc/GMT-3.
_UTC_NAMES = {"UTC", "GMT", "UCT", "Zulu", "Universal", "Greenwich", "GMT0", "Etc/UTC", "Etc/GMT", "Etc/UCT",
              "Etc/Zulu", "Etc/Universal", "Etc/Greenwich", "Etc/GMT0", "Etc/GMT+0", "Etc/GMT-0"}
_ETC = re.compile(r"^Etc/GMT([+-])(\d{1,2})$")


def _name_hours(name):
    """Hours east of Greenwich for an offset-only zone name, else None."""
    if name in _UTC_NAMES:
        return 0.0
    m = _ETC.match(name or "")
    if m:  # POSIX sign is inverted: Etc/GMT-3 is UTC+3
        return float(-int(m.group(2)) if m.group(1) == "+" else int(m.group(2)))
    return None


def build_globe(uids, resolver, optout=(), geo=None, top=6):
    """uids: every current member. Returns the dict the template draws, or None if it can't be built."""
    geo = geo or load_geo()
    if not geo or resolver is None or not getattr(resolver, "by_user", None):
        return None
    pts, bands, countries = Counter(), Counter(), Counter()
    unplaced = hidden = 0
    for uid in uids:
        if str(uid) in optout:
            hidden += 1
            continue
        got = resolver.by_user.get(uid)
        if not got:
            unplaced += 1
            continue
        name, off = resolver.spec(uid)
        z = geo["zones"].get(name) if name else None
        if z:
            pts[(round(z[0]), round(z[1]))] += 1
            countries[geo["countries"].get(z[2], z[2])] += 1
        elif name is None and off is not None:
            bands[round(off / 30) / 2] += 1  # half hours kept: UTC+5:30 sits at 82.5 degrees, not 90
        elif _name_hours(name) is not None:
            bands[_name_hours(name)] += 1
        else:
            unplaced += 1  # a zone name we have no location for
    placed = sum(pts.values()) + sum(bands.values())
    if not placed:
        return None
    top_c = countries.most_common()
    shown = top_c[:top]
    rest = sum(n for _, n in top_c[top:])
    return dict(land=geo["land"], pts=_cluster(pts),
                bands=[[h, n] for h, n in sorted(bands.items())],
                countries=[[c, n] for c, n in shown], more=rest,
                placed=placed, unplaced=unplaced + hidden)

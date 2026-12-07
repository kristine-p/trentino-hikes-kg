#!/usr/bin/env python3
"""Clean the SAT trails (OpenStreetMap route relations): Trail and Trailhead.

    python clean_trails.py [--raw RAW] [--out OUT]

Input   raw/osm_trails_sat.json (tags), raw/osm_trails_sat_geom.json (geometry),
        raw/dem/ (Copernicus DEM GLO-30 tiles, download_data.py dem; for the direction check)
Output  trail.csv, trailhead.csv, trail.geojson

- Tags and geometry are joined on the relation id. A trail without geometry
  (e.g. a route made of other routes) has no start or end point and is dropped.
- The ways of a relation are chained into one line; its first and last point are
  the start and end point (Trailhead). Ends of different trails closer than
  TRAILHEAD_MERGE_M are one Trailhead.
- Direction: the tags from, to, duration:forward and ascent assume the trail runs from
  `from` to `to`, but a relation may be drawn the other way. After merging, each trailhead
  has the from/to names that the trail ends there carry. For a trail with from and to (and
  different start and end trailheads), comparing base names (without the "(bivio ...)"
  part, accents, quotes and case) and counting only names given by OTHER trails:
  as drawn = (from named at the start) + (to named at the end),
  reversed = (from named at the end) + (to named at the start).
  If reversed > as drawn, start_point and end_point are swapped and the geometry is reversed,
  so every line runs from `from` to `to`.
  A trail without name evidence (or with a tie) is checked on altitude instead, because
  ascent, descent, duration and return_duration describe the from -> to direction: if
  |ascent - descent| >= NET_CLIMB_M and DEM(end) - DEM(start) has the opposite sign with
  |DEM(end) - DEM(start)| >= ALT_DIFF_M, it is flipped the same way. Name evidence wins over
  altitude: when both exist and disagree, the name decision is kept and counted.
  The trailhead names are recomputed from the corrected ends after all flips.
- Junction-to-junction segments are dropped (decision 1: a hike has at least one end not at a
  junction; Kristine's review, 7 Dec 2026). A trail is dropped when BOTH its from and to name a
  junction ("bivio" or "incrocio", case ignored, as profile_data.py counts them). This is done
  after the direction check, so their names still count as evidence for the other trails; the
  trailheads are then merged again from the ends of the kept trails only. Trails without
  from/to cannot be judged and are kept (counted).
- name: "SAT <ref>: <from> – <to>" (decision 2), with every "( ... )" part of from and to left
  out, e.g. "SAT 420A: Le Laste – Trincee" for from "Le Laste (bivio 420)"; the OSM name when
  from/to are missing. The trailhead names keep the "(bivio ...)" part (it says which trails
  meet there).
- cai_scale gives difficulty_level (T, E, EE, EEA) and, for EEA, via_ferrata_grade
  (F, PD, D, MD; decision 4).
- length from the tag distance (km), else from the geometry; durations to minutes
  ('05.00' is read as 05:00); round_trip from the tag roundtrip, else true when start
  and end are less than TRAILHEAD_MERGE_M apart.
- max_altitude (Trail) and altitude (Trailhead) stay empty here: they are filled by
  clean_elevation.py (decision 3).
"""
import json
import re
import unicodedata
from collections import Counter, defaultdict

from common import (DEM, args, boolean, coord, haversine, integer, load_osm, minutes, number,
                    report, write_csv)

TRAILHEAD_MERGE_M = 50  # trail ends closer than this are the same trailhead
# altitude direction check: only a clear contradiction flips a trail. NET_CLIMB_M keeps out
# trails whose ascent and descent nearly cancel (loops, ridges), ALT_DIFF_M keeps out ends at
# nearly the same height, where 30 m DEM noise or the trailhead merge could decide the sign.
NET_CLIMB_M = 100
ALT_DIFF_M = 50
CAI = {"T", "E", "EE", "EEA"}
JUNCTION = re.compile(r"bivio|incrocio", re.I)


def plain(x):
    """from/to without its "( ... )" parts (also an unclosed one at the end, and a stray ")")."""
    y = re.sub(r"\s*\([^)]*(\)|$)", " ", x).replace(")", " ")
    return " ".join(y.split()) or x


def merge_ends(ends):
    """Trailheads from trail ends: an end closer than TRAILHEAD_MERGE_M to an existing
    trailhead joins the closest one (grid lookup). Returns the points and, per end, its index."""
    cell = TRAILHEAD_MERGE_M / 111_000 * 2  # degrees, larger than the merge distance
    grid = defaultdict(list)
    points, which = [], []
    for p in ends:
        gx, gy = int(p[0] / cell), int(p[1] / cell)
        best = None
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for h in grid[(gx + dx, gy + dy)]:
                    d = haversine(p, points[h])
                    if d < TRAILHEAD_MERGE_M and (best is None or d < best[0]):
                        best = (d, h)
        if best is None:
            points.append(p)
            grid[(gx, gy)].append(len(points) - 1)
            which.append(len(points) - 1)
        else:
            which.append(best[1])
    return points, which
VF_GRADES = {"F", "PD", "D", "MD"}


def chain(ways):
    """Chain the ways of a relation into lines (lists of (lat, lon)).

    Ways are taken in relation order and flipped when needed so that they
    connect; a gap that no orientation closes starts a new line.
    """
    lines = []
    single = False  # the current line is still one way, so it may be flipped
    for w in ways:
        pts = [(p["lat"], p["lon"]) for p in w]
        if len(pts) < 2:
            continue
        if not lines:
            lines.append(pts)
            single = True
            continue
        cur = lines[-1]
        if cur[-1] == pts[0]:
            cur.extend(pts[1:])
        elif cur[-1] == pts[-1]:
            cur.extend(pts[-2::-1])
        elif single and cur[0] in (pts[0], pts[-1]):
            # the first way was drawn the other way round
            cur.reverse()
            cur.extend(pts[1:] if cur[-1] == pts[0] else pts[-2::-1])
        else:
            # gap: continue from the end of the new way that is closest
            if haversine(cur[-1], pts[-1]) < haversine(cur[-1], pts[0]):
                pts.reverse()
            lines.append(pts)
            single = True
            continue
        single = False
    return lines


def line_length_km(lines):
    return sum(haversine(a, b) for ln in lines for a, b in zip(ln, ln[1:])) / 1000


def main():
    a = args("Clean the SAT trails: trail.csv, trailhead.csv, trail.geojson")
    tags = load_osm(a.raw, "osm_trails_sat.json")
    geom = {e["id"]: e for e in load_osm(a.raw, "osm_trails_sat_geom.json")}

    dropped = Counter()
    trails, ends = [], []  # ends: (trail index, "start"/"end", point, name)
    from_to = []  # (from, to) of each trail
    features = []
    odd_scale, odd_duration = Counter(), Counter()
    for e in sorted(tags, key=lambda e: e["id"]):
        t = e.get("tags", {})
        g = geom.get(e["id"])
        ways = [m["geometry"] for m in (g or {}).get("members", [])
                if m.get("type") == "way" and m.get("geometry")]
        lines = chain(ways)
        if not lines:
            dropped["no geometry (relation without ways, e.g. a route made of other routes)"] += 1
            continue
        start, end = lines[0][0], lines[-1][-1]

        ref = (t.get("ref") or "").strip()
        frm, to = (t.get("from") or "").strip(), (t.get("to") or "").strip()
        if frm and to:
            name = f"SAT {ref}: {plain(frm)} – {plain(to)}" if ref else f"{plain(frm)} – {plain(to)}"
        else:
            name = t.get("name") or (f"SAT {ref}" if ref else None)

        scale = (t.get("cai_scale") or "").strip().upper()
        level, grade = None, None
        if scale:
            level, _, grade = scale.partition(":")
            level, grade = level.strip(), grade.strip() or None
            if level not in CAI:
                odd_scale[scale] += 1
                level, grade = None, None
            elif grade and (level != "EEA" or grade not in VF_GRADES):
                odd_scale[scale] += 1
                grade = None

        dur, ret = t.get("duration:forward"), t.get("duration:backward")
        for d in (dur, ret):
            if d and minutes(d) is None:
                odd_duration[d] += 1

        length = number(t.get("distance"))
        rt = boolean(t.get("roundtrip"))
        if rt is None:
            rt = haversine(start, end) < TRAILHEAD_MERGE_M

        i = len(trails)
        trails.append({
            "sat_ref": ref or None,
            "osm_id": f"relation/{e['id']}",
            "name": name,
            "length": round(length if length else line_length_km(lines), 2),
            "duration": minutes(dur),
            "return_duration": minutes(ret),
            "ascent": integer(t.get("ascent")),
            "descent": integer(t.get("descent")),
            "max_altitude": None,
            "via_ferrata_grade": grade,
            "round_trip": rt,
            "difficulty_level": level,
        })
        from_to.append((frm, to))
        ends.append((i, "start_point", start, frm))
        ends.append((i, "end_point", end, to))
        features.append({
            "type": "Feature",
            "properties": {"osm_id": f"relation/{e['id']}", "sat_ref": ref or None},
            "geometry": ({"type": "LineString", "coordinates": [[lon, lat] for lat, lon in lines[0]]}
                         if len(lines) == 1 else
                         {"type": "MultiLineString",
                          "coordinates": [[[lon, lat] for lat, lon in ln] for ln in lines]}),
        })

    # ---- trailheads of all trails (for the direction check): merge ends closer than TRAILHEAD_MERGE_M
    points, which = merge_ends([p for _, _, p, _ in ends])
    heads = [{"point": p} for p in points]
    coords = {}  # (trail index, role) -> end point as drawn
    for (i, role, p, nm), h in zip(ends, which):
        trails[i][role] = h
        coords[(i, role)] = p

    # ---- direction: does the trail run from `from` to `to` as drawn?
    def same(x):
        # base name: the "(bivio 420 - 403)" part lists the trails meeting there and differs
        # from trail to trail, so it is dropped, with accents, quotes and case
        x = re.sub(r"\([^)]*\)", " ", x)
        x = unicodedata.normalize("NFKD", x).encode("ascii", "ignore").decode()
        return " ".join(re.sub(r"[^a-z0-9]+", " ", x.casefold()).split())

    named = defaultdict(list)  # trailhead -> [(trail index, normalised name)]
    for i, (frm, to) in enumerate(from_to):
        if frm:
            named[trails[i]["start_point"]].append((i, same(frm)))
        if to:
            named[trails[i]["end_point"]].append((i, same(to)))

    def by_others(h, i, nm):
        return any(j != i and n == nm for j, n in named[h])

    dem = DEM(a.raw / "dem")

    def alt_says(i):
        """'reversed', 'as_drawn' or the reason the altitudes cannot tell."""
        asc, desc = trails[i]["ascent"], trails[i]["descent"]
        if asc is None or desc is None:
            return "no ascent/descent tags"
        net = asc - desc
        if abs(net) < NET_CLIMB_M:
            return f"|ascent - descent| < {NET_CLIMB_M} m"
        s_alt, e_alt = (dem.at(*heads[trails[i][r]]["point"]) for r in ("start_point", "end_point"))
        if s_alt is None or e_alt is None:
            return "no DEM value"
        diff = e_alt - s_alt
        if abs(diff) < ALT_DIFF_M:
            return f"ends less than {ALT_DIFF_M} m apart in altitude"
        return "as_drawn" if diff * net > 0 else "reversed"

    checked, flipped, by_alt, ambiguous, no_evidence, conflicts = 0, [], [], 0, 0, 0
    still = Counter()  # trails whose altitudes disagree with the tags, but are not flipped
    for i, (frm, to) in enumerate(from_to):
        s_, e_ = trails[i]["start_point"], trails[i]["end_point"]
        if not (frm and to) or s_ == e_:
            continue
        checked += 1
        f_, t_ = same(frm), same(to)
        as_drawn = by_others(s_, i, f_) + by_others(e_, i, t_)
        rev = by_others(e_, i, f_) + by_others(s_, i, t_)
        alt = alt_says(i)
        if rev != as_drawn:
            names_say = "reversed" if rev > as_drawn else "as_drawn"
            if alt in ("reversed", "as_drawn") and alt != names_say:
                conflicts += 1
            if names_say == "reversed":
                flipped.append(i)
            continue
        if rev:
            ambiguous += 1
        else:
            no_evidence += 1
        if alt == "reversed":
            by_alt.append(i)
    # trails still contradicting their tags after the check, by reason
    for i, (frm, to) in enumerate(from_to):
        if i in flipped or i in by_alt or (JUNCTION.search(frm) and JUNCTION.search(to)):
            continue  # flipped, or dropped below as a junction-to-junction segment
        asc, desc = trails[i]["ascent"], trails[i]["descent"]
        if asc is None or desc is None or asc == desc:
            continue
        s_alt, e_alt = (dem.at(*heads[trails[i][r]]["point"]) for r in ("start_point", "end_point"))
        if s_alt is None or e_alt is None or (e_alt - s_alt) * (asc - desc) >= 0:
            continue
        if trails[i]["start_point"] == trails[i]["end_point"]:
            still["start and end at the same trailhead"] += 1
        elif not (frm and to):
            still["no from/to tags"] += 1
        else:
            reason = alt_says(i)
            still["name evidence says as drawn" if reason == "reversed" else reason] += 1
    for i in flipped + by_alt:
        t = trails[i]
        t["start_point"], t["end_point"] = t["end_point"], t["start_point"]
        coords[(i, "start_point")], coords[(i, "end_point")] = coords[(i, "end_point")], coords[(i, "start_point")]
        g = features[i]["geometry"]
        if g["type"] == "LineString":
            g["coordinates"].reverse()
        else:
            g["coordinates"] = [part[::-1] for part in reversed(g["coordinates"])]
    # ---- decision 1: drop junction-to-junction segments, then merge the kept ends again
    n_all = len(trails)
    no_from_to = sum(not (frm and to) for frm, to in from_to)
    keep = [i for i, (frm, to) in enumerate(from_to)
            if not (JUNCTION.search(frm) and JUNCTION.search(to))]
    dropped["junction-to-junction segment (from and to both a junction, decision 1)"] = n_all - len(keep)
    trails = [trails[i] for i in keep]
    features = [features[i] for i in keep]
    kept_ends = [coords[(i, r)] for i in keep for r in ("start_point", "end_point")]
    from_to = [from_to[i] for i in keep]
    points, which = merge_ends(kept_ends)
    heads = [{"point": p} for p in points]
    for k, t in enumerate(trails):
        t["start_point"], t["end_point"] = which[2 * k], which[2 * k + 1]
    for hd in heads:
        hd["names"] = Counter()
    for i, (frm, to) in enumerate(from_to):
        if frm:
            heads[trails[i]["start_point"]]["names"][frm] += 1
        if to:
            heads[trails[i]["end_point"]]["names"][to] += 1

    # identifier from the coordinates: stable across runs as long as the point stays
    ids = {}
    for h, hd in enumerate(heads):
        lat, lon = hd["point"]
        ids[h] = f"TH-{lat:.5f}-{lon:.5f}"
    trailheads = [{
        "identifier": ids[h],
        "name": hd["names"].most_common(1)[0][0] if hd["names"] else None,
        "latitude": coord(hd["point"][0]),
        "longitude": coord(hd["point"][1]),
        "altitude": None,
    } for h, hd in enumerate(heads)]
    for t in trails:
        t["start_point"], t["end_point"] = ids[t["start_point"]], ids[t["end_point"]]
    trailheads.sort(key=lambda r: r["identifier"])

    report("Trail", len(tags), len(trails), dropped)
    print(f"   kept without from/to (cannot be judged): {no_from_to}")
    print(f"Trailhead: {len(kept_ends)} ends of the kept trails before cleaning, {len(trailheads)} "
          f"trailheads after (ends closer than {TRAILHEAD_MERGE_M} m merged)")
    print(f"   direction: {checked} trails checked (from and to, different ends); flipped by names "
          f"{len(flipped)}, by altitude {len(by_alt)}; name/altitude conflicts (names kept) {conflicts}; "
          f"name tie {ambiguous}, no name evidence {no_evidence}")
    if still:
        print(f"   altitudes still disagree with ascent/descent, not flipped: {sum(still.values())} "
              f"({dict(still.most_common())})")
    if odd_scale:
        print(f"   cai_scale values not on the CAI scale, left empty: {dict(odd_scale)}")
    if odd_duration:
        print(f"   durations not in H:MM, left empty: {dict(odd_duration)}")
    for c in ("duration", "ascent", "difficulty_level", "start_point"):
        print(f"   {c} filled: {sum(t[c] is not None for t in trails)} of {len(trails)}")

    write_csv(a.out, "Trail",
              ["sat_ref", "osm_id", "name", "difficulty_level", "length", "duration", "return_duration",
               "ascent", "descent", "max_altitude", "via_ferrata_grade", "round_trip",
               "start_point", "end_point"],
              trails, key=["osm_id"])
    write_csv(a.out, "Trailhead", ["identifier", "name", "latitude", "longitude", "altitude"],
              trailheads, key=["identifier"])
    gj = a.out / "trail.geojson"
    gj.write_text(json.dumps({"type": "FeatureCollection", "features": features}), encoding="utf-8")
    print(f"   wrote {gj.name}: {len(features)} features")


if __name__ == "__main__":
    main()

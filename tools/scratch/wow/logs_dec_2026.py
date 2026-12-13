"""Boss readiness and spec distributions for a Warcraft Logs zone (default: Hyjal Summit, zone 3002).

Setup:
  1. Create an API client at https://www.warcraftlogs.com/api/clients (client credentials).
  2. Set WCL_CLIENT_ID and WCL_CLIENT_SECRET in .env
  3. Set WCL_HOST to the subdomain you browse. Guild and character name lookups only
     work on the matching one (zone rankings also work on www).

fightRankings returns one row per ranked kill (usually best per guild), so the
counts are roughly "guilds with a public logged kill", not total kills.
Bosses at the API's 1000-ranking cap are skipped.

Usage (healer summary on stderr, all specs as CSV on stdout):
  uv run --env-file .env tools/scratch/wow/logs_dec_2026.py > specs.csv
Pass a zone and boss name fragments to fetch less (the API throttles full runs):
  uv run --env-file .env tools/scratch/wow/logs_dec_2026.py 3002 battalion sylvestris
Set WCL_GUILD_ID to add your own pulls to the comparison.

Responses are cached in .cache/ for 24h, so a throttled run can just be rerun and
picks up where it stopped. Delete .cache/ to force fresh data.
"""

import csv
import hashlib
import json
import os
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime
from functools import cache
from pathlib import Path
from statistics import mean, median, quantiles

import requests

API_HOST = os.environ.get("WCL_HOST", "forever.warcraftlogs.com")
DEFAULT_ZONE_ID = 3002

CACHE_DIR = Path(__file__).parent / ".cache"
CACHE_TTL = 24 * 3600

# The API stops at 20 pages of 50, so a full page 20 means the count is truncated.
PAGE_SIZE = 50
LAST_PAGE = 20

HEALER_SPECS = {
    ("Druid", "Restoration"): "RDruid",
    ("Paladin", "Holy"): "HPal",
    ("Priest", "Discipline"): "Disc",
    ("Priest", "Holy"): "HPriest",
    ("Shaman", "Restoration"): "RSham",
}

ENCOUNTERS_Q = (
    "query($z:Int!){ worldData{ zone(id:$z){ name encounters{ id name } } } }"
)

RANKINGS_Q = """
query($e:Int!, $p:Int!, $players:Boolean!){
  worldData{ encounter(id:$e){ fightRankings(page:$p, includeOtherPlayers:$players) } }
}"""

GUILD_Q = """
query($g:Int!, $z:Int!){
  reportData{ reports(guildID:$g, zoneID:$z, limit:25){ data{
    code startTime
    fights(killType:Encounters){
      id encounterID kill startTime endTime bossPercentage averageItemLevel
    }
  } } }
}"""

CSV_HEADER = [
    "boss",
    "kills",
    "class",
    "spec",
    "healer",
    "players",
    "avg_per_kill",
    "pct_kills_with",
]


def log(msg=""):
    print(msg, file=sys.stderr)


def mmss(seconds):
    return f"{int(seconds // 60)}:{int(seconds % 60):02d}"


@cache
def get_token():
    r = requests.post(
        f"https://{API_HOST}/oauth/token",
        data={"grant_type": "client_credentials"},
        auth=(os.environ["WCL_CLIENT_ID"], os.environ["WCL_CLIENT_SECRET"]),
        timeout=30,
    )
    r.raise_for_status()
    return r.json()["access_token"]


def post(query, variables=None):
    r = requests.post(
        f"https://{API_HOST}/api/v2/client",
        json={"query": query, "variables": variables or {}},
        headers={"Authorization": f"Bearer {get_token()}"},
        timeout=60,
    )
    r.raise_for_status()
    return r.json()


def exit_throttled():
    limits = post("{ rateLimitData{ pointsResetIn } }")["data"]["rateLimitData"]
    reset = datetime.fromtimestamp(time.time() + limits["pointsResetIn"])
    sys.exit(
        f"Throttled by Warcraft Logs. Try again after {reset:%H:%M}, when the hourly "
        "window resets. Finished requests are cached."
    )


def gql(query, variables=None):
    """Run a query, serving it from the on-disk cache when fresh."""
    key = json.dumps([API_HOST, query, variables], sort_keys=True)
    path = CACHE_DIR / f"{hashlib.sha256(key.encode()).hexdigest()[:24]}.json"
    if path.exists() and time.time() - path.stat().st_mtime < CACHE_TTL:
        return json.loads(path.read_text())

    body = post(query, variables)
    if "errors" in body:
        # Refused requests still cost points, so exit instead of retrying. This can
        # happen with hourly points left over.
        if "no database points" in str(body["errors"]):
            exit_throttled()
        raise RuntimeError(body["errors"])
    CACHE_DIR.mkdir(exist_ok=True)
    path.write_text(json.dumps(body["data"]))
    return body["data"]


def fetch_encounters(zone_id):
    return gql(ENCOUNTERS_Q, {"z": zone_id})["worldData"]["zone"]["encounters"]


def fetch_page(encounter_id, page, players=True):
    data = gql(RANKINGS_Q, {"e": encounter_id, "p": page, "players": players})
    return data["worldData"]["encounter"]["fightRankings"]


def fetch_kills(encounter_id):
    """Return every ranked kill, or None if the boss is at the API cap."""
    last = fetch_page(encounter_id, LAST_PAGE, players=False)
    if len(last.get("rankings", [])) >= PAGE_SIZE:
        return None
    kills, page = [], 1
    while True:
        fr = fetch_page(encounter_id, page)
        kills += fr.get("rankings", [])
        if not fr.get("hasMorePages"):
            return kills
        page += 1


def log_readiness(kills):
    """What successful raids looked like: gear, length, deaths, and by healer count."""
    ilvls = [k["bracketData"] for k in kills if k.get("bracketData")]
    secs = [k["duration"] / 1000 for k in kills]
    deaths = [k["deaths"] for k in kills]
    if len(ilvls) > 1:
        log(
            f"  ilvl: median {median(ilvls):.1f}, lowest 10% under {quantiles(ilvls, n=10)[0]:.1f}"
        )
    if len(secs) > 1:
        log(
            f"  kill time: median {mmss(median(secs))}, slowest 10% over {mmss(quantiles(secs, n=10)[-1])}"
        )
    log(
        f"  deaths: median {median(deaths):.0f}, "
        f"{sum(d >= 3 for d in deaths) / len(deaths):.0%} of kills had 3+"
    )
    tanks = Counter(k["tanks"] for k in kills).most_common(2)
    log(
        f"  tanks: {', '.join(f'{t} ({c / len(kills):.0%})' for t, c in tanks)}; "
        f"avg {mean(k['melee'] for k in kills):.1f} melee, "
        f"{mean(k['ranged'] for k in kills):.1f} ranged"
    )
    by_healers = defaultdict(list)
    for k in kills:
        by_healers[k["healers"]].append(k)
    for h, ks in sorted(by_healers.items()):
        if len(ks) < 10:
            continue
        gear = [k["bracketData"] for k in ks if k.get("bracketData")]
        log(
            f"    {h} healers: {len(ks):>3} kills, "
            f"ilvl {median(gear) if gear else 0:.1f}, "
            f"{mmss(median(k['duration'] / 1000 for k in ks))}, "
            f"{mean(k['deaths'] for k in ks):.1f} deaths"
        )


def fetch_guild_reports(guild_id, zone_id):
    data = gql(GUILD_Q, {"g": guild_id, "z": zone_id})
    return data["reportData"]["reports"]["data"]


def group_pulls(reports):
    """Group a guild's pulls by encounter, oldest first."""
    pulls = defaultdict(list)
    for report in sorted(reports, key=lambda r: r["startTime"]):
        for f in report["fights"] or []:
            # Two people logging the same raid would otherwise double count pulls.
            start = round((report["startTime"] + f["startTime"]) / 10_000)
            seen = {p["start"] for p in pulls[f["encounterID"]]}
            if not seen & {start - 1, start, start + 1}:
                pulls[f["encounterID"]].append({**f, "start": start})
    return pulls


def log_guild(reports, names):
    log(f"\nYour guild: {len(reports)} public logs")
    for enc_id, fs in group_pulls(reports).items():
        if enc_id not in names:
            continue
        killed = any(f["kill"] for f in fs)
        wipes = [
            f["bossPercentage"]
            for f in fs
            if not f["kill"] and f["bossPercentage"] is not None
        ]
        gear = [f["averageItemLevel"] for f in fs if f["averageItemLevel"]]
        last = datetime.fromtimestamp(fs[-1]["start"] * 10).strftime("%b %d")
        log(
            f"  {names[enc_id]:<26} {'killed' if killed else 'not killed':<11} "
            f"{len(fs):>3} pulls, best wipe {f'{min(wipes):.0f}%' if wipes else '-':>4}, "
            f"ilvl {f'{gear[-1]:.1f}' if gear else '?'}, last {last}"
        )


def log_kill_order(kill_times, names):
    """For guilds ranked on both bosses, how often each was killed first."""
    log("\nKill order (ranked kill is a guild's best, not always its first):")
    ids = list(kill_times)
    for i, a in enumerate(ids):
        for b in ids[i + 1 :]:
            both = kill_times[a].keys() & kill_times[b].keys()
            if len(both) < 10:
                continue
            a_first = sum(kill_times[a][g] < kill_times[b][g] for g in both) / len(both)
            first, second, pct = (
                (a, b, a_first) if a_first >= 0.5 else (b, a, 1 - a_first)
            )
            log(
                f"  {names[first]} before {names[second]}: {pct:.0%} of {len(both)} guilds"
            )


def count_specs(rosters):
    """Count players per spec, and how many kills had at least one of each."""
    players, kills_with = Counter(), Counter()
    for roster in rosters:
        specs = Counter((c["class"], c["spec"]) for c in roster)
        players.update(specs)
        kills_with.update(specs.keys())
    return players, kills_with


def count_healer_comps(rosters):
    healer_counts, comps = Counter(), Counter()
    for roster in rosters:
        specs = Counter((c["class"], c["spec"]) for c in roster)
        healers = {label: specs[s] for s, label in HEALER_SPECS.items() if specs[s]}
        healer_counts[sum(healers.values())] += 1
        comps[" + ".join(f"{c} {label}" for label, c in healers.items())] += 1
    return healer_counts, comps


def log_healers(rosters, players, kills_with):
    n = len(rosters)
    total_healers = sum(players[s] for s in HEALER_SPECS)
    log(f"  {'spec':<8} {'share':>6} {'avg/kill':>9} {'in % kills':>11}")
    for s in sorted(HEALER_SPECS, key=lambda s: -players[s]):
        share = players[s] / total_healers if total_healers else 0
        log(
            f"  {HEALER_SPECS[s]:<8} {share:>6.0%} {players[s] / n:>9.2f} {kills_with[s] / n:>11.0%}"
        )

    healer_counts, comps = count_healer_comps(rosters)
    log(
        "  healers: "
        + ", ".join(f"{h} ({c / n:.0%})" for h, c in healer_counts.most_common(4))
    )
    log("  top comps:")
    for comp, c in comps.most_common(3):
        log(f"    {c / n:>4.0%}  {comp}")


def write_specs(writer, boss, n, players, kills_with):
    for (cls, spec), count in players.most_common():
        writer.writerow(
            [
                boss,
                n,
                cls,
                spec,
                (cls, spec) in HEALER_SPECS,
                count,
                round(count / n, 3),
                round(kills_with[(cls, spec)] / n, 3),
            ]
        )
    # Keep finished bosses if a later one gets throttled.
    sys.stdout.flush()


def report_boss(boss, kills, writer):
    # Some rows can lack a roster; leave them out so per-kill averages stay right.
    rosters = [k["allCharacters"] for k in kills if k.get("allCharacters")]
    log(f"\n{boss}: {len(kills)} kills, {len(rosters)} with rosters")
    if kills:
        log_readiness(kills)
    if rosters:
        players, kills_with = count_specs(rosters)
        log_healers(rosters, players, kills_with)
        write_specs(writer, boss, len(rosters), players, kills_with)


def main():
    zone_id = int(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_ZONE_ID
    boss_filter = [a.lower() for a in sys.argv[2:]]
    guild_id = int(os.environ.get("WCL_GUILD_ID", 0))

    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(CSV_HEADER)

    names = {e["id"]: e["name"] for e in fetch_encounters(zone_id)}
    if guild_id:
        log_guild(fetch_guild_reports(guild_id, zone_id), names)

    kill_times = {}
    for enc_id, boss in names.items():
        if boss_filter and not any(b in boss.lower() for b in boss_filter):
            continue
        kills = fetch_kills(enc_id)
        if kills is None:
            log(f"\n{boss}: skipped (1000+ kills)")
            continue
        report_boss(boss, kills, writer)
        kill_times[enc_id] = {
            k["guild"]["id"]: k["startTime"] for k in kills if k.get("guild")
        }

    log_kill_order(kill_times, names)


if __name__ == "__main__":
    main()

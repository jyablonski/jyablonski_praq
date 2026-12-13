# Warcraft Logs Boss Readiness

`logs_dec_2026.py` pulls ranked kills for a raid zone from the Warcraft Logs v2 API and summarizes what successful raids looked like on each boss. It defaults to Hyjal Summit (zone 3002).

## Setup

1. Create an API client at https://www.warcraftlogs.com/api/clients.
1. Add the credentials to `.env` in the repo root:

```bash
WCL_CLIENT_ID=...
WCL_CLIENT_SECRET=...
```

`uv run` doesn't load `.env` on its own, so every command below passes `--env-file .env`.

## Usage

Run from the repo root. The summary prints to stderr and the CSV goes to stdout, so redirecting only captures the CSV.

```bash
# Every boss in the zone
uv run --env-file .env tools/scratch/wow/logs_dec_2026.py > specs.csv

# Only some bosses: zone ID, then any part of each boss name
uv run --env-file .env tools/scratch/wow/logs_dec_2026.py 3002 battalion sylvestris > specs.csv

# Include your own guild's pulls
WCL_GUILD_ID=836659 uv run --env-file .env tools/scratch/wow/logs_dec_2026.py > specs.csv
```

| Variable | Required | Purpose |
|---|---|---|
| `WCL_CLIENT_ID`, `WCL_CLIENT_SECRET` | Yes | API credentials |
| `WCL_GUILD_ID` | No | Warcraft Logs guild ID to compare against |
| `WCL_HOST` | No | API host, defaults to `forever.warcraftlogs.com` |

## Output

Summary, per boss:

- **Readiness:** item level, kill time, deaths, tank count and melee/ranged split, plus item level, kill time and deaths by number of healers.
- **Healers:** share, average per kill and % of kills for each healer spec, along with the most common healer counts and comps.

Summary, across bosses:

- **Your guild:** pulls, best wipe and item level per boss from public logs. Only shown when `WCL_GUILD_ID` is set.
- **Kill order:** for guilds ranked on two bosses, how often one was killed before the other.

The CSV has one row per boss and spec, covering all specs: `boss`, `kills`, `class`, `spec`, `healer`, `players`, `avg_per_kill`, `pct_kills_with`. The last column is a fraction from 0 to 1.

## Caching and throttling

Responses are cached in `.cache/` next to the script for 24 hours. The API sometimes refuses requests with `no database points remaining`, even with hourly points left. Refused requests still cost points, so the script exits right away and prints when the hourly window resets. Rerun the same command after that to pick up where it stopped, and avoid running two copies at once. Delete `.cache/` to force fresh data.

## Reading the numbers

- Kills are ranked public kills, usually one per guild, not total kills.
- Rankings stop at 1000 per boss, so bosses at that cap are skipped.
- Kill order is approximate, because a guild's ranked kill may not be its first.
- The data shows what guilds bring, not what works best. It doesn't include other guilds' wipes.

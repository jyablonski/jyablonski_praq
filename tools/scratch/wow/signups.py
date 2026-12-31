#!/usr/bin/env python3
"""Post upcoming raid nights to Discord through the Raid-Helper v4 API.

Safe to re-run: a raid already posted in the channel at the same start time is skipped,
apart from attaching a softres.it sheet if it doesn't have one yet.
After posting, the channel is re-read and the script exits 1 if any raid or sheet is missing.

Settings come from environment variables or a .env file next to this script:
    RAIDHELPER_API_KEY, DISCORD_SERVER_ID, DISCORD_CHANNEL_ID, DISCORD_LEADER_ID

Usage (from the repo root, with the settings in its .env):
    uv run --env-file .env tools/scratch/wow/signups.py --dry-run
    uv run --env-file .env tools/scratch/wow/signups.py --days 7
"""

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

# Edit this section to change the schedule.
TZ = ZoneInfo("America/Los_Angeles")
TEMPLATE_ID = "wowforever"  # "wowforever2" is the other WoW: Forever layout
SOFTRES_DEFAULTS = {
    "faction": "Alliance",
    "resLimitPerItem": 0,  # no limit
    "discordProtection": True,
    "hideReserves": False,
    "botBehaviour": "dm",  # DM the softres link on sign-up
}
MON, TUE, WED, THU, FRI, SAT, SUN = range(7)
RAIDS = [
    {
        "day": TUE,
        "hour": 18,
        "minute": 0,
        "duration_min": 180,
        "title": "Hyjal 20M",
        "description": "13/13 Hyjal Clear",
        "softres": {"instance": "hyjalsummit", "resLimitPerCharacter": 2},
    },
    {
        "day": WED,
        "hour": 18,
        "minute": 0,
        "duration_min": 180,
        "title": "Onyxia + Barrow Deeps 10M Splits",
        "description": "Onyxia into 2 Barrow Deeps splits",
        "softres": {"instance": "onyxia-forever", "resLimitPerCharacter": 1},
    },
]


def load_dotenv():
    path = Path(__file__).resolve().parent / ".env"
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


def env(key):
    value = os.environ.get(key)
    if not value:
        sys.exit(f"missing setting: {key}")
    return value


def request(method, path, body=None, headers=None):
    base = os.environ.get("RAIDHELPER_BASE_URL", "https://raid-helper.xyz/api/v4")
    req = urllib.request.Request(
        base + path,
        method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={
            "Authorization": env("RAIDHELPER_API_KEY"),  # raw key, no "Bearer"
            "Content-Type": "application/json; charset=utf-8",
            "User-Agent": "raidevents/1.0",
            **(headers or {}),
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.load(resp)
    except urllib.error.HTTPError as e:
        detail = e.read().decode(errors="replace")
        raise RuntimeError(f"{method} {path}: HTTP {e.code}: {detail}") from None
    except (OSError, ValueError) as e:
        raise RuntimeError(f"{method} {path}: {e}") from None


def posted_events(server, channel):
    """Events already in the target channel, keyed by start time."""
    events, page = {}, 1
    while True:
        data = request("GET", f"/servers/{server}/events", headers={"Page": str(page)})
        for event in data.get("postedEvents") or []:
            if event["channelId"] == channel:
                events[int(event["startTime"])] = event
        if page >= int(data.get("pages") or 1):
            return events
        page += 1


def upcoming(now, days):
    """Yield (raid, start) for raids after now and within the given number of days."""
    for offset in range(days + 1):
        date = now.date() + timedelta(days=offset)
        for raid in RAIDS:
            start = datetime(
                date.year, date.month, date.day, raid["hour"], raid["minute"], tzinfo=TZ
            )
            if date.weekday() == raid["day"] and now < start <= now + timedelta(
                days=days
            ):
                yield raid, start


def softres_body(raid):
    return {**SOFTRES_DEFAULTS, **raid["softres"]}


def attach_softres(event_id, raid):
    data = request("PATCH", f"/events/{event_id}", {"softres": softres_body(raid)})
    # Raid-Helper returns 200 even when it ignores the softres object
    if not (data.get("event") or {}).get("softresId"):
        raise RuntimeError(f"not attached, status: {data.get('status')!r}")


def create(server, channel, leader, raid, start):
    ts = str(int(start.timestamp()))
    data = request(
        "POST",
        f"/servers/{server}/channels/{channel}/event",
        {
            "leaderId": leader,
            "templateId": TEMPLATE_ID,
            "date": ts,  # unix timestamps avoid the server's date format setting
            "time": ts,
            "title": raid["title"],
            "description": raid["description"],
            "advancedSettings": {"duration": raid["duration_min"]},
            "softres": softres_body(raid),
        },
    )
    event = data.get("event") or {}
    if not event.get("id"):
        raise RuntimeError(f"no event returned, status: {data.get('status')!r}")
    return event


def verify(server, channel, expected, attempts=3, delay=3):
    """Re-read the channel and return {start time: problem} for incomplete raids."""
    for attempt in range(attempts):
        if attempt:
            time.sleep(delay)  # changes may take a moment to show up in the list
        posted = posted_events(server, channel)
        problems = {}
        for ts in expected:
            if ts not in posted:
                problems[ts] = "not posted"
            elif not posted[ts].get("softresId"):
                problems[ts] = "no softres sheet"
        if not problems:
            break
    return posted, problems


def main():
    parser = argparse.ArgumentParser(description="Post upcoming raids to Raid-Helper.")
    parser.add_argument(
        "--days", type=int, default=7, help="how far ahead to post (default 7)"
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="show raids without posting"
    )
    args = parser.parse_args()

    load_dotenv()
    server = env("DISCORD_SERVER_ID")
    channel = env("DISCORD_CHANNEL_ID")
    leader = env("DISCORD_LEADER_ID")

    try:
        posted = posted_events(server, channel)
    except RuntimeError as e:
        sys.exit(f"could not list events: {e}")

    expected = {}
    for raid, start in upcoming(datetime.now(TZ), args.days):
        label = f"{raid['title']}, {start:%a %b %d %I:%M %p %Z}"
        ts = int(start.timestamp())
        expected[ts] = label
        if ts in posted:
            if posted[ts].get("softresId"):
                print(f"skip          {label} (already posted)")
            elif args.dry_run:
                print(f"would attach  softres to {label}")
            else:
                try:
                    attach_softres(posted[ts]["id"], raid)
                except RuntimeError as e:
                    print(f"FAILED        softres for {label}: {e}")
                    continue
                print(f"attached      softres to {label}")
        elif args.dry_run:
            print(f"would create  {label}")
        else:
            try:
                event = create(server, channel, leader, raid, start)
            except RuntimeError as e:
                print(f"FAILED        {label}: {e}")
                continue
            print(f"created       {label} (id {event['id']})")
            if str(event.get("startTime")) != str(ts):
                print(
                    f"WARNING       start time is {event.get('startTime')}, expected {ts}. Check Discord."
                )

    if args.dry_run:
        return
    if not expected:
        print(f"no raids in the next {args.days} days")
        return

    # The channel listing decides success, not the create responses: a request that
    # timed out may still have posted, and a wrong start time shows up as missing.
    try:
        posted, problems = verify(server, channel, expected)
    except RuntimeError as e:
        sys.exit(f"could not verify events: {e}")
    for ts, label in expected.items():
        if ts in problems:
            print(f"MISSING       {label}: {problems[ts]}")
        else:
            print(
                f"softres       {label}: https://softres.it/raid/{posted[ts]['softresId']}"
            )
    print(
        f"verified {len(expected) - len(problems)}/{len(expected)} raids posted with softres"
    )
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()

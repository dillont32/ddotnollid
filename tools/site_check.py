#!/usr/bin/env python3
"""Is ddotnollid.com up to date? A check for Jerome (and anyone) to run any time. No keys, no cost.

  python3 site_check.py          plain-English report; exit 0 = all good, 1 = needs attention
  python3 site_check.py --json   the same as JSON, for Jerome's tools

It checks, using public data only:
  1. The link finder ran recently (GitHub Actions; it runs every 3 hours). Over 12 hours = the schedule
     stopped or failed, so new releases can't reach the site.
  2. Every release in links.config.json "releases" whose day has come (Pacific) is on the live site.
  3. No open "Release missing from ddotnollid.com" alert issue.

Fixes Jerome can offer TD (they need his OK if they cost money or change anything public):
  - Refresh now: GitHub > dillont32/ddotnollid > Actions > Refresh links and publish site > Run workflow.
  - A new release isn't in "releases" yet: add it (title exactly as in DistroKid, date YYYY-MM-DD).
  - Missing 2+ days after release day: check DistroKid delivery and store status.
"""
import json
import sys
import urllib.request
from datetime import datetime, timedelta, timezone

try:
    from zoneinfo import ZoneInfo
    PACIFIC = ZoneInfo("America/Los_Angeles")
except Exception:
    PACIFIC = timezone(timedelta(hours=-8))

REPO = "dillont32/ddotnollid"
SITE = "https://ddotnollid.com"
STALE_HOURS = 12


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "JeromeSiteCheck/1.0", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def norm(s):
    return "".join(ch for ch in (s or "").lower().replace("’", "").replace("'", "") if ch.isalnum())


def main():
    problems, notes = [], []
    now = datetime.now(timezone.utc)

    # 1. Recent successful run
    try:
        runs = get(f"https://api.github.com/repos/{REPO}/actions/workflows/site.yml/runs?per_page=10")["workflow_runs"]
        ok = [r for r in runs if r.get("conclusion") == "success"]
        if runs and runs[0].get("conclusion") == "failure":
            problems.append(f"The latest site refresh FAILED ({runs[0]['html_url']}).")
        if ok:
            last = datetime.fromisoformat(ok[0]["updated_at"].replace("Z", "+00:00"))
            hours = (now - last).total_seconds() / 3600
            notes.append(f"Last good site refresh: {hours:.1f} hours ago.")
            if hours > STALE_HOURS:
                problems.append(f"No good site refresh in {hours:.0f} hours (it should run every 3). "
                                "The schedule may be off: run it by hand and check the Actions tab.")
        else:
            problems.append("No successful site refresh found in the last 10 runs.")
    except Exception as e:
        problems.append(f"Couldn't reach GitHub to check the refresh schedule ({e}).")

    # 2. Released songs are on the live site
    try:
        cfg = get(f"https://raw.githubusercontent.com/{REPO}/main/links.config.json")
        live = get(f"{SITE}/links.json")
        on_site = {norm(t["title"]): t for t in live.get("tracks", [])}
        today = datetime.now(PACIFIC).date().isoformat()
        for r in cfg.get("releases") or []:
            t, d = r.get("title"), r.get("date", "")
            if d > today:
                notes.append(f"Upcoming: {t} ({d}).")
                continue
            track = on_site.get(norm(t))
            if not track:
                problems.append(f"{t} came out {d} but is NOT on ddotnollid.com.")
            elif track.get("pending") or not track.get("links"):
                notes.append(f"{t} is on the site with a placeholder link; stores haven't listed it yet.")
            else:
                notes.append(f"{t} is live on the site ({', '.join(sorted(track['links']))}).")
        if not cfg.get("releases"):
            notes.append("No releases on the watch list. Add each new DistroKid release when it's submitted.")
    except Exception as e:
        problems.append(f"Couldn't read the site or its settings ({e}).")

    # 3. Open alert issues
    try:
        issues = get(f"https://api.github.com/repos/{REPO}/issues?state=open&per_page=20")
        for i in issues:
            if "Release missing" in i.get("title", ""):
                problems.append(f"Open alert: {i['title']} ({i['html_url']}).")
    except Exception:
        pass

    result = {"ok": not problems, "problems": problems, "notes": notes,
              "checked": now.strftime("%Y-%m-%dT%H:%M:%SZ")}
    if "--json" in sys.argv:
        print(json.dumps(result, indent=2))
    else:
        print("ddotnollid.com is up to date." if not problems else "ddotnollid.com needs attention:")
        for p in problems:
            print("  ! " + p)
        for n in notes:
            print("  - " + n)
    sys.exit(0 if not problems else 1)


if __name__ == "__main__":
    main()

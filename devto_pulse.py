#!/usr/bin/env python3
"""devto_pulse — log reaction/view timing on YOUR OWN DEV.to articles.

Stdlib only (runs in a-Shell, Termux, or GitHub Actions).

  poll    fetch your published articles, append changed counts to a CSV
  report  per-article timing: first reaction, views at first reaction,
          reactions within 15/60 min of publish, early reaction:view ratio

Needs DEV_API_KEY (dev.to -> Settings -> Extensions -> API keys).
Only aggregate counts on your own posts are collected; no reactor identities.
"""
import argparse, csv, json, os, sys, time, urllib.error, urllib.request
from datetime import datetime, timezone

API = "https://dev.to/api/articles/me/published"
FIELDS = ["ts_utc", "article_id", "slug", "published_at",
          "min_since_publish", "views", "reactions", "comments"]


def parse_ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def fetch_articles(api_key, fixture=None):
    if fixture:
        with open(fixture) as f:
            return json.load(f)
    out, page = [], 1
    while True:
        req = urllib.request.Request(
            f"{API}?per_page=1000&page={page}",
            headers={"api-key": api_key, "User-Agent": "devto-pulse/1.0",
                     "Accept": "application/vnd.forem.api-v1+json"})
        with urllib.request.urlopen(req, timeout=30) as r:
            batch = json.load(r)
        if not batch:
            return out
        out += batch
        if len(batch) < 1000:
            return out
        page += 1
        time.sleep(1)


def last_state(path):
    """Most recent (views, reactions, comments) per article already logged."""
    state = {}
    if os.path.exists(path):
        with open(path, newline="") as f:
            for row in csv.DictReader(f):
                state[row["article_id"]] = (row["views"], row["reactions"], row["comments"])
    return state


def poll(args):
    key = os.environ.get("DEV_API_KEY", "")
    if not key and not args.fixture:
        sys.exit("DEV_API_KEY not set")
    try:
        articles = fetch_articles(key, args.fixture)
    except urllib.error.HTTPError as e:
        if e.code == 401:
            sys.exit("DEV.to rejected DEV_API_KEY (HTTP 401). Generate a valid DEV Community "
                     "API key and update the DEV_API_KEY GitHub Actions secret.")
        raise
    now = datetime.now(timezone.utc)
    prev = last_state(args.csv)
    new_file = not os.path.exists(args.csv)
    os.makedirs(os.path.dirname(args.csv) or ".", exist_ok=True)
    written = 0
    with open(args.csv, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new_file:
            w.writeheader()
        for a in articles:
            pub = a.get("published_at")
            if not pub:
                continue
            age_min = (now - parse_ts(pub)).total_seconds() / 60
            if age_min > args.max_age_days * 1440:
                continue  # stop tracking old posts
            cur = (str(a.get("page_views_count", 0)),
                   str(a.get("public_reactions_count", 0)),
                   str(a.get("comments_count", 0)))
            if prev.get(str(a["id"])) == cur:
                continue  # only log changes
            w.writerow({"ts_utc": now.isoformat(timespec="seconds"),
                        "article_id": a["id"], "slug": a.get("slug", ""),
                        "published_at": pub, "min_since_publish": round(age_min, 1),
                        "views": cur[0], "reactions": cur[1], "comments": cur[2]})
            written += 1
    print(f"{now:%Y-%m-%d %H:%M}Z  logged {written} change(s)")


def report(args):
    if not os.path.exists(args.csv):
        sys.exit(f"no data at {args.csv}")
    by = {}
    with open(args.csv, newline="") as f:
        for r in csv.DictReader(f):
            by.setdefault(r["article_id"], []).append(r)
    print(f"{'slug':38} {'1st rx min':>10} {'views@1st':>9} {'rx@15m':>6} "
          f"{'rx@60m':>6} {'v@60m':>5} {'rx/v@60m':>8}")
    for rows in by.values():
        rows.sort(key=lambda r: float(r["min_since_publish"]))
        first = next((r for r in rows if int(r["reactions"]) > 0), None)

        def at(m, col):
            vals = [int(r[col]) for r in rows if float(r["min_since_publish"]) <= m]
            return vals[-1] if vals else 0
        rx60, v60 = at(60, "reactions"), at(60, "views")
        ratio = f"{rx60 / v60:.2f}" if v60 else ("inf" if rx60 else "-")
        print(f"{rows[0]['slug'][:38]:38} "
              f"{(first['min_since_publish'] if first else '-'):>10} "
              f"{(first['views'] if first else '-'):>9} "
              f"{at(15, 'reactions'):>6} {rx60:>6} {v60:>5} {ratio:>8}")
    print("\nNote: resolution = poll interval. A post first seen with reactions "
          "already >0 has an upper-bound 'first reaction' time.")


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("cmd", choices=["poll", "report"])
    p.add_argument("--csv", default="data/pulse.csv")
    p.add_argument("--max-age-days", type=float, default=14)
    p.add_argument("--fixture", help="offline JSON instead of the API (testing)")
    a = p.parse_args()
    poll(a) if a.cmd == "poll" else report(a)


if __name__ == "__main__":
    main()

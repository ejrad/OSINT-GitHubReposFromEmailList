#!/usr/bin/env python3
"""
Usage:
    export GITHUB_TOKEN=ghp_yourtoken      # strongly recommended
    python commit_lookup.py emails.txt results.csv [--committer]
"""
import csv
import os
import re
import sys
import time

import requests

API = "https://api.github.com/search/commits"
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
PER_PAGE = 100
MAX_RESULTS = 1000  # GitHub search never returns more than 1000 per query

TOKEN = os.environ.get("GITHUB_TOKEN")
HEADERS = {"Accept": "application/vnd.github+json"}
if TOKEN:
    HEADERS["Authorization"] = f"Bearer {TOKEN}"

# Search API limits: 30 req/min authenticated, 10 req/min unauthenticated
DELAY = 2.2 if TOKEN else 6.5


def parse_emails(path):
    with open(path, encoding="utf-8", errors="ignore") as f:
        found = EMAIL_RE.findall(f.read())
    seen, out = set(), []
    for e in found:
        key = e.lower()
        if key not in seen:
            seen.add(key)
            out.append(key)
    return out


def get_page(params):
    """GET with rate-limit handling."""
    while True:
        r = requests.get(API, headers=HEADERS, params=params, timeout=30)
        if r.status_code in (403, 429):
            retry = r.headers.get("Retry-After")
            reset = r.headers.get("X-RateLimit-Reset")
            if retry:
                wait = int(retry) + 1
            elif reset:
                wait = max(int(reset) - int(time.time()), 1) + 1
            else:
                wait = 60
            print(f"  rate limited, sleeping {wait}s", file=sys.stderr)
            time.sleep(wait)
            continue
        if r.status_code == 422:
            return None  # query rejected (e.g. no matching/visible data)
        r.raise_for_status()
        return r.json()


def commits_for(email, qualifier):
    q = f"{qualifier}:{email}"
    results, page = [], 1
    while len(results) < MAX_RESULTS:
        data = get_page({"q": q, "per_page": PER_PAGE, "page": page,
                         "sort": "author-date", "order": "desc"})
        time.sleep(DELAY)
        if not data or not data.get("items"):
            break
        results.extend(data["items"])
        if len(results) >= data.get("total_count", 0):
            break
        page += 1
    return results


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    in_path, out_path = sys.argv[1], sys.argv[2]
    qualifier = "committer-email" if "--committer" in sys.argv else "author-email"

    emails = parse_emails(in_path)
    print(f"Parsed {len(emails)} unique emails; using {qualifier}")

    with open(out_path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["email", "github_login", "repo", "sha", "date",
                    "author_name", "message_first_line", "url"])
        for i, email in enumerate(emails, 1):
            try:
                commits = commits_for(email, qualifier)
            except requests.RequestException as e:
                print(f"[{i}/{len(emails)}] {email}: error {e}", file=sys.stderr)
                continue
            print(f"[{i}/{len(emails)}] {email}: {len(commits)} commits")
            for c in commits:
                commit = c.get("commit", {})
                who = c.get("author") or {}
                w.writerow([
                    email,
                    who.get("login", ""),
                    c.get("repository", {}).get("full_name", ""),
                    c.get("sha", ""),
                    commit.get("author", {}).get("date", ""),
                    commit.get("author", {}).get("name", ""),
                    commit.get("message", "").split("\n", 1)[0],
                    c.get("html_url", ""),
                ])
            f.flush()


if __name__ == "__main__":
    main()
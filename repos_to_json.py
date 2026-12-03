#!/usr/bin/env python3
"""
Group unique repositories from commit_lookup.py CSV output into JSON by school and user.

Usage:
    python repos_to_json.py [input.csv] [output.json]

Defaults:
    input.csv   = output.csv
    output.json = repos.json
"""
import csv
import json
import sys
from datetime import datetime


def parse_iso_date(date_str):
    if not date_str:
        return datetime.min
    try:
        return datetime.fromisoformat(date_str.replace("Z", "+00:00"))
    except ValueError:
        return datetime.min


def main():
    in_path = sys.argv[1] if len(sys.argv) > 1 else "output.csv"
    out_path = sys.argv[2] if len(sys.argv) > 2 else "repos.json"

    # schools[school][user][repo] = (latest_commit_date_str, github_login)
    schools = {}

    with open(in_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            email = (row.get("email") or "").strip().lower()
            github_login = (row.get("github_login") or "").strip()
            repo = (row.get("repo") or "").strip()
            date_str = (row.get("date") or "").strip()

            if not email or "@" not in email or not repo:
                continue

            school = email.split("@", 1)[1]
            users = schools.setdefault(school, {})
            repos = users.setdefault(email, {})

            prev = repos.get(repo)
            if prev is None or parse_iso_date(date_str) > parse_iso_date(prev[0]):
                repos[repo] = (date_str, github_login or (prev[1] if prev else ""))
            elif github_login and not prev[1]:
                repos[repo] = (prev[0], github_login)

    result = {}
    for school in sorted(schools):
        result[school] = {}
        for user in sorted(schools[school]):
            repo_list = [
                {
                    "name": repo,
                    "username": username,
                    "link": f"https://github.com/{repo}",
                    "latest_commit_date": date_str,
                }
                for repo, (date_str, username) in schools[school][user].items()
            ]
            repo_list.sort(key=lambda r: parse_iso_date(r["latest_commit_date"]), reverse=True)
            result[school][user] = repo_list

    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2)

    total_repos = sum(len(repos) for users in result.values() for repos in users.values())
    print(f"Wrote {total_repos} unique user-repo entries across {len(result)} school(s) to {out_path}")


if __name__ == "__main__":
    main()

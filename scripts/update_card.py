#!/usr/bin/env python3
"""Refresh the live numbers in README.md from the GitHub API.

Fills assets/card.template.txt and writes it between the CARD markers in
README.md. Stdlib only. Needs GITHUB_TOKEN (the Actions token is enough).
"""
import datetime as dt
import json
import os
import re
import sys
import urllib.request

USER = "ypollak2"
FLAGSHIP = "llm-router"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOKEN = os.environ.get("GITHUB_TOKEN") or sys.exit("GITHUB_TOKEN is not set")


def call(url, body=None):
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode() if body else None,
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "Accept": "application/vnd.github+json",
            "User-Agent": "profile-card-updater",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def own_public_repos():
    repos, page = [], 1
    while True:
        batch = call(f"https://api.github.com/users/{USER}/repos?type=owner&per_page=100&page={page}")
        repos += batch
        if len(batch) < 100:
            return [r for r in repos if not r["fork"] and not r["private"]]
        page += 1


def main():
    now = dt.datetime.now(dt.timezone.utc)
    repos = own_public_repos()
    flagship = next(r for r in repos if r["name"] == FLAGSHIP)
    release = call(f"https://api.github.com/repos/{USER}/{FLAGSHIP}/releases/latest")
    gql = call(
        "https://api.github.com/graphql",
        {"query": f"""{{ user(login: "{USER}") {{
            followers {{ totalCount }}
            pullRequests {{ totalCount }}
            contributionsCollection {{ contributionCalendar {{ totalContributions }} }}
        }} }}"""},
    )
    if "errors" in gql:
        sys.exit(f"GraphQL error: {gql['errors']}")
    u = gql["data"]["user"]

    values = {
        "stars": sum(r["stargazers_count"] for r in repos),
        "repos": len(repos),
        "top_stars": flagship["stargazers_count"],
        "llm_router_version": release["tag_name"],
        "contribs": u["contributionsCollection"]["contributionCalendar"]["totalContributions"],
        "prs": u["pullRequests"]["totalCount"],
        "year": now.year,
        "followers": u["followers"]["totalCount"],
        "updated": now.strftime("%Y-%m-%d"),
    }
    template = open(os.path.join(ROOT, "assets", "card.template.txt"), encoding="utf-8").read()
    card = template.format(**{k: f"{v:,}" if isinstance(v, int) and k != "year" else v for k, v in values.items()})

    readme_path = os.path.join(ROOT, "README.md")
    readme = open(readme_path, encoding="utf-8").read()
    block = f"<!-- CARD:START -->\n```text\n{card}```\n<!-- CARD:END -->"
    new, n = re.subn(r"<!-- CARD:START -->.*?<!-- CARD:END -->", lambda _: block, readme, flags=re.S)
    if n != 1:
        sys.exit("CARD markers not found exactly once in README.md")
    open(readme_path, "w", encoding="utf-8").write(new)
    print(json.dumps(values))


if __name__ == "__main__":
    main()

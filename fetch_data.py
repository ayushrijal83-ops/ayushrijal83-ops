"""Fetch real GitHub data for the profile into data.json.

Token: $GITHUB_TOKEN, else `gh auth token`. Without a token it falls back to the
public REST API (no contribution calendar).
"""
import datetime as dt
import json
import os
import subprocess
import urllib.request

USER = "ayushrijal83-ops"
API = "https://api.github.com"


def token():
    t = os.environ.get("GH_PAT") or os.environ.get("GITHUB_TOKEN")
    if t:
        return t
    try:
        return subprocess.run(["gh", "auth", "token"], capture_output=True, text=True, check=True).stdout.strip()
    except Exception:
        return None


TOKEN = token()


def req(url, body=None):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "profile-readme-builder"}
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    data = json.dumps(body).encode() if body is not None else None
    r = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(r, timeout=30) as resp:
        return json.loads(resp.read())


def paged(url):
    out, page = [], 1
    while True:
        sep = "&" if "?" in url else "?"
        chunk = req(f"{url}{sep}per_page=100&page={page}")
        out += chunk
        if len(chunk) < 100:
            return out
        page += 1


def main():
    today = dt.datetime.now(dt.timezone.utc).date()
    user = req(f"{API}/users/{USER}")
    repos = [r for r in paged(f"{API}/users/{USER}/repos?type=owner")
             if not r["fork"] and r["name"].lower() != USER.lower()]  # skip this profile repo

    repo_rows, languages = [], {}
    for r in repos:
        langs = req(r["languages_url"])
        for k, v in langs.items():
            languages[k] = languages.get(k, 0) + v
        forks = paged(f"{API}/repos/{USER}/{r['name']}/forks") if r["forks_count"] else []
        repo_rows.append({
            "name": r["name"],
            "description": r["description"] or "",
            "language": r["language"] or "",
            "stars": r["stargazers_count"],
            "forks": r["forks_count"],
            "pushed_at": r["pushed_at"],
            "fork_dates": sorted(f["created_at"][:10] for f in forks),
        })

    # Contributions (GraphQL needs a token)
    contrib_total, daily = None, []
    if TOKEN:
        start = (today - dt.timedelta(days=365)).isoformat() + "T00:00:00Z"
        q = """query($u:String!,$from:DateTime!){user(login:$u){contributionsCollection(from:$from){
               contributionCalendar{totalContributions weeks{contributionDays{date contributionCount}}}}}}"""
        res = req(f"{API}/graphql", {"query": q, "variables": {"u": USER, "from": start}})
        cal = res["data"]["user"]["contributionsCollection"]["contributionCalendar"]
        contrib_total = cal["totalContributions"]
        days = {d["date"]: d["contributionCount"] for w in cal["weeks"] for d in w["contributionDays"]}
        for i in range(29, -1, -1):
            d = (today - dt.timedelta(days=i)).isoformat()
            daily.append([d, days.get(d, 0)])

    # Cumulative forks over the last 30 days (fork list counts only forks that still exist)
    all_fork_dates = sorted(d for r in repo_rows for d in r["fork_dates"])
    cum_forks = []
    for i in range(29, -1, -1):
        d = (today - dt.timedelta(days=i)).isoformat()
        cum_forks.append([d, sum(1 for f in all_fork_dates if f <= d)])

    data = {
        "fetched": today.isoformat(),
        "user": {"login": USER, "name": user["name"], "followers": user["followers"],
                 "public_repos": user["public_repos"]},
        "totals": {
            "stars": sum(r["stars"] for r in repo_rows),
            "forks": sum(r["forks"] for r in repo_rows),
            "followers": user["followers"],
            "contributions": contrib_total,
            "repos": len(repo_rows),
        },
        "repos": repo_rows,
        "languages": dict(sorted(languages.items(), key=lambda kv: -kv[1])),
        "daily_contributions": daily,
        "cumulative_forks": cum_forks,
    }
    with open("data.json", "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1, ensure_ascii=False)
    print("data.json:", json.dumps(data["totals"]))


if __name__ == "__main__":
    main()

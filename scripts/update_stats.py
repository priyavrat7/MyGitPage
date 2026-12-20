#!/usr/bin/env python3
"""Refresh data/opensource.json from GitHub's public API.

Public data only. Private repositories are not visible to the default Actions
token, so their counts come from data/private_offsets.json, which
scripts/update_private_counts.py refreshes from your own machine.

New repositories are picked up automatically once a pull request is merged there.
Only PUBLISHED security advisories are read: drafts and reports still in triage
must never reach the site.

Usage:  python3 scripts/update_stats.py            (optional env: GITHUB_TOKEN)
"""
import json, os, pathlib, re, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import date

USER = "priyavrat7"
ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "opensource.json"
OFFSETS = ROOT / "data" / "private_offsets.json"
CONFIG = ROOT / "data" / "stats_config.json"
API = "https://api.github.com"


def fetch(url, auth=True):
    """Return (parsed JSON, next page URL or None). Raises HTTPError."""
    req = urllib.request.Request(url, headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": "portfolio-stats-updater",
        "X-GitHub-Api-Version": "2022-11-28",
    })
    token = os.environ.get("GITHUB_TOKEN")
    if token and auth:
        req.add_header("Authorization", f"Bearer {token}")
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                nxt = re.search(r'<([^>]+)>;\s*rel="next"', r.headers.get("Link") or "")
                return json.load(r), nxt.group(1) if nxt else None
        except urllib.error.HTTPError as e:
            limited = e.code == 429 or (e.code == 403 and e.headers.get("X-RateLimit-Remaining") == "0")
            if limited and attempt < 3:                   # rate limited: wait and retry
                time.sleep(20 * (attempt + 1)); continue
            raise


def get(path, params=None):
    url = API + path + ("?" + urllib.parse.urlencode(params) if params else "")
    try:
        return fetch(url)[0]
    except urllib.error.HTTPError as e:
        if e.code in (404, 410, 451):
            return None
        raise


def search(query, page=1, per_page=100):
    data = get("/search/issues", {"q": query, "per_page": per_page, "page": page})
    time.sleep(2.5)                                       # stay inside the search rate limit
    if data is None or data.get("incomplete_results"):
        sys.exit(f"search failed or incomplete: {query}")   # keep the previous numbers
    return data


def search_all(query):
    items, page = [], 1
    while True:
        data = search(query, page)
        items += data["items"]
        if len(items) >= data["total_count"] or not data["items"]:
            return items
        page += 1


def advisories_for(repo):
    """Published advisories in `repo` that credit USER as reporter or finder."""
    url = f"{API}/repos/{repo}/security-advisories?state=published&per_page=100"
    found, auth = [], True
    while url:
        try:
            data, url = fetch(url, auth)
        except urllib.error.HTTPError as e:
            if auth and e.code in (403, 404):             # public data: retry without the token
                auth = False; continue
            if e.code == 404:
                print(f"warning: no advisory list for {repo}")
                return found
            raise
        for a in data:
            if a.get("state") != "published" or a.get("withdrawn_at"):
                continue
            declined = any((c.get("user") or {}).get("login") == USER and c.get("state") == "declined"
                           for c in a.get("credits_detailed") or [])
            mine = any(c.get("login") == USER and c.get("type") in ("reporter", "finder")
                       for c in a.get("credits") or [])
            if mine and not declined:
                found.append({
                    "id": a["ghsa_id"], "repo": repo, "summary": a["summary"], "url": a["html_url"],
                    "severity": a.get("severity"), "cvss": (a.get("cvss") or {}).get("score"),
                    "cwes": a.get("cwe_ids") or [], "published": a["published_at"][:10],
                })
    return found


def contributions(config, offsets):
    """Per-project numbers and advisories, discovered from your public pull requests."""
    repos, backports = {}, {"merged": 0, "open": 0}
    authored, closed = 0, 0                               # public PRs to other people's repos
    for item in search_all(f"author:{USER} is:pr is:public -user:{USER}"):
        repo = item["repository_url"].split("/repos/", 1)[1]
        if repo in config["hide_repos"]:
            continue
        merged = bool((item.get("pull_request") or {}).get("merged_at"))
        state = "merged" if merged else ("open" if item["state"] == "open" else None)
        authored += 1
        if state is None:
            closed += 1                                   # closed without merging
            continue
        repos.setdefault(repo, {"merged": 0, "open": 0})[state] += 1
        if repo == "aces/Loris" and "backport" in item["title"].lower():
            backports[state] += 1

    listed = {r: v for r, v in repos.items() if v["merged"]}
    advisories = []
    for repo in sorted(set(listed) | set(config["watch_repos"])):
        advisories += advisories_for(repo)
    advisories.sort(key=lambda a: (a["published"], a["id"]), reverse=True)

    def total(name, state):
        return repos.get(name, {}).get(state, 0)

    merged_all = sum(v["merged"] for v in listed.values()) + offsets.get("loris_fork_merged", 0)
    decided = merged_all + closed + offsets.get("loris_fork_closed", 0)
    cisco = [v for r, v in repos.items() if r.split("/")[0] in config["cisco_owners"]]
    numbers = {
        "advisories": len(advisories),
        "contrib_prs": authored + offsets.get("loris_fork_prs", 0),
        "contrib_merged": merged_all,
        "contrib_merge_rate": round(100 * merged_all / decided) if decided else 0,
        "loris_core_merged": total("aces/Loris", "merged"),
        "loris_fork_merged": offsets.get("loris_fork_merged", 0),
        "loris_merged": total("aces/Loris", "merged") + offsets.get("loris_fork_merged", 0),
        "backports_merged": backports["merged"],
        "backports_open": backports["open"],
        "cisco_merged": sum(v["merged"] for v in cisco),
        "cisco_open": sum(v["open"] for v in cisco),
        "cisco_prs": sum(v["merged"] + v["open"] for v in cisco),
        "harmonica_merged": total("julia-pfarr/HarmoniCA", "merged"),
    }
    repo_list = [{"repo": r, **v} for r, v in sorted(listed.items(), key=lambda kv: (-kv[1]["merged"], kv[0].lower()))]
    return numbers, advisories, repo_list


def count(query):
    return search(query, per_page=1)["total_count"]


def tracked_prs():
    """PR keys such as 'aces/Loris#11257' found as data-pr attributes in the site's pages."""
    keys = set()
    for f in list(ROOT.glob("*.html")) + list((ROOT / "fr").glob("*.html")):
        for value in re.findall(r'data-pr="([^"]+)"', f.read_text()):
            keys.update(value.split())
    return sorted(keys)


def main():
    offsets = json.loads(OFFSETS.read_text())
    config = json.loads(CONFIG.read_text())
    base = f"author:{USER} is:public"
    pub = {
        "prs": count(f"{base} type:pr"),
        "merged": count(f"{base} type:pr is:merged"),
        "open": count(f"{base} type:pr is:open"),
        "issues": count(f"{base} type:issue"),
    }
    pub["closed"] = pub["prs"] - pub["merged"] - pub["open"]   # closed without merging

    totals = {k: pub[k] + offsets.get(k, 0) for k in ("prs", "merged", "open", "closed", "issues")}
    decided = totals["merged"] + totals["closed"]
    totals["merge_rate"] = round(100 * totals["merged"] / decided) if decided else 0

    numbers, advisories, repo_list = contributions(config, offsets)
    totals.update(numbers)

    statuses = {}
    for key in tracked_prs():
        repo, num = key.rsplit("#", 1)
        pr = get(f"/repos/{repo}/pulls/{num}")
        time.sleep(0.3)
        if pr is None:
            continue                                      # private or missing: keep the page's static badge
        statuses[key] = "merged" if pr.get("merged_at") else ("open" if pr["state"] == "open" else "closed")

    result = {
        "user": USER,
        "totals": totals,
        "public_only": pub,
        "private_offsets_as_of": offsets.get("as_of"),
        "prs": statuses,
        "advisories": advisories,
        "repos": repo_list,
    }
    previous = json.loads(OUT.read_text()) if OUT.exists() else {}
    previous.pop("updated", None)
    if previous == result:
        print("No change.")
        return
    result["updated"] = date.today().isoformat()
    OUT.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print("Updated", OUT.relative_to(ROOT), totals)


if __name__ == "__main__":
    main()

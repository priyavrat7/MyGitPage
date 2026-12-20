#!/usr/bin/env python3
"""Refresh data/private_offsets.json using your own GitHub login (the gh CLI).

Runs on your machine, so no token with private access is ever stored on GitHub.
Only totals leave your computer: no private repository contents or titles.

  python3 scripts/update_private_counts.py            update the file on GitHub if counts changed
  python3 scripts/update_private_counts.py --local    update the file in this checkout instead
  --force    accept counts lower than before (normally a sign that access was lost)
"""
import base64, json, pathlib, subprocess, sys, time
from datetime import date

USER = "priyavrat7"
SITE_REPO = f"{USER}/MyGitPage"
PATH = "data/private_offsets.json"
FORK = "aces/CBIGR"
QUERIES = {
    "prs": "is:private type:pr",
    "merged": "is:private type:pr is:merged",
    "open": "is:private type:pr is:open",
    "closed": "is:private type:pr is:closed is:unmerged",
    "issues": "is:private type:issue",
    "loris_fork_merged": f"repo:{FORK} type:pr is:merged",
    "loris_fork_prs": f"repo:{FORK} type:pr",
    "loris_fork_closed": f"repo:{FORK} type:pr is:closed is:unmerged",
}


def gh(*args):
    out = subprocess.run(["gh", "api", *args], capture_output=True, text=True, timeout=60)
    if out.returncode:
        sys.exit(f"gh failed: {out.stderr.strip()}")
    return json.loads(out.stdout)


def main():
    local = "--local" in sys.argv
    file = pathlib.Path(__file__).resolve().parent.parent / PATH
    if local:
        sha, old = None, json.loads(file.read_text())
    else:
        remote = gh(f"repos/{SITE_REPO}/contents/{PATH}")
        sha, old = remote["sha"], json.loads(base64.b64decode(remote["content"]))

    new = dict(old)
    for key, query in QUERIES.items():
        data = gh("-X", "GET", "search/issues", "-f", f"q=author:{USER} {query}", "-f", "per_page=1")
        if data.get("incomplete_results"):
            sys.exit("GitHub search returned incomplete results; try again later")
        new[key] = data["total_count"]
        time.sleep(2.5)

    if all(new[k] == old.get(k) for k in QUERIES):
        print(date.today(), "private counts unchanged")
        return
    dropped = [k for k in ("prs", "merged", "issues", "loris_fork_merged") if new[k] < old.get(k, 0)]
    if dropped and "--force" not in sys.argv:
        sys.exit(f"{date.today()} counts went down ({', '.join(dropped)}): check your access, or use --force")

    new["as_of"] = date.today().isoformat()
    new["_note"] = ("Counts from private repositories, which the public API cannot see. "
                    "Written by scripts/update_private_counts.py.")
    text = json.dumps(new, indent=2) + "\n"
    if local:
        file.write_text(text)
    else:
        gh("-X", "PUT", f"repos/{SITE_REPO}/contents/{PATH}",
           "-f", "message=chore: refresh private contribution counts",
           "-f", f"content={base64.b64encode(text.encode()).decode()}", "-f", f"sha={sha}")
    print(date.today(), "private counts updated:", {k: new[k] for k in QUERIES})


if __name__ == "__main__":
    main()

"""GITHUB DRY-RUN: review REAL recent merged pull requests of public Python repositories and write the exact
comment the bot would post.  Works WITHOUT a token / API key (uses github.com web pages and raw files):
    python scripts/dry_run_pr.py psf/requests pallets/flask --max 4
Squash-merged PRs appear as one commit '(… #1234)', whose diff is the PR diff."""
import argparse, os, re, sys, urllib.request
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from diffparse import parse_diff
from review_engine import review_file
from explainer import summary
from knowledge import CATEGORIES


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "pr-review-framework-dry-run"})
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.read().decode("utf-8", errors="replace")


def recent(repo, branches=("main", "master")):
    for b in branches:
        try:
            feed = get(f"https://github.com/{repo}/commits/{b}.atom")
        except Exception:
            continue
        out = []
        for e in re.findall(r"<entry>.*?</entry>", feed, re.S):
            sha = re.search(r"/commit/([0-9a-f]{40})", e)
            title = re.search(r"<title>(.*?)</title>", e, re.S)
            if sha and title:
                out.append((sha.group(1), re.sub(r"\s+", " ", title.group(1)).strip()))
        return out
    return []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("repos", nargs="+")
    ap.add_argument("--max", type=int, default=4, help="PRs per repository")
    ap.add_argument("--out", default="results/github_dry_run.md")
    ap.add_argument("--lang", default="en")
    a = ap.parse_args()
    report, total_files, total_findings, n_prs = ["# GitHub dry-run on real merged pull requests\n",
        "Each section is the comment the bot would post on that PR. Nothing was posted. There is no ground truth here, "
        "so these are *qualitative* outputs, not accuracy numbers.\n"], 0, 0, 0
    for repo in a.repos:
        got = 0
        for sha, title in recent(repo):
            if got >= a.max:
                break
            m = re.search(r"\(#(\d+)\)", title)
            try:
                diff = get(f"https://github.com/{repo}/commit/{sha}.diff")
            except Exception:
                continue
            files = {p: ad for p, ad in parse_diff(diff).items() if p.endswith(".py") and "test" not in p.lower() and len(ad) >= 3}
            if not files or len(diff) > 60000:
                continue
            findings = []
            for path, added in files.items():
                try:
                    src = get(f"https://raw.githubusercontent.com/{repo}/{sha}/{path}")
                except Exception:
                    continue
                findings += review_file(path, src, set(added))
                total_files += 1
            got += 1; n_prs += 1; total_findings += len(findings)
            ref = f"#{m.group(1)}" if m else sha[:7]
            report.append(f"## {repo} {ref}: {title}\n\nhttps://github.com/{repo}/commit/{sha}  ·  Python files reviewed: {len(files)}\n")
            report.append(summary(findings, a.lang) + "\n")
            print(f"{repo} {ref}: {len(findings)} finding(s)")
    report.insert(2, f"**{n_prs} real PRs, {total_files} changed Python files, {total_findings} findings in total.**\n")
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    open(a.out, "w", encoding="utf-8").write("\n".join(report))
    print("written", a.out)


if __name__ == "__main__":
    main()

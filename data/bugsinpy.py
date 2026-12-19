"""REAL DATASET 1: BugsInPy  (Widyasari et al., ESEC/FSE 2020)
501 real bugs from 17 real Python projects; every bug has the developers' real fix (bug_patch.txt).
Source: https://github.com/soarsmu/BugsInPy

From each fix we take every *modification hunk* (>=1 removed and >=1 added code line) and make two samples:
    label 1 = the hunk as it was BEFORE the fix (buggy code)      label 0 = the hunk AFTER the fix
This is a proxy for 'would a reviewer flag this changed code as defective'.  Samples are grouped by
project, so train/test splits never share a project (no leakage between projects)."""
import io, os, re, urllib.request, zipfile

URL = "https://codeload.github.com/soarsmu/BugsInPy/zip/refs/heads/master"
HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@")


def download(dest="data/raw"):
    root = os.path.join(dest, "BugsInPy-master")
    if os.path.isdir(os.path.join(root, "projects")):
        return root
    os.makedirs(dest, exist_ok=True)
    with urllib.request.urlopen(URL, timeout=120) as r:
        zipfile.ZipFile(io.BytesIO(r.read())).extractall(dest)
    return root


def _trivial(line):
    s = line.strip()
    return (not s) or s.startswith("#")


def parse_patch(text):
    """Yield (path, before_lines, after_lines, n_removed, n_added, first_new_lineno) for each modification hunk."""
    path, hunks, cur = None, [], None
    for raw in text.splitlines():
        if raw.startswith("diff --git"):
            cur, path = None, None
        elif raw.startswith("+++ "):
            p = raw[4:].strip()
            path = p[2:] if p.startswith("b/") else p
        elif HUNK.match(raw):
            cur = dict(path=path, before=[], after=[], rem=[], add=[], start=int(HUNK.match(raw).group(1)))
            hunks.append(cur)
        elif cur is not None and raw[:1] in (" ", "-", "+"):
            body = raw[1:]
            if raw[0] == " ":
                cur["before"].append(body); cur["after"].append(body)
            elif raw[0] == "-":
                cur["before"].append(body); cur["rem"].append(body)
            else:
                cur["after"].append(body); cur["add"].append(body)
    for h in hunks:
        if h["path"] and h["path"].endswith(".py"):
            rem = [l for l in h["rem"] if not _trivial(l)]
            add = [l for l in h["add"] if not _trivial(l)]
            if rem and add:
                yield h["path"], h["before"], h["after"], rem, add, h["start"]


def load_samples(root=None):
    root = root or download()
    samples = []
    projects = sorted(os.listdir(os.path.join(root, "projects")))
    for proj in projects:
        bdir = os.path.join(root, "projects", proj, "bugs")
        if not os.path.isdir(bdir):
            continue
        for bug in sorted(os.listdir(bdir), key=lambda x: int(x) if x.isdigit() else 0):
            pf = os.path.join(bdir, bug, "bug_patch.txt")
            if not os.path.exists(pf):
                continue
            text = open(pf, encoding="utf-8", errors="replace").read()
            for k, (path, before, after, rem, add, start) in enumerate(parse_patch(text)):
                if max(len(before), len(after)) > 60:      # skip very long hunks
                    continue
                base = f"{proj}-{bug}-{k}"
                for label, lines, changed in ((1, before, rem), (0, after, add)):
                    samples.append(dict(id=f"{base}-{'buggy' if label else 'fixed'}", pair=base, group=proj,
                                        bug=f"{proj}-{bug}", file=path, label=label, line=start,
                                        text="\n".join(lines) + "\n",                    # hunk with context
                                        text_changed="\n".join(changed) + "\n"))          # only the changed lines
    return samples


if __name__ == "__main__":
    s = load_samples()
    print(len(s), "samples from", len({x['bug'] for x in s}), "bugs in", len({x['group'] for x in s}), "projects")

"""OPTIONAL real dataset: CodeReviewer (Li et al., ESEC/FSE 2022)   >>> NOT RUN in the build environment <<<
(Zenodo is blocked there).  Download https://zenodo.org/records/6900648, unzip Diff_Quality_Estimation.zip and pass the
folder.  Task: does this diff hunk need a review comment (label y = 1)?  The loader is tolerant about field names and
raises a clear error listing the fields it found, so you can adapt it to your copy of the files."""
import glob, json, os

TEXT_KEYS = ("patch", "diff", "hunk")
LABEL_KEYS = ("y", "label")
GROUP_KEYS = ("proj", "repo", "project", "ghid")


def load_samples(folder, lang="py", limit=None):
    files = sorted(glob.glob(os.path.join(folder, "**", "*.jsonl"), recursive=True))
    if not files:
        raise FileNotFoundError(f"no .jsonl files under {folder}")
    out = []
    for fp in files:
        for i, line in enumerate(open(fp, encoding="utf-8")):
            r = json.loads(line)
            t = next((r[k] for k in TEXT_KEYS if k in r), None)
            y = next((r[k] for k in LABEL_KEYS if k in r), None)
            g = next((r[k] for k in GROUP_KEYS if k in r), os.path.basename(fp))
            if t is None or y is None:
                raise KeyError(f"unexpected schema, fields found: {sorted(r)}")
            if lang and str(r.get("lang", lang)).lower() not in (lang, "python"):
                continue
            added = "\n".join(l[1:] for l in t.splitlines() if l.startswith("+") and not l.startswith("+++"))
            out.append(dict(id=f"{os.path.basename(fp)}-{i}", pair=f"{os.path.basename(fp)}-{i}", group=str(g),
                            bug=f"{os.path.basename(fp)}-{i}", file="hunk.py", label=int(y), line=1,
                            text=t, text_changed=added or t))
            if limit and len(out) >= limit:
                return out
    return out

"""Train + test the SAME ML model on another REAL dataset (CVEfixes or CodeReviewer), with project-level splits.
   python scripts/train_external.py cvefixes  path/to/CVEfixes.db
   python scripts/train_external.py codereviewer path/to/Diff_Quality_Estimation
>>> Not run in the build environment (the datasets are on Zenodo, which is blocked there). <<<"""
import os, random, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from ml import model as M
from evaluate_real import metrics, auc

kind, path = sys.argv[1], sys.argv[2]
if kind == "cvefixes":
    from data.cvefixes import load_samples
else:
    from data.codereviewer import load_samples
S = load_samples(path)
groups = sorted({s["group"] for s in S}); random.Random(0).shuffle(groups)
cut1, cut2 = int(.7 * len(groups)), int(.85 * len(groups))
tr, dv, te = (set(groups[:cut1]), set(groups[cut1:cut2]), set(groups[cut2:]))
sel = lambda g: [s for s in S if s["group"] in g]
train, dev, test = sel(tr), sel(dv), sel(te)
print(f"{len(train)} train / {len(dev)} dev / {len(test)} test samples (split by project/repo)")
best = None
for C in (0.1, 1, 10):
    p = M.fit([s["text"] for s in train], [s["label"] for s in train], C)
    acc = np.mean((M.proba(p, [s["text"] for s in dev]) >= .5) == np.array([s["label"] for s in dev]))
    best = max(best or (0, C, p), (acc, C, p), key=lambda x: x[0])
_, C, pipe = best
y = [s["label"] for s in test]; p = M.proba(pipe, [s["text"] for s in test])
m = metrics(y, (p >= .5).astype(int))
print(f"TEST  accuracy {m['accuracy']:.1%}  precision {m['precision']:.1%}  recall {m['recall']:.1%}  "
      f"F1 {m['f1']:.1%}  AUC {auc(y, p):.3f}   (C={C}; majority baseline {max(np.mean(y), 1-np.mean(y)):.1%})")

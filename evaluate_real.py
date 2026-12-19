"""EVALUATION ON REAL DATA ONLY (no generated data).

 1) BugsInPy  - real bug-fix hunks of 17 real Python projects.  Task: is this changed hunk defective (the
    version before the fix, label 1) or fixed (label 0)?  The set is balanced (50% / 50%).
    Protocol: split by PROJECT (a project is never in train and test together).  For every split:
        train  -> fits the ML model (C chosen on dev)
        dev    -> estimates the precision of the ML source (Laplace) and picks the fusion threshold tau
        test   -> untouched, used only for the reported numbers
    5 folds x 3 repetitions (different random project groupings).
    Compared systems: Static rules | Heuristic agents | Rules (static+agents) | ML only | Hybrid (all, fused).
 2) SecurityEval - 121 real insecure Python programs (human curated, CWE labelled): recall of the rule layer."""
import json, os, random, sys, ast, textwrap
from collections import Counter, defaultdict
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from data import bugsinpy, securityeval
from static_tools.analyzer import analyze
from review_engine import AGENTS
from ml import model as M
from coordinator import fuse, CAL_PATH
from models import Finding

ROOT = os.path.dirname(os.path.abspath(__file__))
RES = os.path.join(ROOT, "results")
TAUS = [0.5, 0.55, 0.6, 0.65, 0.7, 0.75, 0.8, 0.85, 0.9, 0.95]
SYSTEMS = ["Static rules", "Heuristic agents", "Rules (static+agents)", "ML only", "Hybrid (all fused)"]


# ----------------------------------------------------------------------------- rule layer on code fragments
def analyze_fragment(text, path):
    lines = text.splitlines()
    for a in range(4):
        for b in range(4):
            seg = lines[a:len(lines) - b]
            if not seg:
                continue
            try:
                ast.parse(textwrap.dedent("\n".join(seg)))
            except (SyntaxError, ValueError):
                continue
            return analyze(textwrap.dedent("\n".join(seg)), path), True
    return [], False


def rule_findings(s):
    static, ok = analyze_fragment(s["text"], s["file"])
    agents = []
    for a in AGENTS:
        agents += a.run(s["file"], s["text"])
    return static, agents, ok


def metrics(y, pred):
    y, pred = np.asarray(y), np.asarray(pred)
    tp = int(((y == 1) & (pred == 1)).sum()); fp = int(((y == 0) & (pred == 1)).sum())
    fn = int(((y == 1) & (pred == 0)).sum()); tn = int(((y == 0) & (pred == 0)).sum())
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return dict(accuracy=(tp + tn) / len(y), precision=p, recall=r, f1=f, tp=tp, fp=fp, fn=fn, tn=tn)


def auc(y, p):
    from sklearn.metrics import roc_auc_score
    return float(roc_auc_score(y, p))


# ----------------------------------------------------------------------------- one split
def hybrid_flags(samples, ps, rules, cal, tau):
    out = []
    for s, p in zip(samples, ps):
        st, ag, _ = rules[s["id"]]
        fs = list(st) + list(ag)
        if p >= 0.5:
            fs.append(Finding(s["file"], 1, "LIKELY_DEFECT", "ml"))
        out.append(1 if fuse(fs, cal, tau) else 0)
    return np.array(out)


def run_split(train, dev, test, rules):
    ytr = [s["label"] for s in train]; ydev = np.array([s["label"] for s in dev])
    best = None
    for view in ("text", "text_changed"):                      # feature view and C are chosen on DEV only
        for C in (0.1, 1.0, 10.0):
            pipe = M.fit([s[view] for s in train], ytr, C)
            acc = ((M.proba(pipe, [s[view] for s in dev]) >= 0.5) == ydev).mean()
            if best is None or acc > best[0]:
                best = (acc, view, C, pipe)
    _, view, C, pipe = best
    pdev = M.proba(pipe, [s[view] for s in dev]); ptest = M.proba(pipe, [s[view] for s in test])
    flagged = pdev >= 0.5
    n, tp = int(flagged.sum()), int((ydev[flagged] == 1).sum())
    cal = {"ml": {"LIKELY_DEFECT": round((tp + 1) / (n + 2), 3)}}          # rules keep their prior precision
    scores = []
    for tau in TAUS:
        m = metrics(ydev, hybrid_flags(dev, pdev, rules, cal, tau))
        scores.append((m["accuracy"], m["f1"], -tau, tau))
    tau = max(scores)[3]
    cal["_threshold"] = tau
    return dict(C=C, view=view, cal=cal, tau=tau, ptest=ptest, hybrid=hybrid_flags(test, ptest, rules, cal, tau))


def make_folds(groups, seed, k=5):
    rnd = random.Random(seed)
    g = list(groups); rnd.shuffle(g)
    return [g[i::k] for i in range(k)]


def evaluate_bugsinpy(samples, rules, seeds=(0, 1, 2)):
    groups = sorted({s["group"] for s in samples})
    per_seed, pooled0, chosenC, taus = [], None, [], []
    for seed in seeds:
        folds = make_folds(groups, seed)
        recs = []
        for i, test_g in enumerate(folds):
            dev_g = folds[(i + 1) % len(folds)]
            train = [s for s in samples if s["group"] not in test_g and s["group"] not in dev_g]
            dev = [s for s in samples if s["group"] in dev_g]
            test = [s for s in samples if s["group"] in test_g]
            out = run_split(train, dev, test, rules)
            chosenC.append((out["view"], out["C"])); taus.append(out["tau"])
            for s, p, h in zip(test, out["ptest"], out["hybrid"]):
                st, ag, _ = rules[s["id"]]
                recs.append(dict(id=s["id"], pair=s["pair"], bug=s["bug"], group=s["group"], y=s["label"], p=float(p),
                                 pred={"Static rules": int(bool(st)), "Heuristic agents": int(bool(ag)),
                                       "Rules (static+agents)": int(bool(st or ag)), "ML only": int(p >= .5),
                                       "Hybrid (all fused)": int(h)}))
        y = [r["y"] for r in recs]
        row = {sy: metrics(y, [r["pred"][sy] for r in recs]) for sy in SYSTEMS}
        row["_auc"] = auc(y, [r["p"] for r in recs])
        byp = defaultdict(dict)
        for r in recs:
            byp[r["pair"]][r["y"]] = r["p"]
        row["_pair_acc"] = float(np.mean([v[1] > v[0] for v in byp.values() if 0 in v and 1 in v]))
        per_seed.append(row)
        if seed == seeds[0]:
            pooled0 = recs
    return per_seed, pooled0, chosenC, taus


def cluster_bootstrap(recs, B=2000, seed=11):
    rnd = random.Random(seed)
    by = defaultdict(list)
    for r in recs:
        by[r["bug"]].append(r)
    bugs = list(by)
    def acc(rs, sy): return np.mean([r["pred"][sy] == r["y"] for r in rs])
    res = {sy: [] for sy in SYSTEMS}; d_ml, d_rules = [], []
    for _ in range(B):
        rs = [r for b in (rnd.choice(bugs) for _ in bugs) for r in by[b]]
        a = {sy: acc(rs, sy) for sy in SYSTEMS}
        for sy in SYSTEMS:
            res[sy].append(a[sy])
        d_ml.append(a["Hybrid (all fused)"] - a["ML only"]); d_rules.append(a["Hybrid (all fused)"] - a["Rules (static+agents)"])
    ci = lambda v: (float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5)))
    return {sy: ci(res[sy]) for sy in SYSTEMS}, ci(d_ml), ci(d_rules)


# ----------------------------------------------------------------------------- SecurityEval
def wilson(k, n, z=1.96):
    if n == 0: return (0, 0)
    p = k / n; d = 1 + z * z / n; c = p + z * z / (2 * n); a = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** .5)
    return ((c - a) / d, (c + a) / d)


def evaluate_securityeval(cal):
    rows = [r for r in securityeval.load() if r["category"]]
    stats = defaultdict(lambda: dict(n=0, static=0, agents=0, hybrid=0))
    for r in rows:
        st = analyze(r["code"], r["id"])
        ag = []
        for a in AGENTS:
            ag += a.run(r["id"], r["code"])
        hy = {f.category for f in fuse(st + ag, cal)}
        c = stats[r["category"]]
        c["n"] += 1
        c["static"] += r["category"] in {f.category for f in st}
        c["agents"] += r["category"] in {f.category for f in ag}
        c["hybrid"] += r["category"] in hy
    tot = dict(n=0, static=0, agents=0, hybrid=0)
    for c in stats.values():
        for k in tot: tot[k] += c[k]
    return dict(stats), tot


# ----------------------------------------------------------------------------- main
def main():
    os.makedirs(RES, exist_ok=True)
    samples = bugsinpy.load_samples(bugsinpy.download(os.path.join(ROOT, "data", "raw")))
    rules, parsed = {}, 0
    for s in samples:
        rules[s["id"]] = rule_findings(s)
        parsed += rules[s["id"]][2]
    n_bug = len({s["bug"] for s in samples}); n_proj = len({s["group"] for s in samples})
    print(f"{len(samples)} real samples ({len(samples)//2} hunk pairs, {n_bug} bugs, {n_proj} projects); "
          f"static layer could parse {parsed/len(samples):.0%} of fragments")

    per_seed, pooled0, Cs, taus = evaluate_bugsinpy(samples, rules)
    cis, d_ml, d_rules = cluster_bootstrap(pooled0)

    def ms(sy, k):
        v = [r[sy][k] for r in per_seed]; return np.mean(v), np.std(v)
    L = ["# Evaluation on REAL data (BugsInPy + SecurityEval)\n",
         f"BugsInPy: {len(samples)} samples = {len(samples)//2} real bug-fix hunks (before/after the fix) from {n_bug} bugs in "
         f"{n_proj} real Python projects. Balanced 50/50. Project-level splits (5 folds x 3 repetitions); calibration on a dev "
         f"fold of projects, numbers on unseen test projects.\n",
         "## Hunk-level defect detection (mean ± sd over 3 repetitions; test projects never seen in training)\n",
         "| System | Accuracy | Precision | Recall | F1 | Accuracy 95% CI (cluster bootstrap, rep. 1) |", "|---|---|---|---|---|---|"]
    for sy in SYSTEMS:
        a, p, r, f = (ms(sy, k) for k in ("accuracy", "precision", "recall", "f1"))
        L.append(f"| {sy} | {a[0]:.1%} ± {a[1]:.1%} | {p[0]:.1%} | {r[0]:.1%} | {f[0]:.1%} | {cis[sy][0]:.1%} – {cis[sy][1]:.1%} |")
    auc_m = np.mean([r["_auc"] for r in per_seed]); pa = np.mean([r["_pair_acc"] for r in per_seed])
    L += ["", f"Majority / random baseline accuracy = 50.0% (balanced set). ML ROC-AUC = {auc_m:.3f}. "
          f"Pairwise accuracy (the buggy version scores higher than its own fixed version) = {pa:.1%}.",
          f"Hybrid − ML only: accuracy difference 95% CI {d_ml[0]*100:+.1f} to {d_ml[1]*100:+.1f} points; "
          f"Hybrid − Rules: {d_rules[0]*100:+.1f} to {d_rules[1]*100:+.1f} points.",
          f"Feature view / C chosen on dev (count of 15 splits): {dict(Counter(str(c) for c in Cs))}; thresholds tau: {dict(Counter(taus))}.", ""]
    byg = defaultdict(list)
    for r in pooled0:
        byg[r["group"]].append(r["pred"]["ML only"] == r["y"])
    L += ["## ML accuracy per held-out project (repetition 1)\n", "| Project | Test samples | ML accuracy |", "|---|---|---|"]
    for g, v in sorted(byg.items(), key=lambda x: -len(x[1])):
        L.append(f"| {g} | {len(v)} | {np.mean(v):.1%} |")

    # ---- final model on all data; calibration from out-of-fold predictions (repetition 1)
    y = np.array([r["y"] for r in pooled0]); p = np.array([r["p"] for r in pooled0])
    fl = p >= 0.5
    prec = (int((y[fl] == 1).sum()) + 1) / (int(fl.sum()) + 2)
    cal = {"ml": {"LIKELY_DEFECT": round(prec, 3)}}
    by_id = {s["id"]: s for s in samples}
    oof_samples = [by_id[r["id"]] for r in pooled0]
    best = max(((metrics(y, hybrid_flags(oof_samples, p, rules, cal, t))["accuracy"], -t, t) for t in TAUS))
    cal["_threshold"] = best[2]
    cal["_note"] = "ML precision and threshold learned from out-of-fold BugsInPy predictions; rule sources keep prior precision"
    view, C = Counter(Cs).most_common(1)[0][0]
    final = M.fit([s[view] for s in samples], [s["label"] for s in samples], C)
    M.save(final, view)
    json.dump(cal, open(CAL_PATH, "w"), indent=2)
    from ml.model import explain
    top = sorted(zip(final.named_steps["clf"].coef_[0], final.named_steps["tfidf"].get_feature_names_out()))
    L += ["", "## Tokens the final model associates most with buggy code / fixed code\n",
          "buggy: " + ", ".join(f"`{n}`" for c, n in top[-12:][::-1]),
          "", "fixed: " + ", ".join(f"`{n}`" for c, n in top[:12]), ""]

    st, tot = evaluate_securityeval(cal)
    L += ["## SecurityEval (121 real insecure Python programs): recall of the rule layer on the CWEs this framework covers\n",
          "| Category | Programs | Static layer | Heuristic agents | Hybrid (fused, shipped calibration) |", "|---|---|---|---|---|"]
    for c, v in sorted(st.items()):
        L.append(f"| {c} | {v['n']} | {v['static']}/{v['n']} | {v['agents']}/{v['n']} | {v['hybrid']}/{v['n']} |")
    lo = {k: wilson(tot[k], tot['n']) for k in ("static", "agents", "hybrid")}
    L.append(f"| **All** | {tot['n']} | **{tot['static']}/{tot['n']}** ({tot['static']/tot['n']:.0%}, CI {lo['static'][0]:.0%}-{lo['static'][1]:.0%}) | "
             f"**{tot['agents']}/{tot['n']}** ({tot['agents']/tot['n']:.0%}, CI {lo['agents'][0]:.0%}-{lo['agents'][1]:.0%}) | "
             f"**{tot['hybrid']}/{tot['n']}** ({tot['hybrid']/tot['n']:.0%}, CI {lo['hybrid'][0]:.0%}-{lo['hybrid'][1]:.0%}) |")
    L += ["", "Only recall can be measured here (SecurityEval has no secure counterparts). The other 99+ CWEs of the dataset "
          "(XSS, path traversal, XXE ...) are outside the 12+1 categories of this framework and are not counted.", ""]
    text = "\n".join(L)
    open(os.path.join(RES, "real_data_report.md"), "w", encoding="utf-8").write(text)
    json.dump(dict(per_seed=per_seed, bootstrap=cis, calibration=cal, securityeval=dict(stats=st, total=tot)),
              open(os.path.join(RES, "real_data_metrics.json"), "w"), indent=2, default=float)
    try:
        import matplotlib; matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(figsize=(8.5, 4.5))
        w = 0.38
        for j, (k, lab) in enumerate((("accuracy", "Accuracy"), ("f1", "F1"))):
            vals = [ms(sy, k)[0] for sy in SYSTEMS]; err = [ms(sy, k)[1] for sy in SYSTEMS]
            b = ax.bar([i + j * w for i in range(len(SYSTEMS))], vals, w, yerr=err, label=lab, capsize=3)
            for bb, v in zip(b, vals): ax.text(bb.get_x() + bb.get_width() / 2, v + 0.015, f"{v:.2f}", ha="center", fontsize=7)
        ax.axhline(0.5, color="gray", ls="--", lw=0.8); ax.text(len(SYSTEMS) - 0.5, 0.51, "50% baseline", fontsize=7, ha="right")
        ax.set_xticks([i + w / 2 for i in range(len(SYSTEMS))]); ax.set_xticklabels(SYSTEMS, fontsize=8, rotation=12)
        ax.set_ylim(0, 1); ax.set_title("Real data (BugsInPy), unseen test projects: mean ± sd over 3 repetitions"); ax.legend()
        plt.tight_layout(); plt.savefig(os.path.join(RES, "real_data_comparison.png"), dpi=150)
    except Exception as e:
        print("chart skipped:", e)
    print(text)


if __name__ == "__main__":
    main()

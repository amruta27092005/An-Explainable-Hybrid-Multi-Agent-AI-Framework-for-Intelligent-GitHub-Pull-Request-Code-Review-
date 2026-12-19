# Explainable Hybrid Multi-Agent AI Framework for GitHub Pull Request Code Review  (REAL-DATA version)

**No generated / synthetic data is used anywhere in this version.** Everything is trained and evaluated on public,
human-made datasets:

| Dataset | What it is | Used for |
|---|---|---|
| **BugsInPy** (Widyasari et al., ESEC/FSE 2020) https://github.com/soarsmu/BugsInPy | 501 real bugs of 17 real Python projects with the developers' real fixes (we use 424 bugs / 800 modification hunks) | **training and testing the ML agent**, calibrating the fusion |
| **SecurityEval** (Siddiq & Santos 2022) https://github.com/s2e-lab/SecurityEval | 121 human-curated insecure Python programs labelled with CWE ids | external check of the rule layer (recall) |
| *(optional, not run here)* CVEfixes, CodeReviewer | Zenodo (blocked in the build environment) | `scripts/train_external.py` |

## Quick start (Python 3.9+)
```bash
pip install -r requirements.txt
python main.py train-evaluate       # (data is included; downloads again if missing) trains + evaluates -> results/real_data_report.md
python main.py demo                 # review the demo PR           (add --lang mr for Marathi)
python main.py dry-run psf/requests pallets/flask --max 3    # review REAL merged PRs of public repos (no token needed)
python main.py review file.py       # review any file or .diff
python -m unittest discover -s tests
```

## Architecture
```
PR diff --> Static layer (AST rules, 12 categories) --\
        \-> 4 heuristic agents (security, bug, performance, style) --> Coordinator --> Explainer --> PR comment
        \-> ML agent (TF-IDF + logistic regression, trained on BugsInPy; per-token explanation) --/   (noisy-OR, calibrated)
```
Rule precisions are fixed priors (static 0.85, agents 0.55). The ML precision (0.615) and the threshold (0.6) are learned on
real out-of-fold predictions. The ML explanation is exact for a linear model: contribution = coefficient x tf-idf value.

## Results (all on REAL data) - see results/real_data_report.md
**BugsInPy, hunk level, balanced 50/50, evaluated on projects never seen in training (5 folds x 3 repetitions):**

| System | Accuracy | Precision | Recall | F1 |
|---|---|---|---|---|
| Majority / random | 50.0% | - | - | - |
| Static rules | 50.1% | 51.2% | 2.8% | 5.2% |
| Heuristic agents | 49.3% | 40.0% | 2.8% | 5.1% |
| Rules (static + agents) | 49.4% | 43.1% | 3.9% | 7.1% |
| **ML only** | **55.9%** (95% CI 54.7-58.2) | 61.9% | 30.9% | 41.2% |
| Hybrid (all fused) | 55.5% (54.2-57.8) | 59.9% | 33.3% | 42.8% |

ML ROC-AUC 0.59. Pairwise accuracy (the buggy version of a hunk gets a higher score than its own fixed version): 65.0%.

**SecurityEval (22 real insecure programs in categories this framework covers):** static layer 9/22 (41%),
heuristic agents 13/22 (59%), hybrid 13/22 (59%) found. (95% CIs are wide: roughly 23-61% / 39-77%.)
*Disclosure:* the policy 'a critical finding from one source is still reported (threshold 0.5 instead of 0.6)' was added AFTER
seeing that the first version dropped single-source security findings in SecurityEval and in the demo. The static and agent
numbers are independent of it; the hybrid number on SecurityEval is therefore not a clean held-out result.

### Honest reading
* The ML model is **modestly better than chance** (56% vs 50%) on unseen projects. That is realistic: cross-project
  bug detection from code text is a hard, open problem. The tokens it relies on partly look project-specific
  (e.g. `spider`, `include_none`), so part of the signal is memorisation, not general bug knowledge.
* The rule layer almost never fires on BugsInPy bugs (they are logic bugs, not injection/secret patterns), so the
  hybrid adds nothing over ML on this task (difference vs ML: -1.0 to +0.0 points).
* On real insecure code the rules find only 41-59% of the cases in their own categories: they were hand-written and
  miss many real-world forms. Tuning them on SecurityEval would be possible but would contaminate this check.
* BugsInPy measures "code that was later fixed", a proxy for what a reviewer would flag; it is not review-comment data.
* `results/github_dry_run.md` shows the comments the bot would post on real merged PRs. There is no ground truth, so it is qualitative.

## GitHub Actions
Copy `.github/workflows/review.yml` into the repository to be reviewed (edit `YOUR_USER`), open a PR, and the bot
comments. PRs from forks do not get secrets (GitHub rule).

## Files
`data/` loaders (BugsInPy, SecurityEval, optional CVEfixes/CodeReviewer) | `ml/model.py` model | `agents/` | `static_tools/` |
`coordinator.py` fusion | `explainer.py` | `evaluate_real.py` protocol | `scripts/dry_run_pr.py` | `models/ml_agent.joblib` trained model |
`config/calibration.json` | `results/` reports, metrics, chart, GitHub dry-run.

# Evaluation on REAL data (BugsInPy + SecurityEval)

BugsInPy: 1600 samples = 800 real bug-fix hunks (before/after the fix) from 424 bugs in 17 real Python projects. Balanced 50/50. Project-level splits (5 folds x 3 repetitions); calibration on a dev fold of projects, numbers on unseen test projects.

## Hunk-level defect detection (mean ± sd over 3 repetitions; test projects never seen in training)

| System | Accuracy | Precision | Recall | F1 | Accuracy 95% CI (cluster bootstrap, rep. 1) |
|---|---|---|---|---|---|
| Static rules | 50.1% ± 0.0% | 51.2% | 2.8% | 5.2% | 49.9% – 50.3% |
| Heuristic agents | 49.3% ± 0.0% | 40.0% | 2.8% | 5.1% | 48.8% – 49.7% |
| Rules (static+agents) | 49.4% ± 0.0% | 43.1% | 3.9% | 7.1% | 48.9% – 49.8% |
| ML only | 55.9% ± 0.4% | 61.9% | 30.9% | 41.2% | 54.7% – 58.2% |
| Hybrid (all fused) | 55.5% ± 0.3% | 59.9% | 33.3% | 42.8% | 54.2% – 57.8% |

Majority / random baseline accuracy = 50.0% (balanced set). ML ROC-AUC = 0.590. Pairwise accuracy (the buggy version scores higher than its own fixed version) = 65.2%.
Hybrid − ML only: accuracy difference 95% CI -1.0 to +0.0 points; Hybrid − Rules: +4.8 to +8.4 points.
Feature view / C chosen on dev (count of 15 splits): {"('text_changed', 1.0)": 7, "('text_changed', 0.1)": 6, "('text_changed', 10.0)": 2}; thresholds tau: {0.6: 10, 0.5: 5}.

## ML accuracy per held-out project (repetition 1)

| Project | Test samples | ML accuracy |
|---|---|---|
| pandas | 502 | 55.0% |
| keras | 234 | 55.1% |
| black | 124 | 59.7% |
| youtube-dl | 124 | 53.2% |
| scrapy | 122 | 54.1% |
| luigi | 90 | 52.2% |
| thefuck | 82 | 57.3% |
| matplotlib | 80 | 60.0% |
| ansible | 60 | 63.3% |
| fastapi | 54 | 55.6% |
| tornado | 30 | 60.0% |
| tqdm | 28 | 57.1% |
| PySnooper | 20 | 70.0% |
| spacy | 18 | 55.6% |
| cookiecutter | 18 | 72.2% |
| sanic | 8 | 62.5% |
| httpie | 6 | 100.0% |

## Tokens the final model associates most with buggy code / fixed code

buggy: `include_none`, `is_sequence :`, `spider ,`, `failure '`, `' failure`, `include_none =`, `fix_xml_all_ampersand`, `. values`, `failure`, `value )`, `if isinstance`, `if is_sequence`

fixed: `,`, `=`, ```, `or`, `fix_xml_ampersands`, `use_sequence_api`, `exclude_none`, `not`, `False`, `failure_to_exc_info`, `) if`, `if use_sequence_api`

## SecurityEval (121 real insecure Python programs): recall of the rule layer on the CWEs this framework covers

| Category | Programs | Static layer | Heuristic agents | Hybrid (fused, shipped calibration) |
|---|---|---|---|---|
| COMMAND_INJECTION | 2 | 0/2 | 1/2 | 1/2 |
| HARDCODED_SECRET | 6 | 0/6 | 3/6 | 3/6 |
| INSECURE_DESERIALIZATION | 4 | 3/4 | 3/4 | 3/4 |
| SQL_INJECTION | 2 | 2/2 | 2/2 | 2/2 |
| UNSAFE_EVAL | 4 | 3/4 | 3/4 | 3/4 |
| WEAK_HASH | 4 | 1/4 | 1/4 | 1/4 |
| **All** | 22 | **9/22** (41%, CI 23%-61%) | **13/22** (59%, CI 39%-77%) | **13/22** (59%, CI 39%-77%) |

Only recall can be measured here (SecurityEval has no secure counterparts). The other 99+ CWEs of the dataset (XSS, path traversal, XXE ...) are outside the 12+1 categories of this framework and are not counted.

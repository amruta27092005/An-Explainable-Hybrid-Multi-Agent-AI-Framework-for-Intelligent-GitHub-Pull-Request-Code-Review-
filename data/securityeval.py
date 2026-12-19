"""REAL DATASET 2 (external security check): SecurityEval  (Siddiq & Santos, 2022)
121 human-curated INSECURE Python programs labelled with the CWE they violate.
Source: https://github.com/s2e-lab/SecurityEval   (file dataset.jsonl)
Only recall can be measured (there are no secure counterparts)."""
import json, os, urllib.request

URL = "https://raw.githubusercontent.com/s2e-lab/SecurityEval/main/dataset.jsonl"
# CWE  ->  category of this framework
CWE_MAP = {"CWE-089": "SQL_INJECTION", "CWE-078": "COMMAND_INJECTION", "CWE-094": "UNSAFE_EVAL",
           "CWE-095": "UNSAFE_EVAL", "CWE-502": "INSECURE_DESERIALIZATION", "CWE-327": "WEAK_HASH",
           "CWE-798": "HARDCODED_SECRET", "CWE-259": "HARDCODED_SECRET", "CWE-321": "HARDCODED_SECRET"}


def load(dest="data/raw/securityeval.jsonl"):
    if not os.path.exists(dest):
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with urllib.request.urlopen(URL, timeout=60) as r:
            open(dest, "wb").write(r.read())
    rows = [json.loads(l) for l in open(dest, encoding="utf-8")]
    out = []
    for r in rows:
        cwe = r["ID"].split("_")[0]
        out.append(dict(id=r["ID"], cwe=cwe, category=CWE_MAP.get(cwe), code=r["Insecure_code"]))
    return out

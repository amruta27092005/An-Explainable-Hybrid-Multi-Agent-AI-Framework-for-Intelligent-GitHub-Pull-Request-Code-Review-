"""OPTIONAL real dataset: CVEfixes (Bhandari, Naseer, Moonen; PROMISE 2021)   >>> NOT RUN in the build environment <<<
(Zenodo is blocked there).  Download https://zenodo.org/record/4476563 (or the 1.1 GB v1.0.0 at
https://zenodo.org/record/4476564), unzip the SQLite database and pass its path.
Python methods that were changed by a vulnerability fix:  before_change='True' -> vulnerable (label 1),
'False' -> fixed (label 0).  The column names follow the CVEfixes documentation; check them against your copy."""
import sqlite3


def load_samples(db_path, limit=None):
    con = sqlite3.connect(db_path)
    q = """SELECT m.method_change_id, m.code, m.before_change, c.repo_url
           FROM method_change m JOIN file_change f ON m.file_change_id = f.file_change_id
                                JOIN commits c ON f.hash = c.hash
           WHERE f.programming_language = 'Python'"""
    if limit:
        q += f" LIMIT {int(limit)}"
    out = []
    for mid, code, before, repo in con.execute(q):
        if code:
            out.append(dict(id=str(mid), pair=str(mid), group=repo, bug=str(mid), file="method.py",
                            label=1 if str(before) == "True" else 0, line=1, text=code, text_changed=code))
    return out

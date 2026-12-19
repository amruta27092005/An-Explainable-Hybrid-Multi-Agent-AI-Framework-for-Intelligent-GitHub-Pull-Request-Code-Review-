"""ML AGENT: a model trained on real bug-fix hunks (BugsInPy).  It looks at every changed hunk of a PR
(+/-3 context lines) and reports LIKELY_DEFECT with the tokens that drove the decision (explainability)."""
import os
from models import Finding
from .base import Agent

THRESHOLD = 0.5


def hunks_from_added(source, added_lines, ctx=3, max_len=60, only_changed=False):
    """group changed lines of a file into hunks (start_line, text); with context lines, or only the changed lines"""
    lines = source.splitlines()
    if not added_lines:
        return []
    blocks, cur = [], None
    for n in sorted(added_lines):
        if cur and n - cur[1] <= 2 * ctx + 1:
            cur[1] = n
        else:
            cur = [n, n]
            blocks.append(cur)
    out = []
    for a, b in blocks:
        if only_changed:
            keep = [lines[n - 1] for n in sorted(added_lines) if a <= n <= b and n <= len(lines)]
            if keep:
                out.append((a, "\n".join(keep[:max_len]) + "\n"))
            continue
        lo, hi = max(1, a - ctx), min(len(lines), b + ctx)
        if hi - lo + 1 > max_len:
            hi = lo + max_len - 1
        out.append((a, "\n".join(lines[lo - 1:hi]) + "\n"))
    return out


def docstring_lines(source):
    import ast
    out = set()
    try:
        for n in ast.walk(ast.parse(source)):
            if isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant) and isinstance(n.value.value, str):
                out.update(range(n.lineno, (n.end_lineno or n.lineno) + 1))
    except SyntaxError:
        pass
    return out


class MLAgent(Agent):
    name = "ml"

    def __init__(self, threshold=THRESHOLD):
        self.threshold, self.pipe, self.view, self.tried = threshold, None, "text", False

    def _load(self):
        if not self.tried:
            self.tried = True
            try:
                from ml.model import load
                self.pipe, self.view = load()
            except Exception:
                self.pipe = None
        return self.pipe

    def available(self):
        return self._load() is not None

    def hunks(self, source, added_lines):
        """changed hunks of the PR, without docstring / comment / blank lines (the model reads code only)"""
        self._load()
        skip = docstring_lines(source)
        lines = source.splitlines()
        keep = {n for n in added_lines if n not in skip and n <= len(lines)
                and lines[n - 1].strip() and not lines[n - 1].strip().startswith("#")}
        return hunks_from_added(source, keep, only_changed=(self.view == "text_changed"))

    def run_hunks(self, path, hunks):
        pipe = self._load()
        if pipe is None or not hunks:
            return []
        from ml.model import proba, explain
        out = []
        ps = proba(pipe, [t for _, t in hunks])
        for (line, text), p in zip(hunks, ps):
            if p >= self.threshold:
                toks = ", ".join(f"`{t}` ({c:+.2f})" for t, c in explain(pipe, text)) or "no single dominant token"
                out.append(Finding(path, line, "LIKELY_DEFECT", self.name,
                                   f"model score p(buggy)={p:.2f}; tokens pushing towards 'buggy': {toks}"))
        return out

    def run(self, path, source):
        return []        # the ML agent works on hunks: use run_hunks()

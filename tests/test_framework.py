import os, sys, unittest
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from review_engine import collect, review_diff
from diffparse import parse_diff
from coordinator import fuse
from models import Finding
from agents.ml_agent import hunks_from_added, docstring_lines
from data.bugsinpy import parse_patch

HIGH = {"static": {}, "security": {}, "bug": {}}          # (empty -> priors)


def raw(code):
    st, ag = collect("t.py", code, use_ml=False)
    return {f.category for f in st}, {f.category for f in ag}


class Tests(unittest.TestCase):
    def test_sql_injection_detected_and_parameterized_is_safe(self):
        bad = 'def f(n):\n    cur.execute("SELECT * FROM u WHERE n = \'" + n + "\'")\n'
        ok = 'def f(n):\n    cur.execute("SELECT * FROM u WHERE n = ?", (n,))\n'
        self.assertIn("SQL_INJECTION", raw(bad)[0] | raw(bad)[1])
        self.assertNotIn("SQL_INJECTION", raw(ok)[0] | raw(ok)[1])

    def test_division_guard(self):
        self.assertIn("DIV_BY_ZERO", raw("def f(a, b):\n    return a / b\n")[1])
        self.assertNotIn("DIV_BY_ZERO", raw("def f(a, b):\n    if b == 0:\n        return 0\n    return a / b\n")[1])

    def test_fusion_noisy_or(self):
        fs = [Finding("a.py", 3, "WEAK_HASH", "static"), Finding("a.py", 3, "WEAK_HASH", "security")]
        cal = {"static": {"WEAK_HASH": 0.5}, "security": {"WEAK_HASH": 0.5}}
        out = fuse(fs, cal, threshold=0.7)
        self.assertEqual(len(out), 1)
        self.assertAlmostEqual(out[0].confidence, 0.75)
        self.assertEqual(fuse(fs[:1], cal, threshold=0.7), [])

    def test_diff_parsing(self):
        diff = "diff --git a/x.py b/x.py\n--- a/x.py\n+++ b/x.py\n@@ -1,2 +1,3 @@\n import os\n+PASSWORD = \"abc123\"\n x = 1\n"
        self.assertEqual(list(parse_diff(diff)["x.py"].keys()), [2])
        self.assertTrue(any(f.category == "HARDCODED_SECRET" for f in review_diff(diff)))

    def test_bugsinpy_patch_parser_keeps_only_modification_hunks(self):
        patch = ("diff --git a/m.py b/m.py\n--- a/m.py\n+++ b/m.py\n@@ -1,3 +1,3 @@\n a = 1\n-b = x\n+b = y\n c = 2\n"
                 "@@ -10,2 +10,3 @@\n d = 1\n+e = 2\n f = 3\n")
        hunks = list(parse_patch(patch))
        self.assertEqual(len(hunks), 1)                      # the pure-addition hunk is skipped
        self.assertEqual(hunks[0][3], ["b = x"]); self.assertEqual(hunks[0][4], ["b = y"])

    def test_ml_helpers(self):
        src = 'def f(x):\n    """doc"""\n    y = x + 1\n    return y\n'
        self.assertEqual(docstring_lines(src), {2})
        self.assertEqual(hunks_from_added(src, {3}, only_changed=True)[0][1].strip(), "y = x + 1")

    def test_clean_code(self):
        self.assertEqual(raw("def add(a, b):\n    return a + b\n"), (set(), set()))


if __name__ == "__main__":
    unittest.main()

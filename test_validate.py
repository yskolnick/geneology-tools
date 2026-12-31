import io
import shutil
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from validate import Invalid, main, validate


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "case"
        shutil.copytree(Path(__file__).parent / "example", self.root)

    def append(self, name, row):
        with (self.root / (name + ".csv")).open("a", encoding="utf8") as f:
            f.write(row + "\n")

    def test_example(self):
        validate(self.root)

    def test_cycle(self):
        self.append("parents", "P3,P1,C1")
        self.assertRaisesRegex(Invalid, "cycle", validate, self.root)

    def test_shared_origin(self):
        self.append("claims", "C3,corroborated,S1|S2")
        self.assertRaisesRegex(Invalid, "independent", validate, self.root)

    def test_duplicate(self):
        self.append("sources", "S1,B")
        self.assertRaisesRegex(Invalid, "duplicate", validate, self.root)

    def test_missing_claim(self):
        self.append("parents", "P4,P5,C9")
        self.assertRaisesRegex(Invalid, "unknown claim", validate, self.root)

    def test_diagnostics_omit_data(self):
        self.append("claims", "C3,reported,SENSITIVE_FIXTURE")
        errors = io.StringIO()
        with redirect_stderr(errors):
            self.assertEqual(main([str(self.root)]), 1)
        self.assertNotIn("SENSITIVE_FIXTURE", errors.getvalue())
        self.assertIn("row 4", errors.getvalue())

import json
import pathlib
import subprocess
import sys
import tempfile
import unittest
import warnings
import zipfile

from backup_check import inspect_dump
CLI = pathlib.Path(__file__).with_name("backup_check.py")
class TestBackup(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = pathlib.Path(self.temp.name) / "dump.zip"
    def build(self, entries):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            with zipfile.ZipFile(self.path, "w") as archive:
                for name, value in entries:
                    archive.writestr(name, value)
    def full(self):
        self.build([("gitea-db.sql", b"private-sql"), ("repos/private-project.git/HEAD", b"a"),
                    ("data/private-attachment", b"b"), ("custom/conf/app.ini", b"private-token")])
    def test_cli_and_privacy(self):
        self.full()
        output = subprocess.run([sys.executable, str(CLI), str(self.path)], capture_output=True, check=True)
        self.assertEqual(json.loads(output.stdout)["status"], "checks_passed")
        self.assertEqual(output.stderr, b"")
        self.assertNotIn(b"private-", output.stdout + output.stderr)
        self.assertNotIn(b"dump.zip", output.stdout + output.stderr)
    def test_partial(self):
        self.build([("gitea-db.sql", b""), ("repos/", b"")])
        r = inspect_dump(self.path)
        self.assertEqual(r["status"], "review")
        self.assertFalse(r["checks"]["nonempty_sql"])
        self.assertFalse(r["checks"]["repository_entries_present"])
    def test_corruption(self):
        self.full()
        self.path.write_bytes(self.path.read_bytes().replace(b"private-sql", b"private-bad", 1))
        self.assertEqual(inspect_dump(self.path)["status"], "failed")
    def test_truncation(self):
        self.full()
        self.path.write_bytes(self.path.read_bytes()[:-30])
        self.assertEqual(inspect_dump(self.path)["status"], "failed")
    def test_budget(self):
        self.full()
        self.assertEqual(inspect_dump(self.path, limit=1)["status"], "incomplete")
    def test_duplicates(self):
        self.build([("gitea-db.sql", b"a"), ("gitea-db.sql", b"b")])
        self.assertEqual(inspect_dump(self.path)["status"], "failed")
    def test_traversal(self):
        self.build([("../sample", b"a")])
        self.assertEqual(inspect_dump(self.path)["status"], "failed")
    def test_unknown(self):
        self.path.write_text("not a ZIP")
        self.assertEqual(inspect_dump(self.path)["status"], "failed")
if __name__ == "__main__":
    unittest.main()


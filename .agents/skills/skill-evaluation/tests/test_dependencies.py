"""Exercise CLI startup in disposable checkouts, without Git or model access."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[4]
SCRIPTS = Path(".agents/skills/skill-evaluation/scripts")
SHARED = Path(".agents/skills/behavioral-evals/scripts")
DATABASE = Path(".agents/evals/skills/database")
CHECK = ("suite.py", "check", "database")


class Dependencies(unittest.TestCase):
    def checkout(self, *omit, directory=True):
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        shutil.copytree(ROOT / SCRIPTS, root / SCRIPTS)
        if directory:
            shutil.copytree(ROOT / SHARED, root / SHARED, ignore=shutil.ignore_patterns(*omit, "__pycache__"))
        return root

    def database(self, root):
        shutil.copytree(ROOT / DATABASE, root / DATABASE)
        inputs = set()
        for case in (root / DATABASE).glob("*.yaml"):
            spec = json.loads(case.read_text())
            inputs.update(spec["inputs"], spec.get("read", {}))
        for path in inputs:
            target = (root / path).resolve()
            self.assertTrue(target.is_relative_to(root))
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / path, target)

    def cli(self, root, script, *args):
        # The original checkout on PYTHONPATH must never compensate for a missing local file.
        env = {"PATH": "", "PYTHONPATH": os.pathsep.join((str(root), str(ROOT / SHARED))),
               "PYTHONNOUSERSITE": "1"}
        return subprocess.run([sys.executable, "-B", str(root / SCRIPTS / script), *args],
                              cwd=root, env=env, capture_output=True, text=True, timeout=10)

    def blocked(self, root, missing, *command):
        # Detect access even if a later error handler would hide the attempt.
        (root / "sitecustomize.py").write_text(
            "import sys\n"
            "def watch(event, args):\n"
            "    if event == 'subprocess.Popen' or (event == 'open' and "
            "str(args[0]).endswith(('SKILL.md', '.yaml'))):\n"
            "        print('unexpected access', event, flush=True)\n"
            "        raise AssertionError(event)\n"
            "sys.addaudithook(watch)\n")
        before = set(root.rglob("*"))
        result = self.cli(root, *command)
        self.assertEqual(result.returncode, 1, result)
        self.assertEqual(result.stdout, "")
        self.assertTrue(result.stderr.startswith("BLOCKED:"), result.stderr)
        self.assertIn(str(SHARED / missing), result.stderr)
        self.assertIn("отсутству", result.stderr)
        self.assertIn("восстановите", result.stderr)
        self.assertIn("повторите", result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertEqual(set(root.rglob("*")), before)

    def test_missing_directory_stops_all_entry_points(self):
        root = self.checkout(directory=False)
        for command in (CHECK, ("suite.py", "run", "database", "clone", "home"),
                        ("report.py", "database", "run", "grades", "out"), ("evaluate.py", "routing")):
            with self.subTest(command=command):
                self.blocked(root, "", *command)

    def test_missing_individual_dependency_blocks_before_target_or_scenarios(self):
        for name in ("evidence.py", "history.py", "project.py", "reports.py", "sessions.py"):
            with self.subTest(name=name):
                root = self.checkout(name)
                self.database(root)
                self.blocked(root, name, *CHECK)

    def test_database_ready_with_complete_dependencies_and_without_pilot(self):
        for omit in ((), ("run.py", "import_run.py", "recommend.py")):
            with self.subTest(omit=omit):
                root = self.checkout(*omit)
                self.database(root)
                result = self.cli(root, *CHECK)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertTrue(result.stdout.startswith("READY database "))

    def test_pilot_checks_its_extra_imports(self):
        for name in ("run.py", "import_run.py", "recommend.py"):
            with self.subTest(name=name):
                self.blocked(self.checkout(name), name, "evaluate.py", "pilot", "clone", "home")

    def test_unrelated_import_failure_is_not_a_missing_local_dependency(self):
        root = self.checkout()
        (root / SHARED / "evidence.py").write_text("import nonexistent_inner_dependency_for_test\n")
        result = self.cli(root, *CHECK)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("ModuleNotFoundError: No module named 'nonexistent_inner_dependency_for_test'", result.stderr)
        self.assertNotIn("BLOCKED", result.stderr)

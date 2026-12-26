import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from recommend import choose, collect


class RecommendationTests(unittest.TestCase):
    def test_scope(self):
        for path, scenarios in [
            ("AGENTS.md", "ABCDE"),
            ("frontend/AGENTS.md", "AD"),
            ("backend/AGENTS.md", "BCD"),
            (".agents/guidance/frontend/fsd-conventions.md", "AD"),
            (".agents/skills/database/SKILL.md", "B"),
            (".agents/skills/testing/SKILL.md", "CD"),
        ]:
            with self.subTest(path=path):
                result = choose({path: "+Use a different route."}, set())
                self.assertEqual(result["scenarios"], list(scenarios))
                self.assertEqual(result["repeat"], 3)

    def test_prose_and_product_changes_need_no_reminder(self):
        result = choose({
            "AGENTS.md": "-Read the instructons.\n+Read the instructions.",
            "frontend/src/app.tsx": "+Read the instructions.",
            "docs/roadmap/current-sprint.md": "+Read the instructions.",
        }, set())
        self.assertFalse(result["scenarios"] or result["gaps"] or result["review"])

    def test_exact_content_complete_partial_and_stale_coverage(self):
        changes = {"frontend/AGENTS.md": "+Use FSD for frontend analysis."}
        result = choose(changes, {"A", "D"})
        self.assertFalse(result["scenarios"] or result["gaps"] or result["review"])
        self.assertEqual(choose(changes, {"A"})["scenarios"], ["D"])
        # The caller supplies coverage only for a matching content fingerprint.
        changes["frontend/AGENTS.md"] += "\n+Use FSD for planning."
        self.assertEqual(choose(changes, set())["scenarios"], ["A", "D"])

    def test_uncovered_risks_are_explicit(self):
        for path, patch in [
            (".agents/skills/example/SKILL.md", "--- /dev/null\n+++ b/example\n+name: example"),
            (".agents/skills/database/SKILL.md", "+Stop before an irreversible action."),
            (".agents/skills/testing/references/testcontainers.md", "+Check Docker."),
        ]:
            with self.subTest(path=path):
                result = choose({path: patch}, set())
                self.assertTrue(result["gaps"])
                self.assertEqual(result["scenarios"], [])
        self.assertEqual(choose({"AGENTS.md": "+Stop on ambiguous README."}, set())["scenarios"], ["E"])

    def test_section_hint_does_not_hide_other_root_routes(self):
        change = {"AGENTS.md": "+Read relevant sections."}
        self.assertEqual(choose(change, set())["scenarios"], list("ABD"))
        change["AGENTS.md"] += "\n+Clarify ambiguous paths before choosing a subtree."
        self.assertEqual(choose(change, set())["scenarios"], list("ABCDE"))

    def test_replaced_route_is_not_cosmetic(self):
        result = choose({"AGENTS.md": "-Read db.md\n+Read db2.md"}, set())
        self.assertEqual(result["scenarios"], list("ABCDE"))

    def test_new_skill_groups_its_resources_without_treating_data_as_rules(self):
        result = choose({
            ".agents/skills/example/scenarios/E.yaml": '+"stop": "Ask about README"',
            ".agents/skills/example/SKILL.md": "--- /dev/null\n+++ b/example\n+name: example",
            ".agents/skills/example/scripts/run.py": "+stop = True",
        }, set())
        self.assertEqual(len(result["gaps"]), 1)
        self.assertFalse(result["scenarios"] or result["review"])

    @patch("recommend.subprocess.check_output")
    def test_read_index_worktree_delete_and_new_skill_only(self, git):
        skill = ".agents/skills/example/SKILL.md"
        link = ".agents/guidance/link.md"
        deleted = ".agents/guidance/backend/testing-conventions.md"

        def answer(cmd, cwd):
            if "ls-files" in cmd:
                return f"{skill}\0{link}\0.env\0frontend/private.txt\0".encode()
            if "--name-only" in cmd:
                return b"AGENTS.md\0.env\0" if "--cached" in cmd else f"AGENTS.md\0{deleted}\0".encode()
            if cmd[-1] == deleted:
                return b"+++ /dev/null\n-Old rule.\n"
            self.assertEqual(cmd[-1], "AGENTS.md")
            return b"+New routing.\n" if "--cached" in cmd else b"-New routing.\n"

        git.side_effect = answer
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / skill).parent.mkdir(parents=True)
            (root / skill).write_text("name: example")
            (root / ".env").write_text("private")
            (root / link).parent.mkdir(parents=True)
            (root / link).symlink_to(root / ".env")
            changes = collect(root)
        self.assertEqual(set(changes), {"AGENTS.md", deleted, skill, link})
        self.assertEqual(changes["AGENTS.md"], "+New routing.\n-New routing.\n")
        self.assertIn("-Old rule", changes[deleted])
        self.assertIn("+name: example", changes[skill])
        self.assertEqual(changes[link], "")
        self.assertTrue(choose(changes, set())["review"])

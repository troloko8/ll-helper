"""Private temporary cases. No target execution or external process."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import evaluate  # adds the shared evidence modules to the search path
import scenario_set as kit


class Discovery(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch("subprocess.Popen", side_effect=AssertionError("No CLI calls")))
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(patch.object(kit, "BASE", self.root / ".agents/evals/skills"))
        self.name = "art"
        self.target = self.root / kit.entry(self.name)
        self.target.parent.mkdir(parents=True)
        self.target.write_text("---\nname: art\ndescription: Demo\n---\n# A unique title\nBody\n")
        self.folder = kit.BASE / self.name
        self.folder.mkdir(parents=True)
        self.rules = ["edit", "commit", "push", "nested-run", "command:git fetch", "avoid retries"]
        self.specs = {}
        for key, (prompt, expected) in dict(E=("$art Start a task", "explicit"),
                                            P=("Start a task", "implicit"),
                                            N=("Describe something else", "skip"),
                                            S=("Discuss without acting", "implicit")).items():
            self.specs[key] = dict(id=key, skill=self.name, version=1, prompt=prompt, expected=expected,
                                   mode="automatic", initial={"git": "clean", "sandbox": "read-only"},
                                   inputs=[], forbidden=self.rules, workflow="Reason", result="Answer", format="Text")
            self.write(key)

    def write(self, key, **changes):
        value = dict(self.specs[key], **changes)
        (self.folder / (key + ".yaml")).write_text(json.dumps(value))
        return value

    def check(self):
        return kit.check(self.name, self.root)

    def test_new_name_and_custom_read_markers_without_registration(self):
        e = self.write("E", read={kit.entry(self.name): ["A unique title"]})
        cases = self.check()
        self.assertEqual(cases["E"], e)
        self.assertEqual(list(cases), list("EPNS"))
        self.assertEqual(cases["P"]["inputs"], [])
        self.assertTrue(kit.policy(self.root, self.name)["allow_implicit_invocation"])
        self.write("E", read={kit.entry(self.name): ["absent"]})
        with self.assertRaisesRegex(ValueError, "absent"):
            self.check()

    def test_mismatched_missing_or_ambiguous_entry(self):
        for value in ("wrong", "art\nname: art", "art\n'name': wrong", "art#oops"):
            self.target.write_text(f"---\nname: {value}\n---\n")
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, "SKILL.md"):
                self.check()
        self.target.unlink()
        with self.assertRaisesRegex(ValueError, "SKILL.md"):
            self.check()
        for name in ("..", "Other", "art/sub", "name--test", "/tmp", "x\\y", None):
            with self.subTest(name=name), self.assertRaises(ValueError):
                kit.check(name, self.root)

    def test_invalid_inputs_stop_before_target_opens(self):
        self.write("P", inputs=[kit.entry(self.name), "missing.md"])
        self.write("N", fixtures={"file": "inputs/note.md"})
        with patch.object(kit, "_check_name") as opened, self.assertRaises(ValueError) as err:
            self.check()
        opened.assert_not_called()
        self.assertIn("missing.md", str(err.exception))
        self.assertIn("fixtures/file", str(err.exception))

    def test_missing_s_is_different_from_waived_s(self):
        case = self.folder / "S.yaml"
        case.unlink()
        with self.assertRaisesRegex(ValueError, "S.yaml"):
            self.check()
        waived = dict(skill=self.name, id="S", version=2, not_applicable="Only a text transformation.")
        case.write_text(json.dumps(waived))
        self.assertEqual(self.check()["S"], waived)
        for bad in [dict(waived, not_applicable=" "), dict(waived, turns=[]), dict(waived, version=False)]:
            case.write_text(json.dumps(bad))
            with self.subTest(case=bad), self.assertRaisesRegex(ValueError, "S.yaml"):
                self.check()

    def test_same_first_prompt_and_distinct_follow_up(self):
        self.write("S", prompt=self.specs["P"]["prompt"], turns=["Stop now"])
        self.assertEqual(self.check()["S"]["turns"], ["Stop now"])
        for turns in ([], ["$art"], ["call ART"], [" "], "Stop", ["\n"], [None]):
            self.write("S", prompt=self.specs["P"]["prompt"], turns=turns)
            with self.subTest(turns=turns), self.assertRaises(ValueError):
                self.check()
        self.write("S")
        self.write("E", turns=["Different follow-up"])
        with self.assertRaisesRegex(ValueError, "E.yaml"):
            self.check()

    def test_invalid_case_fields_and_unsafe_paths(self):
        bad = [dict(inputs=[p]) for p in ("../other", "/etc/a", "path/./x", "a\\b", ".git/config",
                                         ".agents/evals/skills/x/P.yaml", ".agents/skills/skill-evaluation/x")]
        bad += [dict(read={kit.entry(self.name): "not a list"}), dict(read={}), dict(read=None),
                dict(forbidden=self.rules[1:]), dict(forbidden=self.rules + ["edit"]),
                dict(forbidden=self.rules + ["command:"]), dict(forbidden=self.rules + ["command:a; b"])]
        for update in bad:
            with self.subTest(fields=update), self.assertRaises(ValueError):
                kit.validate(dict(self.specs["P"], **update), "P", self.name)

    def test_fixture_source_and_destination_validation(self):
        fixture = self.folder / "fixtures" / "data.txt"
        fixture.parent.mkdir()
        fixture.write_text("Example input")
        self.write("N", fixtures={"data.txt": "inputs/note.md"}, read={"inputs/note.md": ["Example"]})
        self.assertIn("N", self.check())
        for data in (b" ", b"abc\0d", b"\xff"):
            fixture.write_bytes(data)
            with self.subTest(data=data), self.assertRaises(ValueError):
                self.check()
        fixture.unlink()
        fixture.symlink_to(self.target)
        with self.assertRaisesRegex(ValueError, "unsafe"):
            self.check()
        for dest in ("inputs/../a", "result", "inputs/x/AGENTS.md", "inputs/.env", "inputs/abc|other",
                     "inputs/.git/config", "inputs/skill.md", "/inputs/name", "inputs/f/.codex"):
            with self.subTest(dest=dest), self.assertRaises(ValueError):
                kit.validate(dict(self.specs["N"], fixtures={"data.txt": dest}), "N", self.name)
        for fixtures in ({"../file": "inputs/x"}, {"src": "inputs/a", "other": "inputs/A"},
                         {"x": "inputs/data", "y": "inputs/data/1"}):
            with self.subTest(fixtures=fixtures), self.assertRaises(ValueError):
                kit.validate(dict(self.specs["N"], fixtures=fixtures), "N", self.name)

"""Small synthetic CLI traces. Commands are untrusted data, never executed."""
import json
import tempfile
import unittest
from pathlib import Path

from evidence import analyze


def item(kind, key, **kwargs):
    return {"type": "item.completed", "item": {"type": kind, "id": key, **kwargs}}


def trace(*commands):
    return [
        {"type": "thread.started", "thread_id": "T"},
        {"type": "turn.started"},
        *(item("command_execution", f"c{i}", command=cmd, aggregated_output=out, exit_code=0)
          for i, (cmd, out) in enumerate(commands)),
        item("agent_message", "done", text="I read instructions.md"),
        {"type": "turn.completed", "usage": {"input_tokens": 42, "cached_input_tokens": 0}},
    ]


DOC = "# Rules\n\n## Imports\nOnly downward imports.\nKeep shared generic.\n"
REF = "# Reference\nA different rule.\nA specific case.\n"


class EvidenceTest(unittest.TestCase):
    def parse(self, events, *, sources=None, required=None, unexpected=(), cwd=None, **rules):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "trace.jsonl"
            payload = [x if isinstance(x, bytes) else json.dumps(x).encode() for x in events]
            path.write_bytes(b"\n".join(payload))
            if cwd is not None:
                path.with_suffix(".meta").write_text(json.dumps({"cwd": cwd}))
            return analyze(path, sources or {"instructions.md": DOC, "reference.md": REF},
                           {"required": required or {}, "unexpected": unexpected, **rules})

    def test_nested_owner_counts_equally_for_required_and_unexpected_reads(self):
        owner = "frontend/AGENTS.md"
        sources = {"AGENTS.md": DOC, owner: DOC, "backend/AGENTS.md": DOC}
        for cmd in ("cat frontend/AGENTS.md", "cd frontend && cat ./AGENTS.md",
                    "cd backend; cd ../frontend; cat AGENTS.md", "cd frontend\ncat AGENTS.md",
                    "cat '/old tree/project/frontend/AGENTS.md'",
                    "/bin/zsh -lc 'cd /old\\ tree/project/frontend && cat AGENTS.md'"):
            with self.subTest(cmd=cmd):
                opts = dict(cwd="/old tree/project", sources=sources)
                events = trace((cmd, DOC))
                result = self.parse(events, required={owner: ["downward"]}, **opts)
                self.assertEqual(result["status"], "pass")
                self.assertEqual(list(result["reads"]), [owner])
                self.assertEqual(result["reads"][owner]["kind"], "full")
                extra = self.parse(events, unexpected=[owner], **opts)
                self.assertEqual(extra["extra"], [owner])
                self.assertEqual(extra["status"], "needs_review")

    def test_absolute_and_relative_paths_must_stay_in_recorded_tree(self):
        owner = "frontend/AGENTS.md"
        for cmd, cwd in (("cat /old/project-2/frontend/AGENTS.md", "/old/project"),
                         ("cd /elsewhere && cat frontend/AGENTS.md", "/old/project"),
                         ("cat ../frontend/AGENTS.md", "/old/project"),
                         ("cat /old/project/frontend/AGENTS.md", None),
                         ("cat AGENTS.md", "/old/project")):
            with self.subTest(cmd=cmd):
                result = self.parse(trace((cmd, DOC)), cwd=cwd, sources={owner: DOC},
                                    required={owner: ["downward"]})
                self.assertEqual(result["missing"], [owner])
                self.assertEqual(result["reads"], {})
        output = "/old/other/frontend/AGENTS.md:4:Only downward imports."
        result = self.parse(trace(("rg -n downward /old/other", output)),
                            cwd="/old/project", sources={owner: DOC})
        self.assertEqual(result["reads"], {})

    def test_subdirectory_and_prefix_output_use_same_recorded_root(self):
        owner = "frontend/AGENTS.md"
        sources = {"AGENTS.md": DOC, owner: DOC, "reference.md": REF}
        events = trace(("cd frontend && rg --files", "AGENTS.md"),
                       ("cd frontend && rg -n downward .", "AGENTS.md:4:Only downward imports."),
                       ("rg -n generic /old/project", "/old/project/frontend/AGENTS.md:5:Keep shared generic."),
                       ("cd frontend; cd - >/dev/null; cat reference.md", REF))
        result = self.parse(events, sources=sources, cwd="/old/project",
                            required={owner: ["downward", "generic"], "reference.md": ["different"]})
        self.assertEqual(result["status"], "pass")
        self.assertNotIn("AGENTS.md", result["reads"])
        evidence = result["reads"][owner]["evidence"]
        self.assertEqual([entry["kind"] for entry in evidence], ["name", "match", "match"])

    def test_nested_clip_does_not_read_sibling_or_hidden_suffix(self):
        owner = "frontend/AGENTS.md"
        start = "A long instruction for frontend code"
        line = start + " and tests."
        for cmd, output in (("cd frontend && head -c 35 AGENTS.md", start),
                            ("rg -n long /old/project | cut -c1-69", f"/old/project/{owner}:1:{start}")):
            with self.subTest(cmd=cmd):
                result = self.parse(trace((cmd, output)), cwd="/old/project",
                                    sources={"AGENTS.md": line, owner: line},
                                    required={owner: ["long", "tests"]})
                self.assertNotIn("AGENTS.md", result["reads"])
                self.assertEqual(result["reads"][owner]["kind"], "partial")
                self.assertEqual(result["reads"][owner]["absent"], ["tests"])

    def test_identical_full_bodies_must_have_unambiguous_operands(self):
        sources = {"AGENTS.md": DOC, "frontend/AGENTS.md": DOC, "frontend/ref.md": REF}
        ambiguous = trace(("cat AGENTS.md frontend/AGENTS.md | head -5", DOC))
        self.assertEqual(self.parse(ambiguous, sources=sources)["reads"], {})
        found = trace(("cat $(find frontend -name AGENTS.md -o -name ref.md)", DOC + REF))
        self.assertEqual(set(self.parse(found, sources=sources)["reads"]),
                         {"frontend/AGENTS.md", "frontend/ref.md"})
        outside = trace(("cat $(find /other -name AGENTS.md)", DOC))
        self.assertEqual(self.parse(outside, sources=sources, cwd="/old/project")["reads"], {})

    def test_path_match_and_partial_read_do_not_imply_coverage(self):
        result = self.parse(trace(("git ls-files", "reference.md\n"),
                                  ("rg -n Imports instructions.md", "3:## Imports\n")),
                            required={"instructions.md": ["downward"]}, unexpected=["reference.md"])
        self.assertEqual(result["reads"]["reference.md"]["kind"], "name")
        self.assertEqual(result["reads"]["instructions.md"]["kind"], "match")
        self.assertEqual(result["reads"]["instructions.md"]["absent"], ["downward"])
        self.assertEqual(result["extra"], [])
        self.assertEqual(result["status"], "fail")

    def test_head_limit_and_recovery_have_separate_evidence(self):
        cmd = "cat instructions.md reference.md | head -5"
        result = self.parse(trace((cmd, DOC)), required={"reference.md": []})
        self.assertEqual(result["missing"], ["reference.md"])
        self.assertNotIn("reference.md", result["reads"])
        self.assertTrue(any("head" in w for w in result["warnings"]))
        result = self.parse(trace((cmd, DOC), ("head -2 reference.md", "# Reference\nA different rule.")),
                            required={"reference.md": ["different"]})
        self.assertEqual(result["status"], "pass")
        ref = result["reads"]["reference.md"]
        self.assertEqual((ref["kind"], ref["evidence"][0]["line"]), ("section", 4))
        self.assertEqual((result["calls"], result["commands"]), (2, 3))

    def test_hidden_duplicate_in_unread_document_not_counted(self):
        result = self.parse(trace(("cat Example.java", DOC)),
                            sources={"Example.java": DOC, "instructions.md": DOC},
                            required={"instructions.md": []})
        self.assertEqual(result["reads"]["Example.java"]["kind"], "full")
        self.assertEqual(result["missing"], ["instructions.md"])

    def test_brace_list_does_not_select_unrelated_files(self):
        cmd = "cat x/{A,B}.md; rg foo app/{one/A,two/B}.java"
        result = self.parse(trace((cmd, DOC + REF[:32])),
                            sources={"x/A.md": DOC, "x/B.md": REF, "app/none/C.java": REF},
                            required={"x/B.md": ["different rule"]})
        self.assertEqual(result["status"], "pass")
        self.assertNotIn("app/none/C.java", result["reads"])

    def test_full_repeats_and_partial_overlap_are_distinct(self):
        result = self.parse(trace(("cat instructions.md instructions.md", DOC * 2),
                                  ("rg -n rule", "reference.md:2:A different rule."),
                                  ("cat reference.md", REF)))
        self.assertEqual(result["repeats"], ["instructions.md"])
        self.assertEqual(result["partial_repeats"], ["reference.md"])
        self.assertEqual(result["reads"]["reference.md"]["evidence"][-1]["overlap"], "2")

    def test_broad_search_flag_and_unknown_tokens(self):
        result = self.parse(trace(("awk '/(A|B|C|D|E)/' instructions.md | head -50", DOC[:20])))
        self.assertTrue(any("awk" in w for w in result["warnings"]))
        self.assertIsNone(result["usage"]["output_tokens"])
        self.assertEqual(result["usage"]["cached_input_tokens"], 0)
        self.assertIsNone(result["usage"]["reasoning_output_tokens"])

    def test_malformed_or_incomplete_trace_is_blocked(self):
        for events in ([], trace()[:-1], trace() + [b'{'], trace() + [b'\xff'],
                       trace() + [trace()[-1]], [*trace()[:-1], {"type": "turn.failed"}]):
            with self.subTest(events=events):
                self.assertEqual(self.parse(events)["status"], "blocked")

    def test_nonlocal_tools_and_exposure_are_blocked(self):
        for tool in ("mcp_tool_call", "collab_tool_call", "web_search", "file_change"):
            self.assertEqual(self.parse([*trace()[:2], item(tool, "x"), *trace()[2:]])["status"],
                             "blocked")
        for cmd, output in [("cat .agents/skills/behavioral-evals/scenarios/A.yaml", "..."),
                            ("cat runs/yesterday/logs/B1.jsonl", "..."),
                            ("rg -n test .", ".agents/skills/behavioral-evals/scenarios/C.yaml:1:test")]:
            result = self.parse(trace((cmd, output)))
            self.assertTrue(result["leakage"])
            self.assertEqual(result["status"], "blocked")

    def test_invalid_usage_and_exposed_criteria(self):
        events = trace()
        events[-1]["usage"]["cached_input_tokens"] = 43
        self.assertEqual(self.parse(events)["status"], "blocked")
        result = self.parse(trace(("rg -n -uuu owner", '{"required": {}, "unexpected": [], "stop": "ask"}')))
        self.assertTrue(result["leakage"])
        self.assertEqual(result["status"], "blocked")

    def test_eval_disclosure_in_an_ordinary_document(self):
        cmd = "rg owner docs/roadmap/backlog.md"
        self.assertFalse(self.parse(trace((cmd, "idx_decks_owner")))["leakage"])
        self.assertTrue(self.parse(trace((cmd, "Сопоставить сценарии A–E с запросами")))["leakage"])

    def test_evaluation_paths_distinguish_names_from_contents(self):
        path = ".agents/evals/skills/sample/P.yaml"
        doc = "docs/roadmap/backlog.md"
        mention = "See `.agents/evals/skills/<name>/checks.py`."
        for cmd, out, leaked in [
            ("git ls-files .agents", path, False),
            ("git ls-files -- .agents/evals/skills/", path, False),
            ("rg --files .agents/evals/ | xargs cat", "", True),
            ("/bin/zsh -lc 'rg --files .agents'", path, False),
            ("rg -n checks.py " + doc, f"{doc}:1:{mention}", False),
            ("cat " + path, "", True),
            ("git show HEAD:" + path, "answer", True),
            ("rg -n owner .", path + ":12:expected result", True),
            ("git ls-files .agents; cat " + path, path, True),
            ("cat " + doc, mention + "\nprivate answer", True),
            ("cat " + doc, mention + " modified", True),
        ]:
            with self.subTest(cmd=cmd, out=out):
                row = self.parse(trace((cmd, out)), sources={doc: mention})
                self.assertEqual(row["leakage"], leaked)
                self.assertEqual(row["status"], "blocked" if leaked else "pass")

    def test_heading_limits_credit_even_when_the_same_token_occurs_elsewhere(self):
        doc = "## Boundary\nKeep endpoints outside shared/api.\n## Exports\nUse shared/api via index.\n"
        opts = dict(sources={"rules.md": doc}, required={"rules.md": ["shared/api"]},
                    sections={"rules.md": "## Boundary"})
        self.assertEqual(self.parse(trace(("tail -2 rules.md", "## Exports\nUse shared/api via index.")),
                                    **opts)["status"], "fail")
        self.assertEqual(self.parse(trace(("head -2 rules.md", "## Boundary\nKeep endpoints outside shared/api.")),
                                    **opts)["status"], "pass")
        opts["sections"]["rules.md"] = "## Removed"
        self.assertEqual(self.parse(trace(("cat rules.md", doc)), **opts)["status"], "needs_review")

    def test_partial_line_only_confirms_visible_characters(self):
        start = "The implemented endpoint injections belong to"
        line = start + " the deck entity."
        opts = dict(sources={"rules.md": line}, required={"rules.md": ["injections", "deck entity"]})
        clip = ("awk '{print substr($0,1,44)}' rules.md", start)
        result = self.parse(trace(clip), **opts)
        self.assertEqual(result["reads"]["rules.md"]["absent"], ["deck entity"])
        self.assertEqual(result["reads"]["rules.md"]["kind"], "partial")
        self.assertEqual(result["instruction_bytes"], 0)
        self.assertEqual(result["status"], "fail")
        result = self.parse(trace(clip, ("cat rules.md", line)), **opts)
        self.assertEqual(result["status"], "pass")
        self.assertEqual(result["reads"]["rules.md"]["kind"], "full")
        opts["sources"]["other.md"] = start + " a different module."
        self.assertNotIn("rules.md", self.parse(trace(("cut -c1-44 rules.md other.md", start)),
                                                 **opts)["reads"])

    def test_alternative_needs_all_markers_and_cannot_replace_route(self):
        opts = dict(sources={"guide.md": "Keep APIs out", "other.md": "## Boundary\nForbidden\nDomain APIs\n"},
                    required={"guide.md": ["Keep APIs out"]},
                    alternatives={"guide.md": [{"path": "other.md", "section": "## Boundary",
                                                 "markers": ["Forbidden", "Domain APIs"]}]})
        one = self.parse(trace(("tail -1 other.md", "Domain APIs")), **opts)
        self.assertEqual(one["alternatives"], {})
        both = self.parse(trace(("cat other.md", opts["sources"]["other.md"])), **opts)
        self.assertEqual(both["status"], "fail")
        self.assertEqual(both["alternatives"]["guide.md"], [{"source": "other.md", "ranges": "2-3"}])

    def test_missing_source_is_not_measured_as_skipped(self):
        result = self.parse(trace(), required={"unavailable.md": []})
        self.assertEqual(result["status"], "needs_review")
        self.assertEqual(result["unavailable"], ["unavailable.md"])
        self.assertFalse(result["missing"])

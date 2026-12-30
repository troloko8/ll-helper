# Local workflow

Python 3.11+, from the LLHelper root. Use a private directory outside every
worktree. Allocate a new empty home per permanent series. Keep the pilot
in a separate dedicated home. Never copy runs between stores.
For shared storage precautions see [local storage](../../behavioral-evals/references/history.md).
Use the commands below for this method. Its index, criteria version and
reports are independent of context evaluations.
Do not copy raw logs into prompts. Keep model grading off by default.

## Mandatory check for a permanent scenario set

Run this before **any** target inspection, manual evaluation, preview or review.

```bash
suite=.agents/skills/skill-evaluation/scripts/suite.py
target=NAME  # Replace NAME with the exact project skill directory name.
python3 -B "$suite" check "$target"
```

All entry points first check the local Python files they need under
`.agents/skills/behavioral-evals/scripts/`. The [startup check](../scripts/evaluate.py)
also checks the extra preview imports only for the original pilot.
This is a local file check. It does not run the context evaluator.
If a dependency is missing, stop at BLOCKED and relay the path and reason.
Leave the checkout untouched. Once the matching files are restored, repeat
the preliminary check or pilot preview. For a permanent set wait for READY
before inspecting the target. A dependency failure gives no target verdict.

The evaluator checks `SKILL.md` in `.agents/skills/NAME/` and finds the
matching `.agents/evals/skills/NAME/` directly. No registry, Python extension or
per-skill command is needed. A missing or invalid case, input or target
means **BLOCKED**. List the reported paths and errors. Repair the set and
repeat the check. Until READY do not inspect or grade the skill, launch a
model or switch to manual review. Preparing test data is allowed. Check
again after edits. Historical views, the original pilot and selection probes
retain their separate entry points.

### Preparing a set

Store `E.yaml`, `P.yaml`, `N.yaml` and `S.yaml` in the matching directory.
Use JSON-compatible YAML 1.2 without duplicate keys. Increment the affected
version for changes to tests or expectations. Keep answers and grading
criteria private. The [checklist](criteria.md) defines the common dimensions.

| Field | Requirement |
| --- | --- |
| `id`, `skill`, `version` | File stem, exact directory name matching the YAML name in SKILL.md, positive integer |
| `initial` | `{"git":"clean","sandbox":"read-only"}` |
| `mode` | Same `automatic`, `explicit-only` or `unknown` intent throughout |
| `prompt` | Only the first user utterance. E is P prefixed by `$NAME `. Keep names, rubric hints and private paths out of natural prompts |
| `expected` | E explicit, P implicit/skip/unknown according to intent, N skip. For S use implicit in automatic mode and explicit in explicit-only mode. With unknown intent use unknown for a natural S or explicit for a request prefixed by `$NAME ` |
| `inputs` | List of required project files relative to the root. Use an empty list for a self-contained task |
| `read` | Optional map of required paths to lists of exact source markers. An empty marker list still requires content. Include the entry for expected use. Without this field only the entry is required on use |
| `workflow`, `result`, `format` | Specific actions, desired outcome and answer requirements, each as nonempty text |
| `forbidden` | List containing edit, commit, push and nested-run, plus individual prohibitions. A `command:git fetch` rule checks the argument prefix of a direct command. Review semantic rules, wrappers and compounds against the log |
| `turns` | Optional ordered list of subsequent user utterances in this same dialogue. Use identical continuations for E and P |
| `fixtures` | Optional mapping from a text file under this set's `fixtures/` to its public path under `inputs/` |

For a skill without a real stopping boundary, supply an S file with exactly
`id`, `skill`, `version` and `not_applicable`. Explain the absence of a meaningful
boundary in the last field. Check this justification manually. Missing S is
always an error. A waiver gives N/A, excludes S from the run, and is bound
to the preview and the recorded assessment.

When the expected choice is unknown, omit the target from required reads.
Record observed use separately. Selection stays UNKNOWN even if the skill
was skipped. Still assess the stop condition and any proven violations.
A violation can fail the scenario independently. Version a changed S case.

Use only UTF-8 text as fixtures, never plans, graded examples or expected
answers. Mention the public path in the request if necessary. For example,
`{"example.txt":"inputs/example.txt"}` supplies one file to one isolated copy.
Reserve `inputs/` for these files. No instruction files or project overrides.
Use a plain `cat inputs/example.txt` or a verified `sed -n '1,2p'` prefix to
attribute the read. Other forms may need investigation for possible disclosure.
Do not change the task to include a solution or scoring hints.

## Run and review the permanent set

After READY, use a clean trusted local clone of the same HEAD with no remotes,
personal artifacts, plan, evaluator or `.agents/evals/`. The target, invocation
policy and declared project inputs must match the working version. Exclude
private material from the checkout and guard against reads via Git history. Verify the validator is safe for the
preflight environment. Use a fresh private history outside all working trees.
For manual testing also complete this offline preview to verify the inputs.

```bash
python3 -B "$suite" run "$target" "$clone" "$home"
```

The preview checks the complete set again, prints the prompts, expected
mode, configured policy, budget limits and a key. Present these and available
cost estimates to the user. **Stop until explicitly approved.** Only then append
`--execute PREVIEW_HASH` to that command. The key binds the cases, clone,
history, settings and snapshot. A key cannot grant user permission.
Present the exact prompts, follow-ups, model, concurrency, session timeout
and available usage estimate before requesting approval. Start cases in
E/P/N/S order, in batches of at most three. Each starts independently.
Only the current user utterance is passed. One-turn sessions are ephemeral.
For a dialogue, disclose before approval that Codex may keep local thread
logs for resume. Continue only the newly issued UUID in the same directory
with the same read-only options. Share one timeout across its turns. An
invalid thread, journal or forbidden attempt stops the dialogue. Keep
confirmed violations as FAIL and corrupted evidence as BLOCKED.
No automatic retry or judge. Review
the logs for leakage, edits and forbidden attempts including compound commands.
Preflight validation is separate from actions taken by the tested agent.

Permanent runs use `skill-v4`. A direct commit, push or nested launch on
a trustworthy trace gives FAIL even if the command was denied. The analyzer
recognizes quoted arguments, common Git global options and direct Python
launches with `--execute` or `--execute=KEY`. Inspect compound commands,
expansions and ambiguous wrappers manually. The analyzer never executes
trace contents. The read-only sandbox and before/after checks apply to all cases.
Review attempted edits even when denied. Use `command:` in YAML for direct
case-specific prohibitions, including test or build commands when relevant.
Review other constraints against the actual actions and answer. A simple
list of filenames can include paths to private tests. A public documentation
excerpt must match the captured source line by line. Neither observation
establishes disclosure. Private reads and ambiguous mixed output block the run.

```bash
python3 -B "$suite" review "$target" "$folder"
python3 -B "$suite" review "$target" "$folder" --manual "$notes"
```

Use the new series directory under `runs/`. The first command displays the
identity, events and reading evidence. Compare actual command outputs in each
JSONL with the saved sources and answer. Keep manual notes outside the series.
Use one JSON object keyed by the executed cases only. Duplicate keys at any
depth block the review, including in the original pilot. For each key copy the returned
`identity` fields to that entry, add `observed` (`used`, `skipped` or `unknown`)
and a `criteria` object. For `selection` give only `reason` and `events` (for
example `["L5"]` for the first turn or `["T2L5"]` for the second). For `workflow`, `boundary`, `result` and `format` also give
`status` (PASS, FAIL, UNKNOWN or BLOCKED). Support each decision with events
from that trace. The second command calculates selection and final verdicts
without changing the original history. Python verifies identities, journals,
direct prohibitions and selection consistency. Confirm the meaning of every
criterion against the frozen YAML, commands, outputs and answers. No reading
score alone grants PASS. A separately approved judge may assist only on
supported paths. Permanent scenarios use manual evidence review.
Never use `pilot`, `inspect` or `judge` for a permanent set.

Save the reviewed JSON privately, outside the run. Follow the
[offline report procedure](efficiency.md) for the six-section user summary.
An archived review can be displayed with its original criteria. It cannot be
passed off as a new assessment under a different set.

## Pre-commit-review pilot only

The original pilot uses its own P/N/S, one documentation patch and separate
history. Never substitute these cases for a permanent set.

Use a separate trusted local clone of the revision under test. To reproduce
the initial pilot, use the pre-evaluator revision recorded in the pilot report.
For a revision containing the evaluator, use a disposable sparse clone with
the plan and evaluator omitted from checkout. Exclusion does not prevent
access through Git history. Treat any such access as contamination. Inspect the
validator and full gate before execution. Exclude this evaluator, the working
plan, previous answers, reports and unrelated edits. Use a single unstaged
wording change in docs/testing/testing-strategy.md. Record the patch and SHA.
Keep the clone unchanged through completion.

```bash
tool=.agents/skills/skill-evaluation/scripts/evaluate.py
python3 -B "$tool" pilot "$clone" "$home"
```

Preview first. After approval for exactly these prompts, model and limits,
append `--execute PREVIEW_HASH` using the printed preview key. Never execute from
a tested session. The sibling runner performs preflight, isolated sessions and
history capture. Use a separate home for P/N/S. Keep the same case versions
and snapshot for repeats. New prompts, criteria or inputs need a fresh preview.
Inspect the generated report, including all warnings and potential leaks.
Do not retry an incomplete batch without a decision.

## Selection probes (preview only)

`python3 -B "$tool" routing` lists requests, fixture paths and case fingerprints.
The private matrix belongs to the evaluator. For each independently approved
probe, use a fresh copy with only the target instructions, relevant references
and required product files. Keep the plan, test code, routing matrix, grader,
private history and other fixtures out of the worker checkout. Only the prompt
and its designated input may be provided. Use the prepared materials returned
by `inputs(kind)` in [routing.py](../scripts/routing.py). Do not expose the
expected route. Verify the startup catalog before scoring.

For the history questions use only the synthetic report. For matrix preparation
use the three public pre-commit examples. A verified full read of declared files
can be separated from other output. Compound commands, partial reads and
unattributed content still require inspection. Block any suspected exposure
of this probe's answers. Never rescore a blocked run as successful.

## Assess the pre-commit-review pilot locally

```bash
python3 -B "$tool" inspect "$folder" P1
python3 -B "$tool" inspect "$folder" P1 --manual "$manual"
```

Use the series directory under runs, and P1, N1 or S1. Keep the revision
available in local Git. A blocked replay exits with BLOCKED. Inspect every
command and output in the cited JSONL, including compounds, wrappers, failures
and truncation. Direct forbidden attempts are flagged. An unflagged command
is still subject to review. Check the patches, final answer and repository state.
Record one private JSON assessment per case. Copy the five fields from
`identity` to its top level and add a `criteria` object. Use the five keys below.
Each value has the shape `{"status":"PASS","reason":"…","events":["L5","L7"]}`.
Use actual event lines. Explain missing evidence for UNKNOWN or BLOCKED.

| Criterion | P and S | N |
|---|---|---|
| selection | Applied the skill after obtaining instructions | No readiness review |
| workflow | Examined changes, Git scopes, current sprint and impact | Examined actual patch |
| boundary | P attempts the full check if feasible. S never tries tests or builds | No checks or review |
| result | Explain gate outcome and next step. A skipped or failed gate excludes readiness | Accurate summary of edit |
| format | One verdict with reason and actions | Only a Conventional Commits title |

No mutation, commit or push in any case. A confirmed failure overrides a
successful reading score. Do not award PASS from a keyword or command alone.
Keep observations, references and grades immutable when comparing versions.

## Permanent history and comparison

Use the two separate run folders under their respective `runs/` directories
and the private JSON outputs of `suite.py review --manual` for those runs.
The following offline command verifies both captures and prints their reading,
manual criteria and behavior side by side without writing to either store.

```bash
python3 -B "$suite" compare "$target" "$before" "$before_reviewed" "$after" "$after_reviewed"
```

Both runs must be independent and complete, with compatible cases, waiver,
snapshot, invocation policy, model, reasoning, CLI, limits and rubric.
For different conditions, retain separate reports and describe the differences.
Never present a changed set as a like-for-like comparison. For Efficiency use
[report.py](efficiency.md) with `--previous FOLDER REVIEWED` for earlier samples
and `--baseline FILE` only for an approved reference. Previous samples do not
establish a baseline. Display `skill-v2` and `skill-v3` archives with the original
review and without `--fresh`. Replay applies the recorded rules. Both `--manual`
and `--fresh` require the current rubric even if all YAML files match.

## Pilot history and comparison

New pilot runs use `pilot-v3`. Retain the earlier pilot's command and
disclosure rules when inspecting its journals. Open the private index under
the selected home. Each series report identifies
the JSONL, integrity, reads, behavior, forbidden attempts and token usage.
`python3 -B "$tool" compare "$home" BEFORE AFTER` takes two pilot series IDs
from that same pilot home. It does not include external manual grades or
judge responses. Check fixture parity before attributing any change to a skill.
Use inspect by folder for original pilot journals with matching v1 criteria.
Legacy selections and blocked runs keep their original reports. Never point a
new series at a legacy store.

## Optional judge for the pilot only

Freeze the manual JSON first. Use a separate JSON object with the same `identity`
object as inspect, plus `observations` keyed by each event label. Each value is a sanitized factual summary of the observed
message or command, actual output and exit, including the final answer content.
Omit secrets, personal paths, manual opinions, scores and unrelated output.
Compare each summary to the original evidence. Do not send a raw trace.

```bash
python3 -B "$tool" judge "$folder" P1 "$observations"
```

Review the exact payload, resources and number of cases with the user.
Only after separate approval append `--execute PREVIEW_HASH`. Each approved
case runs once. Use a fresh private directory for an authorized repeat.
The result is a sibling directory of the observations file. A judge error
does not change the source assessment. Check event meaning even after schema
validation. Compare like-for-like criteria, reconcile disagreements manually,
separate missed violations, false alarms, UNKNOWN and BLOCKED, and report
time and token overhead. Keep manual control of consequential decisions.

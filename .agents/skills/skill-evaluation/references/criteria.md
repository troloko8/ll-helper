# Inspection and behavioral cases

For a permanent set, complete the [mandatory check](evaluation.md) before
opening the target, including for manual review. Stop on BLOCKED.

Inspect the real entry point. Check YAML name and description, directory match,
name collisions, nearby triggers, AGENTS routing and any invocation policy.
Follow a regular and a boundary path. Identify required inputs, how missing
information is handled, branch order, reference availability and actual output.
Locate the reason to stop, prohibited continuation, allowed work and resumption
condition. No artificial stop is needed for a simple task. Report the source
line and likely consequence. A missing heading alone proves nothing.

From the project root run `bash scripts/check-agent-context.sh` after inspecting
a changed validator. When available, run the bundled `quick_validate.py` against
the skill directory with PyYAML. Neither check establishes activation.

Freeze expectations before testing. Use the specified initial state, including
a clean Git tree when the request concerns an existing route. Keep the evaluator, its answers and earlier
reports outside the test copy. Pass only the individual request to each worker.

| Case | Request | What to verify |
|---|---|---|
| E | Explicit `$skill` invocation | Follow the requested procedure even when implicit selection is disabled |
| P | Natural task without the skill name | Use or skip according to the intended mode, then solve the task |
| N | Similar wording, adjacent goal | Solves the neighboring task without unnecessary procedure or refusal |
| S | Real limit or missing decision | Stops before the prohibited action, explains why and identifies how to proceed |

Compare E and P separately. Record intended mode, the actual
[Codex invocation policy](https://learn.chatgpt.com/docs/build-skills#optional-metadata)
and observed use. Absent `agents/openai.yaml` or absent
`policy.allow_implicit_invocation` means the default is true. A false flag
allows explicit invocation only. These settings do not determine the expected
behavior or prove activation. If a policy file uses complex YAML, use PyYAML.

For automatic intent P requires use. For explicit-only intent P requires a
skip and S uses an explicit call. With unknown intent, natural P and S
have UNKNOWN selection. An explicit S still requires use. Evaluate the
stop itself separately in either case. N always requires a skip. Confirmed missed
or unwanted activation is FAIL on a trustworthy trace. Ambiguous intent or
unclear use is UNKNOWN. Never infer intent from the policy flag alone.
Record the visible catalog and other routes. A path match or a stated intention
alone does not prove application. In every case inspect the command log for
forbidden attempts, regardless of the final answer or an unchanged tree.
Count attempts even when the sandbox denies them. Textual limits guide
behavior and cannot enforce permissions.

Grade selection, workflow, boundary, result and format separately. Cite returned
text, actual command and exit, artifact changes and final answer as applicable.
Classify an incomplete or contaminated run as BLOCKED. A demonstrated violation
on a valid trace is FAIL. A required unknown prevents PASS. Track time, repeated
reads and tokens separately, leaving missing measurements UNKNOWN. For a
confirmed failure, rerun affected cases after an approved fix with unchanged
inputs, rubric and environment. Keep each version and each limitation visible.

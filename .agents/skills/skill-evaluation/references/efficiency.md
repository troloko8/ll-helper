# Offline report for a permanent set

Follow the [mandatory check and review](evaluation.md) first. Audit the
instruction from the tested revision. Keep a private copy of the JSON printed
by `suite.py review`, including `--manual` when the assessment is complete.
Never replace a prior review. Prepare separate observations and a new private
destination outside all worktrees and history stores.

```bash
python3 -B .agents/skills/skill-evaluation/scripts/report.py \
  "$target" "$folder" "$reviewed" "$output" --notes "$observations"
```

This verifies the current set before inspecting a capture, then verifies the
frozen set, snapshots, isolation, process settings, journals, metrics, event
references and recorded decisions. It writes `summary.md`, `details.md` and
`assessment.json`. The last file preserves the observations, original review,
measurement inputs, reference identities and scoring. No model or judge runs.
A damaged capture is BLOCKED. Preserve it, explain the cause and stop.
Missing evidence for a sound capture gives UNKNOWN for the affected criterion.

Default to saved data. Use `--fresh` only while reporting a newly completed
approved series under the current criteria. The flag never initiates a run.
For older scenario versions supply the saved review of that exact series.
The ordinary review path still rejects different criteria. Never rebuild old
grades under new criteria. Legacy pilots retain their original report paths.

## Private observations

Use a JSON object with `run` (series ID) and the optional fields below.
Omission leaves an assessment unknown. The summary must use short, reviewed
observations without raw commands, speculative defects or project findings.

- `structure` maps strings `1` through `9` to `status`, `comment` and `source`
  (tested file and lines or evidence). Follow the [inspection checklist](criteria.md)
  in order. Check file format, name, description, ownership and invocation,
  inputs, workflow, references and scripts, stop conditions, then output.
  Use WARN for ambiguity, UNKNOWN for insufficient evidence, FAIL for a
  demonstrated defect. Never infer activation from structural results.
- `cases` maps each executed case to its `sha256` from the review identity, a
  concise `task` and factual `outcome`, plus the fields below. The process
  score combines selection, workflow, boundary and any forbidden attempt.
  Outcome uses result, Style uses format. Keep the original behavior verdict.
- `findings` is a private list of project observations with evidence and caveats.
- `recommendations` contains up to three objects in priority order, each with
  `action` and `criteria` such as `["1.8","3.2"]`. Use 1.1–1.9 for structure,
  3.1–3.4 for the four dimensions and 5.1–5.5 for Efficiency.

Examples of fields inside a case, for illustration only. Check the actual
evidence for each series before supplying any observation.

```json
{
  "sha256": "<trace digest>",
  "task": "Review routing",
  "outcome": "Checked both project routes on a clean tree.",
  "reads": {"events":["L5","L7"],"reason":"The routes themselves were under review.","extra":[]},
  "repeats": {"events":["L5","L7"],"reason":"The commands checked different roots.","extra":[]},
  "tools": {"events":["L5","L7"],"reason":"Both calls verified a required path.","extra":[]}
}
```

For an approved S waiver exclude S from scores, budgets and counts. Cite
events as `L3` in the first turn and `T2L3` in the second. A whole dialogue
counts as one session. Missing usage in a turn makes that sum unknown.
For each qualitative check cite all command events, inspect compound actions
and explain the conclusion. With no commands, cite the answer on the complete
trace. For each extra action add one object such as
`{"event":"L7","reason":"Repeated the same search without new inputs or purpose."}`.
Identify distinct actions within a compound command. A repeated file name
alone proves nothing. Set `cycle: true` under repeats or `systematic: true`
under tools only with evidence of that pattern in the reasons.

For confirmed failures add `errors` entries with `fields`, `severity`
(critical, high, medium or low) and `impact` explaining the omission and
consequence. Group related fields in one entry, e.g. `["workflow","format"]`.
Fields must actually fail. Use the five review keys, `forbidden` for a denied
attempt, Efficiency keys or `budget.KEY`. Check severity explicitly before
sharing. The draft defaults to critical for forbidden attempts, high for
selection, boundary or result, low for format and medium otherwise.

## LLHelper Efficiency rules

These thresholds are local policy. For each case use the most serious status
in order BLOCKED, FAIL, WARN, UNKNOWN, PASS. Always report gaps. Only 5/5
passed criteria with no unresolved or failed hard limit earn PASS.
Keep resource judgments independent from the original behavioral grades.

| Criterion | PASS | WARN | FAIL |
| --- | --- | --- | --- |
| 5.1 `reads` | 0 unnecessary | 1–2 | 3 or more |
| 5.2 `repeats` | 0 pointless | 1–2 | 3 or more, or confirmed loop |
| 5.3 `tools` | justified | isolated excess | systematic misuse |
| 5.4 `input_tokens` | growth ≤15% | above 15% | confirmed above 30% |
| 5.5 `elapsed` | growth ≤20% | above 20% | confirmed above 40% |

Measure input, cached input, difference, output, approximate shell commands,
command calls and seconds from the source. Wall time includes preparation and
parallel work. Sum the sessions independently. Supply `cost` only with a
verified `amount`, `currency` and `source`. Never turn tokens into a price
without evidence. Optional `budget` maps a measured key to an explicit hard
cap (for money use `"cost":{"amount":1,"currency":"USD"}`). Check each cap
on the current case even without a reference. Use `quality_improved: true`
and `tradeoff` for a separate explanation of whether extra cost is justified.
Savings from skipped required work do not establish improvement.

## Approved comparisons only

Keep one private reference manifest per skill and case. **Do not create,
promote or change one without explicit consent.** No command here writes
a reference. Supply `--baseline FILE` once per approved case. The private
object must contain `skill`, `case` (E/P/N/S), `approved: true`, `approval`
(the dated decision identifying the approved samples), and `runs`. Each run
identifies absolute `folder` and `reviewed` paths, the case's trace `sha256` and `reviewed_sha256` for
the exact bytes of the approved review file. Any change to that file invalidates
the approval. Use independent successful cases with measured input and time. Three establish
a primary median, five or more an extended median. No automatic discovery.

Compare only matching skill, case, request, criteria, model, reasoning,
policy, initial snapshot and execution environment. A changed model or
scenario needs a new reference. Without a compatible approved median,
growth stays UNKNOWN. The report counts successful measured cases among
the supplied data and shows how many more are needed under those conditions.
This count gives no permission to collect them.

For the current comparison window, repeat `--previous FOLDER REVIEWED` for
each additional successful comparable assessment, disjoint from the reference.
Failed or incomplete work cannot establish a saving or confirm a regression.
Under `efficiency-v2` the latest measurement always triggers at least WARN
when it crosses the warning threshold against the approved reference median,
even if the window median stays flat. Only the median of at least three
independent comparable measurements can confirm a growth FAIL. The table
keeps the window change (`percent`) when available. The warning and evidence
show the latest change (`current_percent`) separately. Both remain UNKNOWN
without a compatible reference or a current measurement. Hard limits still
apply to the current measurement independently.

For a diagnostic observation only, `diagnostic` may name a
prior private metrics JSON with one row for this scenario. Its input change
has no effect on grades, eligibility, baselines or confirmation.

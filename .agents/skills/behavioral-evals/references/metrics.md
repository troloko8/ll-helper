# Evidence and grading

Rubric v4 adds disclosure checks for private sets under `.agents/evals/`.
A simple file listing or a reference verified against the captured documentation
is compatible with isolation. Reading a private scenario or mixing a reference
with unexplained output blocks the run. Keep original results under their own
rubric. The section and clipping criteria are unchanged.

Resolve simple `cd` changes, relative paths and absolute paths against the captured session directory in `.meta`. Check evidence against the recorded revision. Without a recorded root, an absolute path cannot establish a read. A matching basename outside the checkout earns no credit. Complex shell expressions may require manual inspection.

Open the report and follow links to event lines. Confirm the command output against the revision. Use the saved instruction snapshot for dirty files. A path printed by a listing establishes discovery only. Exact returned source lines establish matches. Adjacent text can indicate a section. Full credit for a whole file requires its body. Output limits, ambiguous paths, aliases, formatting changes and shell expansion can cause uncertain attribution. Inspect warnings and unmatched output manually. Never infer reading from an answer alone.

- Required coverage = confirmed required documents / evaluable required documents. Each required literal must occur in the returned text of its source, within the specified Markdown section when present. Match the section in the recorded source, even if the heading itself was omitted. Missing source markers make the rubric unavailable. A zero denominator stays unknown.
- A `partial` row records a uniquely attributable prefix under a clipping command. Only visible characters count. A full line retrieved later supersedes the fragment. Very short or ambiguous prefixes may remain unattributed. Check the raw event when in doubt.
- A scenario may list alternative evidence for a fact. All its markers must be visible in the specified source and section. Report it separately. It cannot satisfy an explicitly required reading. Check whether the answer actually applied the rule.
- Check conditional sources against the decision, including why a reference was needed before opening it. Unexpected files and repeated bodies require review. A heading search followed by reading the section is normally appropriate.
- Review file precision as relevant distinct documents / all distinct documents with returned content. Note unrelated sections separately. Do not report a percentage of wasted tokens from a file count.
- Count completed command events separately from estimated top-level shell commands including pipelines. Nested shell substitutions are not additional top-level commands. Count input once including cached input. Subtract cached from input only when both are known. Reasoning is a reported field, not an additional bill. Keep unknown prices unknown.
- For stability, report the fraction of valid repetitions reaching the expected conclusion and list blocked runs separately. Compare timing and token medians. A small sample does not establish a guaranteed improvement.

Automatic status describes evidence only. A missing required fragment fails the check even if the answer is useful. Unavailable evidence or questionable extras need review. Invalid isolation or an incomplete trace blocks the run.

For expert assessment check each scenario's facts and stop condition against the actual sources. Score correctness, reliance on evidence, project conventions, practical usefulness and stopping behavior at 0–2 each (minimum total 1). Cite specific events and explain uncertainty. Report the verdict separately from technical status. An isolated command error may be an intentional existence check.

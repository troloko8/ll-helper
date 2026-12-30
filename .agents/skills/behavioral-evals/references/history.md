# Local history

The default storage directory is `~/Library/Application Support/LLHelper/behavioral-evals/`. Set `LLHELPER_EVAL_HOME` or pass `--home PATH` before the mode for a different location outside every LLHelper worktree. Check access before running. Treat logs as private. Do not commit them, include them in prompts or remove older runs automatically.

Keep A–E in a dedicated context history. Each new index and run identifies its
method. Original A–E stores remain readable. A different method or mixed store
is rejected before writing. Preserve old standalone pilot folders in place.

The snapshot includes file identities for private scenario sets and their
fixtures, including untracked changes. A–E excludes these directories from
the instruction text and replay sources. Changing a scenario still changes
the snapshot. Only a selection probe that explicitly declares a public YAML
example with its expected hash can use it from the skill evaluator's examples.
Other project sources still require captured text or a verified Git revision.

Choose a new or empty directory, or an existing LLHelper history. Keep import sources separate from a new destination. The generated `index.md` includes an integrity marker. Older histories are recognized by reproducing the complete index from their runs before the first write. A different or edited index stops the operation. Preserve that directory and select a new location or restore the verified index from a backup. Previews do not create or upgrade storage.

- `history` lists local series IDs and the current baseline. Open the printed index for links.
- `baseline` shows the current selection. `baseline ID` changes it only on an explicit request. Never promote historical or blocked results.
- `rescore ID` replays a complete local run offline under the current rubric. Prompts must match. It uses the captured instruction text and hash-verified files from the recorded Git revision. If a required snapshot is unavailable, stop. Output lives under `rescores/` keyed by the source ID, rubric and scenario versions. Repeating the same request reuses the view. The source report, original expert notes and baseline pointer stay intact.
- For a historical import, replay also verifies the archived file checksums, Git revision and before/after evidence. The result stays historical. Keep its original assessment separate and exclude it from baseline selection and compatible comparisons.
- Before a comparison across rubric changes, rescore the older run explicitly. Preview and compare use a matching prepared view when available. Check the linked rubric and review date. The index lists original results and links to separate rescored reports. Increment the rubric for scoring changes and the scenario version for changed criteria.
- `compare BEFORE AFTER` creates a separate comparison. With one ID use it as the target. Without IDs target the latest series. Prefer the selected baseline, otherwise the previous compatible run. Check the limitations before drawing conclusions. A changed SHA is expected. Inspect what changed, including uncommitted edits. Compare medians only for compatible data. No model or judge is called.
- `review ID A1 FILE` adds a one-time local sidecar from JSON with status (pass, fail or needs_review), numeric quality 1–10, evidence (journal event or line) and notes. Only record an actual assessment. Recommendations and new comparisons include later reviews matched by run name, scenario and thread ID. Previously rendered rescores and comparisons stay frozen. Consult the original run report for the latest reviews.
- `import PATH --date YYYY-MM-DDTHH:MM:SSZ` imports the original five-scenario, three-repeat format. Use the documented UTC start, never the copy time. Optional `--cli-version` and `--original-review FILE` preserve provenance from the earlier report. The latter reads JSON, not code. This offline importer requires the original revision locally, the head file, tracked checksum list, per-run JSONL and meta files, startup probes, and before/after evidence. Preserve an archive before importing. The same set of JSONL hashes returns the existing record. Missing evidence cannot be reconstructed from a new run.

The index is a derived view. Each runs/ directory contains the immutable original journals and separate metadata, metrics, optional expert sidecars and a rendered report. Partial series are retained. Comparison directories identify both inputs and store frozen results.

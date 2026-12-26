# Preparing a run

Use the skill entry point from the root. Preview before spending model usage.
`quick` runs B, D, E once. `full` runs A–E three times each. `scenario B C --repeat 2` runs four sessions. Select `--model`, `--reasoning`, `--workers` (1–3), `--timeout` (seconds per session, at most 900) and `--reason` as needed. Limit each series to 30 sessions. The preview uses the most recent per-scenario medians, including historical estimates where applicable. It excludes startup checks and does not establish billing. A user decision to run a specific series is required before adding `--execute`.

The runner stores a Git snapshot including staged, working and untracked content identity. It checks the static validator and renders the startup input in root, backend and frontend. A rendering is an independent probe of discovery. It cannot prove that any instruction was applied. If CLI capabilities, project discovery or isolation cannot be confirmed, stop and investigate the blocked report.

Each worker starts a fresh ephemeral process in the repository root, with read-only sandbox, approvals disabled, no stdin, no inherited thread ID, no memory, apps, plugins, hooks, web search or configured MCP integrations. Some CLI versions still expose collaboration tools. Require the delegation prohibition in that case and invalidate traces showing other tools. Check session IDs, final events, process exits and the final Git snapshot. Stop scheduling later batches after a blocked session. Do not publish logs.

## Scenario integrity

Store the scenario as JSON-compatible YAML 1.2 data. Match the filename to its uppercase ID. Increment version when revising a prompt, rubric or expected behavior. The runner validates fields and passes only the prompt to each session. Keep prompts free of suggested routes or references. Test positive, negative and meaningful stop behavior separately. Never treat the skill description alone as proof of activation.

Read-only access does not hide the scenario folder or local history. The analyzer flags likely exposure in commands and outputs, including scenario descriptions returned by broad searches in ordinary documents. Inspect broad searches and tool warnings for indirect exposure. Treat suspected access to answers, grading criteria or other sessions as blocked. Do not compare contaminated runs. The model-visible checkout is not a secure blind-test environment.

Official references for future checks:
[AGENTS discovery](https://learn.chatgpt.com/docs/agent-configuration/agents-md),
[skill loading](https://learn.chatgpt.com/docs/build-skills),
[CLI events](https://learn.chatgpt.com/docs/non-interactive-mode),
[skill evaluations](https://developers.openai.com/blog/eval-skills).

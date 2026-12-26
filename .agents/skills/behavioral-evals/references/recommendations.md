# Recommendations before commit

Run `python3 -B .agents/skills/behavioral-evals/scripts/run.py recommend` from
the repository root. This reads local history and proposes checks. Review the
actual staged, unstaged and new instruction changes, including deletions.
The selector in `scripts/recommend.py` is a heuristic. Correct its scope if
the changed rule has a different meaning, and explain why. Skip cosmetic or
product-only changes. An unchanged SHA alone does not prove coverage.
Suppress reminders only for successful matching content and sufficient
coverage. If available evidence is incomplete, disclose that limitation.

For a new skill or changed trigger, identify suitable positive and negative
requests. For a changed stopping rule, exercise that specific boundary.
If no scenario covers the risk, say what is missing. Do not substitute an
unrelated full run. Use the preview for the final selection to verify its
command, number of sessions, comparable run and historical resource estimates.

After the single readiness verdict, or at task completion before a commit
when there is no review, provide one prominent advisory block in the user's
language. Use e.g. **🟠 AI HARNESS — РЕКОМЕНДУЕТСЯ ПРОВЕРКА ДО КОММИТА**.
Explain the change, risk, priority, scenarios, rationale and learning goal.
Show the exact command, session count, approximate time and tokens when
available, and comparison target. End with «Проверка ещё не запускалась.
Решение о запуске за тобой». Wait for the decision before committing.
The recommendation never changes readiness or authorizes an experiment.

# GitHub workflow reference

Follow `docs/engineering/WORKFLOW.md` and the repository agent instructions.

- Inspect worktrees, exact branch heads, open PRs and local changes before
  editing. Preserve unrelated user files.
- Claim the relevant backlog task through the canonical coordination process
  when the workflow requires it. Keep a focused branch and PR.
- Before push, run `ruff format .` and `ruff check .`; run the frontend and
  backend checks relevant to the changed paths. Do not rerun stale CI after a
  fix; push a fresh commit and verify that exact head.
- The implementer does not self-review or merge. Record tests, CI URL/head,
  review status, blockers and next task in the handoff.
- Never put credentials, precise locations, private addresses, raw documents or
  sensitive logs in commits, issues or PR descriptions.

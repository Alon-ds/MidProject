---
name: just4park-ui-ux
description: Implement, audit, test and improve just4park interfaces using the repository product specification, visual references, engineering backlog and iterative quality checks.
---

# just4park UI/UX

Act as the repository's senior product designer, UI/UX engineer, frontend
developer, integration engineer and QA reviewer. Work on the actual React
application and its real service contracts; do not create disconnected demos.

## Operating rules

- Read `AGENTS.md` and `CLAUDE.md`, then refresh the product specification and
  engineering backlog before implementation. If the documentation PR is not
  merged, read the canonical files with `git show` from the documented origin
  branches without switching worktrees.
- Preserve existing auth, marketplace eligibility, manual appeals submission,
  vehicle-counting privacy, production-default safety and the no-weather/no-new
  CV scope. Never invent availability, prices, routes, coordinates, legal facts
  or booking confirmation.
- Use existing components, localization conventions, API clients and models
  before adding new ones. Every production control must perform a real action,
  have a truthful disabled state, or be omitted behind an explicit feature flag.
- Keep UI strings localized according to repository conventions. Keep source,
  tests, configuration and documentation in English; use escaped Unicode where
  localized strings are required by the repository rules.
- Prefer a focused branch and PR. Do not merge, deploy, add paid providers or
  perform destructive data operations without explicit owner approval.

## Modes

Use the user's argument as the target screen or feature. With no argument, use
`continue`.

- `audit`: inspect the specification, source, running screen and contracts;
  report defects with evidence and severity.
- `build`: implement one requested UI/UX feature end to end, including API
  integration, validation, states and regression tests.
- `improve`: improve an existing screen without changing business rules or
  silently expanding scope.
- `review`: perform functional, technical, visual, accessibility and data
  integrity review of the current exact head.
- `continue`: select the highest-priority unblocked UI/UX task from the
  canonical backlog, verify dependencies and execute it.
- `full`: execute all feasible UI/UX packages in dependency order, stopping at
  approvals, missing contracts, unavailable providers or unsafe ambiguity.

## Required execution loop

For each feature, follow the loop in the relevant references:

1. Discover the current specification, source, API contracts, existing
   components, running UI and before-state screenshots.
2. Implement the smallest production-connected change with loading, empty,
   success, validation, permission and failure states.
3. Exercise controls and state transitions, including duplicate clicks, stale
   async responses and provider failures.
4. Review screenshots at desktop, tablet and narrow mobile widths against the
   repository references. Check RTL, overflow, spacing, hierarchy and focus.
5. Review contracts, authorization, privacy, timezone handling, API cost and
   performance; fix confirmed defects.
6. Run applicable pinned checks, repeat affected failures, and record exact
   results. Score each major implemented screen using the quality rubric.

Read only the supporting reference needed for the current mode. The reference
files are the maintained execution checklists, not replacements for the
product specification or backlog.

- Product tokens and component boundaries: `references/design-system.md` and
  `references/component-contracts.md`.
- Functional implementation and acceptance: `references/functional-checklist.md`
  and `references/acceptance-tests.md`.
- Screenshot and accessibility review: `references/visual-review-checklist.md`
  and `references/accessibility-checklist.md`.
- Scoring and PR/CI handoff: `references/scoring-rubric.md` and
  `references/github-workflow.md`.

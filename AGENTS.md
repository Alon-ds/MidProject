# Just4Park agent instructions

All source code, tests, configuration, prompts, and documentation must contain English text only. Localized UI strings may use Unicode escapes. Verify this with a repository-wide Hebrew code-point scan.

Use the relevant repository skill before changing these areas:

- Parking GIS, occupancy, forecasts, database records, or public-lots APIs use `skills/just4park-live-data/SKILL.md`.
- OAuth, JWT, user sessions, roles, or frontend authentication use `skills/just4park-auth-integration/SKILL.md`.

Use FastAPI conventions for API changes and test behavior through normal service entry points. Preserve manual appeal submission and vehicle-counting privacy boundaries.

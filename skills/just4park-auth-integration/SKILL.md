---
name: just4park-auth-integration
description: Verify or change Just4Park Google OAuth, JWT authorization, frontend session restoration, logout, role refresh, or authenticated service integration.
---

# Just4Park authentication integration

Use the Google OAuth subject as the external identity key. Accept a Google profile only when `email_verified` is the boolean value `true` and subject and email are non-empty strings.

Preserve these invariants:

- OAuth state uses a secure HTTP-only cookie and a constant-time comparison.
- Production startup rejects default JWT and internal API secrets.
- The frontend stores a token only while `/auth/me` resolves to a valid user.
- Login replaces prior user state, logout clears it, and storage events synchronize tabs.
- Roles are loaded from the database on authenticated requests so host onboarding does not depend on stale token claims.
- Development login remains unavailable outside `ENV=dev`.

Verify backend OAuth tests, frontend API-client and AuthProvider tests, the integration flow, lint, type checking, and production build.

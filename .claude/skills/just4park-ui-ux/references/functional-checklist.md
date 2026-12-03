# Functional implementation checklist

For every changed screen, verify:

- Initial loading, loaded, empty, error, retry and permission-denied states.
- Required validation, invalid ranges, timezone/DST boundaries and midnight.
- Keyboard interaction, Enter/Escape behavior, focus movement and duplicate
  activation.
- Successful API response, malformed response, timeout, authorization failure
  and stale concurrent response.
- State persistence after editing, refresh and navigation where the product
  contract requires it.
- Public/private scope, role visibility, ownership boundaries and privacy.
- No control claims an action that the backend does not support.

Use mocked provider responses for deterministic tests. Keep live provider tests
separate and never add a paid integration merely to make a UI test pass.

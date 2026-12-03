# Component and integration contracts

Before changing a component, inspect its callers, tests, route guards and API
client. A visual control is complete only when its state is backed by a real
contract.

- Search: destination must be resolved, origin must remain independently
  editable, local date/time must be converted deliberately, duration must be
  positive, and budget must be integer ILS agorot. Public and private results
  remain distinct.
- Location: browser geolocation is explicit and permission-aware. Manual,
  saved and map origins remain available. A typed unresolved address is not a
  coordinate, and no hidden IP tracking is allowed.
- Routing: ignore stale responses, bound provider fanout and cost, preserve a
  manual arrival override, and never show a fabricated ETA.
- Pricing: only verified tariff evidence can produce an exact quote. Missing
  evidence stays unavailable and cannot pass a hard budget filter.
- Booking and host actions: use canonical backend states, authorization and
  atomic overlap handling. A pending request is not a confirmed reservation.
- Appeals: preserve user confirmation and manual submission. Extraction is
  editable user input, not an asserted legal fact.
- Async controls: disable or guard duplicate actions, expose progress, restore
  focus after dialogs, and provide retry paths for recoverable failures.

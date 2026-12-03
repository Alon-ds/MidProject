# Design system execution reference

Refresh `docs/product/UI-UX-SPEC.md` and `docs/product/ui-ux/tokens.json` before
using this reference. The specification is authoritative; this file only
routes decisions.

- Use RTL document flow, logical CSS properties, and a Hebrew-capable system
  font. Use `dir="ltr"` only for coordinates, numeric values, timestamps or
  other content that genuinely reads left-to-right.
- Reuse the existing stylesheet and component patterns. Migrate tokens
  incrementally; do not replace the global visual system in an unrelated task.
- Maintain the approved hierarchy: clear page heading, one primary action per
  section, warm cards, restrained borders, teal primary action and semantic
  status colors with text or icons as a second channel.
- Keep controls at least 44px high, use visible labels and inline errors, and
  avoid placeholder-only labels or horizontal overflow at 320px.
- Search results use stable lot IDs, separate driving and walking durations,
  candidate-specific arrival and verified full-stay pricing. Unknown values are
  explicit and never rendered as zero.
- Reuse target responsibilities such as `AddressInput`, `ArrivalTimeField`,
  `RecommendedLotCard`, `Map`, `RequestCard`, `AvailabilityCalendar` and
  `AsyncState` when they exist; do not create duplicate abstractions.

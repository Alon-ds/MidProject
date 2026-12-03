# Accessibility checklist

- Every input has a visible label, programmatic name, required/invalid state
  and useful error text.
- Keyboard focus is visible and the tab order follows the visual task order.
- Interactive elements have at least 44px targets and do not rely on color,
  hover, icon shape or position alone.
- Status, loading, error and success updates are announced appropriately
  without stealing focus.
- Dialogs trap focus, close safely, restore focus and have a clear accessible
  name.
- Contrast meets WCAG 2.2 AA for normal text and controls; motion respects
  reduced-motion preferences.
- Test at 320px without horizontal scrolling and with browser zoom where
  practical. Include RTL keyboard and screen-reader semantics in review notes.

import { describe, expect, it } from "vitest";
import { localInputToUtcIso, toLocalInput } from "./time";

describe("Asia/Jerusalem conversion", () => {
  it("converts winter (UTC+2) and summer (UTC+3) wall-clock times to UTC", () => {
    expect(localInputToUtcIso("2026-12-01T10:00")).toBe("2026-12-01T08:00:00.000Z");
    expect(localInputToUtcIso("2026-07-01T10:00")).toBe("2026-07-01T07:00:00.000Z");
  });

  it("round-trips through the datetime-local format", () => {
    expect(toLocalInput(new Date("2026-12-01T08:00:00Z"))).toBe("2026-12-01T10:00");
  });
});

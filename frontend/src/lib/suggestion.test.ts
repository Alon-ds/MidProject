import { describe, expect, it } from "vitest";
import type { Routine } from "../types";
import { routineDestinationName, todaySuggestion } from "./suggestion";
import { jerusalemWeekday } from "./time";

function routine(over: Partial<Routine>): Routine {
  return {
    id: "r1",
    user_id: "u1",
    label: "",
    destination_lat: 32.0853,
    destination_lon: 34.7818,
    day_of_week: 0,
    departure_time: "08:30",
    city: "tel_aviv",
    ...over,
  };
}

// Sunday 2026-11-29 06:00 UTC = 08:00 in Jerusalem (UTC+2).
const SUNDAY_0800 = new Date("2026-11-29T06:00:00Z");

describe("jerusalemWeekday", () => {
  it("uses Sunday = 0 in Jerusalem time", () => {
    expect(jerusalemWeekday(SUNDAY_0800)).toBe(0);
    // Saturday 22:30 UTC is already Sunday 00:30 in Jerusalem.
    expect(jerusalemWeekday(new Date("2026-11-28T22:30:00Z"))).toBe(0);
    expect(jerusalemWeekday(new Date("2026-12-02T10:00:00Z"))).toBe(3);
  });
});

describe("todaySuggestion", () => {
  it("suggests a routine for today that departs later", () => {
    const s = todaySuggestion([routine({})], SUNDAY_0800);
    expect(s?.time).toBe("08:30");
    expect(s?.when).toBe("2026-11-29T08:30");
  });

  it("ignores a departure already in the past", () => {
    expect(todaySuggestion([routine({ departure_time: "07:59" })], SUNDAY_0800)).toBeNull();
    expect(todaySuggestion([routine({ departure_time: "08:00" })], SUNDAY_0800)).toBeNull();
  });

  it("ignores other weekdays", () => {
    expect(todaySuggestion([routine({ day_of_week: 3 })], SUNDAY_0800)).toBeNull();
  });

  it("uses the Jerusalem date, not UTC, around midnight", () => {
    const lateSaturdayUtc = new Date("2026-11-28T22:30:00Z"); // Sunday 00:30 local
    const s = todaySuggestion([routine({ departure_time: "07:15" })], lateSaturdayUtc);
    expect(s?.when).toBe("2026-11-29T07:15");
  });

  it("picks the earliest upcoming routine", () => {
    const s = todaySuggestion(
      [routine({ id: "b", departure_time: "18:00" }), routine({ id: "a", departure_time: "09:00" })],
      SUNDAY_0800,
    );
    expect(s?.routine.id).toBe("a");
  });

  it("returns null without routines", () => {
    expect(todaySuggestion([], SUNDAY_0800)).toBeNull();
  });
});

describe("routineDestinationName", () => {
  it("prefers the label, then a matching place, then a generic name", () => {
    expect(routineDestinationName(routine({ label: "עבודה" }))).toBe("לעבודה");
    expect(routineDestinationName(routine({ destination_lat: 32.0777, destination_lon: 34.7745 }))).toBe(
      "לכיכר דיזנגוף",
    );
    expect(routineDestinationName(routine({}))).toBe("ליעד השמור");
  });
});

import { describe, expect, it } from "vitest";
import { filterPlaces, PLACES } from "./places";

describe("filterPlaces", () => {
  it("matches a Hebrew substring of a place name", () => {
    // "\u05d3\u05d9\u05d6\u05e0" is the Hebrew substring "dizn" from "Dizengoff".
    const results = filterPlaces("\u05d3\u05d9\u05d6\u05e0");
    expect(results.some((p) => p.id === "dizengoff")).toBe(true);
  });

  it("returns an empty array when nothing matches", () => {
    expect(filterPlaces("xyzxyz")).toHaveLength(0);
  });

  it("returns all places for an empty query", () => {
    expect(filterPlaces("")).toHaveLength(7);
    expect(filterPlaces("")).toEqual(PLACES);
  });
});

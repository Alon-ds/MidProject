import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { getCurrentPosition, isGeoError } from "./geolocation";

function makeGeoPosition(lat: number, lon: number): GeolocationPosition {
  return {
    coords: {
      latitude: lat,
      longitude: lon,
      accuracy: 20,
      altitude: null,
      altitudeAccuracy: null,
      heading: null,
      speed: null,
      toJSON: () => ({}),
    },
    timestamp: 1_000_000,
    toJSON: () => ({}),
  };
}

function makeGeoError(code: number): GeolocationPositionError {
  return { code, message: "err", PERMISSION_DENIED: 1, POSITION_UNAVAILABLE: 2, TIMEOUT: 3 };
}

describe("getCurrentPosition", () => {
  const originalGeo = navigator.geolocation;
  const originalCtx = window.isSecureContext;

  beforeEach(() => {
    Object.defineProperty(window, "isSecureContext", { value: true, configurable: true });
  });

  afterEach(() => {
    Object.defineProperty(navigator, "geolocation", { value: originalGeo, configurable: true });
    Object.defineProperty(window, "isSecureContext", { value: originalCtx, configurable: true });
    vi.restoreAllMocks();
  });

  it("resolves with coords on success", async () => {
    const fake = { getCurrentPosition: vi.fn((ok) => ok(makeGeoPosition(32.1, 34.8))) };
    Object.defineProperty(navigator, "geolocation", { value: fake, configurable: true });
    const result = await getCurrentPosition();
    expect(result.lat).toBe(32.1);
    expect(result.lon).toBe(34.8);
    expect(result.accuracyM).toBe(20);
  });

  it("rejects with permission_denied on code 1", async () => {
    const fake = { getCurrentPosition: vi.fn((_, fail) => fail(makeGeoError(1))) };
    Object.defineProperty(navigator, "geolocation", { value: fake, configurable: true });
    await expect(getCurrentPosition()).rejects.toMatchObject({ kind: "permission_denied" });
  });

  it("rejects with position_unavailable on code 2", async () => {
    const fake = { getCurrentPosition: vi.fn((_, fail) => fail(makeGeoError(2))) };
    Object.defineProperty(navigator, "geolocation", { value: fake, configurable: true });
    await expect(getCurrentPosition()).rejects.toMatchObject({ kind: "position_unavailable" });
  });

  it("rejects with timeout on code 3", async () => {
    const fake = { getCurrentPosition: vi.fn((_, fail) => fail(makeGeoError(3))) };
    Object.defineProperty(navigator, "geolocation", { value: fake, configurable: true });
    await expect(getCurrentPosition()).rejects.toMatchObject({ kind: "timeout" });
  });

  it("rejects with insecure_context when not secure", async () => {
    Object.defineProperty(window, "isSecureContext", { value: false, configurable: true });
    await expect(getCurrentPosition()).rejects.toMatchObject({ kind: "insecure_context" });
  });

  it("rejects with unsupported when navigator.geolocation absent", async () => {
    Object.defineProperty(navigator, "geolocation", { value: undefined, configurable: true });
    await expect(getCurrentPosition()).rejects.toMatchObject({ kind: "unsupported" });
  });

  it("passes correct options to the browser API", async () => {
    const fake = {
      // Named params so Vitest preserves the full arity in mock.calls tuples.
      getCurrentPosition: vi.fn(
        (ok: PositionCallback, _fail?: PositionErrorCallback, _opts?: PositionOptions) =>
          ok(makeGeoPosition(0, 0)),
      ),
    };
    Object.defineProperty(navigator, "geolocation", { value: fake, configurable: true });
    await getCurrentPosition();
    // mock.calls[0] is typed as the function's parameter tuple.
    const calls = fake.getCurrentPosition.mock.calls as [PositionCallback, PositionErrorCallback?, PositionOptions?][];
    const opts = calls[0][2];
    expect(opts).toMatchObject({ enableHighAccuracy: false, timeout: 15000, maximumAge: 60000 });
  });
});

describe("isGeoError", () => {
  it("returns true for a GeoError", () => {
    expect(isGeoError({ kind: "timeout", message: "x" })).toBe(true);
  });
  it("returns false for a plain Error", () => {
    expect(isGeoError(new Error("x"))).toBe(false);
  });
  it("returns false for null", () => {
    expect(isGeoError(null)).toBe(false);
  });
});

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import {
  clearSavedOrigin,
  getCurrentPosition,
  isGeoError,
  loadSavedOrigin,
  resolveOrigin,
  saveOrigin,
} from "./geolocation";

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
      getCurrentPosition: vi.fn(
        (...args: [PositionCallback, PositionErrorCallback?, PositionOptions?]) =>
          args[0](makeGeoPosition(0, 0)),
      ),
    };
    Object.defineProperty(navigator, "geolocation", { value: fake, configurable: true });
    await getCurrentPosition();
    const opts = fake.getCurrentPosition.mock.calls[0][2];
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

describe("saveOrigin / loadSavedOrigin / clearSavedOrigin", () => {
  afterEach(() => {
    clearSavedOrigin();
  });

  it("round-trips a saved origin", () => {
    saveOrigin({ lat: 32.08, lon: 34.78, kind: "map_pin", label: "Test pin" });
    const loaded = loadSavedOrigin();
    expect(loaded).not.toBeNull();
    expect(loaded!.lat).toBe(32.08);
    expect(loaded!.lon).toBe(34.78);
    expect(loaded!.kind).toBe("map_pin");
    expect(loaded!.label).toBe("Test pin");
  });

  it("returns null when nothing saved", () => {
    expect(loadSavedOrigin()).toBeNull();
  });

  it("returns null after clear", () => {
    saveOrigin({ lat: 32.08, lon: 34.78, kind: "saved", label: "Home" });
    clearSavedOrigin();
    expect(loadSavedOrigin()).toBeNull();
  });

  it("returns null for corrupt storage", () => {
    localStorage.setItem("j4p_saved_origin", "not-json{{{");
    expect(loadSavedOrigin()).toBeNull();
  });

  it("returns null for missing lat", () => {
    localStorage.setItem("j4p_saved_origin", JSON.stringify({ lon: 34.78 }));
    expect(loadSavedOrigin()).toBeNull();
  });
});

describe("resolveOrigin", () => {
  const originalGeo = navigator.geolocation;
  const originalCtx = window.isSecureContext;

  beforeEach(() => {
    Object.defineProperty(window, "isSecureContext", { value: true, configurable: true });
    clearSavedOrigin();
  });

  afterEach(() => {
    Object.defineProperty(navigator, "geolocation", { value: originalGeo, configurable: true });
    Object.defineProperty(window, "isSecureContext", { value: originalCtx, configurable: true });
    clearSavedOrigin();
    vi.restoreAllMocks();
  });

  it("returns the override when provided", async () => {
    const override = { lat: 32.1, lon: 34.9, kind: "map_pin" as const, label: "Pin" };
    const result = await resolveOrigin(override);
    expect(result.kind).toBe("map_pin");
    expect(result.lat).toBe(32.1);
  });

  it("resolves device GPS when no override", async () => {
    const fake = { getCurrentPosition: vi.fn((ok) => ok(makeGeoPosition(32.5, 34.5))) };
    Object.defineProperty(navigator, "geolocation", { value: fake, configurable: true });
    const result = await resolveOrigin();
    expect(result.kind).toBe("device");
    expect(result.lat).toBe(32.5);
  });

  it("falls back to saved origin when GPS fails", async () => {
    const fake = { getCurrentPosition: vi.fn((_, fail) => fail(makeGeoError(1))) };
    Object.defineProperty(navigator, "geolocation", { value: fake, configurable: true });
    saveOrigin({ lat: 32.0, lon: 34.7, kind: "saved", label: "Home" });
    const result = await resolveOrigin();
    expect(result.kind).toBe("saved");
    expect(result.lat).toBe(32.0);
  });

  it("throws GeoError when GPS fails and no saved origin", async () => {
    const fake = { getCurrentPosition: vi.fn((_, fail) => fail(makeGeoError(1))) };
    Object.defineProperty(navigator, "geolocation", { value: fake, configurable: true });
    await expect(resolveOrigin()).rejects.toMatchObject({ kind: "permission_denied" });
  });

  it("resolveOrigin with null override behaves same as no override", async () => {
    const fake = { getCurrentPosition: vi.fn((ok) => ok(makeGeoPosition(32.1, 34.8))) };
    Object.defineProperty(navigator, "geolocation", { value: fake, configurable: true });
    const result = await resolveOrigin(null);
    expect(result.kind).toBe("device");
  });
});

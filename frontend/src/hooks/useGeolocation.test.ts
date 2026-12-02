import { act, renderHook } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import * as geo from "../lib/geolocation";
import { useGeolocation } from "./useGeolocation";

describe("useGeolocation", () => {
  afterEach(() => vi.restoreAllMocks());

  it("starts idle", () => {
    const { result } = renderHook(() => useGeolocation());
    expect(result.current.position).toBeNull();
    expect(result.current.error).toBeNull();
    expect(result.current.loading).toBe(false);
  });

  it("sets loading while request is in-flight", async () => {
    let resolve: (v: geo.GeoResult) => void;
    vi.spyOn(geo, "getCurrentPosition").mockReturnValue(
      new Promise((res) => {
        resolve = res;
      }),
    );
    const { result } = renderHook(() => useGeolocation());
    act(() => result.current.request());
    expect(result.current.loading).toBe(true);
    await act(async () =>
      resolve({ lat: 32, lon: 34, accuracyM: 10, timestamp: 1 }),
    );
    expect(result.current.loading).toBe(false);
    expect(result.current.position).toMatchObject({ lat: 32, lon: 34 });
  });

  it("stores error on failure", async () => {
    vi.spyOn(geo, "getCurrentPosition").mockRejectedValue({
      kind: "permission_denied",
      message: "denied",
    } as geo.GeoError);
    const { result } = renderHook(() => useGeolocation());
    await act(async () => result.current.request());
    expect(result.current.error).toMatchObject({ kind: "permission_denied" });
    expect(result.current.loading).toBe(false);
  });

  it("does not retry after permission_denied", async () => {
    const spy = vi
      .spyOn(geo, "getCurrentPosition")
      .mockRejectedValue({ kind: "permission_denied", message: "denied" } as geo.GeoError);
    const { result } = renderHook(() => useGeolocation());
    await act(async () => result.current.request());
    await act(async () => result.current.request()); // second call
    expect(spy).toHaveBeenCalledTimes(1);
  });

  it("does not fire a duplicate request while loading", async () => {
    let resolve: (v: geo.GeoResult) => void;
    const spy = vi.spyOn(geo, "getCurrentPosition").mockReturnValue(
      new Promise((res) => {
        resolve = res;
      }),
    );
    const { result } = renderHook(() => useGeolocation());
    act(() => result.current.request());
    act(() => result.current.request()); // second call while in-flight
    await act(async () =>
      resolve({ lat: 0, lon: 0, accuracyM: 0, timestamp: 0 }),
    );
    expect(spy).toHaveBeenCalledTimes(1);
  });
});

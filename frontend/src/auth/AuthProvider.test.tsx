import { act, renderHook, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import { getToken, setToken, TOKEN_KEY } from "../api/client";
import { usersApi } from "../api/services";
import type { User } from "../types";
import { AuthProvider, useAuth } from "./AuthProvider";

const driver: User = { id: "1", email: "driver@example.org", roles: ["driver"] };
const host: User = { id: "2", email: "host@example.org", roles: ["driver", "host"] };

function pendingProfile() {
  let resolve!: (user: User) => void;
  let reject!: (error: Error) => void;
  const promise = new Promise<User>((res, rej) => { resolve = res; reject = rej; });
  return { promise, resolve, reject };
}

afterEach(() => {
  vi.restoreAllMocks();
  localStorage.clear();
});

it("keeps a replacement login when the initial profile request fails late", async () => {
  setToken("old");
  const initial = pendingProfile();
  vi.spyOn(usersApi, "me").mockReturnValueOnce(initial.promise).mockResolvedValueOnce(driver);
  const { result } = renderHook(useAuth, { wrapper: AuthProvider });
  await act(() => result.current.login("new"));
  expect(result.current.loading).toBe(false);
  await act(async () => initial.reject(new Error("Old session expired")));
  expect(getToken()).toBe("new");
  expect(result.current.user).toEqual(driver);
});

it("clears the previous profile and roles as soon as a replacement login starts", async () => {
  setToken("host");
  const replacement = pendingProfile();
  vi.spyOn(usersApi, "me").mockResolvedValueOnce(host).mockReturnValueOnce(replacement.promise);
  const { result } = renderHook(useAuth, { wrapper: AuthProvider });
  await waitFor(() => expect(result.current.hasRole("host")).toBe(true));
  let login!: Promise<User>;
  act(() => { login = result.current.login("replacement"); });
  expect(result.current.user).toBeNull();
  expect(result.current.hasRole("host")).toBe(false);
  expect(result.current.loading).toBe(true);
  await act(async () => {
    replacement.reject(new Error("Profile unavailable"));
    await expect(login).rejects.toThrow();
  });
  expect(getToken()).toBeNull();
  expect(result.current.loading).toBe(false);
});

it("discards a pending refresh after logout even when the same token is used again", async () => {
  setToken("token");
  const stale = pendingProfile();
  vi.spyOn(usersApi, "me").mockResolvedValueOnce(host).mockReturnValueOnce(stale.promise)
    .mockResolvedValueOnce(driver);
  const { result } = renderHook(useAuth, { wrapper: AuthProvider });
  await waitFor(() => expect(result.current.user).toEqual(host));
  const refresh = result.current.refresh();
  act(() => result.current.logout());
  await act(() => result.current.login("token"));
  await act(async () => {
    stale.resolve(host);
    await expect(refresh).rejects.toThrow();
  });
  expect(result.current.user).toEqual(driver);
  expect(result.current.hasRole("host")).toBe(false);
});

it("follows token replacement and storage clearing in another tab", async () => {
  setToken("host");
  vi.spyOn(usersApi, "me").mockResolvedValueOnce(host).mockResolvedValueOnce(driver);
  const { result } = renderHook(useAuth, { wrapper: AuthProvider });
  await waitFor(() => expect(result.current.user).toEqual(host));
  act(() => {
    setToken("driver");
    window.dispatchEvent(new StorageEvent("storage", { key: TOKEN_KEY, storageArea: localStorage }));
  });
  await waitFor(() => expect(result.current.user).toEqual(driver));
  act(() => {
    localStorage.clear();
    window.dispatchEvent(new StorageEvent("storage", { key: null, storageArea: localStorage }));
  });
  expect(result.current.user).toBeNull();
  expect(result.current.loading).toBe(false);
});

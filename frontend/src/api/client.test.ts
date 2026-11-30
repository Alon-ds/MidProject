import type { InternalAxiosRequestConfig } from "axios";
import { afterEach, describe, expect, it, vi } from "vitest";
import { errorMessage, getToken, http, setToken, setUnauthorizedHandler, TOKEN_KEY } from "./client";

async function runRequestInterceptors(): Promise<InternalAxiosRequestConfig> {
  let config = { headers: new (await import("axios")).AxiosHeaders() } as InternalAxiosRequestConfig;
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const handlers = (http.interceptors.request as any).handlers as { fulfilled: (c: InternalAxiosRequestConfig) => InternalAxiosRequestConfig }[];
  for (const h of handlers) if (h) config = h.fulfilled(config);
  return config;
}

afterEach(() => {
  localStorage.clear();
  setUnauthorizedHandler(null);
});

describe("api client", () => {
  it("attaches the bearer token from localStorage", async () => {
    setToken("abc.def");
    expect(localStorage.getItem(TOKEN_KEY)).toBe("abc.def");
    const config = await runRequestInterceptors();
    expect(config.headers.get("Authorization")).toBe("Bearer abc.def");
  });

  it("sends no Authorization header without a token", async () => {
    const config = await runRequestInterceptors();
    expect(config.headers.get("Authorization")).toBeFalsy();
  });

  it("logs out on a 401 response", async () => {
    setToken("t");
    const onLogout = vi.fn();
    setUnauthorizedHandler(onLogout);
    http.defaults.adapter = async (config) => {
      throw Object.assign(new Error("401"), {
        isAxiosError: true,
        config,
        response: { status: 401, data: { error: { code: "TOKEN_EXPIRED", message: "x" } }, headers: {}, config },
      });
    };
    await expect(http.get("/x")).rejects.toBeTruthy();
    expect(onLogout).toHaveBeenCalledOnce();
    expect(getToken()).toBe("t"); // clearing the token is the handler's job
  });

  it.each(["old", null])("ignores a 401 sent with a superseded credential (%s)", async (old) => {
    setToken(old);
    setUnauthorizedHandler(() => setToken(null));
    await expect(http.get("/x", {
      adapter: async (config) => {
        setToken("replacement");
        throw Object.assign(new Error("Unauthorized"), {
          isAxiosError: true, config, response: { status: 401, config },
        });
      },
    })).rejects.toThrow("Unauthorized");
    expect(getToken()).toBe("replacement");
  });

  it("falls back to a Hebrew generic message for English backend errors", () => {
    expect(errorMessage(new Error("boom"))).toMatch(/[\u0590-\u05ff]/);
  });
});

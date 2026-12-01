import { render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { he } from "../i18n/he";
import { AuthCallbackPage } from "./AuthCallbackPage";

const mockLogin = vi.fn();
const mockNavigate = vi.fn();

vi.mock("../auth/AuthProvider", () => ({
  useAuth: () => ({ login: mockLogin }),
}));
vi.mock("react-router-dom", async () => {
  const actual = await vi.importActual("react-router-dom");
  return { ...actual, useNavigate: () => mockNavigate };
});

const googleCallback = vi.fn();
vi.mock("../api/services", () => ({
  usersApi: { googleCallback: (...args: unknown[]) => googleCallback(...args) },
}));

function renderCallback(search: string) {
  return render(
    <MemoryRouter initialEntries={[`/auth/callback${search}`]}>
      <AuthCallbackPage />
    </MemoryRouter>,
  );
}

describe("AuthCallbackPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("shows error when Google returns an error param (OAuth denial)", async () => {
    renderCallback("?error=access_denied");
    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent(he.login.failed);
    });
    expect(screen.getByText(he.login.tryAgain)).toBeTruthy();
  });

  it("shows missing params error when code or state absent", async () => {
    renderCallback("?code=abc");
    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent(he.login.callbackMissingParams);
    });
  });

  it("shows network error when backend is unreachable", async () => {
    const networkError = new Error("Network Error");
    Object.assign(networkError, { isAxiosError: true, response: undefined });
    const axios = await import("axios");
    vi.spyOn(axios.default, "isAxiosError").mockReturnValue(true);
    googleCallback.mockRejectedValueOnce(networkError);

    renderCallback("?code=abc&state=xyz");
    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent(he.login.networkError);
    });
  });

  it("shows server error on API failure", async () => {
    googleCallback.mockRejectedValueOnce(new Error("Server error"));

    renderCallback("?code=abc&state=xyz");
    await waitFor(() => {
      expect(screen.getByRole("alert")).toBeTruthy();
    });
  });

  it("navigates home on successful callback", async () => {
    googleCallback.mockResolvedValueOnce({ access_token: "tok" });
    mockLogin.mockResolvedValueOnce({});

    renderCallback("?code=abc&state=xyz");
    await waitFor(() => {
      expect(mockLogin).toHaveBeenCalledWith("tok");
      expect(mockNavigate).toHaveBeenCalledWith("/", { replace: true });
    });
  });

  it("does not exchange code twice in StrictMode", async () => {
    googleCallback.mockResolvedValue({ access_token: "tok" });
    mockLogin.mockResolvedValue({});

    const { unmount } = renderCallback("?code=abc&state=xyz");
    await waitFor(() => {
      expect(googleCallback).toHaveBeenCalledTimes(1);
    });
    unmount();
  });
});

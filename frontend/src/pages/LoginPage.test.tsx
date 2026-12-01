import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { he } from "../i18n/he";
import { LoginPage } from "./LoginPage";

const mockLogin = vi.fn();
const mockNavigate = vi.fn();

vi.mock("../auth/AuthProvider", () => ({
  useAuth: () => ({ user: null, login: mockLogin }),
}));
vi.mock("react-router-dom", async () => {
  const actual = await vi.importActual("react-router-dom");
  return { ...actual, useNavigate: () => mockNavigate };
});

const devLogin = vi.fn();
vi.mock("../api/services", () => ({
  usersApi: { devLogin: (...args: unknown[]) => devLogin(...args) },
}));

function renderLogin(route = "/login") {
  return render(
    <MemoryRouter initialEntries={[route]}>
      <LoginPage />
    </MemoryRouter>,
  );
}

describe("LoginPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("shows session expired message from query param", () => {
    renderLogin("/login?error=session_expired");
    expect(screen.getByRole("alert")).toHaveTextContent(he.common.unauthorized);
  });

  it("shows no error on normal visit", () => {
    renderLogin();
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("shows network error when backend is unreachable", async () => {
    const user = userEvent.setup();
    const networkError = new Error("Network Error");
    Object.assign(networkError, { isAxiosError: true, response: undefined });
    // Patch axios.isAxiosError to recognize our error
    const axios = await import("axios");
    vi.spyOn(axios.default, "isAxiosError").mockReturnValue(true);
    devLogin.mockRejectedValueOnce(networkError);

    renderLogin();
    await user.type(screen.getByRole("textbox"), "a@b.com");
    await user.click(screen.getByRole("button", { name: he.login.devSubmit }));

    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent(he.login.networkError);
    });
  });

  it("shows server error on API failure", async () => {
    const user = userEvent.setup();
    devLogin.mockRejectedValueOnce(new Error("Server error"));

    renderLogin();
    await user.type(screen.getByRole("textbox"), "a@b.com");
    await user.click(screen.getByRole("button", { name: he.login.devSubmit }));

    await waitFor(() => {
      expect(screen.getByRole("alert")).toBeTruthy();
    });
  });

  it("navigates on successful login", async () => {
    const user = userEvent.setup();
    devLogin.mockResolvedValueOnce({ access_token: "tok" });
    mockLogin.mockResolvedValueOnce({});

    renderLogin();
    await user.type(screen.getByRole("textbox"), "a@b.com");
    await user.click(screen.getByRole("button", { name: he.login.devSubmit }));

    await waitFor(() => {
      expect(mockLogin).toHaveBeenCalledWith("tok");
      expect(mockNavigate).toHaveBeenCalled();
    });
  });
});

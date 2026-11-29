import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { he } from "../i18n/he";
import type { Booking } from "../types";
import { BookingPage } from "./BookingPage";

const confirmBooking = vi.fn();
vi.mock("../api/services", () => ({
  marketplaceApi: {
    createQuote: vi.fn(),
    confirmBooking: (...args: unknown[]) => confirmBooking(...args),
    cancelBooking: vi.fn(),
  },
}));

const booking: Booking = {
  id: "11111111-2222-3333-4444-555555555555",
  listing_id: "l1",
  start_at: "2026-12-01T08:00:00Z",
  end_at: "2026-12-01T10:00:00Z",
  status: "confirmed",
  payment_status: "paid",
  nav_lat: 32.07,
  nav_lon: 34.77,
  total: "20.00",
};

describe("BookingPage", () => {
  beforeEach(() => {
    confirmBooking.mockReset();
    let n = 0;
    vi.spyOn(crypto, "randomUUID").mockImplementation(() => `key-${++n}` as `${string}-${string}-${string}-${string}-${string}`);
  });

  it("reuses the same idempotency key when a failed confirm is retried", async () => {
    confirmBooking.mockRejectedValueOnce(new Error("network down")).mockResolvedValueOnce(booking);
    const user = userEvent.setup();
    render(
      <MemoryRouter initialEntries={["/book?quote=q-1"]}>
        <BookingPage />
      </MemoryRouter>,
    );

    await user.click(screen.getByRole("button", { name: he.booking.confirm }));
    await user.click(await screen.findByRole("button", { name: he.booking.retryConfirm }));
    await waitFor(() => expect(screen.getByText(he.booking.confirmed)).toBeInTheDocument(), { timeout: 4000 });

    expect(confirmBooking).toHaveBeenCalledTimes(2);
    expect(confirmBooking.mock.calls[0]).toEqual(["q-1", "key-1"]);
    expect(confirmBooking.mock.calls[1]).toEqual(["q-1", "key-1"]);
  });

  it("shows a Hebrew message on 409", async () => {
    confirmBooking.mockRejectedValueOnce(
      Object.assign(new Error("409"), { isAxiosError: true, response: { status: 409, data: {} } }),
    );
    const user = userEvent.setup();
    render(
      <MemoryRouter initialEntries={["/book?quote=q-1"]}>
        <BookingPage />
      </MemoryRouter>,
    );
    await user.click(screen.getByRole("button", { name: he.booking.confirm }));
    expect(await screen.findByRole("alert")).toHaveTextContent(he.booking.conflict);
  });
});

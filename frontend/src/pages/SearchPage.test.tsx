import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { he } from "../i18n/he";
import type { Routine } from "../types";
import { SearchPage } from "./SearchPage";

const listRoutines = vi.fn();
const lotsSearch = vi.fn();
const searchListings = vi.fn();
vi.mock("../api/services", () => ({
  routinesApi: {
    list: () => listRoutines(),
    create: vi.fn(),
    remove: vi.fn(),
  },
  lotsApi: { search: (p: unknown) => lotsSearch(p) },
  marketplaceApi: { searchListings: (p: unknown) => searchListings(p) },
}));
vi.mock("../components/Map", () => ({
  Map: () => <div data-testid="map" />,
  MARKER_COLORS: { AVAILABLE: "", LIMITED: "", FULL: "", UNKNOWN: "", PRIVATE: "" },
}));

const routine: Routine = {
  id: "r1",
  user_id: "u1",
  label: "\u05e2\u05d1\u05d5\u05d3\u05d4",
  destination_lat: 32.0853,
  destination_lon: 34.7818,
  day_of_week: 0, // Sunday
  departure_time: "08:30",
  city: "tel_aviv",
};

describe("SearchPage proactive suggestion", () => {
  beforeEach(() => {
    vi.useFakeTimers({ toFake: ["Date"] });
    vi.setSystemTime(new Date("2026-11-29T06:00:00Z")); // Sunday 08:00 Jerusalem
    listRoutines.mockReset().mockResolvedValue([routine]);
    lotsSearch.mockReset().mockResolvedValue({ lots: [], partial_error: null });
    searchListings.mockReset().mockResolvedValue([]);
  });
  afterEach(() => vi.useRealTimers());

  it("shows today's upcoming routine and runs the search with its destination and time", async () => {
    const user = userEvent.setup();
    render(
      <MemoryRouter>
        <SearchPage />
      </MemoryRouter>,
    );
    const card = await screen.findByTestId("suggestion");
    expect(card).toHaveTextContent("\u05d9\u05d5\u05e6\u05d0 \u05d4\u05d9\u05d5\u05dd \u05d1-08:30 \u05dc\u05e2\u05d1\u05d5\u05d3\u05d4");
    await user.click(screen.getByRole("button", { name: he.search.suggestion.action }));
    await waitFor(() => expect(lotsSearch).toHaveBeenCalledTimes(1));
    expect(lotsSearch.mock.calls[0][0]).toMatchObject({
      lat: 32.0853,
      lon: 34.7818,
      at: "2026-11-29T06:30:00.000Z",
    });
    expect(searchListings.mock.calls[0][0]).toMatchObject({ start_at: "2026-11-29T06:30:00.000Z" });
  });

  it("shows no card when the routine is on another day", async () => {
    listRoutines.mockResolvedValue([{ ...routine, day_of_week: 2 }]);
    render(
      <MemoryRouter>
        <SearchPage />
      </MemoryRouter>,
    );
    await waitFor(() => expect(listRoutines).toHaveBeenCalled());
    expect(screen.queryByTestId("suggestion")).not.toBeInTheDocument();
  });

  it("passes the chosen start time as `at` on a manual search", async () => {
    listRoutines.mockResolvedValue([]);
    const user = userEvent.setup();
    render(
      <MemoryRouter>
        <SearchPage />
      </MemoryRouter>,
    );
    await user.click(screen.getByRole("button", { name: he.search.submit }));
    await waitFor(() => expect(lotsSearch).toHaveBeenCalled());
    expect(lotsSearch.mock.calls[0][0].at).toBe("2026-11-29T06:30:00.000Z"); // now + 30 min
  });
});

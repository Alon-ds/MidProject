import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { he } from "../i18n/he";
import type { Lot, Routine } from "../types";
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

describe("SearchPage redesigned form", () => {
  beforeEach(() => {
    vi.useFakeTimers({ toFake: ["Date"] });
    vi.setSystemTime(new Date("2026-12-02T14:00:00Z"));
    listRoutines.mockReset().mockResolvedValue([]);
    lotsSearch.mockReset().mockResolvedValue({ lots: [], partial_error: null });
    searchListings.mockReset().mockResolvedValue([]);
  });
  afterEach(() => vi.useRealTimers());

  it("forwards vehicle_type to both API calls", async () => {
    const user = userEvent.setup();
    render(<MemoryRouter><SearchPage /></MemoryRouter>);
    // Click truck button (\u{1F69A})
    await user.click(screen.getByRole("button", { name: /\u{1F69A}/u }));
    await user.click(screen.getByRole("button", { name: he.search.submit }));
    await waitFor(() => expect(lotsSearch).toHaveBeenCalled());
    expect(lotsSearch.mock.calls[0][0].vehicle_type).toBe("truck");
    expect(searchListings.mock.calls[0][0].vehicle_type).toBe("truck");
  });

  it("shows error without calling API when exit time is before arrival time", async () => {
    const user = userEvent.setup();
    render(<MemoryRouter><SearchPage /></MemoryRouter>);
    // Set exit time earlier than the default arrival
    const exitInput = screen.getByLabelText(new RegExp(he.arrivalTime.exit));
    await user.clear(exitInput);
    await user.type(exitInput, "2026-12-02T14:00");
    await user.click(screen.getByRole("button", { name: he.search.submit }));
    expect(await screen.findByRole("alert")).toHaveTextContent(new RegExp(he.search.exitTimeBeforeArrival.slice(0, 10)));
    expect(lotsSearch).not.toHaveBeenCalled();
  });

  it("limits public lots display to top 3", async () => {
    const lots: Lot[] = Array.from({ length: 5 }, (_, i) => ({
      id: `lot${i}`, name: `Lot ${i}`, lat: 32.07, lon: 34.77, city: "tel_aviv",
      status: "AVAILABLE" as const, source: "live", freshness_minutes: 1,
      is_stale: false, confidence: 1, distance_m: i * 100, score: 10 - i,
      tariff_day: null, tariff_night: null,
    }));
    lotsSearch.mockResolvedValue({ lots, partial_error: null });
    const user = userEvent.setup();
    render(<MemoryRouter><SearchPage /></MemoryRouter>);
    await user.click(screen.getByRole("button", { name: he.search.submit }));
    await waitFor(() => expect(screen.getAllByTestId("lot-card")).toHaveLength(3));
  });
  it("does not render or warn about private listings when searching public parking", async () => {
    const user = userEvent.setup();
    render(<MemoryRouter><SearchPage /></MemoryRouter>);
    await user.click(screen.getByRole("radio", { name: he.parkingKind.public }));
    await user.click(screen.getByRole("button", { name: he.search.submit }));
    await waitFor(() => expect(lotsSearch).toHaveBeenCalledOnce());
    expect(searchListings).not.toHaveBeenCalled();
    expect(screen.queryByText(he.search.listingsHeading)).not.toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("does not render or warn about public lots when searching private parking", async () => {
    const user = userEvent.setup();
    render(<MemoryRouter><SearchPage /></MemoryRouter>);
    await user.click(screen.getByRole("radio", { name: he.parkingKind.private }));
    await user.click(screen.getByRole("button", { name: he.search.submit }));
    await waitFor(() => expect(searchListings).toHaveBeenCalledOnce());
    expect(lotsSearch).not.toHaveBeenCalled();
    expect(screen.queryByText(he.search.topLotsHeading)).not.toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("restore automatic arrival resets to departure rather than keeping the manual time", async () => {
    const user = userEvent.setup();
    render(<MemoryRouter><SearchPage /></MemoryRouter>);
    const arrival = screen.getByLabelText(he.arrivalTime.arrival) as HTMLInputElement;
    const departure = screen.getAllByLabelText(he.arrivalTime.departure)[0] as HTMLInputElement;
    const automaticValue = departure.value;
    fireEvent.change(arrival, { target: { value: "2026-12-02T18:00" } });
    expect(arrival.value).toBe("2026-12-02T18:00");
    await user.click(screen.getByRole("button", { name: he.arrivalTime.restoreAuto }));
    expect(arrival.value).toBe(automaticValue);
  });

  it("rejects an unresolved typed destination instead of searching an unrelated location", async () => {
    const user = userEvent.setup();
    render(<MemoryRouter><SearchPage /></MemoryRouter>);
    fireEvent.change(screen.getByPlaceholderText(he.search.addressPlaceholder), { target: { value: "unknown destination" } });
    await user.click(screen.getByRole("button", { name: he.search.submit }));
    expect(screen.getByRole("alert")).toHaveTextContent(he.search.chooseSuggestedDestination);
    expect(lotsSearch).not.toHaveBeenCalled();
    expect(searchListings).not.toHaveBeenCalled();
  });

  it.each(["public", "private"] as const)("reports total failure when the only requested source fails: %s", async (kind) => {
    const user = userEvent.setup();
    lotsSearch.mockRejectedValue(new Error("offline"));
    searchListings.mockRejectedValue(new Error("offline"));
    render(<MemoryRouter><SearchPage /></MemoryRouter>);
    await user.click(screen.getByRole("radio", { name: he.parkingKind[kind] }));
    await user.click(screen.getByRole("button", { name: he.search.submit }));
    expect(await screen.findByRole("alert")).toHaveTextContent(he.search.bothFailed);
  });

  it("rejects an empty arrival time before calling either API", async () => {
    const user = userEvent.setup();
    render(<MemoryRouter><SearchPage /></MemoryRouter>);
    fireEvent.change(screen.getByLabelText(he.arrivalTime.arrival), { target: { value: "" } });
    await user.click(screen.getByRole("button", { name: he.search.submit }));
    expect(await screen.findByRole("alert")).toHaveTextContent(he.search.invalidRange);
    expect(lotsSearch).not.toHaveBeenCalled();
    expect(searchListings).not.toHaveBeenCalled();
  });

});

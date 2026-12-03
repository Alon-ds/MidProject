import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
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
  Map: ({ onMapClick }: { onMapClick?: (lat: number, lon: number) => void }) => (
    <div>
      <button type="button" data-testid="map" onClick={() => onMapClick?.(32.05, 34.76)}>Map fixture</button>
      <button type="button" data-testid="map-other" onClick={() => onMapClick?.(32.09, 34.8)}>Other point</button>
    </div>
  ),
  MARKER_COLORS: { AVAILABLE: "", LIMITED: "", FULL: "", UNKNOWN: "", PRIVATE: "" },
}));

async function selectDestination(user: ReturnType<typeof userEvent.setup>) {
  await user.click(screen.getByPlaceholderText(he.search.addressPlaceholder));
  await user.keyboard("{ArrowDown}{Enter}");
}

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
    await selectDestination(user);
    await user.click(screen.getByRole("button", { name: he.search.submit }));
    await waitFor(() => expect(lotsSearch).toHaveBeenCalled());
    expect(lotsSearch.mock.calls[0][0].at).toBe("2026-11-29T06:30:00.000Z"); // now + 30 min
  });

  it("adjusts exitAt when suggestion arrival would fall after the current exit time", async () => {
    // departure = 08:30 Jerusalem (now+30min), default exit = 10:30 Jerusalem (now+2.5h)
    // Routine at 11:00 Jerusalem is later than current exit 10:30 → stale-closure bug would
    // reject with "exit before arrival"; the fix must bump exit to arrival + 2h.
    listRoutines.mockResolvedValue([{ ...routine, departure_time: "11:00" }]);
    const user = userEvent.setup();
    render(<MemoryRouter><SearchPage /></MemoryRouter>);
    await screen.findByTestId("suggestion");
    await user.click(screen.getByRole("button", { name: he.search.suggestion.action }));
    await waitFor(() => expect(lotsSearch).toHaveBeenCalledOnce());
    // Arrival is the suggestion time; exit should be arrival + at-least-2h (not the old exitAt).
    const { at: arrival, end_at: exit } = {
      at: lotsSearch.mock.calls[0][0].at,
      end_at: searchListings.mock.calls[0][0].end_at,
    };
    expect(arrival).toBe("2026-11-29T09:00:00.000Z"); // 11:00 Jerusalem UTC
    const durationMs = new Date(exit).getTime() - new Date(arrival).getTime();
    expect(durationMs).toBeGreaterThanOrEqual(2 * 3600_000);
    // No error must be shown.
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("does not fire a concurrent search when busy", async () => {
    let resolveLots!: (v: unknown) => void;
    lotsSearch.mockReturnValue(new Promise((r) => { resolveLots = r; }));
    const user = userEvent.setup();
    render(<MemoryRouter><SearchPage /></MemoryRouter>);
    // Wait for the suggestion card to appear (routines loaded).
    const card = await screen.findByTestId("suggestion");
    const actionBtn = within(card).getByRole("button", { name: he.search.suggestion.action });
    // Start a hanging search via the submit button.
    await selectDestination(user);
    await user.click(screen.getByRole("button", { name: he.search.submit }));
    await waitFor(() => expect(lotsSearch).toHaveBeenCalledOnce());
    // Clicking the suggestion action while busy must be a no-op (busy guard).
    await user.click(actionBtn);
    expect(lotsSearch).toHaveBeenCalledOnce();
    resolveLots({ lots: [], partial_error: null });
  });
});

describe("SearchPage redesigned form", () => {
  it("does not treat the default map center as a confirmed destination", async () => {
    const user = userEvent.setup();
    render(<MemoryRouter><SearchPage /></MemoryRouter>);
    await user.click(screen.getByRole("button", { name: he.search.submit }));
    expect(screen.getByRole("alert")).toHaveTextContent(he.search.chooseSuggestedDestination);
    expect(lotsSearch).not.toHaveBeenCalled();
    expect(searchListings).not.toHaveBeenCalled();
  });

  it("requires explicit confirmation of map destination and does not overwrite it when choosing origin", async () => {
    const user = userEvent.setup();
    render(<MemoryRouter><SearchPage /></MemoryRouter>);
    await user.click(screen.getByRole("button", { name: he.search.chooseDestinationOnMap }));
    await user.click(screen.getByTestId("map"));
    await user.click(screen.getByRole("button", { name: he.search.confirmMapLocation }));
    expect(screen.getByPlaceholderText(he.search.addressPlaceholder)).toHaveValue(he.search.pickOnMap);
    await user.click(screen.getByRole("button", { name: he.origin.mapPin }));
    expect(screen.getByRole("button", { name: he.search.confirmMapLocation })).toBeDisabled();
    await user.click(screen.getByTestId("map-other"));
    await user.click(screen.getByRole("button", { name: he.common.cancel }));
    expect(screen.getByPlaceholderText(he.search.addressPlaceholder)).toHaveValue(he.search.pickOnMap);
    await user.click(screen.getByRole("button", { name: he.origin.mapPin }));
    await user.click(screen.getByTestId("map-other"));
    await user.click(screen.getByRole("button", { name: he.search.confirmMapLocation }));
    expect(screen.getByText(he.origin.mapPinSet)).toBeInTheDocument();
    expect(screen.getByPlaceholderText(he.search.addressPlaceholder)).toHaveValue(he.search.pickOnMap);
    await user.click(screen.getByRole("button", { name: he.search.submit }));
    await waitFor(() => expect(lotsSearch).toHaveBeenCalledOnce());
    expect(lotsSearch.mock.calls[0][0]).toMatchObject({ lat: 32.05, lon: 34.76 });
  });

  beforeEach(() => {
    vi.useFakeTimers({ toFake: ["Date"] });
    vi.setSystemTime(new Date("2026-12-02T14:00:00Z"));
    listRoutines.mockReset().mockResolvedValue([]);
    lotsSearch.mockReset().mockResolvedValue({ lots: [], partial_error: null });
    searchListings.mockReset().mockResolvedValue([]);
  });
  afterEach(() => vi.useRealTimers());

  it("forwards default vehicle_type to both API calls (vehicle selector removed from search form per spec)", async () => {
    const user = userEvent.setup();
    render(<MemoryRouter><SearchPage /></MemoryRouter>);
    // Vehicle type selector is not in the primary search form; default "car" is forwarded
    await selectDestination(user);
    await user.click(screen.getByRole("button", { name: he.search.submit }));
    await waitFor(() => expect(lotsSearch).toHaveBeenCalled());
    expect(lotsSearch.mock.calls[0][0].vehicle_type).toBe("car");
    expect(searchListings.mock.calls[0][0].vehicle_type).toBe("car");
  });

  it("shows error without calling API when exit time is before arrival time", async () => {
    const user = userEvent.setup();
    render(<MemoryRouter><SearchPage /></MemoryRouter>);
    // Set exit time earlier than the default arrival
    const exitInput = screen.getByLabelText(new RegExp(he.arrivalTime.exit));
    await user.clear(exitInput);
    await user.type(exitInput, "2026-12-02T14:00");
    await selectDestination(user);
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
    await selectDestination(user);
    await user.click(screen.getByRole("button", { name: he.search.submit }));
    await waitFor(() => expect(screen.getAllByTestId("lot-card")).toHaveLength(3));
  });
  it("does not render or warn about private listings when searching public parking", async () => {
    const user = userEvent.setup();
    render(<MemoryRouter><SearchPage /></MemoryRouter>);
    await user.click(screen.getByRole("radio", { name: he.parkingKind.public }));
    await selectDestination(user);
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
    await selectDestination(user);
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
    await selectDestination(user);
    await user.click(screen.getByRole("button", { name: he.search.submit }));
    expect(await screen.findByRole("alert")).toHaveTextContent(he.search.bothFailed);
  });

  it("rejects an empty arrival time before calling either API", async () => {
    const user = userEvent.setup();
    render(<MemoryRouter><SearchPage /></MemoryRouter>);
    fireEvent.change(screen.getByLabelText(he.arrivalTime.arrival), { target: { value: "" } });
    await selectDestination(user);
    await user.click(screen.getByRole("button", { name: he.search.submit }));
    expect(await screen.findByRole("alert")).toHaveTextContent(he.search.invalidRange);
    expect(lotsSearch).not.toHaveBeenCalled();
    expect(searchListings).not.toHaveBeenCalled();
  });

});

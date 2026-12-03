import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { AuthProvider } from "../auth/AuthProvider";
import { he } from "../i18n/he";
import type { Lot, Routine } from "../types";
import { SearchPage } from "./SearchPage";

const listRoutines = vi.fn();
const lotsSearch = vi.fn();
const searchListings = vi.fn();
const listSavedLocations = vi.fn();
vi.mock("../api/services", () => ({
  routinesApi: {
    list: () => listRoutines(),
    create: vi.fn(),
    remove: vi.fn(),
  },
  savedLocationsApi: { list: () => listSavedLocations() },
  lotsApi: { search: (p: unknown) => lotsSearch(p) },
  marketplaceApi: { searchListings: (p: unknown) => searchListings(p) },
}));
vi.mock("../components/Map", () => ({
  Map: () => <div data-testid="map" />,
  MARKER_COLORS: { AVAILABLE: "", LIMITED: "", FULL: "", UNKNOWN: "", PRIVATE: "" },
}));

function Wrapper({ children }: { children: React.ReactNode }) {
  return (
    <AuthProvider>
      <MemoryRouter>{children}</MemoryRouter>
    </AuthProvider>
  );
}

function renderSearchPage() {
  return render(<SearchPage />, { wrapper: Wrapper });
}

const routine: Routine = {
  id: "r1",
  user_id: "u1",
  label: "עבודה",
  destination_lat: 32.0853,
  destination_lon: 34.7818,
  day_of_week: 0, // Sunday
  departure_time: "08:30",
  city: "tel_aviv",
  enabled: true,
  origin_lat: null,
  origin_lon: null,
  days_of_week: null,
  duration_minutes: null,
  max_budget_agorot: null,
  radius_m: null,
  parking_kind: null,
};

describe("SearchPage proactive suggestion", () => {
  beforeEach(() => {
    vi.useFakeTimers({ toFake: ["Date"] });
    vi.setSystemTime(new Date("2026-11-29T06:00:00Z")); // Sunday 08:00 Jerusalem
    listRoutines.mockReset().mockResolvedValue([routine]);
    listSavedLocations.mockReset().mockResolvedValue([]);
    lotsSearch.mockReset().mockResolvedValue({ lots: [], partial_error: null });
    searchListings.mockReset().mockResolvedValue([]);
  });
  afterEach(() => vi.useRealTimers());

  it("shows today's upcoming routine and runs the search with its destination and time", async () => {
    const user = userEvent.setup();
    renderSearchPage();
    const card = await screen.findByTestId("suggestion");
    expect(card).toHaveTextContent("יוצא היום ב-08:30 לעבודה");
    await user.click(screen.getByRole("button", { name: he.search.suggestion.action }));
    // FIX-007: applySuggestion populates form; user must click Submit
    await waitFor(() => expect(screen.getByRole("button", { name: he.search.submit })).not.toBeDisabled());
    await user.click(screen.getByRole("button", { name: he.search.submit }));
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
    renderSearchPage();
    await waitFor(() => expect(listRoutines).toHaveBeenCalled());
    expect(screen.queryByTestId("suggestion")).not.toBeInTheDocument();
  });

  it("shows no card when the routine is disabled", async () => {
    listRoutines.mockResolvedValue([{ ...routine, enabled: false }]);
    renderSearchPage();
    await waitFor(() => expect(listRoutines).toHaveBeenCalled());
    expect(screen.queryByTestId("suggestion")).not.toBeInTheDocument();
  });

  it("matches routine when days_of_week includes today", async () => {
    listRoutines.mockResolvedValue([{ ...routine, day_of_week: 2, days_of_week: [0, 2, 4] }]);
    renderSearchPage();
    expect(await screen.findByTestId("suggestion")).toBeInTheDocument();
  });

  it("dismisses suggestion on dismiss click", async () => {
    const user = userEvent.setup();
    renderSearchPage();
    await screen.findByTestId("suggestion");
    await user.click(screen.getByRole("button", { name: he.search.suggestion.dismiss }));
    expect(screen.queryByTestId("suggestion")).not.toBeInTheDocument();
  });

  it("adjusts exitAt when suggestion arrival would fall after the current exit time", async () => {
    listRoutines.mockResolvedValue([{ ...routine, departure_time: "11:00" }]);
    const user = userEvent.setup();
    renderSearchPage();
    await screen.findByTestId("suggestion");
    await user.click(screen.getByRole("button", { name: he.search.suggestion.action }));
    // FIX-007: applySuggestion populates form; user must click Submit
    await waitFor(() => expect(screen.getByRole("button", { name: he.search.submit })).not.toBeDisabled());
    await user.click(screen.getByRole("button", { name: he.search.submit }));
    await waitFor(() => expect(lotsSearch).toHaveBeenCalledOnce());
    const { at: arrival, end_at: exit } = {
      at: lotsSearch.mock.calls[0][0].at,
      end_at: searchListings.mock.calls[0][0].end_at,
    };
    expect(arrival).toBe("2026-11-29T09:00:00.000Z"); // 11:00 Jerusalem UTC
    const durationMs = new Date(exit).getTime() - new Date(arrival).getTime();
    expect(durationMs).toBeGreaterThanOrEqual(60 * 60_000);
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("does not fire a concurrent search when busy", async () => {
    let resolveLots!: (v: unknown) => void;
    lotsSearch.mockReturnValue(new Promise((r) => { resolveLots = r; }));
    const user = userEvent.setup();
    renderSearchPage();
    await screen.findByTestId("suggestion");
    // Apply suggestion — sets destination, enables submit
    await user.click(screen.getByRole("button", { name: he.search.suggestion.action }));
    const submitBtn = screen.getByRole("button", { name: he.search.submit });
    await waitFor(() => expect(submitBtn).not.toBeDisabled());
    // First submit — starts search, button becomes disabled
    await user.click(submitBtn);
    await waitFor(() => expect(lotsSearch).toHaveBeenCalledOnce());
    // Submit again while busy → button is disabled, no second call
    expect(submitBtn).toBeDisabled();
    resolveLots({ lots: [], partial_error: null });
    expect(lotsSearch).toHaveBeenCalledOnce();
  });
});

describe("SearchPage redesigned form", () => {
  beforeEach(() => {
    vi.useFakeTimers({ toFake: ["Date"] });
    vi.setSystemTime(new Date("2026-12-02T14:00:00Z"));
    listRoutines.mockReset().mockResolvedValue([]);
    listSavedLocations.mockReset().mockResolvedValue([]);
    lotsSearch.mockReset().mockResolvedValue({ lots: [], partial_error: null });
    searchListings.mockReset().mockResolvedValue([]);
  });
  afterEach(() => vi.useRealTimers());

  /** Helper: select a destination from the address input suggestion list */
  async function pickDestination(user: ReturnType<typeof userEvent.setup>) {
    const destInput = screen.getByPlaceholderText(he.search.addressPlaceholder);
    await user.click(destInput); // focus opens the dropdown (empty query → all places)
    const suggestion = await screen.findAllByRole("option");
    await user.click(suggestion[0]);
  }

  it("forwards default vehicle_type to both API calls", async () => {
    const user = userEvent.setup();
    renderSearchPage();
    await pickDestination(user);
    await user.click(screen.getByRole("button", { name: he.search.submit }));
    await waitFor(() => expect(lotsSearch).toHaveBeenCalled());
    expect(lotsSearch.mock.calls[0][0].vehicle_type).toBe("car");
    expect(searchListings.mock.calls[0][0].vehicle_type).toBe("car");
  });

  it("requires destination before searching", async () => {
    renderSearchPage();
    expect(screen.getByRole("button", { name: he.search.submit })).toBeDisabled();
  });

  it("shows error without calling API when exit time is before arrival time", async () => {
    const user = userEvent.setup();
    renderSearchPage();
    await pickDestination(user);
    // Switch to fixed exit time mode so the exit datetime field is visible
    await user.click(screen.getByRole("radio", { name: he.search.useFixedExit }));
    // getByLabelText returns multiple (radio + datetime) — pick the datetime input
    const exitInput = screen.getAllByLabelText(new RegExp(he.search.fixedExitTime)).find(
      (el) => (el as HTMLInputElement).type === "datetime-local",
    )!;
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
    renderSearchPage();
    await pickDestination(user);
    await user.click(screen.getByRole("button", { name: he.search.submit }));
    await waitFor(() => expect(screen.getAllByTestId("lot-card")).toHaveLength(3));
  });

  it("does not render or warn about private listings when searching public parking", async () => {
    const user = userEvent.setup();
    renderSearchPage();
    await pickDestination(user);
    await user.click(screen.getByRole("radio", { name: he.parkingKind.public }));
    await user.click(screen.getByRole("button", { name: he.search.submit }));
    await waitFor(() => expect(lotsSearch).toHaveBeenCalledOnce());
    expect(searchListings).not.toHaveBeenCalled();
    expect(screen.queryByText(he.search.listingsHeading)).not.toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("does not render or warn about public lots when searching private parking", async () => {
    const user = userEvent.setup();
    renderSearchPage();
    await pickDestination(user);
    await user.click(screen.getByRole("radio", { name: he.parkingKind.private }));
    await user.click(screen.getByRole("button", { name: he.search.submit }));
    await waitFor(() => expect(searchListings).toHaveBeenCalledOnce());
    expect(lotsSearch).not.toHaveBeenCalled();
    expect(screen.queryByText(he.search.topLotsHeading)).not.toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("restore automatic arrival resets to departure rather than keeping the manual time", async () => {
    const user = userEvent.setup();
    renderSearchPage();
    const arrival = screen.getByLabelText(he.arrivalTime.arrival) as HTMLInputElement;
    const departure = screen.getAllByLabelText(he.arrivalTime.departure)[0] as HTMLInputElement;
    const automaticValue = departure.value;
    fireEvent.change(arrival, { target: { value: "2026-12-02T18:00" } });
    expect(arrival.value).toBe("2026-12-02T18:00");
    await user.click(screen.getByRole("button", { name: he.arrivalTime.restoreAuto }));
    expect(arrival.value).toBe(automaticValue);
  });

  it("disables submit when destination is typed but not confirmed from suggestions", async () => {
    renderSearchPage();
    fireEvent.change(screen.getByPlaceholderText(he.search.addressPlaceholder), { target: { value: "unknown destination" } });
    expect(screen.getByRole("button", { name: he.search.submit })).toBeDisabled();
    expect(lotsSearch).not.toHaveBeenCalled();
    expect(searchListings).not.toHaveBeenCalled();
  });

  it.each(["public", "private"] as const)("reports total failure when the only requested source fails: %s", async (kind) => {
    const user = userEvent.setup();
    lotsSearch.mockRejectedValue(new Error("offline"));
    searchListings.mockRejectedValue(new Error("offline"));
    renderSearchPage();
    await pickDestination(user);
    await user.click(screen.getByRole("radio", { name: he.parkingKind[kind] }));
    await user.click(screen.getByRole("button", { name: he.search.submit }));
    expect(await screen.findByRole("alert")).toHaveTextContent(he.search.bothFailed);
  });

  it("rejects an empty arrival time before calling either API", async () => {
    const user = userEvent.setup();
    renderSearchPage();
    await pickDestination(user);
    fireEvent.change(screen.getByLabelText(he.arrivalTime.arrival), { target: { value: "" } });
    await user.click(screen.getByRole("button", { name: he.search.submit }));
    expect(await screen.findByRole("alert")).toHaveTextContent(he.search.invalidRange);
    expect(lotsSearch).not.toHaveBeenCalled();
    expect(searchListings).not.toHaveBeenCalled();
  });
});

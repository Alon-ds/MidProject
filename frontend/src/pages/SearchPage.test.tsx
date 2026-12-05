import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { he } from "../i18n/he";
import type { RecommendedLot } from "../api/services";
import type { Routine } from "../types";
import { SearchPage } from "./SearchPage";

const listRoutines = vi.fn();
const searchV2Spy = vi.fn();
const searchListings = vi.fn();
const drivingEta = vi.fn();

vi.mock("../api/services", () => ({
  routinesApi: {
    list: () => listRoutines(),
    create: vi.fn(),
    remove: vi.fn(),
  },
  lotsApi: {
    searchV2: (p: unknown) => searchV2Spy(p),
    drivingEta: (o: unknown, d: unknown, at: string) => drivingEta(o, d, at),
  },
  marketplaceApi: { searchListings: (p: unknown) => searchListings(p) },
}));
vi.mock("../components/Map", () => ({
  Map: () => <div data-testid="map" />,
  MARKER_COLORS: { AVAILABLE: "", LIMITED: "", FULL: "", UNKNOWN: "", PRIVATE: "" },
}));

const routine: Routine = {
  id: "r1",
  user_id: "u1",
  label: "עבודה",
  destination_lat: 32.0853,
  destination_lon: 34.7818,
  day_of_week: 0, // Sunday
  departure_time: "08:30",
  city: "tel_aviv",
};

/** Build a minimal RecommendedLot for use in mock returns. */
function makeRecommendedLot(id: string, overrides: Partial<RecommendedLot> = {}): RecommendedLot {
  return {
    lot_id: id,
    name: `Lot ${id}`,
    lat: 32.07,
    lon: 34.77,
    address: null,
    parking_arrival_at: null,
    destination_arrival_at: null,
    driving: { duration_seconds: null, status: "unavailable", provider: null },
    walking: { duration_seconds: null, status: "unavailable", provider: null },
    price: {
      total_agorot: null,
      status: "unavailable",
      billed_hours: null,
      capped_by_daily_maximum: false,
      unavailable_reason: "not verified",
    },
    availability: {
      tier: "AVAILABLE",
      source: "live",
      is_stale: false,
      freshness_minutes: 5,
      confidence: 1,
    },
    distance_m: 500,
    ranking: {
      score: 0.8,
      availability_score: 0.9,
      price_score: 0.5,
      drive_score: 0.5,
      walk_score: 0.5,
      distance_score: 0.9,
      reasons: [],
      missing: [],
      limitations: [],
    },
    ...overrides,
  };
}

function makeV2Response(recommendations: RecommendedLot[] = []) {
  return {
    recommendations,
    total_candidates: recommendations.length,
    shortlisted: recommendations.length,
    routing_active: false,
    generated_at: new Date().toISOString(),
    constraint_messages: [],
    degradation_messages: [],
  };
}

describe("SearchPage proactive suggestion", () => {
  beforeEach(() => {
    vi.useFakeTimers({ toFake: ["Date"] });
    vi.setSystemTime(new Date("2026-11-29T06:00:00Z")); // Sunday 08:00 Jerusalem
    listRoutines.mockReset().mockResolvedValue([routine]);
    searchV2Spy.mockReset().mockResolvedValue(makeV2Response());
    searchListings.mockReset().mockResolvedValue([]);
    drivingEta.mockReset().mockResolvedValue({ arrival_at: "2026-11-29T07:15:00Z", duration_seconds: 4500 });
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
    expect(card).toHaveTextContent("יוצא היום ב-08:30 לעבודה");
    await user.click(screen.getByRole("button", { name: he.search.suggestion.action }));
    await waitFor(() => expect(searchV2Spy).toHaveBeenCalledTimes(1));
    expect(searchV2Spy.mock.calls[0][0]).toMatchObject({
      destination: { lat: 32.0853, lon: 34.7818 },
      departure_at: "2026-11-29T06:30:00.000Z",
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

  it("passes the departure time as departure_at on a manual search", async () => {
    listRoutines.mockResolvedValue([]);
    const user = userEvent.setup();
    render(
      <MemoryRouter>
        <SearchPage />
      </MemoryRouter>,
    );
    await user.click(screen.getByRole("button", { name: he.search.submit }));
    await waitFor(() => expect(searchV2Spy).toHaveBeenCalled());
    expect(searchV2Spy.mock.calls[0][0].departure_at).toBe("2026-11-29T06:30:00.000Z"); // now + 30 min
  });

  it("adjusts exitAt when suggestion arrival would fall after the current exit time", async () => {
    listRoutines.mockResolvedValue([{ ...routine, departure_time: "11:00" }]);
    const user = userEvent.setup();
    render(<MemoryRouter><SearchPage /></MemoryRouter>);
    await screen.findByTestId("suggestion");
    await user.click(screen.getByRole("button", { name: he.search.suggestion.action }));
    await waitFor(() => expect(searchV2Spy).toHaveBeenCalledOnce());
    const { departure_at: arrival, exit_at: exit } = searchV2Spy.mock.calls[0][0] as {
      departure_at: string;
      exit_at: string;
    };
    expect(arrival).toBe("2026-11-29T09:00:00.000Z"); // 11:00 Jerusalem UTC
    const durationMs = new Date(exit).getTime() - new Date(arrival).getTime();
    expect(durationMs).toBeGreaterThanOrEqual(2 * 3600_000);
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("does not fire a concurrent search when busy", async () => {
    let resolveV2!: (v: unknown) => void;
    searchV2Spy.mockReturnValue(new Promise((r) => { resolveV2 = r; }));
    const user = userEvent.setup();
    render(<MemoryRouter><SearchPage /></MemoryRouter>);
    const card = await screen.findByTestId("suggestion");
    const actionBtn = within(card).getByRole("button", { name: he.search.suggestion.action });
    await user.click(screen.getByRole("button", { name: he.search.submit }));
    await waitFor(() => expect(searchV2Spy).toHaveBeenCalledOnce());
    await user.click(actionBtn);
    expect(searchV2Spy).toHaveBeenCalledOnce();
    resolveV2(makeV2Response());
  });
});

describe("SearchPage redesigned form", () => {
  beforeEach(() => {
    vi.useFakeTimers({ toFake: ["Date"] });
    vi.setSystemTime(new Date("2026-12-02T14:00:00Z"));
    listRoutines.mockReset().mockResolvedValue([]);
    searchV2Spy.mockReset().mockResolvedValue(makeV2Response());
    searchListings.mockReset().mockResolvedValue([]);
    drivingEta.mockReset();
  });
  afterEach(() => vi.useRealTimers());

  it("passes vehicle_type=car to the marketplace API", async () => {
    const user = userEvent.setup();
    render(<MemoryRouter><SearchPage /></MemoryRouter>);
    await user.click(screen.getByRole("button", { name: he.search.submit }));
    await waitFor(() => expect(searchListings).toHaveBeenCalled());
    expect(searchListings.mock.calls[0][0].vehicle_type).toBe("car");
  });

  it("shows error without calling API when exit time is before arrival time", async () => {
    const user = userEvent.setup();
    render(<MemoryRouter><SearchPage /></MemoryRouter>);
    const exitInput = screen.getByLabelText(new RegExp(he.arrivalTime.exit));
    await user.clear(exitInput);
    await user.type(exitInput, "2026-12-02T14:00");
    await user.click(screen.getByRole("button", { name: he.search.submit }));
    expect(await screen.findByRole("alert")).toHaveTextContent(new RegExp(he.search.exitTimeBeforeArrival.slice(0, 10)));
    expect(searchV2Spy).not.toHaveBeenCalled();
  });

  it("shows recommended lot cards for V2 public lot results", async () => {
    const recs = Array.from({ length: 3 }, (_, i) => makeRecommendedLot(`lot${i}`));
    searchV2Spy.mockResolvedValue(makeV2Response(recs));
    const user = userEvent.setup();
    render(<MemoryRouter><SearchPage /></MemoryRouter>);
    await user.click(screen.getByRole("button", { name: he.search.submit }));
    await waitFor(() => expect(screen.getAllByTestId("recommended-lot-card")).toHaveLength(3));
  });

  it("does not render or warn about private listings when searching public parking", async () => {
    const user = userEvent.setup();
    render(<MemoryRouter><SearchPage /></MemoryRouter>);
    await user.click(screen.getByRole("radio", { name: he.parkingKind.public }));
    await user.click(screen.getByRole("button", { name: he.search.submit }));
    await waitFor(() => expect(searchV2Spy).toHaveBeenCalledOnce());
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
    expect(searchV2Spy).not.toHaveBeenCalled();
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
    expect(searchV2Spy).not.toHaveBeenCalled();
    expect(searchListings).not.toHaveBeenCalled();
  });

  it.each(["public", "private"] as const)("reports total failure when the only requested source fails: %s", async (kind) => {
    const user = userEvent.setup();
    searchV2Spy.mockRejectedValue(new Error("offline"));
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
    expect(searchV2Spy).not.toHaveBeenCalled();
    expect(searchListings).not.toHaveBeenCalled();
  });

  it("fills arrival from a traffic route and allows a manual override", async () => {
    listRoutines.mockResolvedValue([]);
    drivingEta.mockResolvedValue({ arrival_at: "2026-12-02T15:15:00Z", duration_seconds: 2700 });
    const user = userEvent.setup();
    const original = navigator.geolocation;
    const getCurrentPosition = vi.fn((success: PositionCallback) => success({
      coords: { latitude: 31.9, longitude: 34.8 },
    } as GeolocationPosition));
    Object.defineProperty(navigator, "geolocation", {
      configurable: true,
      value: { getCurrentPosition },
    });
    try {
      render(<MemoryRouter><SearchPage /></MemoryRouter>);
      await user.click(screen.getByRole("button", { name: he.search.calculateArrival }));
      await waitFor(() => expect(drivingEta).toHaveBeenCalled());
      expect(getCurrentPosition).toHaveBeenCalledWith(expect.any(Function), expect.any(Function), expect.objectContaining({ maximumAge: 0 }));
      expect(drivingEta.mock.calls[0][2]).toBe("2026-12-02T14:30:00.000Z");
      const arrival = screen.getByLabelText(he.arrivalTime.arrival);
      await waitFor(() => expect(arrival).toHaveValue("2026-12-02T17:15"));
      await user.clear(arrival);
      await user.type(arrival, "2026-12-02T18:00");
      expect(arrival).toHaveValue("2026-12-02T18:00");
      await user.click(screen.getByRole("button", { name: he.search.calculateArrival }));
      await waitFor(() => expect(drivingEta).toHaveBeenCalledTimes(2));
      expect(getCurrentPosition).toHaveBeenCalledTimes(2);
      expect(arrival).toHaveValue("2026-12-02T18:00");
    } finally {
      Object.defineProperty(navigator, "geolocation", { configurable: true, value: original });
    }
  });

  it("does not request a route when current location is denied", async () => {
    listRoutines.mockResolvedValue([]);
    const original = navigator.geolocation;
    const getCurrentPosition = vi.fn((_success: PositionCallback, error: PositionErrorCallback) =>
      error({ code: 1, message: "Permission denied" } as GeolocationPositionError));
    Object.defineProperty(navigator, "geolocation", {
      configurable: true,
      value: { getCurrentPosition },
    });
    try {
      render(<MemoryRouter><SearchPage /></MemoryRouter>);
      await userEvent.setup().click(screen.getByRole("button", { name: he.search.calculateArrival }));
      expect(await screen.findByRole("status")).toHaveTextContent(he.search.locationUnavailable);
      expect(getCurrentPosition).toHaveBeenCalledTimes(1);
      expect(drivingEta).not.toHaveBeenCalled();
    } finally {
      Object.defineProperty(navigator, "geolocation", { configurable: true, value: original });
    }
  });
});

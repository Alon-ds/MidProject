import { render, screen } from "@testing-library/react";
import { he } from "../i18n/he";
import type { Lot, LotStatus } from "../types";
import { LotCard, statusLabel } from "./LotCard";

const lot: Lot = {
  id: "l1",
  name: "\u05d7\u05e0\u05d9\u05d5\u05df \u05d4\u05d1\u05d9\u05de\u05d4",
  lat: 32.07,
  lon: 34.77,
  city: "tel_aviv",
  status: "AVAILABLE",
  source: "live",
  freshness_minutes: 3,
  is_stale: false,
  tariff_day: 12,
  tariff_night: 5,
  confidence: 0.9,
  distance_m: 150,
  score: 0.8,
};

describe("LotCard", () => {
  it("shows a prominent stale-data warning when is_stale", () => {
    render(<LotCard lot={{ ...lot, is_stale: true, freshness_minutes: 42 }} />);
    expect(screen.getByRole("alert")).toHaveTextContent(he.lot.stale);
    expect(screen.getByRole("alert")).toHaveTextContent("42");
  });

  it("shows no warning for fresh data", () => {
    render(<LotCard lot={lot} />);
    expect(screen.queryByText(he.lot.stale)).not.toBeInTheDocument();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("shows the camera count of free spots for a gate-camera lot", () => {
    render(<LotCard lot={{ ...lot, capacity: 100, free_spots: 99 }} />);
    expect(screen.getByTestId("free-spots")).toHaveTextContent(he.lot.freeSpotsValue(99, 100));
  });

  it("shows no count for lots without a camera", () => {
    render(<LotCard lot={lot} />);
    expect(screen.queryByTestId("free-spots")).not.toBeInTheDocument();
  });

  it("shows GIS details even when the lot has no occupancy data", () => {
    render(<LotCard lot={{
      ...lot, source: "none", address: "12 Market St", capacity: 240,
      opening_hours: "Sun-Thu 07:00-22:00", tariff_notes: "Residents pay half.",
    }} />);
    expect(screen.getByText(he.lot.address).nextElementSibling).toHaveTextContent("12 Market St");
    expect(screen.getByText(he.lot.capacity).nextElementSibling).toHaveTextContent("240");
    expect(screen.getByText(he.lot.openingHours).nextElementSibling).toHaveTextContent("Sun-Thu 07:00-22:00");
    expect(screen.getByText(he.lot.tariffNotes).nextElementSibling).toHaveTextContent("Residents pay half.");
    expect(screen.queryByTestId("free-spots")).not.toBeInTheDocument();
  });

  it("shows the original tariff wording for each period even when a number is available", () => {
    const rates = {
      tariff_day_text: "First hour free\nthen 12 per hour",
      tariff_night_text: "5 per entry after 19:00",
      tariff_daily_text: "Maximum 40 on weekdays only",
    };
    render(<LotCard lot={{ ...lot, tariff_daily: 40, ...rates }} />);
    expect(screen.getByText(he.lot.tariffDay).nextElementSibling?.textContent).toBe(rates.tariff_day_text);
    expect(screen.getByText(he.lot.tariffNight).nextElementSibling?.textContent).toBe(rates.tariff_night_text);
    expect(screen.getByText(he.lot.tariffDaily).nextElementSibling?.textContent).toBe(rates.tariff_daily_text);
  });

  it("falls back to numeric rates by period and keeps zero prices", () => {
    render(<LotCard lot={{
      ...lot, tariff_day: 0, tariff_day_text: "  ", tariff_night_text: null, tariff_daily: 35,
    }} />);
    expect(screen.getByText(he.lot.tariffDay).nextElementSibling?.textContent).toBe(`${he.common.shekel}0 ${he.lot.perHour}`);
    expect(screen.getByText(he.lot.tariffNight).nextElementSibling?.textContent).toBe(`${he.common.shekel}5 ${he.lot.perHour}`);
    expect(screen.getByText(he.lot.tariffDaily).nextElementSibling?.textContent).toBe(`${he.common.shekel}35`);
  });

  it("omits unavailable GIS details and retains the missing day and night tariff labels", () => {
    render(<LotCard lot={{
      ...lot, tariff_day: null, tariff_night: null, address: "  ", capacity: null,
      tariff_daily_text: "", opening_hours: null,
    }} />);
    expect(screen.getAllByText(he.lot.noTariff)).toHaveLength(2);
    for (const label of [he.lot.address, he.lot.capacity, he.lot.tariffDaily, he.lot.openingHours, he.lot.tariffNotes]) {
      expect(screen.queryByText(label)).not.toBeInTheDocument();
    }
  });

  it("labels forecast data as a forecast", () => {
    render(<LotCard lot={{ ...lot, source: "forecast", freshness_minutes: null }} />);
    expect(screen.getByText(he.lot.forecast)).toBeInTheDocument();
  });

  it("labels bundled sample data as demo data, not live", () => {
    render(<LotCard lot={{ ...lot, source: "sample" }} />);
    expect(screen.getByText(he.lot.sample)).toBeInTheDocument();
    expect(screen.queryByText(new RegExp(he.lot.live))).not.toBeInTheDocument();
  });

  it("links to Google Maps directions", () => {
    render(<LotCard lot={lot} />);
    expect(screen.getByRole("link", { name: he.common.navigate })).toHaveAttribute(
      "href",
      "https://www.google.com/maps/dir/?api=1&destination=32.07,34.77",
    );
  });
});

describe("statusLabel", () => {
  it.each<[LotStatus, string]>([
    ["AVAILABLE", "\u05e4\u05e0\u05d5\u05d9"],
    ["LIMITED", "\u05de\u05e7\u05d5\u05de\u05d5\u05ea \u05de\u05d5\u05e2\u05d8\u05d9\u05dd"],
    ["FULL", "\u05de\u05dc\u05d0"],
    ["CLOSED", "\u05e1\u05d2\u05d5\u05e8"],
    ["UNKNOWN", "\u05dc\u05d0 \u05d9\u05d3\u05d5\u05e2"],
  ])("maps %s to Hebrew", (status, label) => {
    expect(statusLabel(status)).toBe(label);
  });
});

import { render, screen } from "@testing-library/react";
import { he } from "../i18n/he";
import type { Lot, LotStatus } from "../types";
import { LotCard, statusLabel } from "./LotCard";

const lot: Lot = {
  id: "l1",
  name: "חניון הבימה",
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
    ["AVAILABLE", "פנוי"],
    ["LIMITED", "מקומות מועטים"],
    ["FULL", "מלא"],
    ["CLOSED", "סגור"],
    ["UNKNOWN", "לא ידוע"],
  ])("maps %s to Hebrew", (status, label) => {
    expect(statusLabel(status)).toBe(label);
  });
});

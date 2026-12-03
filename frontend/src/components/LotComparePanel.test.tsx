import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { he } from "../i18n/he";
import type { RecommendedLot } from "../api/services";
import { LotComparePanel } from "./LotComparePanel";

const baseLot: RecommendedLot = {
  lot_id: "lot1",
  name: "Lot A",
  lat: 32.07,
  lon: 34.77,
  address: "Street 1",
  distance_m: 500,
  availability: { tier: "AVAILABLE", is_stale: false, freshness_minutes: 2, source: "live" },
  driving: { status: "exact", duration_seconds: 300 },
  walking: { status: "exact", duration_seconds: 600 },
  price: { status: "exact", total_agorot: 1500 },
  parking_arrival_at: "2026-12-03T10:00:00Z",
  destination_arrival_at: "2026-12-03T10:10:00Z",
  ranking: { score: 90, reasons: [], limitations: [] },
};

const lot2: RecommendedLot = {
  ...baseLot,
  lot_id: "lot2",
  name: "Lot B",
  distance_m: 800,
  price: { status: "exact", total_agorot: 2000 },
};

describe("LotComparePanel", () => {
  it("returns null with fewer than 2 lots", () => {
    const { container } = render(<LotComparePanel lots={[baseLot]} onClose={vi.fn()} />);
    expect(container.innerHTML).toBe("");
  });

  it("renders comparison table with lot names and metrics", () => {
    render(<LotComparePanel lots={[baseLot, lot2]} onClose={vi.fn()} />);
    expect(screen.getByText("Lot A")).toBeInTheDocument();
    expect(screen.getByText("Lot B")).toBeInTheDocument();
    expect(screen.getByText(he.lot.drivingDuration)).toBeInTheDocument();
    expect(screen.getByText(he.lot.totalCost)).toBeInTheDocument();
  });

  it("calls onClose when clear button is clicked", async () => {
    const onClose = vi.fn();
    const user = userEvent.setup();
    render(<LotComparePanel lots={[baseLot, lot2]} onClose={onClose} />);
    await user.click(screen.getByRole("button", { name: he.lot.clearCompare }));
    expect(onClose).toHaveBeenCalledTimes(1);
  });
});

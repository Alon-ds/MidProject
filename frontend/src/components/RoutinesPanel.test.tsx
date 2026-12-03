import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { he } from "../i18n/he";
import type { Routine } from "../types";
import { RoutinesPanel } from "./RoutinesPanel";

const create = vi.fn();
const remove = vi.fn();
const update = vi.fn();
vi.mock("../api/services", () => ({
  routinesApi: {
    create: (b: unknown) => create(b),
    remove: (id: string) => remove(id),
    update: (id: string, b: unknown) => update(id, b),
  },
}));

const existing: Routine = {
  id: "r1",
  user_id: "u1",
  label: "עבודה",
  destination_lat: 32.0853,
  destination_lon: 34.7818,
  day_of_week: 0,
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

describe("RoutinesPanel", () => {
  beforeEach(() => {
    create.mockReset();
    remove.mockReset().mockResolvedValue(undefined);
    update.mockReset();
  });

  it("adds a routine with multiple days selected", async () => {
    create.mockImplementation(async (b) => ({ ...existing, ...b, id: "r2" }));
    const onChange = vi.fn();
    const user = userEvent.setup();
    render(<RoutinesPanel routines={[existing]} onChange={onChange} picked={null} />);
    // Check Wednesday (day 4) in the add form
    const wedCheckboxes = screen.getAllByLabelText(he.routines.daysShort[4]);
    // The last checkbox is in the add form
    await user.click(wedCheckboxes[wedCheckboxes.length - 1]);
    await user.click(screen.getByRole("button", { name: he.routines.add }));
    expect(create).toHaveBeenCalledWith(
      expect.objectContaining({ days_of_week: [4], day_of_week: 4, departure_time: "08:30" }),
    );
    expect(onChange).toHaveBeenCalledWith([existing, expect.objectContaining({ id: "r2" })]);
  });

  it("deletes a routine after inline confirmation", async () => {
    const onChange = vi.fn();
    const user = userEvent.setup();
    render(<RoutinesPanel routines={[existing]} onChange={onChange} picked={null} />);
    await user.click(screen.getByRole("button", { name: he.routines.remove }));
    await user.click(screen.getByRole("button", { name: he.routines.confirmDelete }));
    expect(remove).toHaveBeenCalledWith("r1");
    expect(onChange).toHaveBeenCalledWith([]);
  });

  it("toggles enabled state via server update", async () => {
    update.mockImplementation(async (id, b) => ({ ...existing, id, ...b }));
    const onChange = vi.fn();
    const user = userEvent.setup();
    render(<RoutinesPanel routines={[existing]} onChange={onChange} picked={null} />);
    await user.click(screen.getByRole("button", { name: he.routines.disable }));
    expect(update).toHaveBeenCalledWith("r1", expect.objectContaining({ enabled: false }));
    expect(onChange).toHaveBeenCalled();
  });

  it("disabled routine renders with disabled badge", () => {
    const disabled: Routine = { ...existing, enabled: false };
    render(<RoutinesPanel routines={[disabled]} onChange={vi.fn()} picked={null} />);
    expect(screen.getByText(he.routines.disabled)).toBeTruthy();
    expect(screen.getByRole("button", { name: he.routines.enable })).toBeTruthy();
  });

  it("duplicates a routine via create API", async () => {
    create.mockImplementation(async (b) => ({ ...existing, ...b, id: "r-dup" }));
    const onChange = vi.fn();
    const user = userEvent.setup();
    render(<RoutinesPanel routines={[existing]} onChange={onChange} picked={null} />);
    await user.click(screen.getByRole("button", { name: he.routines.duplicate }));
    expect(create).toHaveBeenCalledWith(
      expect.objectContaining({
        destination_lat: existing.destination_lat,
        destination_lon: existing.destination_lon,
      }),
    );
    expect(onChange).toHaveBeenCalledWith([existing, expect.objectContaining({ id: "r-dup" })]);
  });

  it("opens edit form when edit button is clicked", async () => {
    const user = userEvent.setup();
    render(<RoutinesPanel routines={[existing]} onChange={vi.fn()} picked={null} />);
    await user.click(screen.getByRole("button", { name: he.routines.edit }));
    expect(screen.getByRole("form", { name: he.routines.edit })).toBeInTheDocument();
  });

  it("shows empty state when no routines exist", () => {
    render(<RoutinesPanel routines={[]} onChange={vi.fn()} picked={null} />);
    expect(screen.getByText(he.routines.none)).toBeInTheDocument();
  });
});

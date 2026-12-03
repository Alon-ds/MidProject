import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { he } from "../i18n/he";
import type { Routine } from "../types";
import { RoutinesPanel } from "./RoutinesPanel";

const create = vi.fn();
const remove = vi.fn();
vi.mock("../api/services", () => ({
  routinesApi: { create: (b: unknown) => create(b), remove: (id: string) => remove(id) },
}));

const existing: Routine = {
  id: "r1",
  user_id: "u1",
  label: "\u05e2\u05d1\u05d5\u05d3\u05d4",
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
  });

  it("adds a routine from the places list", async () => {
    create.mockImplementation(async (b) => ({ ...existing, ...b, id: "r2" }));
    const onChange = vi.fn();
    const user = userEvent.setup();
    render(<RoutinesPanel routines={[existing]} onChange={onChange} picked={null} />);
    await user.selectOptions(screen.getByLabelText(he.routines.day), "3");
    await user.click(screen.getByRole("button", { name: he.routines.add }));
    expect(create).toHaveBeenCalledWith(
      expect.objectContaining({ day_of_week: 3, departure_time: "08:30", destination_lat: 32.0777 }),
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
});

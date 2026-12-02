import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { VehicleTypeSelect } from "./VehicleTypeSelect";

describe("VehicleTypeSelect", () => {
  it("renders four vehicle buttons with emoji", () => {
    render(<VehicleTypeSelect value="car" onChange={vi.fn()} />);
    expect(screen.getByRole("button", { name: /\u{1F697}/u })).toBeInTheDocument(); // 🚗
    expect(screen.getByRole("button", { name: /\u{1F3CD}/u })).toBeInTheDocument(); // 🏍️
    expect(screen.getByRole("button", { name: /\u{1F699}/u })).toBeInTheDocument(); // 🚙
    expect(screen.getByRole("button", { name: /\u{1F69A}/u })).toBeInTheDocument(); // 🚚
  });

  it("highlights the selected vehicle type", () => {
    render(<VehicleTypeSelect value="motorcycle" onChange={vi.fn()} />);
    const btn = screen.getByRole("button", { name: /\u{1F3CD}/u });
    expect(btn).toHaveAttribute("aria-pressed", "true");
  });

  it("calls onChange with the correct type on click", async () => {
    const user = userEvent.setup();
    const onChange = vi.fn();
    render(<VehicleTypeSelect value="car" onChange={onChange} />);
    await user.click(screen.getByRole("button", { name: /\u{1F69A}/u })); // truck
    expect(onChange).toHaveBeenCalledWith("truck");
  });
});

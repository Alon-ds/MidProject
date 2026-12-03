import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { AddressInput } from "./AddressInput";

// Hebrew test strings are written as Unicode escapes (repo rule: English-only source).
const DIZN = "\u05d3\u05d9\u05d6\u05e0"; // substring of the Dizengoff name
const DIZENGOFF_NAME = "\u05db\u05d9\u05db\u05e8 \u05d3\u05d9\u05d6\u05e0\u05d2\u05d5\u05e3"; // "Dizengoff Circle"
const DIZENGOFF_RE = /\u05d3\u05d9\u05d6\u05e0\u05d2\u05d5\u05e3/;

describe("AddressInput", () => {
  it("shows dropdown suggestions when the user types a known place substring", async () => {
    const user = userEvent.setup();
    render(<AddressInput value="" onChange={vi.fn()} />);
    await user.type(screen.getByRole("combobox"), DIZN);
    expect(screen.getByText(DIZENGOFF_RE)).toBeInTheDocument();
  });

  it("calls onChange with coords when a suggestion is selected", async () => {
    const user = userEvent.setup();
    const onChange = vi.fn();
    render(<AddressInput value="" onChange={onChange} />);
    await user.type(screen.getByRole("combobox"), DIZN);
    await user.click(screen.getByText(DIZENGOFF_RE));
    expect(onChange).toHaveBeenLastCalledWith(DIZENGOFF_NAME, { lat: 32.0777, lon: 34.7745 });
  });

  it("selects the active suggestion with keyboard navigation", async () => {
    const user = userEvent.setup();
    const onChange = vi.fn();
    render(<AddressInput value="" onChange={onChange} />);
    const input = screen.getByRole("combobox");
    await user.type(input, DIZN);
    await user.keyboard("{ArrowDown}{Enter}");
    expect(onChange).toHaveBeenLastCalledWith(DIZENGOFF_NAME, { lat: 32.0777, lon: 34.7745 });
  });

  it("calls onChange with null coords when the user clears the field", async () => {
    const user = userEvent.setup();
    const onChange = vi.fn();
    render(<AddressInput value={DIZENGOFF_NAME} onChange={onChange} />);
    await user.clear(screen.getByRole("combobox"));
    expect(onChange).toHaveBeenLastCalledWith("", null);
  });
});

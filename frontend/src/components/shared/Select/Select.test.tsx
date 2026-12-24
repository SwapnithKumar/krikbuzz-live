import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { Select } from "./Select";

const OPTIONS = [
  { value: "ALL", label: "All batters" },
  { value: "vk", label: "V. Kohli" },
  { value: "rs", label: "R. Sharma" },
];

describe("Select", () => {
  it("opens anchored listbox on click, selects an option, and closes", async () => {
    const user = userEvent.setup();
    const onChange = vi.fn();
    render(<Select ariaLabel="Filter by batter" value="ALL" options={OPTIONS} onChange={onChange} />);

    const trigger = screen.getByRole("combobox", { name: "Filter by batter" });
    expect(trigger).toHaveAttribute("aria-expanded", "false");

    await user.click(trigger);
    expect(trigger).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByRole("listbox")).toBeInTheDocument();

    await user.click(screen.getByRole("option", { name: "V. Kohli" }));
    expect(onChange).toHaveBeenCalledWith("vk");
    expect(screen.queryByRole("listbox")).not.toBeInTheDocument();
  });

  it("supports keyboard navigation and closes on Escape or outside click", async () => {
    const user = userEvent.setup();
    const onChange = vi.fn();
    render(
      <div>
        <button type="button">Outside</button>
        <Select ariaLabel="Theme" value="ALL" options={OPTIONS} onChange={onChange} />
      </div>,
    );

    const trigger = screen.getByRole("combobox", { name: "Theme" });
    trigger.focus();
    await user.keyboard("{ArrowDown}{ArrowDown}{Enter}");
    expect(onChange).toHaveBeenCalledWith("vk");
    expect(screen.queryByRole("listbox")).not.toBeInTheDocument();

    await user.click(trigger);
    expect(screen.getByRole("listbox")).toBeInTheDocument();
    await user.keyboard("{Escape}");
    expect(screen.queryByRole("listbox")).not.toBeInTheDocument();

    await user.click(trigger);
    expect(screen.getByRole("listbox")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Outside" }));
    expect(screen.queryByRole("listbox")).not.toBeInTheDocument();
  });
});

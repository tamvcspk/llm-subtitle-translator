import { MantineProvider } from "@mantine/core";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { SubTabs } from "./SubTabs";

const TABS = [
  { value: "list", label: "List" },
  { value: "relations", label: "Relations" },
] as const;

function show(onChange = vi.fn()) {
  render(
    <MantineProvider>
      <SubTabs label="View" value="list" tabs={TABS} onChange={onChange} />
    </MantineProvider>,
  );
  return onChange;
}

describe("SubTabs", () => {
  it("is a named tab list with every tab and the chosen one selected", () => {
    show();
    expect(screen.getByRole("tablist", { name: "View" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "List" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByRole("tab", { name: "Relations" })).toHaveAttribute("aria-selected", "false");
  });

  it("says which tab was tapped, and nothing for the one already chosen", async () => {
    const onChange = show();
    await userEvent.click(screen.getByRole("tab", { name: "List" }));
    expect(onChange).not.toHaveBeenCalled();
    await userEvent.click(screen.getByRole("tab", { name: "Relations" }));
    expect(onChange).toHaveBeenCalledWith("relations");
  });
});

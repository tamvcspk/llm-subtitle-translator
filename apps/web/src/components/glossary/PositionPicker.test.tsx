import { MantineProvider } from "@mantine/core";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { minuteOptions } from "../../lib/unit";
import { PositionPicker } from "./PositionPicker";

const show = (value: string, onChange = vi.fn(), episodes = ["S01E01", "S01E02"]) => {
  render(
    <MantineProvider>
      <PositionPicker label="From" value={value} episodes={episodes} onChange={onChange} />
    </MantineProvider>,
  );
  return onChange;
};

describe("picking a place in the story", () => {
  it("writes the episode, then the minute in it", async () => {
    const onChange = show("S01E02");
    await userEvent.selectOptions(screen.getByRole("combobox", { name: "From, time" }), "00:32:00");
    expect(onChange).toHaveBeenCalledWith("S01E02 00:32:00");
  });

  it("keeps a stored time with seconds, and an episode the list lost", () => {
    show("S09E01 00:32:10");
    expect(screen.getByRole("combobox", { name: "From" })).toHaveValue("S09E01");
    expect(screen.getByRole("combobox", { name: "From, time" })).toHaveValue("00:32:10");
  });

  it("is a text box while there is no episode list", () => {
    show("S01E01", vi.fn(), []);
    expect(screen.getByRole("textbox", { name: "From" })).toHaveValue("S01E01");
  });

  it("offers whole minutes up to the end", () => {
    expect(minuteOptions(90_000).map((minute) => minute.value)).toEqual(["00:00:00", "00:01:00", "00:02:00"]);
    expect(minuteOptions(3_600_000).at(-1)).toEqual({ value: "01:00:00", label: "1:00:00" });
  });
});

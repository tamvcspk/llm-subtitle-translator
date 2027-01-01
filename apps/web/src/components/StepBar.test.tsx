import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { progressRow } from "../test/fixtures";
import { sent, serve, show } from "../test/render";
import { base, cue, cues, episode } from "../test/unit-fixtures";

const routes = (row: ReturnType<typeof progressRow>, extra: Parameters<typeof serve>[0] = {}) => ({
  ...base,
  "/api/units/7": { body: episode() },
  "/api/units/7/cues?lang=vi&offset=0&limit=50": { body: cues([cue(1)]) },
  "/api/units/7/progress?lang=vi": { body: { row } },
  ...extra,
});

afterEach(() => {
  vi.unstubAllGlobals();
  localStorage.clear();
});

describe("the step bar of an episode", () => {
  it("draws only the steps asked for and stops the whole request", async () => {
    const row = progressRow({
      steps: [{ id: "translate", state: "active" }, { id: "watch", state: "todo" }], progress_done: 3, progress_total: 9,
    });
    serve(routes(row, { "/api/units/7/stop": { body: { ok: true, stopped: 1 } } }));
    show("/unit/7/subtitles");
    const bar = await screen.findByLabelText("Progress");
    expect(within(bar).getByText("Translating · 3 of 9 lines")).toBeInTheDocument();
    expect(within(bar).queryByText("Your review")).not.toBeInTheDocument();
    await userEvent.click(within(bar).getByRole("button", { name: "Stop" }));
    await waitFor(() => expect(sent("/api/units/7/stop")).toEqual([{ lang: "vi" }]));
  });

  it("offers no second Stop while one is on its way", async () => {
    serve(routes(progressRow({ stopping: true })));
    show("/unit/7/subtitles");
    const bar = await screen.findByLabelText("Progress");
    expect(within(bar).queryByRole("button", { name: "Stop" })).not.toBeInTheDocument();
  });

  it("is gone for good once a finished one is closed", async () => {
    serve(routes(progressRow({ group: "finished", stage: "watch", version: 2, steps: [{ id: "watch", state: "done" }] })));
    show("/unit/7/subtitles");
    await userEvent.click(await screen.findByRole("button", { name: "Close progress" }));
    expect(screen.queryByLabelText("Progress")).not.toBeInTheDocument();
    expect(localStorage.getItem("progress-seen")).toContain("7:vi:2");
  });
});

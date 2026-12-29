import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { sent, serve, show } from "../../test/render";
import { base, cue, cues, episode } from "../../test/unit-fixtures";

const media = (state: string) => ({ state, reason: "", bytes: 0, duration: 10, job_id: "" });
const watch = (flags: unknown[] = []) => ({ lang: "vi", speakers: ["Hal", "S2"], voices: ["S1", "S2"], flags });

const routes = (state = "ready", extra: Parameters<typeof serve>[0] = {}) => ({
  ...base,
  "/api/units/7": { body: episode() },
  "/api/units/7/media": { body: media(state) },
  "/api/units/7/cues?lang=vi&offset=0&limit=5000": { body: cues([cue(1), cue(2)]) },
  "/api/units/7/watch?lang=vi": { body: watch() },
  ...extra,
});

afterEach(() => vi.unstubAllGlobals());

describe("Watch", () => {
  it("flags the line being said and takes a reason", async () => {
    serve(
      routes("ready", {
        "/api/units/7/flags/2": (body) => ({ body: watch([{ n: 2, reason: String(body?.reason ?? "") }]) }),
      }),
    );
    show("/unit/7/watch");
    const player = await screen.findByLabelText("Episode video");
    Object.defineProperty(player, "currentTime", { configurable: true, writable: true, value: 2.1 });
    fireEvent.timeUpdate(player);
    expect(screen.getByLabelText("Subtitle")).toHaveTextContent("Target line 2");
    await userEvent.click(screen.getByRole("button", { name: "Flag line" }));
    const why = await screen.findByRole("group", { name: "Why line 2" });
    await userEvent.click(within(why).getByText("Timing"));
    await waitFor(() => expect(sent("/api/units/7/flags/2")).toEqual([{ lang: "vi", reason: "" }, { lang: "vi", reason: "timing" }]));
    expect(screen.getByText("1 flagged")).toBeInTheDocument();
  });

  it("shows who speaks and repeats a line that is tapped", async () => {
    serve(routes());
    show("/unit/7/watch");
    const second = await screen.findByRole("button", { name: "Line 2" });
    expect(within(second).getByText("? voice")).toBeInTheDocument();
    await userEvent.click(second);
    expect(within(second).getByText("repeating")).toBeInTheDocument();
  });

  it("offers to make the video when there is none", async () => {
    serve(routes("absent"));
    show("/unit/7/watch");
    expect(await screen.findByRole("button", { name: "Prepare video" })).toBeInTheDocument();
    expect(screen.queryByLabelText("Episode video")).not.toBeInTheDocument();
  });
});

import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { sent, serve, show, type Replier } from "../../test/render";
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
    await userEvent.click(within(why).getByRole("button", { name: "Timing" }));
    await waitFor(() => expect(sent("/api/units/7/flags/2")).toEqual([{ lang: "vi", reason: "" }, { lang: "vi", reason: "timing" }]));
    expect(screen.getByText("1 flagged")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Unflag line" })).toHaveAttribute("aria-pressed", "true");
  });

  it("moves a flag pressed too late to the line before, and takes it off with the same button", async () => {
    const flags = new Map<number, string>();
    const set = (n: number): Replier => (body, method) => {
      if (method === "DELETE") flags.delete(n);
      else flags.set(n, String(body?.reason ?? ""));
      return { body: watch([...flags].map(([cueN, reason]) => ({ n: cueN, reason }))) };
    };
    serve(routes("ready", { "/api/units/7/flags/1": set(1), "/api/units/7/flags/2": set(2), "/api/units/7/flags/1?lang=vi": set(1), "/api/units/7/flags/2?lang=vi": set(2) }));
    show("/unit/7/watch");
    const player = await screen.findByLabelText<HTMLVideoElement>("Episode video");
    Object.defineProperty(player, "currentTime", { configurable: true, writable: true, value: 2.1 });
    fireEvent.timeUpdate(player);
    fireEvent.keyDown(window, { key: "m" });
    await screen.findByRole("group", { name: "Why line 2" });
    await screen.findByText("1 flagged");
    await userEvent.click(screen.getByRole("button", { name: "Previous line instead" }));
    await screen.findByRole("group", { name: "Why line 1" });
    await waitFor(() => expect([...flags.keys()]).toEqual([1]));
    player.currentTime = 1.2;
    fireEvent.timeUpdate(player);
    await userEvent.click(await screen.findByRole("button", { name: "Unflag line" }));
    await waitFor(() => expect(flags.size).toBe(0));
  });

  it("shows who speaks and goes to a line that is tapped", async () => {
    serve(routes());
    show("/unit/7/watch");
    const second = await screen.findByRole("button", { name: "Line 2" });
    expect(within(second).getByText("? voice")).toBeInTheDocument();
    await userEvent.click(second);
    expect(second).toHaveAttribute("aria-current", "true");
  });

  it("stops at the end of a line by default, plays the next line on Next, and repeats only when asked", async () => {
    serve(routes());
    show("/unit/7/watch");
    const player = await screen.findByLabelText<HTMLVideoElement>("Episode video");
    let paused = true;
    Object.defineProperty(player, "currentTime", { configurable: true, writable: true, value: 1.1 });
    Object.defineProperty(player, "paused", { configurable: true, get: () => paused });
    const pause = vi.spyOn(player, "pause").mockImplementation(() => {
      paused = true;
    });
    const play = () => {
      paused = false;
      fireEvent.play(player);
    };
    const asked = vi.spyOn(player, "play").mockImplementation(() => {
      play();
      return Promise.resolve();
    });
    const tick = (seconds: number) => {
      player.currentTime = seconds;
      fireEvent.timeUpdate(player);
    };
    expect(screen.getByRole("button", { name: "Line" })).toHaveAttribute("aria-pressed", "true");

    play();
    expect(player.currentTime).toBe(cue(1).start_ms / 1000);
    tick(cue(1).end_ms / 1000 + 0.2);
    expect(pause).toHaveBeenCalledTimes(1);
    expect(player.currentTime).toBe(cue(1).end_ms / 1000);

    await userEvent.click(screen.getByRole("button", { name: "Next line" }));
    expect(player.currentTime).toBe(cue(2).start_ms / 1000);
    expect(asked).toHaveBeenCalledTimes(1);
    expect(paused).toBe(false);
    expect(screen.getByLabelText("Subtitle")).toHaveTextContent("Target line 2");
    tick(cue(2).end_ms / 1000);
    expect(paused).toBe(true);

    // Line 2 has ended: asking to repeat it takes that line, not the one after.
    player.currentTime = cue(2).end_ms / 1000;
    await userEvent.click(screen.getByRole("button", { name: "Repeat" }));
    play();
    expect(player.currentTime).toBe(cue(2).start_ms / 1000);
    tick(cue(2).end_ms / 1000);
    expect(player.currentTime).toBe(cue(2).start_ms / 1000);
    expect(paused).toBe(false);
  });

  it("offers to make the video when there is none", async () => {
    serve(routes("absent"));
    show("/unit/7/watch");
    expect(await screen.findByRole("button", { name: "Prepare video" })).toBeInTheDocument();
    expect(screen.queryByLabelText("Episode video")).not.toBeInTheDocument();
  });
});

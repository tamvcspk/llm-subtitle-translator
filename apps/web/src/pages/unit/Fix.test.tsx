import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { linesBetween, listenerOf } from "../../lib/player";
import { sent, serve, show } from "../../test/render";
import { base, cue, cues, episode } from "../../test/unit-fixtures";
import { moved } from "./FixTools";

const rows = [cue(1), cue(2, { locked: true }), cue(3)];
const watch = { lang: "vi", speakers: ["Hal", "Reese", "Hal"], voices: ["S1", "S2", "S1"], flags: [{ n: 3, reason: "address" }] };
const routes = (extra: Parameters<typeof serve>[0] = {}) => ({
  ...base,
  "/api/units/7": { body: episode() },
  "/api/units/7/media": { body: { state: "ready", reason: "", bytes: 0, duration: 10, job_id: "" } },
  "/api/units/7/cues?lang=vi&offset=0&limit=50": { body: cues(rows) },
  "/api/units/7/cues?lang=vi&offset=0&limit=5000": { body: cues(rows) },
  "/api/units/7/watch?lang=vi": { body: watch },
  "/api/units/7/corrections": { body: { ok: true, scope: "episode", ids: [1], version: 4, warnings: [] } },
  ...extra,
});

const edit = async (n: number) => {
  await userEvent.click(await screen.findByRole("button", { name: "Edit" }));
  await userEvent.click(screen.getByRole("button", { name: `Edit cue ${n}` }));
};

afterEach(() => vi.unstubAllGlobals());

describe("Fixing on the player", () => {
  it("keeps the end after the start", () => {
    expect(moved({ start: 1000, end: 1800 }, "start", 2500)).toEqual({ start: 2500, end: 2600 });
    expect(moved({ start: 1000, end: 1800 }, "end", 500)).toEqual({ start: 400, end: 500 });
    expect(moved({ start: 1000, end: 1800 }, "start", -5)).toEqual({ start: 0, end: 1800 });
  });

  it("knows who a line is said to, and only between named people who answer each other", () => {
    const turns = [cue(1), cue(2), cue(3), cue(30)];
    expect(listenerOf(turns, ["Hal", "Reese", "Hal", "Reese"], 1)).toBe("Hal");
    expect(listenerOf(turns, ["S1", "Reese", "", ""], 1)).toBe("");
    expect(linesBetween(turns, ["Hal", "Reese", "Hal", "Reese"], "Reese", "Hal")).toEqual([1, 2, 3]);
  });

  it("sends new times with the Save, set by a step or from the player", async () => {
    serve(routes());
    show("/unit/7/subtitles");
    await edit(1);
    await userEvent.click(screen.getByRole("button", { name: "Timing" }));
    await userEvent.click(screen.getByRole("button", { name: "Start +0.1s" }));
    expect(screen.getByRole("group", { name: "Start" })).toHaveTextContent("Start 00:00:01,100−1s");
    const player = await screen.findByLabelText("Line video");
    Object.defineProperty(player, "currentTime", { configurable: true, writable: true, value: 2.5 });
    fireEvent.click(screen.getByRole("button", { name: "Set end from player" }));
    expect(screen.getByText("1 change")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Save" }));
    await userEvent.click(within(await screen.findByRole("dialog", { name: "Save as a new version?" })).getByRole("button", { name: "Save new version" }));
    await waitFor(() =>
      expect(sent("/api/units/7/corrections").at(-1)).toMatchObject({ payload: { edits: [{ cue: 1, text: "Target line 1", start_ms: 1100, end_ms: 2500 }] } }),
    );
  });

  it("lists the flagged lines", async () => {
    serve(routes());
    show("/unit/7/subtitles");
    await userEvent.click(await screen.findByRole("button", { name: "Edit" }));
    await userEvent.click(await screen.findByText("Flagged (1)"));
    const list = await screen.findByRole("list", { name: "Cues" });
    await waitFor(() => expect(within(list).getAllByRole("listitem")).toHaveLength(1));
    expect(within(list).getByText("Source line 3")).toBeInTheDocument();
  });

  it("makes a rule from a corrected line and saves it before pricing the retranslation", async () => {
    serve(routes({ "/api/units/7/prepare/address": { body: { state: "none" } } }));
    show("/unit/7/subtitles");
    await edit(2);
    await userEvent.click(await screen.findByRole("button", { name: "Make this a rule: Reese → Hal" }));
    expect(screen.getByText("applies to 3 lines in this episode")).toBeInTheDocument();
    await userEvent.type(screen.getByRole("textbox", { name: "Reese to Hal" }), "con - bố");
    await userEvent.type(screen.getByRole("textbox", { name: "Hal to Reese" }), "bố - con");
    await userEvent.click(screen.getByRole("button", { name: "Save rule and retranslate…" }));
    await waitFor(() => expect(sent("/api/units/7/prepare/address")).toEqual([{ a: "Reese", b: "Hal", a_to_b: "con - bố", b_to_a: "bố - con", lang: "vi" }]));
    expect(await screen.findByRole("dialog", { name: /Translate lines 1–3/ })).toBeInTheDocument();
  });

  it("names the speaker of a line on the player", async () => {
    serve(routes({ "/api/units/7/speakers/S2/cues/2": { body: {} } }));
    show("/unit/7/watch");
    const player = await screen.findByLabelText("Episode video");
    Object.defineProperty(player, "currentTime", { configurable: true, writable: true, value: 2.1 });
    fireEvent.timeUpdate(player);
    await userEvent.click(screen.getByRole("button", { name: "Speaker" }));
    await userEvent.click(within(screen.getByRole("group", { name: "Who says line 2" })).getByText("Hal"));
    await waitFor(() => expect(sent("/api/units/7/speakers/S2/cues/2")).toEqual([{ name: "Hal" }]));
  });
});

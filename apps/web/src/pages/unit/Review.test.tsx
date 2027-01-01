import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { sent, serve, show } from "../../test/render";
import { progressRow } from "../../test/fixtures";
import { base, cue, cues, episode } from "../../test/unit-fixtures";

const line = (n: number, name: string) => ({ n, name, start: n, end: n + 1, timecode: `0:00:0${n}`, text: `Line ${n}` });

const view = (overrides = {}) => ({
  state: "ready",
  step: "address",
  voices: false,
  jobs_open: 0,
  waiting: "",
  failed: [],
  item_id: 51,
  pairs: [{ a: "Hal", b: "Lois", lines: 4, samples: [line(1, "Hal"), line(2, "Lois")], rule: null, suggestion: null }],
  names: [{ id: 3, kind: "term", title: "Krelboyne", detail: "Krelboyne" }],
  ...overrides,
});

const price = {
  estimate_only: true,
  planned_total: 1,
  planned: [],
  skipped_total: 0,
  skipped_by_reason: {},
  estimate: {
    jobs: 1, cues: 12, calls: 0, calls_left_today: null, paused_until: null, minutes: null, finish_at: null,
    extract_calls: 2, extract_model: "lite", suggest_calls: 3, suggest_model: "lite",
  },
};

const routes = (current: ReturnType<typeof view>, extra: Parameters<typeof serve>[0] = {}) => ({
  ...base,
  "/api/units/7": { body: episode() },
  "/api/units/7/cues?lang=vi&offset=0&limit=50": { body: cues([cue(1)]) },
  "/api/units/7/prepare?lang=vi": { body: current },
  "/api/units/7/media": { body: { state: "absent", reason: "", bytes: 0, duration: 0, job_id: "" } },
  ...extra,
});

afterEach(() => vi.unstubAllGlobals());

describe("Review first", () => {
  it("saves an address for a pair and keeps the card in place", async () => {
    serve(routes(view(), { "/api/units/7/prepare/address": { body: view({ pairs: [] }) } }));
    show("/unit/7/review");
    const card = await screen.findByRole("region", { name: "Hal and Lois" });
    expect(within(card).getByRole("button", { name: "Save address" })).toBeDisabled();
    await userEvent.type(within(card).getByLabelText("Hal to Lois"), "anh - em");
    await userEvent.click(within(card).getByRole("button", { name: "Save address" }));
    await waitFor(() => expect(within(card).getByText("✓ Saved")).toBeInTheDocument());
    expect(sent("/api/units/7/prepare/address")).toEqual([{ a: "Hal", b: "Lois", a_to_b: "anh - em", b_to_a: "", lang: "vi" }]);
  });

  it("goes to the next page with Continue and has no Voices page without a track", async () => {
    serve(
      routes(view(), {
        "/api/units/7/prepare": { body: view({ step: "names" }) },
      }),
    );
    show("/unit/7/review");
    await screen.findByRole("region", { name: "Hal and Lois" });
    expect(screen.queryByRole("button", { name: "Voices" })).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Continue" }));
    await waitFor(() => expect(screen.getByText("Krelboyne")).toBeInTheDocument());
    expect(sent("/api/units/7/prepare")).toEqual([{ step: "names", lang: "vi" }]);
  });

  it("says it is still preparing and asks nothing yet", async () => {
    serve(routes(view({ state: "preparing", jobs_open: 2, pairs: [], names: [] })));
    show("/unit/7/review");
    expect(await screen.findByText(/2 jobs are still running/)).toBeInTheDocument();
    expect(screen.queryByRole("region", { name: "Hal and Lois" })).not.toBeInTheDocument();
  });

  it("ends in the Estimate box of the catalog item", async () => {
    serve(routes(view({ step: "translate" }), { "/api/jobs": { body: { ...price, mode: "auto", estimate: { ...price.estimate, calls: 1 } } } }));
    show("/unit/7/review");
    await userEvent.click(await screen.findByRole("button", { name: "Translate…" }));
    await waitFor(() => expect(sent("/api/jobs")).toEqual([{ items: [51], languages: ["vi"], mode: "auto", estimate_only: true }]));
  });

  it("says on the page of the episode that the review waits, with the ways out", async () => {
    const row = progressRow({ group: "needs_you", stage: "review", steps: [{ id: "review", state: "needs_you" }, { id: "translate", state: "todo" }] });
    serve(routes(view(), { "/api/units/7/progress?lang=vi": { body: { row } } }));
    show("/unit/7/subtitles");
    expect(await screen.findByText("Ready for your review")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Review" })).toHaveAttribute("href", "/unit/7/review?lang=vi");
    expect(await screen.findByRole("button", { name: "Skip and translate…" })).toBeInTheDocument();
  });

  it("can be chosen in the Estimate box, which then translates nothing", async () => {
    serve(
      routes(view({ step: "translate" }), {
        "/api/jobs": { body: { ...price, mode: "auto" } },
        "/api/prepare": (body) => (body?.estimate_only ? { body: price } : { body: { ...price, ok: true, unit_ids: [7] } }),
      }),
    );
    show("/unit/7/review");
    await userEvent.click(await screen.findByRole("button", { name: "Translate…" }));
    await userEvent.click(await screen.findByText("Review first, then translate"));
    expect(await screen.findByText("Suggestions (at most)")).toBeInTheDocument();
    expect(screen.queryByText("Translate (est.)")).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Confirm" }));
    // Confirming leads to the page of the episode, where the step bar follows the work.
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
    expect(sent("/api/prepare")).toHaveLength(2);
    expect(sent("/api/jobs")).toHaveLength(1); // only the price asked before the choice
  });
});

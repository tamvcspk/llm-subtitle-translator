import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { episode, series, seriesPage } from "../../test/fixtures";
import { sent, serve, show } from "../../test/render";

const status = { synced_at: null, attempted_at: null, status: "ok", warning: "", items: 3 };

const doc = {
  version: 1,
  target_lang: "vi",
  terms: [],
  characters: [{ name: "Vi", target: "Vi" }],
  address_rules: [
    { a: "Vi", b: "Powder", a_to_b: "chị–em", b_to_a: "em–chị", until: "S01E02" },
    { a: "Vi", b: "Powder", a_to_b: "tôi–cô", b_to_a: "cô–tôi", from: "S01E02" },
    { a: "Vi", b: "Hal", a_to_b: "tôi–anh" },
  ],
};
const answer = { lang: "vi", exists: true, doc, yaml: "terms:\n", version: 4, stale_units: 0 };
const empty = (name: string) => ({ body: { status: name, counts: { pending: 0, accepted: 0, rejected: 0 }, series: [], items: [] } });

const pin = { unit_id: 501, label: "S01E01", season: 1, episode: 1, a: "Powder", b: "Vi", relation: "family", detail: "sisters", cue: 4, confidence: 0.9, timecode: null, position: null };
const opened = { ...pin, timecode: "00:00:06", position: "S01E01 00:00:06" };
const eventsOf = (events: unknown[], unit: number | null = null) => ({ body: { series_id: 9, unit_id: unit, min_confidence: 0.8, events } });

const base = {
  "/api/series/9/style?lang=vi": {
    body: { series: { id: 9, title: "Arcane" }, lang: "vi", preset: "", style: {}, effective: { formality: "neutral", profanity: "soften", localization: "balanced" }, presets: [], cards: [] },
  },
  "/api/status": {
    body: { queue: { pending: 0, processing: 0, deferred: 0, done: 0, failed: 0 }, daily_quota_pause: null, providers: [], settings: { key_warnings: [] } },
  },
  "/api/catalog/status": { body: status },
  "/api/auth/me": { body: { user: "admin", via: "session", can_change_password: true } },
  "/api/catalog/series/1": { body: seriesPage([episode(1), episode(2), episode(3)]) },
  "/api/catalog": {
    body: { status, languages: ["vi"], series: [series({ id: 1, title: "Arcane", series_id: 9 })], movies: { count: 0, missing: {}, failed: {}, ignored: {} } },
  },
  "/api/suggestions/summary": { body: { counts: { pending: 0, accepted: 0, rejected: 0 }, pending: 0, series: [] } },
  "/api/suggestions?series=9&status=pending": empty("pending"),
  "/api/suggestions?series=9&status=accepted": empty("accepted"),
  "/api/suggestions?series=9&status=rejected": empty("rejected"),
  "/api/series/9/glossary?lang=vi": { body: answer },
  "/api/series/9/glossary/bulk?lang=vi": (body: Record<string, unknown> | null) => ({
    body: { ok: true, saved: body?.dry_run !== true, version: body?.dry_run ? null : 5, stale_now: 0, stale_after: 2, would_stale: 2 },
  }),
  "/api/series/9/memory/events": eventsOf([pin]),
  "/api/series/9/memory/events?unit_id=501": eventsOf([opened], 501),
};

const real = () => sent("/api/series/9/glossary/bulk?lang=vi").filter((body) => body !== null && body.dry_run !== true);

async function openTimeline() {
  show("/series/1/glossary?view=timeline");
  return screen.findByRole("region", { name: "Timeline: Vi ⇄ Powder" });
}

function wide<T>(run: () => Promise<T>): Promise<T> {
  const real = window.matchMedia;
  window.matchMedia = ((query: string) => ({ matches: true, media: query, onchange: null, addEventListener: () => undefined, removeEventListener: () => undefined, addListener: () => undefined, removeListener: () => undefined, dispatchEvent: () => false })) as typeof window.matchMedia;
  return run().finally(() => {
    window.matchMedia = real;
  });
}

describe("Timeline view (P20c)", () => {
  it("shows the pairs that change over the story first, as lanes of stages, and every pair when asked", async () => {
    serve(base);
    const lane = await openTimeline();
    expect(screen.getByRole("tab", { name: "Timeline" })).toHaveAttribute("aria-selected", "true");
    expect(within(lane).getByText("2 stages")).toBeInTheDocument();
    expect(within(lane).getByText("1. Start → S01E02")).toBeInTheDocument();
    expect(within(lane).getByText("2. S01E02 → End")).toBeInTheDocument();
    expect(within(lane).getByRole("img", { name: "Vi and Powder: S01E01 to S01E01, then S01E02 to S01E03" })).toBeInTheDocument();
    expect(screen.queryByRole("region", { name: "Timeline: Vi ⇄ Hal" })).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("radio", { name: "All pairs (2)" }));
    expect(await screen.findByRole("region", { name: "Timeline: Vi ⇄ Hal" })).toBeInTheDocument();
    // The pins come from one request that reads no subtitle: no episode is named.
    expect(sent("/api/series/9/memory/events")).toHaveLength(1);
    expect(sent("/api/series/9/memory/events?unit_id=501")).toHaveLength(0);
  });

  it("opens a pin to read its time once, and splits the stage there", async () => {
    serve(base);
    const lane = await openTimeline();
    await userEvent.click(await within(lane).findByRole("button", { name: "S01E01 · cue 4: family" }));
    const panel = await within(lane).findByRole("group", { name: "Pin S01E01 cue 4" });
    expect(await within(panel).findByText(/at 00:00:06/)).toBeInTheDocument();
    expect(sent("/api/series/9/memory/events?unit_id=501")).toHaveLength(1);
    // Closed and opened again: the time is already known, the episode is not asked for twice.
    await userEvent.click(within(panel).getByRole("button", { name: "Close pin" }));
    await waitFor(() => expect(within(lane).queryByRole("group", { name: "Pin S01E01 cue 4" })).not.toBeInTheDocument());
    await userEvent.click(within(lane).getByRole("button", { name: "S01E01 · cue 4: family" }));
    expect(await within(lane).findByText(/at 00:00:06/)).toBeInTheDocument();
    expect(sent("/api/series/9/memory/events?unit_id=501")).toHaveLength(1);
    const again = within(lane).getByRole("group", { name: "Pin S01E01 cue 4" });
    await userEvent.click(within(again).getByRole("button", { name: "Split stage at S01E01 00:00:06" }));
    expect(await within(lane).findByText("3 stages")).toBeInTheDocument();
    expect(within(lane).getByText("1. Start → S01E01 00:00:06")).toBeInTheDocument();
    expect(within(lane).getByText("2. S01E01 00:00:06 → S01E02")).toBeInTheDocument();
    // The new stage starts as a copy of the one it was cut from, ready to be edited; nothing is saved yet.
    expect(within(lane).getAllByRole("textbox", { name: "Vi calls Powder, stage 2" })[0]).toHaveValue("chị–em");
    expect(real()).toEqual([]);
  });

  it("splits at the start of the pin's episode when the time is not known", async () => {
    const later = { ...pin, unit_id: 503, label: "S01E03", episode: 3 };
    serve({ ...base, "/api/series/9/memory/events": eventsOf([later]), "/api/series/9/memory/events?unit_id=503": eventsOf([later], 503) });
    const lane = await openTimeline();
    await userEvent.click(await within(lane).findByRole("button", { name: "S01E03 · cue 4: family" }));
    const panel = await within(lane).findByRole("group", { name: "Pin S01E03 cue 4" });
    expect(await within(panel).findByText(/no time: the source subtitle is not there/)).toBeInTheDocument();
    expect(within(panel).queryByRole("button", { name: /^Split stage at S01E03 0/ })).not.toBeInTheDocument();
    await userEvent.click(within(panel).getByRole("button", { name: "Split stage at the start of S01E03" }));
    expect(await within(lane).findByText("3 stages")).toBeInTheDocument();
  });

  it("says so, and still offers the stage split, when the time of a pin cannot be read", async () => {
    serve({ ...base, "/api/series/9/memory/events?unit_id=501": { status: 500, body: { error: "broken" } } });
    const lane = await openTimeline();
    await userEvent.click(await within(lane).findByRole("button", { name: "S01E01 · cue 4: family" }));
    const panel = await within(lane).findByRole("group", { name: "Pin S01E01 cue 4" });
    expect(await within(panel).findByText(/the time could not be read/, {}, { timeout: 5000 })).toBeInTheDocument();
    expect(within(panel).queryByText(/the source subtitle is not there/)).not.toBeInTheDocument();
    expect(within(panel).getByRole("button", { name: "Split stage at the start of S01E01" })).toBeInTheDocument();
  });

  it("zooms to one episode even when the series has a single season", async () => {
    serve(base);
    const lane = await openTimeline();
    await userEvent.selectOptions(screen.getByRole("combobox", { name: "Zoom" }), "Season 1");
    await userEvent.selectOptions(screen.getByRole("combobox", { name: "Episode" }), "S01E03");
    expect(within(lane).getByRole("img", { name: "Vi and Powder: S01E03 to S01E03" })).toBeInTheDocument();
  });

  it("will not start a stage at the first episode or before it: nothing would be left for the stage before", async () => {
    const lane = await (async () => {
      serve(base);
      return openTimeline();
    })();
    await userEvent.click(within(lane).getByRole("button", { name: "Split a stage of Vi ⇄ Powder" }));
    const box = within(lane).getByRole("textbox", { name: "New stage starts at" });
    await userEvent.type(box, "S00E01");
    await userEvent.click(within(lane).getByRole("button", { name: "Split here" }));
    expect(await within(lane).findByText("No episode comes before S01E01: start the stage after it.")).toBeInTheDocument();
    expect(within(lane).getByText("2 stages")).toBeInTheDocument();
    // Enter in the box does what the button does.
    await userEvent.clear(box);
    await userEvent.type(box, "S01E03{Enter}");
    expect(await within(lane).findByText("3 stages")).toBeInTheDocument();
    // The button that was pressed is gone: focus rests on the lane's name, not on `Remove stage`.
    await waitFor(() => expect(within(lane).getByText("Vi ⇄ Powder")).toHaveFocus());
  });

  it("says why a typed position cannot split, then splits on a good one", async () => {
    serve(base);
    const lane = await openTimeline();
    await userEvent.click(within(lane).getByRole("button", { name: "Split a stage of Vi ⇄ Powder" }));
    await userEvent.type(within(lane).getByRole("textbox", { name: "New stage starts at" }), "E3");
    await userEvent.click(within(lane).getByRole("button", { name: "Split here" }));
    expect(await within(lane).findByText("Use S01E06, or S01E06 00:32:10")).toBeInTheDocument();
    const box = within(lane).getByRole("textbox", { name: "New stage starts at" });
    await userEvent.clear(box);
    await userEvent.type(box, "S01E02"); // a stage begins there already
    await userEvent.click(within(lane).getByRole("button", { name: "Split here" }));
    expect(await within(lane).findByText("A stage already starts there, or no stage covers it.")).toBeInTheDocument();
    await userEvent.clear(box);
    await userEvent.type(box, "S01E03");
    await userEvent.click(within(lane).getByRole("button", { name: "Split here" }));
    expect(await within(lane).findByText("3 stages")).toBeInTheDocument();
    expect(within(lane).getByText("3. S01E03 → End")).toBeInTheDocument();
  });

  it("moves a boundary, and the stage before ends where the next one now starts", async () => {
    serve(base);
    const lane = await openTimeline();
    expect(within(lane).queryByRole("button", { name: "Move the boundary of stage 1" })).not.toBeInTheDocument(); // the first stage starts with the series
    await userEvent.click(within(lane).getByRole("button", { name: "Move the boundary of stage 2" }));
    const box = within(lane).getByRole("textbox", { name: "Stage 2 starts at" });
    expect(box).toHaveValue("S01E02");
    await userEvent.clear(box);
    await userEvent.type(box, "S01E03");
    await userEvent.click(within(lane).getByRole("button", { name: "Apply the new start of stage 2" }));
    expect(await within(lane).findByText("1. Start → S01E03")).toBeInTheDocument();
    expect(within(lane).getByText("2. S01E03 → End")).toBeInTheDocument();
    // The note names what this boundary flags; it goes with the next edit of the lane.
    const note = within(lane).getByRole("status");
    expect(note).toHaveTextContent(
      "Moving the start of stage 2 from S01E02 to S01E03 changes the forms in S01E02. Those already translated are flagged Stale when you save; nothing is retranslated.",
    );
    await userEvent.click(within(lane).getByRole("button", { name: "Split a stage of Vi ⇄ Powder" }));
    expect(within(lane).queryByRole("status")).not.toBeInTheDocument();
  });

  it("drops the note of a move when the draft is discarded: the stage starts where it did again", async () => {
    serve(base);
    const lane = await openTimeline();
    await userEvent.click(within(lane).getByRole("button", { name: "Move the boundary of stage 2" }));
    const box = within(lane).getByRole("textbox", { name: "Stage 2 starts at" });
    await userEvent.clear(box);
    await userEvent.type(box, "S01E03");
    await userEvent.click(within(lane).getByRole("button", { name: "Apply the new start of stage 2" }));
    expect(await within(lane).findByRole("status")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Discard" }));
    await userEvent.click(within(await screen.findByRole("dialog", { name: /^Discard \d+ changes?\?$/ })).getByRole("button", { name: "Discard" }));
    expect(await within(lane).findByText("2. S01E02 → End")).toBeInTheDocument();
    expect(within(lane).queryByRole("status")).not.toBeInTheDocument();
  });

  it("names the button of a pair's only stage for what it does: it deletes the pair's rule", async () => {
    serve(base);
    await openTimeline();
    await userEvent.click(screen.getByRole("radio", { name: "All pairs (2)" }));
    const lane = await screen.findByRole("region", { name: "Timeline: Vi ⇄ Hal" });
    expect(within(lane).getByRole("button", { name: "Delete the only stage of Vi ⇄ Hal" })).toHaveTextContent("Delete");
  });

  it("removes a stage and saves the draft with the one window left, through the one Save", async () => {
    serve(base);
    const lane = await openTimeline();
    await userEvent.click(within(lane).getByRole("button", { name: "Remove stage 2 of Vi ⇄ Powder" }));
    await screen.findByText("Saving flags 2 episodes stale.");
    expect(real()).toEqual([]); // nothing is written until Save
    await userEvent.click(screen.getByRole("button", { name: "Save" }));
    await userEvent.click(within(await screen.findByRole("dialog", { name: "Save glossary?" })).getByRole("button", { name: "Confirm" }));
    await waitFor(() => expect(real()).toHaveLength(1));
    const rules = (real()[0] as { doc: { address_rules: Array<Record<string, string>> } }).doc.address_rules;
    expect(rules).toEqual([
      { a: "Vi", b: "Powder", a_to_b: "chị–em", b_to_a: "em–chị" }, // the stage covers the whole story again: no window is sent
      { a: "Vi", b: "Hal", a_to_b: "tôi–anh" },
    ]);
  });

  it("keeps working, and says so, when the pins cannot be read", async () => {
    serve({ ...base, "/api/series/9/memory/events": { status: 500, body: { error: "broken" } } });
    const lane = await openTimeline();
    expect(await screen.findByText(/The story pins could not be read/, {}, { timeout: 5000 })).toBeInTheDocument(); // the query tries once more first
    expect(within(lane).getByText("2 stages")).toBeInTheDocument();
  });
});

describe("Matrix Grid (P20c)", () => {
  it("is offered from 1024 px only", async () => {
    serve(base);
    show("/series/1/glossary?view=relations");
    await screen.findByRole("region", { name: "Focus character" });
    expect(screen.queryByRole("tab", { name: "Matrix Grid" })).not.toBeInTheDocument();
  });

  it("puts the main cast on both axes, shows what each calls the other, and opens a pair in a sheet", async () => {
    serve(base);
    await wide(async () => {
      show("/series/1/glossary?view=relations");
      await userEvent.click(await screen.findByRole("tab", { name: "Matrix Grid" }));
      const grid = await screen.findByRole("region", { name: "Matrix Grid" });
      // Vi to Powder has two stages: the last one's form, and how many there are.
      const cell = within(grid).getByRole("button", { name: "Vi calls Powder: tôi–cô, 2 stages" });
      expect(cell).toHaveTextContent("tôi–cô ×2");
      expect(within(grid).getByRole("button", { name: "Vi calls Hal: tôi–anh" })).toBeInTheDocument();
      expect(within(grid).getByRole("button", { name: "Hal calls Vi: not set" })).toBeInTheDocument(); // the pair is there, this way is not said
      expect(within(grid).getByRole("button", { name: "Hal calls Powder: no pair yet" })).toBeInTheDocument();
      await userEvent.click(cell);
      const sheet = await screen.findByRole("dialog", { name: "Vi ⇄ Powder" });
      expect(within(sheet).getAllByRole("region", { name: "Relation: Vi ⇄ Powder" })).toHaveLength(2);
    });
  });

  it("makes the pair when an empty cell is tapped, in the draft only", async () => {
    serve(base);
    await wide(async () => {
      show("/series/1/glossary?view=relations");
      await userEvent.click(await screen.findByRole("tab", { name: "Matrix Grid" }));
      const grid = await screen.findByRole("region", { name: "Matrix Grid" });
      await userEvent.click(within(grid).getByRole("button", { name: "Powder calls Hal: no pair yet" }));
      const sheet = await screen.findByRole("dialog", { name: "Powder ⇄ Hal" });
      await userEvent.type(within(sheet).getByRole("textbox", { name: "Powder calls Hal" }), "em–anh");
      await userEvent.click(within(sheet).getByRole("button", { name: "Done" }));
      await waitFor(() => expect(screen.queryByRole("dialog", { name: "Powder ⇄ Hal" })).not.toBeInTheDocument());
      expect(within(screen.getByRole("region", { name: "Matrix Grid" })).getByRole("button", { name: "Powder calls Hal: em–anh" })).toBeInTheDocument();
      expect(real()).toEqual([]);
    });
  });
});

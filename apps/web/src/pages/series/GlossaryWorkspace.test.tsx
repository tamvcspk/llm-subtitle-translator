import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { episode, series, seriesPage } from "../../test/fixtures";
import { sent, serve, show } from "../../test/render";

const status = { synced_at: null, attempted_at: null, status: "ok", warning: "", items: 3 };

const doc = {
  version: 1,
  target_lang: "vi",
  terms: [{ source: "Enforcer", target: "Cảnh vệ" }],
  characters: [{ name: "Vi", target: "Vi" }],
  address_rules: [
    { a: "Vi", b: "Powder", a_to_b: "chị–em", b_to_a: "em–chị" },
    { a: "Vi", b: "Hal", a_to_b: "tôi–anh" },
  ],
};
const answer = { lang: "vi", exists: true, doc, yaml: "terms:\n", version: 4, stale_units: 0 };

const pendingOne = { counts: { pending: 1, accepted: 0, rejected: 0 }, pending: 1, series: [{ series_id: 9, series: "Arcane", pending: 1 }] };
const inbox = (name: string) => ({ body: { status: name, counts: pendingOne.counts, series: pendingOne.series, items: [] } });

const overview = (cards: unknown[] = []) => ({
  series: { id: 9, title: "Arcane" },
  lang: "vi",
  preset: "",
  style: {},
  effective: { formality: "neutral", profanity: "soften", localization: "balanced" },
  presets: [],
  cards,
});

const base = {
  "/api/series/9/style?lang=vi": { body: overview() },
  "/api/status": {
    body: { queue: { pending: 0, processing: 0, deferred: 0, done: 0, failed: 0 }, daily_quota_pause: null, providers: [], settings: { key_warnings: [] } },
  },
  "/api/catalog/status": { body: status },
  "/api/auth/me": { body: { user: "admin", via: "session", can_change_password: true } },
  "/api/catalog/series/1": { body: seriesPage([episode(1), episode(2)]) },
  "/api/catalog": {
    body: { status, languages: ["vi"], series: [series({ id: 1, title: "Arcane", series_id: 9 })], movies: { count: 0, missing: {}, failed: {}, ignored: {} } },
  },
  "/api/suggestions/summary": { body: pendingOne },
  "/api/suggestions?series=9&status=pending": inbox("pending"),
  "/api/suggestions?series=9&status=accepted": inbox("accepted"),
  "/api/suggestions?series=9&status=rejected": inbox("rejected"),
  "/api/series/9/glossary?lang=vi": { body: answer },
  "/api/series/9/glossary/bulk?lang=vi": (body: Record<string, unknown> | null) => ({
    body: { ok: true, saved: body?.dry_run !== true, version: body?.dry_run ? null : 5, stale_now: 0, stale_after: 2, would_stale: 2 },
  }),
};

const bulk = () => sent("/api/series/9/glossary/bulk?lang=vi").filter((body) => body !== null);
const real = () => bulk().filter((body) => body?.dry_run !== true);

describe("The one Glossary tab (P20a, UX 6.8)", () => {
  it("has four tabs, and the Glossary tab says what waits in Triage", async () => {
    serve(base);
    show("/series/1/glossary");
    expect(await screen.findByRole("tab", { name: "Glossary (1)" })).toHaveAttribute("aria-selected", "true");
    const route = screen.getAllByRole("tablist")[0]!;
    expect(within(route).getAllByRole("tab").map((tab) => tab.textContent)).toEqual(["Episodes", "Style", "Glossary (1)", "Context"]);
    expect(screen.getByRole("tab", { name: "List" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByRole("tab", { name: "Triage (1)" })).toBeInTheDocument();
  });

  it("sends the old Characters and Suggestions addresses to the same things inside the tab, keeping the language", async () => {
    serve(base);
    const view = show("/series/1/characters?lang=vi");
    await waitFor(() => expect(screen.getByRole("tab", { name: /^Characters \(/ })).toHaveAttribute("aria-selected", "true"));
    expect(screen.getByRole("tab", { name: "List" })).toHaveAttribute("aria-selected", "true");
    expect(screen.getByRole("tab", { name: "Glossary (1)" })).toHaveAttribute("aria-selected", "true");
    view.unmount();
    show("/series/1/suggestions?lang=vi");
    expect(await screen.findByRole("tab", { name: "Triage (1)" })).toHaveAttribute("aria-selected", "true");
  });

  it("switches views from the View control", async () => {
    serve(base);
    show("/series/1/glossary");
    await userEvent.click(await screen.findByRole("tab", { name: "Relations" }));
    await waitFor(() => expect(screen.getByRole("tab", { name: "Relations" })).toHaveAttribute("aria-selected", "true"));
    expect(await screen.findByRole("region", { name: "Focus character" })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("tab", { name: "Triage (1)" }));
    expect(await screen.findByRole("tab", { name: "Triage (1)" })).toHaveAttribute("aria-selected", "true");
    expect(screen.queryByRole("combobox", { name: "Scope" })).not.toBeInTheDocument(); // Triage has no scope: it writes the glossary, not a draft
  });

  describe("Scope X-ray", () => {
    const scope = (extra: Record<string, unknown> = {}) => ({
      lang: "vi", unit_id: 502, season: 1, episode: 2, version: 4, scope_known: true, unknown_reason: "", tmdb_cast: "cached",
      cast: [{ name: "Vi", source: "facts" }, { name: "Powder", source: "tmdb" }],
      terms: [{ source: "Enforcer", active: true, reason: "in_window" }],
      address_rules: [
        { a: "Vi", b: "Powder", start: null, active: true, reason: "both_in_cast", missing: [] },
        { a: "Vi", b: "Hal", start: null, active: false, reason: "not_in_cast", missing: ["Hal"] },
      ],
      characters: [{ name: "Vi", active: true, reason: "in_cast" }],
      ...extra,
    });

    async function pick(label: string) {
      await userEvent.click(await screen.findByRole("combobox", { name: "Scope" }));
      // Scope's own list: the position pickers of the rows offer the same episodes.
      await userEvent.click(await within(await screen.findByRole("listbox", { hidden: true })).findByRole("option", { name: new RegExp(label), hidden: true }));
    }

    it("says how many forms of address reach the episode, and why, without leaving the draft", async () => {
      serve({ ...base, "/api/series/9/glossary/scope?lang=vi&unit_id=502": { body: scope() } });
      show("/series/1/glossary");
      expect(await screen.findByText("All 2 rules")).toBeInTheDocument();
      await pick("S01E02");
      expect(await screen.findByText("1 of 2 rules reach this episode · cast 2")).toBeInTheDocument();

      await userEvent.click(screen.getByRole("button", { name: "Why these?" }));
      const sheet = await screen.findByRole("dialog");
      expect(within(sheet).getByText(/Reads the saved glossary, not your unsaved draft/)).toBeInTheDocument();
      expect(within(sheet).getByText("Cast (2): Vi (story facts), Powder (TMDB)")).toBeInTheDocument();
      expect(within(sheet).getByText("both are in the cast")).toBeInTheDocument();
      await userEvent.click(within(sheet).getByRole("radio", { name: "Outside (1)" }));
      expect(await within(sheet).findByText("Hal is not in the cast")).toBeInTheDocument();
      expect(within(sheet).getByText("Vi ↔ Hal")).toBeInTheDocument();
    });

    it("says when TMDB's cast was not fetched yet, so a job may see a larger cast", async () => {
      serve({ ...base, "/api/series/9/glossary/scope?lang=vi&unit_id=502": { body: scope({ tmdb_cast: "not_cached", cast: [{ name: "Vi", source: "facts" }] }) } });
      show("/series/1/glossary?scope=S01E02");
      expect(await screen.findByText(/cast 1 · TMDB cast incomplete/)).toBeInTheDocument();
      await userEvent.click(screen.getByRole("button", { name: "Why these?" }));
      expect(await screen.findByText(/TMDB's cast has not been fetched for this series yet/)).toBeInTheDocument();
    });

    it("says so when the cast is not known, and keeps no count", async () => {
      serve({ ...base, "/api/series/9/glossary/scope?lang=vi&unit_id=502": { body: scope({ scope_known: false, unknown_reason: "memory_off", cast: [] }) } });
      show("/series/1/glossary?scope=S01E02");
      expect(await screen.findByText("Scope unknown for this episode, all rules apply")).toBeInTheDocument();
      expect(screen.queryByText(/rules reach this episode/)).not.toBeInTheDocument();
      await userEvent.click(screen.getByRole("button", { name: "Why these?" }));
      expect(await screen.findByText(/Story memory is off for this series/)).toBeInTheDocument();
    });
  });

  describe("leaving a draft for Triage", () => {
    async function editTerm() {
      const target = within(await screen.findByRole("region", { name: "Term 1" })).getByRole("textbox", { name: "Target" });
      await userEvent.type(target, "!");
      await screen.findByText("Saving flags 2 episodes stale.");
    }

    it("goes straight there when nothing was changed", async () => {
      serve(base);
      show("/series/1/glossary");
      await userEvent.click(await screen.findByRole("tab", { name: "Triage (1)" }));
      expect(await screen.findByRole("tab", { name: "Triage (1)" })).toHaveAttribute("aria-selected", "true");
      expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    });

    it("asks with three buttons, and Stay keeps the draft where it was", async () => {
      serve(base);
      show("/series/1/glossary");
      await editTerm();
      await userEvent.click(screen.getByRole("tab", { name: "Triage (1)" }));
      const sheet = await screen.findByRole("dialog", { name: "Unsaved changes" });
      expect(within(sheet).getByText(/Saving flags 2 episodes stale. Triage changes the glossary at once/)).toBeInTheDocument();
      await userEvent.click(within(sheet).getByRole("button", { name: "Stay" }));
      await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
      expect(screen.getByRole("tab", { name: "List" })).toHaveAttribute("aria-selected", "true");
      expect(within(screen.getByRole("region", { name: "Term 1" })).getByRole("textbox", { name: "Target" })).toHaveValue("Cảnh vệ!");
    });

    it("Save & open Triage writes the draft first, on the version it was made on", async () => {
      serve(base);
      show("/series/1/glossary");
      await editTerm();
      await userEvent.click(screen.getByRole("tab", { name: "Triage (1)" }));
      await userEvent.click(within(await screen.findByRole("dialog")).getByRole("button", { name: "Save & open Triage" }));
      await waitFor(() => expect(real()).toHaveLength(1));
      expect((real()[0] as { base_version: number }).base_version).toBe(4);
      await waitFor(() => expect(screen.getByRole("tab", { name: "Triage (1)" })).toHaveAttribute("aria-selected", "true"));
    });

    it("Discard & open Triage writes nothing", async () => {
      serve(base);
      show("/series/1/glossary");
      await editTerm();
      await userEvent.click(screen.getByRole("tab", { name: "Triage (1)" }));
      await userEvent.click(within(await screen.findByRole("dialog")).getByRole("button", { name: "Discard & open Triage" }));
      expect(await screen.findByRole("tab", { name: "Triage (1)" })).toHaveAttribute("aria-selected", "true");
      expect(real()).toEqual([]);
    });

    it("tells on the bar that suggestions wait, and the button asks the same way", async () => {
      serve(base);
      show("/series/1/glossary");
      expect(screen.queryByRole("button", { name: /pending suggestion/ })).not.toBeInTheDocument(); // nothing is being edited
      await editTerm();
      await userEvent.click(screen.getByRole("button", { name: "1 pending suggestion →" }));
      expect(await screen.findByRole("dialog", { name: "Unsaved changes" })).toBeInTheDocument();
    });

    it("does not let a draft with a conflict be saved on the way out", async () => {
      // The worker has already moved on (Research), and the same term was edited both ways.
      const latest = { ...answer, version: 5, doc: { ...doc, terms: [{ source: "Enforcer", target: "Lính gác" }] } };
      let moved = false;
      serve({
        ...base,
        "/api/series/9/glossary?lang=vi": () => ({ body: moved ? latest : answer }),
        "/api/series/9/glossary/bulk?lang=vi": (body: Record<string, unknown> | null) =>
          body?.base_version === 4 && moved
            ? { status: 409, body: { error: "moved", version: 5 } }
            : { body: { ok: true, saved: body?.dry_run !== true, version: body?.dry_run ? null : 6, stale_now: 0, stale_after: 2, would_stale: 2 } },
        "/api/series/9/glossary/history?lang=vi": { body: { lang: "vi", items: [] } },
      });
      show("/series/1/glossary");
      const target = within(await screen.findByRole("region", { name: "Term 1" })).getByRole("textbox", { name: "Target" });
      moved = true;
      await userEvent.type(target, "!");
      await screen.findByRole("region", { name: "Conflicts" });
      await userEvent.click(screen.getByRole("tab", { name: "Triage (1)" }));
      const sheet = await screen.findByRole("dialog", { name: "Unsaved changes" });
      expect(within(sheet).getByText("Resolve 1 conflict first.")).toBeInTheDocument();
      expect(within(sheet).getByRole("button", { name: "Save & open Triage" })).toBeDisabled();
    });
  });

  it("sends a Save the worker refused once more by itself when the merge left no conflict and the count is the same", async () => {
    const state = { version: 4, extra: false };
    serve({
      ...base,
      "/api/series/9/glossary?lang=vi": () => ({
        body: { ...answer, version: state.version, doc: state.extra ? { ...doc, terms: [...doc.terms, { source: "Hextech", target: "Hextech" }] } : doc },
      }),
      "/api/series/9/glossary/history?lang=vi": { body: { lang: "vi", items: [{ version: 4, at: 1_800_000_000, note: "research", source: "research", terms: 1, characters: 1, address_rules: 2 }] } },
      "/api/series/9/glossary/bulk?lang=vi": (body: Record<string, unknown> | null) => {
        if (body?.dry_run !== true && state.version === 4) {
          state.version = 5; // Research wrote between the count and the Save
          state.extra = true;
        }
        if (body?.base_version !== state.version) return { status: 409, body: { error: "moved", version: state.version } };
        return { body: { ok: true, saved: body?.dry_run !== true, version: body?.dry_run ? null : 6, stale_now: 0, stale_after: 2, would_stale: 2 } };
      },
    });
    show("/series/1/glossary");
    const target = within(await screen.findByRole("region", { name: "Term 1" })).getByRole("textbox", { name: "Target" });
    await userEvent.type(target, "!");
    await screen.findByText("Saving flags 2 episodes stale.");
    await userEvent.click(screen.getByRole("button", { name: "Save" }));
    await userEvent.click(within(await screen.findByRole("dialog")).getByRole("button", { name: "Confirm" }));

    // The first Save was refused on version 4; the second was made by itself on version 5, with both edits in it.
    await waitFor(() => expect(real()).toHaveLength(2));
    const [first, second] = real() as Array<{ base_version: number; doc: typeof doc }>;
    expect([first!.base_version, second!.base_version]).toEqual([4, 5]);
    expect(second!.doc.terms.map((t) => t.source)).toEqual(["Enforcer", "Hextech"]);
    expect(second!.doc.terms[0]!.target).toBe("Cảnh vệ!");
    expect(screen.queryByText(/The glossary changed while you were saving/)).not.toBeInTheDocument();
  });

  it("does not send it again when the count changed, and leaves the admin to read the new line", async () => {
    const state = { version: 4, count: 2 };
    serve({
      ...base,
      "/api/series/9/glossary?lang=vi": () => ({
        body: { ...answer, version: state.version, doc: state.version === 5 ? { ...doc, terms: [...doc.terms, { source: "Hextech", target: "Hextech" }] } : doc },
      }),
      "/api/series/9/glossary/history?lang=vi": { body: { lang: "vi", items: [] } },
      "/api/series/9/glossary/bulk?lang=vi": (body: Record<string, unknown> | null) => {
        if (body?.dry_run !== true && state.version === 4) {
          state.version = 5;
          state.count = 5; // what the merge flags is different now
        }
        if (body?.base_version !== state.version) return { status: 409, body: { error: "moved", version: state.version } };
        return { body: { ok: true, saved: body?.dry_run !== true, version: body?.dry_run ? null : 6, stale_now: 0, stale_after: state.count, would_stale: state.count } };
      },
    });
    show("/series/1/glossary");
    const target = within(await screen.findByRole("region", { name: "Term 1" })).getByRole("textbox", { name: "Target" });
    await userEvent.type(target, "!");
    await screen.findByText("Saving flags 2 episodes stale.");
    await userEvent.click(screen.getByRole("button", { name: "Save" }));
    await userEvent.click(within(await screen.findByRole("dialog")).getByRole("button", { name: "Confirm" }));
    expect(await screen.findByText("Saving flags 5 episodes stale.")).toBeInTheDocument();
    expect(await screen.findByText(/The glossary changed while you were saving/)).toBeInTheDocument();
    expect(real()).toHaveLength(1); // only the refused one: the admin presses Save again
  });
});

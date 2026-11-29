import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { episode, seriesPage } from "../../test/fixtures";
import { sent, serve, show } from "../../test/render";

const base = {
  "/api/status": {
    body: { queue: { pending: 0, processing: 0, deferred: 0, done: 0, failed: 0 }, daily_quota_pause: null, providers: [], settings: { key_warnings: [] } },
  },
  "/api/catalog/status": { body: { synced_at: null, attempted_at: null, status: "ok", warning: "", items: 3 } },
  "/api/auth/me": { body: { user: "admin", via: "session", can_change_password: true } },
  "/api/catalog/series/1": { body: seriesPage([episode(1), episode(2)]) },
};

describe("Series Suggestions tab", () => {
  it("shows the pending count on the tab and renders the filtered review inbox inline", async () => {
    serve({
      ...base,
      "/api/suggestions/summary": {
        body: {
          counts: { pending: 2, accepted: 0, rejected: 0 },
          pending: 2,
          series: [{ series_id: 9, series: "Arcane", pending: 1 }],
        },
      },
      "/api/suggestions?series=9&status=accepted": {
        body: {
          status: "accepted",
          counts: { pending: 1, accepted: 2, rejected: 0 },
          series: [{ series_id: 9, series: "Arcane", pending: 1 }],
          items: [
            { id: 10, series_id: 9, series: "Arcane", lang: "vi", kind: "term", source: "facts", status: "accepted", confidence: 0.9, payload: { source: "A", target: "a" }, evidence: [], sources: [], created_at: 1_700_000_000, decided_at: 1_700_000_010, note: "", undo: null },
            { id: 11, series_id: 9, series: "Arcane", lang: "vi", kind: "term", source: "facts", status: "accepted", confidence: 0.9, payload: { source: "B", target: "b" }, evidence: [], sources: [], created_at: 1_700_000_000, decided_at: 1_700_000_020, note: "", undo: null },
          ],
        },
      },
      "/api/suggestions?series=9&status=rejected": {
        body: {
          status: "rejected",
          counts: { pending: 1, accepted: 2, rejected: 0 },
          series: [{ series_id: 9, series: "Arcane", pending: 1 }],
          items: [],
        },
      },
      "/api/suggestions?series=9&status=pending": {
        body: {
          status: "pending",
          counts: { pending: 1, accepted: 0, rejected: 0 },
          series: [{ series_id: 9, series: "Arcane", pending: 1 }],
          items: [
            {
              id: 42,
              series_id: 9,
              series: "Arcane",
              lang: "vi",
              kind: "address_rule",
              source: "facts",
              status: "pending",
              confidence: 0.9,
              payload: { a: "Vi", b: "Powder", a_to_b: "chị–em", b_to_a: "em–chị" },
              evidence: [],
              sources: [],
              created_at: 1_700_000_000,
              decided_at: 0,
              note: "",
              undo: null,
            },
          ],
        },
      },
    });
    show("/series/1/suggestions");
    // The old address lands inside the one Glossary tab, on its Triage view, and the tab says what waits there.
    await waitFor(() => expect(screen.getByRole("tab", { name: "Glossary (1)" })).toHaveAttribute("aria-selected", "true"));
    await waitFor(() => expect(screen.getByRole("radio", { name: "Triage (1)" })).toBeChecked());
    const card = await screen.findByRole("region", { name: "Form of address: Vi ↔ Powder" });
    expect(within(card).getByText("Vi ↔ Powder")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Accept Vi ↔ Powder" })).toBeInTheDocument();
    // F2: History shows the series' decided count even while the deck is shown.
    expect(await screen.findByRole("radio", { name: "History (2)" })).toBeInTheDocument();
  });

  it("updates the inner History tab count immediately after Accept all while staying on Pending", async () => {
    const item = {
      id: 42,
      series_id: 9,
      series: "Arcane",
      lang: "vi",
      kind: "address_rule",
      source: "facts",
      status: "pending",
      confidence: 0.9,
      payload: { a: "Vi", b: "Powder", a_to_b: "chị–em", b_to_a: "em–chị" },
      evidence: [],
      sources: [],
      created_at: 1_700_000_000,
      decided_at: 0,
      note: "",
      undo: null,
    };
    let accepted = false;
    serve({
      ...base,
      "/api/suggestions/summary": () => ({
        body: {
          counts: { pending: accepted ? 0 : 1, accepted: accepted ? 1 : 0, rejected: 0 },
          pending: accepted ? 0 : 1,
          series: accepted ? [] : [{ series_id: 9, series: "Arcane", pending: 1 }],
        },
      }),
      "/api/suggestions?series=9&status=pending": () => ({
        body: {
          status: "pending",
          counts: { pending: accepted ? 0 : 1, accepted: accepted ? 1 : 0, rejected: 0 },
          series: accepted ? [] : [{ series_id: 9, series: "Arcane", pending: 1 }],
          items: accepted ? [] : [item],
        },
      }),
      "/api/suggestions?series=9&status=accepted": () => ({
        body: {
          status: "accepted",
          counts: { pending: accepted ? 0 : 1, accepted: accepted ? 1 : 0, rejected: 0 },
          series: accepted ? [] : [{ series_id: 9, series: "Arcane", pending: 1 }],
          items: accepted ? [{ ...item, status: "accepted", decided_at: 1_700_000_050 }] : [],
        },
      }),
      "/api/suggestions?series=9&status=rejected": () => ({
        body: {
          status: "rejected",
          counts: { pending: accepted ? 0 : 1, accepted: accepted ? 1 : 0, rejected: 0 },
          series: [],
          items: [],
        },
      }),
      "/api/suggestions/bulk": (body: Record<string, unknown> | null) => {
        if (body?.dry_run) return { body: { ok: true, saved: false, count: 1, would_stale: 0 } };
        accepted = true;
        return { body: { ok: true, saved: true, count: 1, would_stale: 0, failed: [], series: "Arcane" } };
      },
    });
    show("/series/1/suggestions");
    expect(await screen.findByRole("radio", { name: "Deck (1)" })).toBeInTheDocument();
    expect(await screen.findByRole("radio", { name: "History (0)" })).toBeInTheDocument();

    await userEvent.click(await screen.findByRole("button", { name: "Accept all in Arcane" }));
    const sheet = await screen.findByRole("dialog", { name: "Accept all · Arcane" });
    await userEvent.click(await within(sheet).findByRole("button", { name: "Accept 1" }));

    expect(await screen.findByRole("radio", { name: "Deck (0)" })).toBeInTheDocument();
    expect(await screen.findByRole("radio", { name: "History (1)" })).toBeInTheDocument();
  });

  it("explains when the worker keeps nothing for the series yet", async () => {
    serve({ ...base, "/api/catalog/series/1": { body: seriesPage([episode(1)], { series_id: null }) } });
    show("/series/1/suggestions");
    expect(await screen.findByText(/keeps nothing for this series yet/)).toBeInTheDocument();
  });
});

/** A pending suggestion of the series 9 (Arcane) for the Triage deck. */
const waiting = (id: number, kind: "term" | "address_rule" | "character", payload: Record<string, unknown>) => ({
  id,
  series_id: 9,
  series: "Arcane",
  lang: "vi",
  kind,
  source: "facts",
  status: "pending",
  confidence: 0.9,
  payload,
  evidence: [],
  sources: [],
  created_at: 1_700_000_000,
  decided_at: 0,
  note: "",
  undo: null,
});

describe("Series Triage deck", () => {
  const term = waiting(1, "term", { source: "Kyber crystal", target: "tinh thể Kyber" });
  const address = waiting(2, "address_rule", { a: "Vi", b: "Powder", a_to_b: "chị–em", b_to_a: "em–chị" });
  const character = waiting(3, "character", { name: "Jinx" });
  const decided = (item: object, status: string) => ({ ...item, status, undoable: status === "accepted", decided_at: 1_700_000_100 });

  function deckServe() {
    serve({
      ...base,
      "/api/suggestions/summary": { body: { counts: { pending: 3, accepted: 0, rejected: 0 }, pending: 3, series: [{ series_id: 9, series: "Arcane", pending: 3 }] } },
      "/api/suggestions?series=9&status=pending": { body: { status: "pending", counts: { pending: 3, accepted: 0, rejected: 0 }, series: [], items: [term, address, character] } },
      "/api/suggestions?series=9&status=accepted": { body: { status: "accepted", counts: { pending: 3, accepted: 0, rejected: 0 }, series: [], items: [] } },
      "/api/suggestions?series=9&status=rejected": { body: { status: "rejected", counts: { pending: 3, accepted: 0, rejected: 0 }, series: [], items: [] } },
      "/api/suggestions/3/accept": { body: { ok: true, saved: true, would_stale: 0, stale_now: 0, stale_after: 0, suggestion: decided(character, "accepted") } },
      "/api/suggestions/3/undo": { body: { ok: true, saved: true, would_stale: 0, stale_now: 0, stale_after: 0, suggestion: character } },
      "/api/suggestions/1/reject": { body: { ok: true, suggestion: decided(term, "rejected") } },
      "/api/suggestions/bulk": { body: { ok: true, saved: false, count: 3, would_stale: 0 } },
    });
  }

  it("walks the queue as characters, then forms of address, then terms, one card at a time", async () => {
    deckServe();
    show("/series/1/suggestions");
    expect(await screen.findByRole("region", { name: "Character: Jinx" })).toBeInTheDocument();
    expect(screen.getByText("Queue: Characters → Form of address → Terms · 3 waiting")).toBeInTheDocument();
    expect(screen.queryByRole("region", { name: "Term: Kyber crystal → tinh thể Kyber" })).toBeNull();
  });

  it("accepts with A, skips with Space to the end of the visit, rejects with R, and Z takes back the last accept", async () => {
    deckServe();
    show("/series/1/suggestions");
    await screen.findByRole("region", { name: "Character: Jinx" });

    await userEvent.keyboard("a");
    expect(await screen.findByRole("region", { name: "Form of address: Vi ↔ Powder" })).toBeInTheDocument();
    expect(sent("/api/suggestions/3/accept")).toEqual([{}]);

    await userEvent.keyboard(" ");
    expect(await screen.findByRole("region", { name: "Term: Kyber crystal → tinh thể Kyber" })).toBeInTheDocument();
    expect(sent("/api/suggestions/2/accept")).toHaveLength(0); // skip is not a decision

    await userEvent.keyboard("r");
    expect(await screen.findByText("Only 1 skipped card is left.")).toBeInTheDocument();
    expect(sent("/api/suggestions/1/reject")).toHaveLength(1);

    await userEvent.click(screen.getByRole("button", { name: "Show skipped (1)" }));
    expect(await screen.findByRole("region", { name: "Form of address: Vi ↔ Powder" })).toBeInTheDocument();

    await userEvent.keyboard("z");
    await waitFor(() => expect(sent("/api/suggestions/3/undo")).toHaveLength(1));
  });

  it("does not act on the keys while the admin types in a box", async () => {
    deckServe();
    show("/series/1/suggestions");
    await screen.findByRole("region", { name: "Character: Jinx" });
    await userEvent.click(screen.getByRole("button", { name: "Accept all in Arcane" }));
    // The sheet owns the keys now: A must not accept the card behind it.
    await screen.findByRole("dialog", { name: "Accept all · Arcane" });
    await userEvent.keyboard("a");
    expect(sent("/api/suggestions/3/accept")).toHaveLength(0);
  });
});

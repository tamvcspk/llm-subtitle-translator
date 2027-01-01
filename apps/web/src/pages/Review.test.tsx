import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { Suggestion, SuggestionList } from "../api/types";
import { sent, serve, show } from "../test/render";

const suggestion = (id: number, extra: Partial<Suggestion> = {}): Suggestion => ({
  id,
  series_id: 7,
  series: "Arcane",
  lang: "vi",
  kind: "term",
  source: "facts",
  payload: { source: "Kyber crystal", target: "tinh thể Kyber" },
  evidence: [{ episode: "S01E05", cue: 5, timecode: "00:00:08,000", text: "The Kyber crystal glows", unit_id: 505 }],
  sources: [],
  status: "pending",
  auto_accepted: false,
  decided_at: 0,
  created_at: 1_900_000_000,
  undoable: false,
  edited: false,
  search_display_id: null,
  ...extra,
});

const rule = suggestion(2, {
  kind: "address_rule",
  source: "memory",
  payload: { a: "Vi", b: "Jinx", a_to_b: "chị", b_to_a: "em" },
  evidence: ["Vi: “Come here, kid.”"],
});
const other = suggestion(3, { series_id: 9, series: "Severance", payload: { source: "Lumon", target: "Lumon" } });

function list(items: Suggestion[], counts = { pending: items.length, accepted: 0, rejected: 0 }): SuggestionList {
  const per = new Map<number, { series_id: number; series: string; pending: number }>();
  for (const item of items.filter((i) => i.status === "pending")) {
    const row = per.get(item.series_id) ?? { series_id: item.series_id, series: item.series, pending: 0 };
    row.pending += 1;
    per.set(item.series_id, row);
  }
  return { items, counts, pending: counts.pending, series: [...per.values()] };
}

const shell = {
  "/api/status": { body: { queue: { pending: 0, processing: 0, deferred: 0, done: 0, failed: 0 }, daily_quota_pause: null, providers: [], settings: { key_warnings: [] } } },
  "/api/catalog/status": { body: { synced_at: Date.now() / 1000, attempted_at: null, status: "ok", warning: "", items: 3 } },
  "/api/auth/me": { body: { user: "admin", via: "session", can_change_password: true } },
};

const impact = (would: number, saved = false) => ({ body: { ok: true, saved, stale_now: 0, stale_after: would, would_stale: would } });

/** The worker's side of the inbox: a dry run answers with a count and never writes; a real accept does. */
function inbox(extra: Record<string, unknown> = {}, items: Suggestion[] = [suggestion(1), rule, other]) {
  return {
    ...shell,
    "/api/suggestions/summary": { body: list(items) },
    "/api/suggestions?status=pending": { body: list(items) },
    "/api/suggestions?status=accepted": { body: list([], { pending: 0, accepted: 0, rejected: 0 }) },
    "/api/suggestions?status=rejected": { body: list([], { pending: 0, accepted: 0, rejected: 0 }) },
    "/api/suggestions/1/accept": (body: Record<string, unknown> | null) =>
      body?.dry_run
        ? impact(body.payload ? 2 : 12)
        : { body: { ...impact(12, true).body, suggestion: suggestion(1, { status: "accepted", decided_at: 1, undoable: true }) } },
    "/api/suggestions/2/accept": () => impact(0),
    "/api/suggestions/3/accept": () => impact(4),
    ...extra,
  };
}

afterEach(() => vi.unstubAllGlobals());

describe("Review", () => {
  it("groups what is waiting by series, with its kind, source and evidence", async () => {
    // The series page is addressed by the catalog's id (3), not the worker's own series id (7) the suggestion carries.
    serve(inbox({ "/api/catalog": { body: { status: {}, languages: ["vi"], series: [{ id: 3, title: "Arcane", series_id: 7 }], movies: {} } } }));
    show("/suggestions");
    const arcane = await screen.findByRole("region", { name: "Arcane" });
    expect(await within(arcane).findByRole("link", { name: "Arcane" })).toHaveAttribute("href", "/series/3/glossary");
    expect(within(screen.getByRole("region", { name: "Severance" })).queryByRole("link", { name: "Severance" })).toBeNull(); // no catalog row: plain text
    expect(within(arcane).getByText("2 suggestions waiting")).toBeInTheDocument();
    const term = within(arcane).getByRole("listitem", { name: "Term: Kyber crystal → tinh thể Kyber" });
    expect(within(term).getByText("Story facts")).toBeInTheDocument();
    expect(within(term).getByText("The Kyber crystal glows")).toBeInTheDocument();
    expect(within(term).getByRole("link", { name: "S01E05 · cue 5 · 00:00:08,000" })).toHaveAttribute("href", "/unit/505/subtitles");
    const address = within(arcane).getByRole("listitem", { name: "Form of address: Vi ↔ Jinx" });
    expect(within(address).getByText("Vi calls Jinx “chị”")).toBeInTheDocument();
    expect(within(address).getByText("Vi: “Come here, kid.”")).toBeInTheDocument();
    expect(within(screen.getByRole("region", { name: "Severance" })).getByText("1 suggestion waiting")).toBeInTheDocument();
  });

  it("shows what a research proposal rests on as the sites it came from, each a link of its own that opens in a new tab", async () => {
    const researched = suggestion(1, {
      source: "research",
      evidence: [],
      sources: ["https://www.wikipedia.org/wiki/Fern", "https://fandom.com/wiki/Fern"],
    });
    serve(inbox({}, [researched]));
    show("/suggestions");
    const term = await screen.findByRole("listitem", { name: "Term: Kyber crystal → tinh thể Kyber" });
    expect(within(term).getByText("Research")).toBeInTheDocument();
    const sources = within(term).getByRole("list", { name: "Sources" });
    expect(within(sources).getByText("2 sources")).toBeInTheDocument();
    const wiki = within(sources).getByRole("link", { name: "wikipedia.org" });
    expect(wiki).toHaveAttribute("href", "https://www.wikipedia.org/wiki/Fern");
    expect(wiki).toHaveAttribute("target", "_blank");
    expect(wiki).toHaveAttribute("rel", "noreferrer");
    expect(within(sources).getByRole("link", { name: "fandom.com" })).toBeInTheDocument();
  });

  it("shows Google's Search Suggestions of a research proposal as they came, in a sandboxed frame, and nothing for the other sources", async () => {
    const html = '<div class="container"><a class="chip" href="https://www.google.com/search?q=fern">fern vietnamese</a></div>';
    const researched = suggestion(1, { source: "research", evidence: [], search_display_id: 41 });
    serve(
      inbox(
        {
          "/api/suggestions/search/41": { body: { id: 41, series_id: 7, lang: "vi", html, queries: ["fern vietnamese"], created_at: 1_900_000_000 } },
        },
        [researched, rule],
      ),
    );
    show("/suggestions");
    const term = await screen.findByRole("listitem", { name: "Term: Kyber crystal → tinh thể Kyber" });
    const frame = await within(term).findByTitle("Google Search Suggestions");
    expect(frame).toHaveAttribute("sandbox", "allow-popups allow-popups-to-escape-sandbox"); // no scripts, no access to the console
    expect(frame.getAttribute("srcdoc")).toContain(html); // Google's HTML, unchanged
    expect(frame.getAttribute("srcdoc")).toContain('<base target="_blank">');
    expect(within(screen.getByRole("listitem", { name: "Form of address: Vi ↔ Jinx" })).queryByTitle("Google Search Suggestions")).toBeNull();
  });

  it("does not run per-card dry runs on load; counts affected translations only when the disclosure is opened", async () => {
    serve(inbox());
    show("/suggestions");
    const term = await screen.findByRole("listitem", { name: "Term: Kyber crystal → tinh thể Kyber" });
    expect(sent("/api/suggestions/1/accept")).toHaveLength(0);
    expect(sent("/api/suggestions/2/accept")).toHaveLength(0);
    expect(sent("/api/suggestions/3/accept")).toHaveLength(0);
    await userEvent.click(within(term).getByText("Affected translations"));
    expect(await within(term).findByText("Accepting flags 12 translations stale. Nothing is redone.")).toBeInTheDocument();
    expect(sent("/api/suggestions/1/accept")).toEqual([{ dry_run: true }]);
    expect(sent("/api/suggestions/2/accept")).toHaveLength(0);
  });

  it("does not invalidate or refetch other cards' dry-run impact after accepting one card", async () => {
    serve(inbox());
    show("/suggestions");
    const term = await screen.findByRole("listitem", { name: "Term: Kyber crystal → tinh thể Kyber" });
    await userEvent.click(within(term).getByText("Affected translations"));
    await within(term).findByText("Accepting flags 12 translations stale. Nothing is redone.");
    await userEvent.click(within(term).getByRole("button", { name: "Accept Kyber crystal → tinh thể Kyber" }));
    await screen.findByText(/Accepted “Kyber crystal → tinh thể Kyber”/);
    await waitFor(() => expect(vi.mocked(fetch).mock.calls.some(([input]) => String(input) === "/api/suggestions?status=pending")).toBe(true));
    expect(sent("/api/suggestions/1/accept").filter((body) => body?.dry_run)).toHaveLength(1);
    expect(sent("/api/suggestions/2/accept")).toHaveLength(0);
  });

  it("runs parallel accepts independently without stopping or losing either card's notice", async () => {
    let resolveFirst!: (value: Response) => void;
    let resolveSecond!: (value: Response) => void;
    const base = inbox();
    const jsonResponse = (body: unknown) =>
      new Response(JSON.stringify(body), { status: 200, headers: { "Content-Type": "application/json" } });
    vi.stubGlobal(
      "fetch",
      vi.fn((input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        if (url === "/api/suggestions/1/accept" && init?.method === "POST") {
          return new Promise<Response>((resolve) => {
            resolveFirst = resolve;
          });
        }
        if (url === "/api/suggestions/2/accept" && init?.method === "POST") {
          return new Promise<Response>((resolve) => {
            resolveSecond = resolve;
          });
        }
        const entry = (base as Record<string, unknown>)[url] as { body: unknown } | undefined;
        if (!entry) return Promise.resolve(new Response(JSON.stringify({ error: "not found" }), { status: 404, headers: { "Content-Type": "application/json" } }));
        return Promise.resolve(jsonResponse(entry.body));
      }),
    );
    show("/suggestions");
    const btn1 = await screen.findByRole("button", { name: "Accept Kyber crystal → tinh thể Kyber" });
    const btn2 = screen.getByRole("button", { name: "Accept Vi ↔ Jinx" });
    await userEvent.click(btn1);
    await userEvent.click(btn2);
    // Both cards are busy simultaneously (neither stopped the other).
    expect(screen.getAllByText("Applying and counting affected translations…")).toHaveLength(2);
    resolveFirst(
      jsonResponse({
        ...impact(12, true).body,
        suggestion: suggestion(1, { status: "accepted", decided_at: 1, undoable: true }),
      }),
    );
    expect(await screen.findByText(/Accepted “Kyber crystal → tinh thể Kyber”/)).toBeInTheDocument();
    // Second card is still in flight.
    expect(screen.getAllByText("Applying and counting affected translations…")).toHaveLength(1);
    resolveSecond(
      jsonResponse({
        ...impact(0, true).body,
        suggestion: { ...rule, status: "accepted", decided_at: 2, undoable: true },
      }),
    );
    expect(await screen.findByText(/Accepted “Vi ↔ Jinx”/)).toBeInTheDocument();
    expect(screen.getByText(/Accepted “Kyber crystal → tinh thể Kyber”/)).toBeInTheDocument();
  });

  it("accepts with one tap, says what it did, and Undo puts it back", async () => {
    serve(inbox({ "/api/suggestions/1/undo": { body: { ...impact(12, true).body, suggestion: suggestion(1) } } }));
    show("/suggestions");
    await userEvent.click(await screen.findByRole("button", { name: "Accept Kyber crystal → tinh thể Kyber" }));
    const notice = await screen.findByText(/Accepted “Kyber crystal → tinh thể Kyber”\. 12 translations are now Stale; none is redone\./);
    await waitFor(() => expect(sent("/api/suggestions/1/accept").filter((body) => !body?.dry_run)).toEqual([{}]));
    await userEvent.click(within(notice.closest("[role=status]") as HTMLElement).getByRole("button", { name: "Undo" }));
    await waitFor(() => expect(sent("/api/suggestions/1/undo")).toHaveLength(1));
    expect(await screen.findByText(/Undone: “Kyber crystal → tinh thể Kyber” is back in the inbox\./)).toBeInTheDocument();
  });

  it("takes the Undo button off an older notice once that card was undone some other way", async () => {
    const accepted = suggestion(1, { status: "accepted", decided_at: 1_900_000_100, undoable: true });
    serve(
      inbox({
        "/api/suggestions?status=accepted": { body: list([accepted], { pending: 0, accepted: 1, rejected: 0 }) },
        "/api/suggestions/1/undo": { body: { ...impact(12, true).body, suggestion: suggestion(1) } },
      }),
    );
    show("/suggestions");
    await userEvent.click(await screen.findByRole("button", { name: "Accept Kyber crystal → tinh thể Kyber" }));
    const notice = (await screen.findByText(/Accepted “Kyber crystal → tinh thể Kyber”\. 12 translations are now Stale/)).closest("[role=status]") as HTMLElement;
    expect(within(notice).getByRole("button", { name: "Undo" })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("tab", { name: /History/ }));
    const item = await screen.findByRole("listitem", { name: "Term: Kyber crystal → tinh thể Kyber" });
    await userEvent.click(within(item).getByRole("button", { name: /^Undo/ }));
    await waitFor(() => expect(sent("/api/suggestions/1/undo")).toHaveLength(1));
    expect(await screen.findByText(/Undone: “Kyber crystal → tinh thể Kyber” is back in the inbox\./)).toBeInTheDocument();
    // The old notice stays as a record, but its Undo would now undo a card that is already back.
    expect(within(notice).queryByRole("button", { name: "Undo" })).toBeNull();
  });

  it("shows the stages a proposal has beyond the first when it is edited, since the boxes only edit the first", async () => {
    const staged = suggestion(2, {
      kind: "address_rule",
      source: "memory",
      payload: { a: "Vi", b: "Jinx", stages: [{ a_to_b: "chị", b_to_a: "em" }, { from: "S01E03", a_to_b: "tôi", b_to_a: "em" }] },
      evidence: [],
    });
    serve(inbox({}, [staged]));
    show("/suggestions");
    await userEvent.click(await screen.findByRole("button", { name: "Edit Vi ↔ Jinx" }));
    const sheet = await screen.findByRole("dialog", { name: "Edit, then accept" });
    const later = within(sheet).getByLabelText("Later stages");
    expect(later).toHaveTextContent("From S01E03: Vi calls Jinx “tôi” · Jinx calls Vi “em”");
    expect(later).not.toHaveTextContent("Base");
    expect(within(sheet).getByText(/the boxes above edit the first stage/i)).toBeInTheDocument();
  });

  it("edits then accepts: the count follows the edit and the edited text is what is sent", async () => {
    serve(inbox());
    show("/suggestions");
    await userEvent.click(await screen.findByRole("button", { name: "Edit Kyber crystal → tinh thể Kyber" }));
    const sheet = await screen.findByRole("dialog", { name: "Edit, then accept" });
    const target = within(sheet).getByRole("textbox", { name: "Translation" });
    await userEvent.clear(target);
    await userEvent.type(target, "đá Kyber");
    expect(await within(sheet).findByText("Accepting flags 2 translations stale. Nothing is redone.")).toBeInTheDocument();
    expect(sent("/api/suggestions/1/accept").at(-1)).toEqual({ dry_run: true, payload: { source: "Kyber crystal", target: "đá Kyber" } });
    await userEvent.click(within(sheet).getByRole("button", { name: "Accept edited" }));
    await waitFor(() =>
      expect(sent("/api/suggestions/1/accept").filter((body) => !body?.dry_run)).toEqual([{ payload: { source: "Kyber crystal", target: "đá Kyber" } }]),
    );
    expect(await screen.findByText(/Accepted “Kyber crystal → tinh thể Kyber”/)).toBeInTheDocument();
  });

  it("will not accept an edit that leaves a box empty", async () => {
    serve(inbox());
    show("/suggestions");
    await userEvent.click(await screen.findByRole("button", { name: "Edit Vi ↔ Jinx" }));
    const sheet = await screen.findByRole("dialog", { name: "Edit, then accept" });
    await userEvent.clear(within(sheet).getByRole("textbox", { name: "First calls second" }));
    await userEvent.clear(within(sheet).getByRole("textbox", { name: "Second calls first" }));
    expect(within(sheet).getByText("Say how at least one of them addresses the other.")).toBeInTheDocument();
    expect(within(sheet).getByRole("button", { name: "Accept edited" })).toBeDisabled();
  });

  it("rejects, and says it will not be proposed again", async () => {
    serve(inbox({ "/api/suggestions/3/reject": { body: { ok: true, suggestion: suggestion(3, { status: "rejected" }) } } }));
    show("/suggestions");
    await userEvent.click(await screen.findByRole("button", { name: "Reject Lumon → Lumon" }));
    expect(await screen.findByText("Rejected “Lumon → Lumon”. It will not be proposed again.")).toBeInTheDocument();
    expect(sent("/api/suggestions/3/reject")).toHaveLength(1);
  });

  it("accepts all of one series after showing the number and what it would flag, and sends the number it showed", async () => {
    serve(
      inbox({
        "/api/suggestions/bulk": (body: Record<string, unknown> | null) =>
          body?.dry_run
            ? { body: { ok: true, saved: false, count: 2, would_stale: 12 } }
            : { body: { ok: true, saved: true, count: 2, would_stale: 12, failed: [], series: "Arcane" } },
      }),
    );
    show("/suggestions");
    await userEvent.click(await screen.findByRole("button", { name: "Accept all in Arcane" }));
    const sheet = await screen.findByRole("dialog", { name: "Accept all · Arcane" });
    expect(within(sheet).getByText(/Accept 2 suggestions for Arcane\?/)).toBeInTheDocument();
    expect(await within(sheet).findByText("Accepting flags 12 translations stale. Nothing is redone.")).toBeInTheDocument();
    expect(sent("/api/suggestions/bulk")[0]).toEqual({ series_id: 7, dry_run: true });
    await userEvent.click(within(sheet).getByRole("button", { name: "Accept 2" }));
    await waitFor(() => expect(sent("/api/suggestions/bulk")).toContainEqual({ series_id: 7, expect: 2 }));
    expect(await screen.findByText(/Accepted 2 suggestions for Arcane\. 12 translations are now Stale; none is redone\./)).toBeInTheDocument();
    // F3: confirming Accept all must not fire an extra dry_run bulk request while the sheet closes.
    expect(sent("/api/suggestions/bulk")).toEqual([
      { series_id: 7, dry_run: true },
      { series_id: 7, expect: 2 },
    ]);
  });

  it("stops the accept-all when the list has changed since the number was shown", async () => {
    serve(inbox({ "/api/suggestions/bulk": { body: { ok: true, saved: false, count: 3, would_stale: 1 } } }));
    show("/suggestions");
    await userEvent.click(await screen.findByRole("button", { name: "Accept all in Arcane" }));
    const sheet = await screen.findByRole("dialog", { name: "Accept all · Arcane" });
    expect(await within(sheet).findByText(/The list has changed: 3 suggestions are waiting now/)).toBeInTheDocument();
    expect(within(sheet).getByRole("button", { name: "Accept 2" })).toBeDisabled();
  });

  it("keeps what was decided in History, marks the ones auto-accepted, and undoes them", async () => {
    const auto = suggestion(5, { status: "accepted", auto_accepted: true, undoable: true, decided_at: 1_900_000_100, source: "research" });
    const edited = suggestion(6, { status: "accepted", edited: true, undoable: true, decided_at: 1_900_000_050, payload: { source: "Gem", target: "Ngọc" } });
    const no = suggestion(7, { status: "rejected", decided_at: 1_900_000_000, payload: { source: "Zed", target: "Zed" } });
    serve(
      inbox({
        "/api/suggestions/summary": { body: list([], { pending: 0, accepted: 2, rejected: 1 }) },
        "/api/suggestions?status=accepted": { body: list([auto, edited], { pending: 0, accepted: 2, rejected: 1 }) },
        "/api/suggestions?status=rejected": { body: list([no], { pending: 0, accepted: 2, rejected: 1 }) },
        "/api/suggestions/5/undo": { body: { ...impact(3, true).body, suggestion: { ...auto, status: "pending", auto_accepted: false } } },
      }),
    );
    show("/suggestions?tab=history");
    const item = await screen.findByRole("listitem", { name: "Term: Kyber crystal → tinh thể Kyber" });
    expect(within(item).getByText("Auto")).toBeInTheDocument();
    expect(within(item).getByText("Research")).toBeInTheDocument();
    expect(screen.getByText("Edited")).toBeInTheDocument();
    expect(screen.getByRole("listitem", { name: "Term: Zed → Zed" })).toHaveTextContent("not proposed again");
    const undos = screen.getAllByRole("button", { name: /^Undo/ });
    expect(undos).toHaveLength(2); // only the accepted ones
    await userEvent.click(undos[0] as HTMLElement);
    await waitFor(() => expect(sent("/api/suggestions/5/undo")).toHaveLength(1));
    expect(await screen.findByText(/is back in the inbox\. 3 translations are Stale again; none is redone\./)).toBeInTheDocument();
  });

  it("says so when nothing is waiting", async () => {
    serve(inbox({}, []));
    show("/suggestions");
    expect(await screen.findByText("Nothing is waiting for review.")).toBeInTheDocument();
  });

  it("shows the error when a decision is refused", async () => {
    serve(inbox({ "/api/suggestions/3/reject": { status: 400, body: { error: "this suggestion was already accepted" } } }));
    show("/suggestions");
    await userEvent.click(await screen.findByRole("button", { name: "Reject Lumon → Lumon" }));
    expect(await screen.findByText("this suggestion was already accepted")).toBeInTheDocument();
  });
});

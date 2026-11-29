import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { episode, series, seriesPage } from "../../test/fixtures";
import { sent, serve, show } from "../../test/render";

const status = { synced_at: null, attempted_at: null, status: "ok", warning: "", items: 3 };

const base = {
  "/api/status": {
    body: { queue: { pending: 0, processing: 0, deferred: 0, done: 0, failed: 0 }, daily_quota_pause: null, providers: [], settings: { key_warnings: [] } },
  },
  "/api/catalog/status": { body: status },
  "/api/auth/me": { body: { user: "admin", via: "session", can_change_password: true } },
  "/api/catalog/series/1": { body: seriesPage([episode(1), episode(2)]) },
  "/api/catalog": {
    body: {
      status,
      languages: ["vi"],
      series: [series({ id: 1, title: "Arcane", series_id: 9 }), series({ id: 4, title: "Cyberpunk", series_id: 12 })],
      movies: { count: 0, missing: {}, failed: {}, ignored: {} },
    },
  },
};

const doc = {
  version: 1,
  target_lang: "vi",
  terms: [{ source: "Enforcer", target: "Cảnh vệ", aliases: ["Enforcers"], locked: true, note: "Piltover police", from: "S01E01" }],
  characters: [{ name: "Vi", target: "Vi" }],
  address_rules: [{ a: "Vi", b: "Powder", a_to_b: "chị–em", b_to_a: "em–chị", from: "S01E01" }],
};

const answer = { lang: "vi", exists: true, doc, yaml: "terms:\n- source: Enforcer\n", version: 4, stale_units: 0 };

const overview = (cards: unknown[] = []) => ({
  series: { id: 9, title: "Arcane" },
  lang: "vi",
  preset: "",
  style: {},
  effective: { formality: "neutral", profanity: "soften", localization: "balanced" },
  presets: [],
  cards,
});

function glossary(extra: Record<string, unknown> = {}, impact = { stale_now: 0, stale_after: 3, would_stale: 3 }) {
  return {
    ...base,
    "/api/series/9/glossary?lang=vi": (body: Record<string, unknown> | null) =>
      body === null ? { body: answer } : { body: { ok: true, saved: body.dry_run !== true, version: body.dry_run ? null : 5, ...impact } },
    // The one Save of the workspace (P20a): the editor counts and saves through it, with the version the draft was made on.
    "/api/series/9/glossary/bulk?lang=vi": (body: Record<string, unknown> | null) => ({
      body: { ok: true, saved: body?.dry_run !== true, version: body?.dry_run ? null : 5, ...impact },
    }),
    "/api/series/9/style?lang=vi": { body: overview() },
    ...extra,
  };
}

const puts = (path = "/api/series/9/glossary/bulk?lang=vi") => sent(path).filter((body) => body !== null);
const imports = () => puts("/api/series/9/glossary?lang=vi");

afterEach(() => vi.unstubAllGlobals());

describe("Series Glossary tab", () => {
  it("shows the version, the terms and the forms of address of the stored glossary", async () => {
    serve(glossary());
    show("/series/1/glossary");
    expect(await screen.findByText("Version v4")).toBeInTheDocument();
    const term = screen.getByRole("region", { name: "Term 1" });
    expect(within(term).getByRole("textbox", { name: "Source" })).toHaveValue("Enforcer");
    expect(within(term).getByRole("textbox", { name: "Target" })).toHaveValue("Cảnh vệ");
    expect(within(term).getByRole("checkbox", { name: /Locked/ })).toBeChecked();
    expect(within(term).getByRole("textbox", { name: "From episode" })).toHaveValue("S01E01");
    expect(within(term).getByText("Also matches: Enforcers")).toBeInTheDocument();
    expect(screen.queryByRole("region", { name: "Form of address 1" })).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("radio", { name: "Forms of address (1)" }));
    const rule = screen.getByRole("region", { name: "Form of address 1" });
    expect(within(rule).getByRole("textbox", { name: /A calls B/ })).toHaveValue("chị–em");
    expect(screen.getByText("No changes.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Save" })).toBeDisabled();
    // Characters have a tab of their own, not a sub-tab here.
    expect(screen.queryByRole("heading", { name: "Characters" })).not.toBeInTheDocument();
  });

  it("groups address rules by pair, filters rows, and cleans up duplicates", async () => {
    const dupDoc = {
      version: 1,
      target_lang: "vi",
      terms: [
        { source: "Enforcer", target: "Cảnh vệ" },
        { source: "Hextech", target: "Hextech" },
      ],
      address_rules: [
        { a: "Vi", b: "Powder", a_to_b: "chị–em", b_to_a: "em–chị" },
        { a: "Powder", b: "Vi", a_to_b: "em–chị", b_to_a: "chị–em", from: "S01E03" },
        { a: "Vi", b: "Powder", a_to_b: "tôi–cô", b_to_a: "tôi–chị", from: "S02E01" },
      ],
    };
    serve(
      glossary({
        "/api/series/9/glossary?lang=vi": (body: Record<string, unknown> | null) =>
          body === null
            ? { body: { ...answer, doc: dupDoc } }
            : { body: { ok: true, saved: body.dry_run !== true, version: body.dry_run ? null : 5, stale_now: 0, stale_after: 1, would_stale: 1 } },
      }),
    );
    show("/series/1/glossary");
    await screen.findByRole("region", { name: "Term 1" });
    await userEvent.type(screen.getByRole("textbox", { name: "Filter glossary" }), "hex");
    expect(screen.queryByRole("region", { name: "Term 1" })).not.toBeInTheDocument();
    expect(screen.getByRole("region", { name: "Term 2" })).toBeInTheDocument();

    await userEvent.clear(screen.getByRole("textbox", { name: "Filter glossary" }));
    await userEvent.click(screen.getByRole("radio", { name: "Forms of address (3)" }));
    const pairGroup = screen.getByRole("region", { name: "Vi ↔ Powder" });
    expect(within(pairGroup).getByText("3 stages")).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "Clean up duplicates (1)" }));
    expect(screen.getByRole("radio", { name: "Forms of address (2)" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Clean up duplicates/ })).not.toBeInTheDocument();
    expect(screen.getByText(/Unsaved · 1 change/)).toBeInTheDocument();
  });

  it("folds a rule written with an alias into the character, says so, and merges it on Clean up duplicates (P19b)", async () => {
    const aliasDoc = {
      version: 1,
      target_lang: "vi",
      characters: [{ name: "Caroline Miller", aliases: ["Carolyn Miller"] }, { name: "Malcolm" }],
      address_rules: [
        { a: "Malcolm", b: "Caroline Miller", a_to_b: "em–cô", b_to_a: "cô–em" },
        { a: "Malcolm", b: "Carolyn Miller", a_to_b: "em–cô", b_to_a: "cô–em", from: "S02E01" },
      ],
    };
    serve(
      glossary({
        "/api/series/9/glossary?lang=vi": (body: Record<string, unknown> | null) =>
          body === null
            ? { body: { ...answer, doc: aliasDoc } }
            : { body: { ok: true, saved: body.dry_run !== true, version: body.dry_run ? null : 5, stale_now: 0, stale_after: 1, would_stale: 1 } },
      }),
    );
    show("/series/1/glossary");
    await userEvent.click(await screen.findByRole("radio", { name: "Forms of address (2)" }));
    const group = screen.getByRole("region", { name: "Malcolm ↔ Caroline Miller" });
    expect(within(group).getByText("2 stages")).toBeInTheDocument();
    expect(within(group).getByText("Written via alias: Carolyn Miller (merges on Clean up duplicates)")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Clean up duplicates (1)" }));
    expect(screen.getByRole("radio", { name: "Forms of address (1)" })).toBeInTheDocument();
    expect(screen.queryByText(/Written via alias/)).not.toBeInTheDocument();
  });

  it("says a rule written with an alias merges only when Clean up duplicates would merge it (R19-7)", async () => {
    const lone = {
      version: 1,
      target_lang: "vi",
      characters: [{ name: "Caroline Miller", aliases: ["Carolyn Miller"] }, { name: "Malcolm" }],
      address_rules: [{ a: "Malcolm", b: "Carolyn Miller", a_to_b: "em–cô", b_to_a: "cô–em" }],
    };
    serve(glossary({ "/api/series/9/glossary?lang=vi": { body: { ...answer, doc: lone } } }));
    show("/series/1/glossary");
    await userEvent.click(await screen.findByRole("radio", { name: "Forms of address (1)" }));
    expect(screen.getByText("Written via alias: Carolyn Miller")).toBeInTheDocument();
    expect(screen.queryByText(/merges on Clean up duplicates/)).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Clean up duplicates/ })).not.toBeInTheDocument();
  });

  it("warns, without blocking, on an old rule for Mom, and names stages that disagree", async () => {
    const oldDoc = {
      version: 1,
      target_lang: "vi",
      characters: [{ name: "Malcolm" }, { name: "Lois" }],
      address_rules: [
        { a: "Malcolm", b: "Mom", a_to_b: "con–mẹ", b_to_a: "mẹ–con" },
        { a: "Malcolm", b: "Lois", a_to_b: "con–mẹ", b_to_a: "mẹ–con" },
        { a: "Lois", b: "Malcolm", a_to_b: "tôi–anh", b_to_a: "tôi–em" },
      ],
    };
    serve(
      glossary({
        "/api/series/9/glossary?lang=vi": (body: Record<string, unknown> | null) =>
          body === null ? { body: { ...answer, doc: oldDoc } } : { body: { ok: true, saved: false, version: null, stale_now: 0, stale_after: 0, would_stale: 0 } },
      }),
    );
    show("/series/1/glossary");
    await userEvent.click(await screen.findByRole("radio", { name: "Forms of address (3)" }));
    const mom = screen.getByRole("region", { name: "Malcolm ↔ Mom" });
    expect(within(mom).getByRole("note")).toHaveTextContent('"Mom" is a generic form of address, not a character.');
    expect(within(mom).getByRole("textbox", { name: "Person B" })).toHaveValue("Mom"); // kept as it was stored
    expect(screen.getByText("Conflicting stages")).toBeInTheDocument(); // Malcolm ↔ Lois say two things about the same window
    expect(screen.queryByText(/Unsaved/)).not.toBeInTheDocument(); // reading it changed nothing
  });

  it("counts what a change flags, live, and saves the whole document only after a confirmation", async () => {
    serve(glossary());
    show("/series/1/glossary");
    const target = within(await screen.findByRole("region", { name: "Term 1" })).getByRole("textbox", { name: "Target" });
    await userEvent.clear(target);
    await userEvent.type(target, "Cảnh sát");
    expect(await screen.findByText("Saving flags 3 episodes stale.")).toBeInTheDocument();
    expect(screen.getByText(/Unsaved · 1 change/)).toBeInTheDocument();
    const dry = puts().at(-1) as { doc: typeof doc; dry_run: boolean; base_version: number };
    expect(dry.dry_run).toBe(true);
    expect(dry.base_version).toBe(4); // the version the draft was made on, so the worker can tell when it moved on
    // What the form does not edit (aliases, characters, version) is sent back as it was.
    expect(dry.doc.terms[0]).toMatchObject({ source: "Enforcer", target: "Cảnh sát", aliases: ["Enforcers"], locked: true });
    expect(dry.doc.characters).toEqual([{ name: "Vi", target: "Vi" }]);

    await userEvent.click(screen.getByRole("button", { name: "Save" }));
    const sheet = await screen.findByRole("dialog");
    expect(within(sheet).getByText(/Saving flags 3 episodes stale. Nothing is retranslated./)).toBeInTheDocument();
    expect(puts().filter((body) => body?.dry_run !== true)).toEqual([]);
    await userEvent.click(within(sheet).getByRole("button", { name: "Confirm" }));
    await waitFor(() => expect(puts().filter((body) => body?.dry_run !== true)).toHaveLength(1));
    expect(puts().filter((body) => body?.dry_run !== true)[0]).toEqual({ base_version: 4, doc: dry.doc });
  });

  it("saves at once when no translation is affected, and ignores a row nobody filled in", async () => {
    serve(glossary({}, { stale_now: 0, stale_after: 0, would_stale: 0 }));
    show("/series/1/glossary");
    await userEvent.click(await screen.findByRole("button", { name: "Add term" }));
    expect(screen.getByRole("region", { name: "Term 2" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Save" })).toBeDisabled();
    expect(screen.getByText("No changes.")).toBeInTheDocument();

    const second = screen.getByRole("region", { name: "Term 2" });
    await userEvent.type(within(second).getByRole("textbox", { name: "Source" }), "Hextech");
    await userEvent.type(within(second).getByRole("textbox", { name: "Target" }), "Hextech");
    expect(await screen.findByText("No translation is affected.")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Save" }));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    await waitFor(() => expect(puts().filter((body) => body?.dry_run !== true)).toHaveLength(1));
  });

  it("deletes a term from the form and counts the effect of that", async () => {
    serve(glossary());
    show("/series/1/glossary");
    await userEvent.click(await screen.findByRole("button", { name: "Delete term 1" }));
    expect(screen.queryByRole("region", { name: "Term 1" })).not.toBeInTheDocument();
    expect(await screen.findByText("Saving flags 3 episodes stale.")).toBeInTheDocument();
    expect((puts().at(-1) as { doc: { terms?: unknown } }).doc.terms).toBeUndefined();
  });

  it("shows the path the worker names when the glossary is refused, and keeps Save off", async () => {
    serve({
      ...glossary(),
      "/api/series/9/glossary/bulk?lang=vi": { status: 400, body: { error: "terms[0].from: expected 'S01E06', got '1x06'" } },
    });
    show("/series/1/glossary");
    const from = within(await screen.findByRole("region", { name: "Term 1" })).getByRole("textbox", { name: "From episode" });
    await userEvent.clear(from);
    await userEvent.type(from, "1x06");
    expect(within(screen.getByRole("region", { name: "Term 1" })).getByText("Use S01E06, or S01E06 00:32:10")).toBeInTheDocument();
    expect(await screen.findByText("terms[0].from: expected 'S01E06', got '1x06'")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Save" })).toBeDisabled();
  });

  it("imports pasted YAML after counting its effect, and says where a broken one is wrong", async () => {
    serve({
      ...glossary(),
      "/api/series/9/glossary?lang=vi": (body: Record<string, unknown> | null) => {
        if (body === null) return { body: answer };
        const yaml = String(body.yaml ?? "");
        if (yaml.includes("broken")) return { status: 400, body: { error: "terms[0]: missing required field 'target'" } };
        return { body: { ok: true, saved: body.dry_run !== true, version: body.dry_run ? null : 5, stale_now: 0, stale_after: 5, would_stale: 5 } };
      },
    });
    show("/series/1/glossary");
    await userEvent.click(await screen.findByRole("button", { name: "Import YAML" }));
    const sheet = await screen.findByRole("dialog");
    expect(within(sheet).getByRole("button", { name: "Import" })).toBeDisabled();

    const box = within(sheet).getByRole("textbox", { name: "Or paste it here" });
    await userEvent.click(box);
    await userEvent.paste("terms:\n  - source: broken\n");
    expect(await within(sheet).findByText("terms[0]: missing required field 'target'")).toBeInTheDocument();
    expect(within(sheet).getByRole("button", { name: "Import" })).toBeDisabled();

    await userEvent.clear(box);
    await userEvent.click(box);
    await userEvent.paste("terms:\n  - source: Enforcer\n    target: Cảnh vệ\n");
    expect(await within(sheet).findByText(/Importing flags 5 episodes stale. The current glossary is kept in History./)).toBeInTheDocument();
    await userEvent.click(within(sheet).getByRole("button", { name: "Import" }));
    await waitFor(() => expect(imports().filter((body) => body?.dry_run !== true)).toHaveLength(1));
    expect(imports().filter((body) => body?.dry_run !== true)[0]).toEqual({ yaml: "terms:\n  - source: Enforcer\n    target: Cảnh vệ\n" });
  });

  describe("when the worker's glossary changes under an open draft (FR-10.6.3, criterion 28c-e)", () => {
    const history = {
      "/api/series/9/glossary/history?lang=vi": {
        body: { lang: "vi", items: [{ version: 4, at: 1_800_000_000, note: "research", source: "research", terms: 1, characters: 1, address_rules: 1 }] },
      },
    };

    /** The worker has moved on to `latest` (version 5) as soon as it is told so; a count or Save made on version 4 is refused. */
    function moved(latest: Record<string, unknown>, { saveRefused = false }: { saveRefused?: boolean } = {}) {
      const state: { current: Record<string, unknown> & { version: number } } = { current: answer };
      const refuse = { status: 409, body: { error: "the glossary is at version 5 now; read it again and merge before saving", version: 5 } };
      serve(
        glossary({
          ...history,
          "/api/series/9/glossary?lang=vi": () => ({ body: state.current }),
          "/api/series/9/glossary/bulk?lang=vi": (body: Record<string, unknown> | null) => {
            if (body?.base_version !== state.current.version || (saveRefused && body?.dry_run !== true)) return refuse;
            return { body: { ok: true, saved: body?.dry_run !== true, version: body?.dry_run ? null : 6, stale_now: 0, stale_after: 2, would_stale: 2 } };
          },
        }),
      );
      return () => {
        state.current = { ...answer, version: 5, doc: latest };
      };
    }

    it("keeps what was typed, takes what Research wrote, and says so without asking anything", async () => {
      const worker = moved({ ...doc, terms: [...doc.terms, { source: "Hextech", target: "Hextech" }] });
      show("/series/1/glossary");
      const target = within(await screen.findByRole("region", { name: "Term 1" })).getByRole("textbox", { name: "Target" });
      worker(); // Research writes while the admin is typing
      await userEvent.clear(target);
      await userEvent.type(target, "Cảnh sát");

      expect(await screen.findByText("Glossary updated")).toBeInTheDocument();
      expect(await screen.findByText(/Research changed an entry while you were editing. Your changes were kept./)).toBeInTheDocument();
      // What Research wrote is marked on its row and listed under Details; nothing of the draft's own is lost.
      expect(within(screen.getByRole("region", { name: "Term 2" })).getByText("Updated")).toBeInTheDocument();
      await userEvent.click(screen.getByRole("button", { name: "Details" }));
      expect(await screen.findByText(/\+ Term Hextech/)).toBeInTheDocument();
      expect(screen.getByText(/Your 1 edit is untouched/)).toBeInTheDocument();
      await userEvent.click(screen.getByRole("button", { name: "Close" }));
      expect(within(screen.getByRole("region", { name: "Term 1" })).getByRole("textbox", { name: "Target" })).toHaveValue("Cảnh sát");
      expect(within(screen.getByRole("region", { name: "Term 2" })).getByRole("textbox", { name: "Source" })).toHaveValue("Hextech");
      expect(screen.getByText("Version v5")).toBeInTheDocument();
      expect(screen.queryByRole("region", { name: "Conflicts" })).not.toBeInTheDocument();

      // The count and the Save now say they were made on version 5: nothing is written over what Research wrote.
      expect(await screen.findByText("Saving flags 2 episodes stale.")).toBeInTheDocument();
      expect((puts().at(-1) as { base_version: number }).base_version).toBe(5);
      await userEvent.click(screen.getByRole("button", { name: "Dismiss" }));
      // the Details sheet closed a moment ago and its title stays until the drawer's exit transition ends: wait for it
      await waitFor(() => expect(screen.queryByText("Glossary updated")).not.toBeInTheDocument());
    });

    it("turns a clash into a card, keeps Save off until it is decided, and takes either side", async () => {
      const worker = moved({ ...doc, terms: [{ ...doc.terms[0]!, target: "Lính gác" }] });
      show("/series/1/glossary");
      const target = within(await screen.findByRole("region", { name: "Term 1" })).getByRole("textbox", { name: "Target" });
      worker();
      await userEvent.clear(target);
      await userEvent.type(target, "Cảnh sát");

      const conflicts = await screen.findByRole("region", { name: "Conflicts" });
      expect(within(conflicts).getByText("Conflicts (1)")).toBeInTheDocument();
      const card = within(conflicts).getByRole("region", { name: "Conflict: Enforcer" });
      expect(within(card).getByText(/target: Cảnh vệ/)).toBeInTheDocument(); // base
      expect(within(card).getByText(/target: Lính gác/)).toBeInTheDocument(); // theirs
      expect(await within(card).findByText("Theirs · Research")).toBeInTheDocument();
      expect(within(card).getByText(/target: Cảnh sát/)).toBeInTheDocument(); // mine
      expect(screen.getByText(/Resolve 1 conflict to save/)).toBeInTheDocument();
      expect(screen.getByRole("button", { name: "Save" })).toBeDisabled();

      await userEvent.click(within(card).getByRole("button", { name: "Take theirs: Enforcer" }));
      // The card shrinks to one line that can be taken back until Save; nothing is left to decide.
      expect(screen.queryByText(/Conflicts \(/)).not.toBeInTheDocument();
      expect(screen.getByText("✓ Enforcer: took theirs")).toBeInTheDocument();
      expect(within(screen.getByRole("region", { name: "Term 1" })).getByRole("textbox", { name: "Target" })).toHaveValue("Lính gác");

      await userEvent.click(screen.getByRole("button", { name: "Undo: Enforcer" }));
      expect(await screen.findByText("Conflicts (1)")).toBeInTheDocument();
      expect(within(screen.getByRole("region", { name: "Term 1" })).getByRole("textbox", { name: "Target" })).toHaveValue("Cảnh sát");
      expect(screen.getByRole("button", { name: "Save" })).toBeDisabled();
    });

    it("keeps the draft's own side when told to, and then counts and saves on the new version", async () => {
      const worker = moved({ ...doc, terms: [{ ...doc.terms[0]!, target: "Lính gác" }] });
      show("/series/1/glossary");
      const target = within(await screen.findByRole("region", { name: "Term 1" })).getByRole("textbox", { name: "Target" });
      worker();
      await userEvent.clear(target);
      await userEvent.type(target, "Cảnh sát");
      await userEvent.click(await screen.findByRole("button", { name: "Keep mine: Enforcer" }));
      expect(within(screen.getByRole("region", { name: "Term 1" })).getByRole("textbox", { name: "Target" })).toHaveValue("Cảnh sát");
      expect(await screen.findByText("Saving flags 2 episodes stale.")).toBeInTheDocument();
      await userEvent.click(screen.getByRole("button", { name: "Save" }));
      await userEvent.click(within(await screen.findByRole("dialog")).getByRole("button", { name: "Confirm" }));
      await waitFor(() => expect(puts().filter((body) => body?.dry_run !== true)).toHaveLength(1));
      expect((puts().filter((body) => body?.dry_run !== true)[0] as { base_version: number }).base_version).toBe(5);
    });

    it("does not hand the admin a 409: a Save the worker refuses is read again and merged", async () => {
      // The worker answers the count (no change yet), then moves on just before Save, which it refuses.
      const state: { current: Record<string, unknown> } = { current: answer };
      serve(
        glossary({
          ...history,
          "/api/series/9/glossary?lang=vi": () => ({ body: state.current }),
          "/api/series/9/glossary/bulk?lang=vi": (body: Record<string, unknown> | null) => {
            if (body?.dry_run === true) return { body: { ok: true, saved: false, version: null, stale_now: 0, stale_after: 3, would_stale: 0 } };
            state.current = { ...answer, version: 5, doc: { ...doc, terms: [...doc.terms, { source: "Hextech", target: "Hextech" }] } };
            return { status: 409, body: { error: "the glossary is at version 5 now; read it again and merge before saving", version: 5 } };
          },
        }),
      );
      show("/series/1/glossary");
      const target = within(await screen.findByRole("region", { name: "Term 1" })).getByRole("textbox", { name: "Target" });
      await userEvent.type(target, "!");
      await screen.findByText("No translation is affected.");
      await userEvent.click(screen.getByRole("button", { name: "Save" }));
      expect(await screen.findByText(/The glossary changed while you were saving/)).toBeInTheDocument();
      expect(screen.queryByText(/the glossary is at version 5 now/)).not.toBeInTheDocument(); // never the worker's words for it
      expect(within(await screen.findByRole("region", { name: "Term 2" })).getByText("Updated")).toBeInTheDocument();
      expect(within(screen.getByRole("region", { name: "Term 1" })).getByRole("textbox", { name: "Target" })).toHaveValue("Cảnh vệ!");
    });

    it("does not save by itself after the admin decides a clash that a refused Save left (FR-10.6.2)", async () => {
      const state: { current: Record<string, unknown> } = { current: answer };
      serve(
        glossary({
          ...history,
          "/api/series/9/glossary?lang=vi": () => ({ body: state.current }),
          "/api/series/9/glossary/bulk?lang=vi": (body: Record<string, unknown> | null) => {
            if (body?.dry_run === true) return { body: { ok: true, saved: false, version: null, stale_now: 0, stale_after: 3, would_stale: 0 } };
            // Research changed the same field just before Save: refused, and the re-merge is a clash
            state.current = { ...answer, version: 5, doc: { ...doc, terms: [{ ...doc.terms[0]!, target: "Lính gác" }] } };
            return { status: 409, body: { error: "moved", version: 5 } };
          },
        }),
      );
      show("/series/1/glossary");
      const target = within(await screen.findByRole("region", { name: "Term 1" })).getByRole("textbox", { name: "Target" });
      await userEvent.type(target, "!");
      await screen.findByText("No translation is affected.");
      await userEvent.click(screen.getByRole("button", { name: "Save" }));
      await userEvent.click(await screen.findByRole("button", { name: "Keep mine: Enforcer" }));
      expect(await screen.findByText("No translation is affected.")).toBeInTheDocument(); // counted again on version 5
      await new Promise((resolve) => setTimeout(resolve, 100));
      expect(puts().filter((body) => body?.dry_run !== true)).toHaveLength(1); // the refused one; the admin has not pressed Save again
    });
  });

  it("lists the history, asks before it restores one, and restores it as a new version", async () => {
    serve(
      glossary({
        "/api/series/9/glossary/history?lang=vi": {
          body: {
            lang: "vi",
            items: [
              { version: 3, at: 1_800_000_000, note: "restore", source: "restore", terms: 2, characters: 1, address_rules: 0 },
              { version: 2, at: 1_700_000_000, note: "import", source: "import", terms: 1, characters: 0, address_rules: 0 },
              { version: 1, at: 1_600_000_000, note: "triage", source: "triage", terms: 1, characters: 0, address_rules: 0 },
              { version: 0, at: 1_500_000_000, note: "suggestion", source: "suggestion", terms: 1, characters: 0, address_rules: 0 },
            ],
          },
        },
        "/api/series/9/glossary/restore": (body: Record<string, unknown> | null) => ({
          body: { ok: true, saved: body?.dry_run !== true, version: body?.dry_run ? null : 5, restored: 3, stale_now: 0, stale_after: 2, would_stale: 2 },
        }),
      }),
    );
    show("/series/1/glossary");
    await userEvent.click(await screen.findByRole("button", { name: "History" }));
    const sheet = await screen.findByRole("dialog");
    const list = await within(sheet).findByRole("list", { name: "Versions" });
    expect(within(list).getByText("(current)")).toBeInTheDocument();
    expect(within(list).getByText(/restored · 2 terms · 1 characters/)).toBeInTheDocument();
    expect(within(list).getByText(/imported · 1 terms/)).toBeInTheDocument();
    expect(within(list).getByText(/Triage · 1 terms/)).toBeInTheDocument(); // who made it: Research and Triage are told apart (FR-10.6.5)
    expect(within(list).getByText(/another source · 1 terms/)).toBeInTheDocument(); // a line from before P20a cannot say

    await userEvent.click(within(list).getByRole("button", { name: "Restore v3" }));
    expect(await screen.findByText(/The glossary goes back to v3 as a new version/)).toBeInTheDocument();
    // What it flags is counted live, by a dry run, before the button can be pressed.
    expect(await screen.findByText("Restoring flags 2 episodes stale.")).toBeInTheDocument();
    expect(sent("/api/series/9/glossary/restore")).toEqual([{ lang: "vi", version: 3, dry_run: true }]);
    await userEvent.click(screen.getByRole("button", { name: "Restore" }));
    await waitFor(() =>
      expect(sent("/api/series/9/glossary/restore")).toEqual([{ lang: "vi", version: 3, dry_run: true }, { lang: "vi", version: 3 }]),
    );
  });

  it("copies the glossary of another series, merging by default", async () => {
    serve(
      glossary({
        "/api/series/9/glossary/copy": (body: Record<string, unknown> | null) => ({
          body: { ok: true, saved: body?.dry_run !== true, version: body?.dry_run ? null : 5, from: "Cyberpunk", stale_now: 0, stale_after: 1, would_stale: 1 },
        }),
      }),
    );
    show("/series/1/glossary");
    await userEvent.click(await screen.findByRole("button", { name: "Copy from another series" }));
    const sheet = await screen.findByRole("dialog");
    // The series itself is not offered; the other is chosen by name and sent by the worker's own id.
    await userEvent.click(await within(sheet).findByRole("combobox", { name: "From" }));
    await userEvent.click(await screen.findByRole("option", { name: "Cyberpunk", hidden: true }));
    expect(screen.queryByRole("option", { name: "Arcane", hidden: true })).not.toBeInTheDocument();
    expect(within(sheet).getByRole("radio", { name: /Merge/ })).toBeChecked();
    expect(await within(sheet).findByText("Copying flags 1 episode stale.")).toBeInTheDocument();
    await userEvent.click(within(sheet).getByRole("button", { name: "Copy" }));
    await waitFor(() =>
      expect(sent("/api/series/9/glossary/copy")).toEqual([
        { lang: "vi", from_series: 12, merge: true, dry_run: true },
        { lang: "vi", from_series: 12, merge: true },
      ]),
    );
  });

  it("says when the other series has no glossary", async () => {
    serve(glossary({ "/api/series/9/glossary/copy": { status: 404, body: { error: "the other series has no glossary in this language" } } }));
    show("/series/1/glossary");
    await userEvent.click(await screen.findByRole("button", { name: "Copy from another series" }));
    const sheet = await screen.findByRole("dialog");
    await userEvent.click(await within(sheet).findByRole("combobox", { name: "From" }));
    await userEvent.click(await screen.findByRole("option", { name: "Cyberpunk", hidden: true }));
    // The dry run is refused the same way, and the copy cannot be pressed.
    expect(await within(sheet).findByText("the other series has no glossary in this language")).toBeInTheDocument();
    expect(within(sheet).getByRole("button", { name: "Copy" })).toBeDisabled();
  });

  it("exports through a link the server serves and a Copy button, never a blob", async () => {
    serve(glossary());
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, "clipboard", { value: { writeText }, configurable: true });
    show("/series/1/glossary");
    await userEvent.click(await screen.findByRole("button", { name: "Export YAML" }));
    const sheet = await screen.findByRole("dialog");
    const link = within(sheet).getByRole("link", { name: "Download glossary YAML" });
    expect(link).toHaveAttribute("href", "/api/series/9/glossary.yaml?lang=vi");
    expect(link).toHaveAttribute("download");
    expect(within(sheet).getByRole("textbox", { name: "YAML" })).toHaveValue(answer.yaml);
    await userEvent.click(within(sheet).getByRole("button", { name: "Copy YAML" }));
    expect(writeText).toHaveBeenCalledWith(answer.yaml);
    expect(await within(sheet).findByText("Copied.")).toBeInTheDocument();
  });

  it("falls back to selecting the text when the clipboard is blocked", async () => {
    serve(glossary());
    Object.defineProperty(navigator, "clipboard", { value: { writeText: vi.fn().mockRejectedValue(new Error("blocked")) }, configurable: true });
    show("/series/1/glossary");
    await userEvent.click(await screen.findByRole("button", { name: "Export YAML" }));
    const sheet = await screen.findByRole("dialog");
    await userEvent.click(within(sheet).getByRole("button", { name: "Copy YAML" }));
    expect(await within(sheet).findByText(/Copying was blocked here/)).toBeInTheDocument();
  });

  it("has nothing to export before a glossary is saved, and starts empty with a clear first step", async () => {
    serve({
      ...glossary(),
      "/api/series/9/glossary?lang=vi": { body: { lang: "vi", exists: false, doc: { version: 1 }, yaml: "", version: 0, stale_units: 0 } },
    });
    show("/series/1/glossary");
    expect(await screen.findByText("No glossary yet")).toBeInTheDocument();
    expect(screen.getByText(/No terms yet/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Export YAML" }));
    expect(await screen.findByText(/nothing to export yet/)).toBeInTheDocument();
  });

  it("says there is no target language instead of spinning for a series that has none", async () => {
    serve({ ...base, "/api/catalog/series/1": { body: { ...seriesPage([episode(1)]), languages: [] } } });
    for (const tab of ["glossary", "characters", "style"]) {
      const view = show(`/series/1/${tab}`);
      expect(await screen.findByText(/no target language to work in/)).toBeInTheDocument();
      expect(screen.queryByLabelText(/Loading/)).not.toBeInTheDocument();
      view.unmount();
    }
  });

  it("says so for a series the worker keeps nothing of yet", async () => {
    serve({ ...base, "/api/catalog/series/1": { body: seriesPage([episode(1)], { series_id: null }) } });
    show("/series/1/glossary");
    expect(await screen.findByText(/keeps nothing for this series yet/)).toBeInTheDocument();
  });
});

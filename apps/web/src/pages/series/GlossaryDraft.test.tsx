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
  "/api/suggestions/summary": { body: { counts: { pending: 0, accepted: 0, rejected: 0 }, pending: 0, series: [] } },
};

const doc = {
  version: 1,
  characters: [
    { name: "Vi", target: "Vi", gender: "f", description: "Brawler from Zaun" },
    { name: "Caitlyn", target: "Caitlyn" },
  ],
  address_rules: [{ a: "Vi", b: "Powder", a_to_b: "chị–em", b_to_a: "em–chị" }],
};

const overview = (cards: unknown[]) => ({
  series: { id: 9, title: "Arcane" },
  lang: "vi",
  preset: "",
  style: {},
  effective: { formality: "neutral", profanity: "soften", localization: "balanced" },
  presets: [],
  cards,
});

const vi = { name: "Vi", aliases: ["Violet"], speech: "Blunt, street slang", catchphrases: ["Cupcake"], samples: ["a", "b"], style: { profanity: "keep" }, always: true };

/** The one route that counts and saves: 2 episodes for a change of the glossary alone, 5 when a card is written or deleted too. */
function workspace(cards: unknown[] = [vi], glossaryDoc: unknown = doc, extra: Record<string, unknown> = {}) {
  return {
    ...base,
    "/api/series/9/glossary?lang=vi": { body: { lang: "vi", exists: true, doc: glossaryDoc, yaml: "", version: 2, stale_units: 0 } },
    "/api/series/9/style?lang=vi": { body: overview(cards) },
    "/api/series/9/glossary/bulk?lang=vi": (body: Record<string, unknown> | null) => {
      const would = body?.cards || body?.delete_cards ? 5 : 2;
      return { body: { ok: true, saved: body?.dry_run !== true, version: body?.dry_run ? null : 3, stale_now: 0, stale_after: would, would_stale: would } };
    },
    ...extra,
  };
}

type Body = { base_version: number; doc: typeof doc; cards?: Array<Record<string, unknown>>; delete_cards?: string[]; dry_run?: boolean };
const bulk = (path = "/api/series/9/glossary/bulk?lang=vi") => sent(path).filter((body) => body !== null) as Body[];
const real = () => bulk().filter((body) => body.dry_run !== true);

async function save() {
  await userEvent.click(screen.getByRole("button", { name: "Save" }));
  await userEvent.click(within(await screen.findByRole("dialog", { name: "Save glossary?" })).getByRole("button", { name: "Confirm" }));
}

describe("Characters in the one draft (UX 6.8)", () => {
  it("shows each character with its Name and Voice, and the forms of address as read only", async () => {
    serve(workspace());
    show("/series/1/glossary?section=characters");
    const card = await screen.findByRole("region", { name: "Vi" });
    expect(within(card).getByText("Brawler from Zaun")).toBeInTheDocument();
    expect(within(card).getByText("Blunt, street slang")).toBeInTheDocument();
    expect(within(card).getByText("Violet")).toBeInTheDocument();
    expect(within(card).getByText(/Swearing = Keep/)).toBeInTheDocument();
    expect(within(card).getByText("2 lines")).toBeInTheDocument();
    expect(within(card).getByText("Always in the prompt")).toBeInTheDocument();
    expect(within(card).getByText("with Powder: chị–em / em–chị")).toBeInTheDocument();
    expect(within(screen.getByRole("region", { name: "Caitlyn" })).getByText(/No voice yet/)).toBeInTheDocument();
    expect(within(card).queryByRole("textbox")).not.toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Characters (2)" })).toHaveAttribute("aria-selected", "true");
  });

  it("starts with a clear first step when there are no characters", async () => {
    serve(workspace([], { version: 1 }));
    show("/series/1/glossary?section=characters");
    expect(await screen.findByText(/No character cards yet/)).toBeInTheDocument();
  });

  it("changes the draft only, counts both halves as one, and writes the Name and the Voice in the one Save", async () => {
    serve(workspace());
    show("/series/1/glossary?section=characters");
    await userEvent.click(await screen.findByRole("button", { name: "Edit Vi" }));
    const sheet = await screen.findByRole("dialog", { name: "Edit Vi" });
    expect(within(sheet).getByRole("textbox", { name: /Source name/ })).toHaveValue("Vi");
    expect(within(sheet).getByText("with Powder: chị–em / em–chị")).toBeInTheDocument();
    expect(within(sheet).getByRole("link", { name: /Manage in Forms of address/ })).toHaveAttribute("href", "/series/1/glossary?section=address");
    expect(within(sheet).getByRole("button", { name: "Apply to draft" })).toBeDisabled();

    const speech = within(sheet).getByRole("textbox", { name: "Speech" });
    await userEvent.clear(speech);
    await userEvent.type(speech, "Calm");
    await userEvent.click(within(sheet).getByRole("button", { name: "Apply to draft" }));
    await waitFor(() => expect(screen.queryByRole("dialog", { name: "Edit Vi" })).not.toBeInTheDocument());

    // Applied to the draft: the card says so, the bar counts it, and nothing is written yet.
    const card = screen.getByRole("region", { name: "Vi" });
    expect(within(card).getByText("Calm")).toBeInTheDocument();
    expect(within(card).getByText("Edited")).toBeInTheDocument();
    expect(await screen.findByText("Saving flags 5 episodes stale.")).toBeInTheDocument();
    expect(screen.getByText(/Unsaved · 2 changes/)).toBeInTheDocument(); // the Name entry took the card's alias too, and the Voice changed
    expect(real()).toEqual([]);

    await save();
    await waitFor(() => expect(real()).toHaveLength(1));
    const written = real()[0]!;
    expect(written.base_version).toBe(2);
    // The card's alias is the character's alias too: one list, written to both halves (P19b).
    expect(written.doc.characters[0]).toEqual({ name: "Vi", target: "Vi", gender: "f", description: "Brawler from Zaun", aliases: ["Violet"] });
    expect(written.doc.address_rules).toEqual(doc.address_rules);
    expect(written.cards).toEqual([{ name: "Vi", aliases: ["Violet"], speech: "Calm", catchphrases: ["Cupcake"], samples: ["a", "b"], style: { profanity: "keep" }, always: true }]);
    expect(written.delete_cards).toBeUndefined();
  });

  it("adds a character with only a name to the glossary, and sends a card only once there is a voice", async () => {
    serve(workspace());
    show("/series/1/glossary?section=characters");
    await userEvent.click(await screen.findByRole("button", { name: "Add character" }));
    let sheet = await screen.findByRole("dialog", { name: "Add character" });
    await userEvent.type(within(sheet).getByRole("textbox", { name: /Source name/ }), "Jayce");
    await userEvent.click(within(sheet).getByRole("button", { name: "Apply to draft" }));
    expect(await screen.findByText("Saving flags 2 episodes stale.")).toBeInTheDocument(); // a name alone changes the glossary only
    expect((bulk().at(-1) as Body).cards).toBeUndefined();

    await userEvent.click(screen.getByRole("button", { name: "Edit Jayce" }));
    sheet = await screen.findByRole("dialog", { name: "Edit Jayce" });
    await userEvent.type(within(sheet).getByRole("textbox", { name: "Speech" }), "Measured");
    await userEvent.click(within(sheet).getByRole("button", { name: "Apply to draft" }));
    expect(await screen.findByText("Saving flags 5 episodes stale.")).toBeInTheDocument();
    await save();
    await waitFor(() => expect(real()).toHaveLength(1));
    expect(real()[0]!.cards).toEqual([{ name: "Jayce", speech: "Measured" }]);
    expect(real()[0]!.doc.characters.map((item) => item.name)).toEqual(["Vi", "Caitlyn", "Jayce"]);
  });

  it("keeps the Aliases box in the Name part, and fills it from the card when the glossary has none (P19b)", async () => {
    serve(workspace());
    show("/series/1/glossary?section=characters");
    await userEvent.click(await screen.findByRole("button", { name: "Edit Vi" }));
    const sheet = await screen.findByRole("dialog", { name: "Edit Vi" });
    expect(within(sheet).getAllByRole("textbox", { name: "Aliases" })).toHaveLength(1);
    expect(within(sheet).getByRole("textbox", { name: "Aliases" })).toHaveValue("Violet");
  });

  it("writes an alias to the Name alone for a character with no voice, and never makes an empty card for it", async () => {
    serve(workspace());
    show("/series/1/glossary?section=characters");
    await userEvent.click(await screen.findByRole("button", { name: "Edit Caitlyn" }));
    const sheet = await screen.findByRole("dialog", { name: "Edit Caitlyn" });
    await userEvent.type(within(sheet).getByRole("textbox", { name: "Aliases" }), "Cait, Officer Kiramman");
    await userEvent.click(within(sheet).getByRole("button", { name: "Apply to draft" }));
    expect(await screen.findByText("Saving flags 2 episodes stale.")).toBeInTheDocument();
    await save();
    await waitFor(() => expect(real()).toHaveLength(1));
    expect(real()[0]!.cards).toBeUndefined();
    expect(real()[0]!.doc.characters[1]).toEqual({ name: "Caitlyn", target: "Caitlyn", aliases: ["Cait", "Officer Kiramman"] });
  });

  it("refuses a form of address as a name or an alias, and an alias another character has, on the form", async () => {
    serve(workspace());
    show("/series/1/glossary?section=characters");
    await userEvent.click(await screen.findByRole("button", { name: "Edit Caitlyn" }));
    const sheet = await screen.findByRole("dialog", { name: "Edit Caitlyn" });
    const aliases = within(sheet).getByRole("textbox", { name: "Aliases" });
    await userEvent.type(aliases, "Mom");
    expect(within(sheet).getByText(`"Mom" is a relative form of address, not a character's name.`)).toBeInTheDocument();
    expect(within(sheet).getByRole("button", { name: "Apply to draft" })).toBeDisabled();
    await userEvent.clear(aliases);
    await userEvent.type(aliases, "Violet"); // Vi's, by her card
    expect(within(sheet).getByText('"Violet" already belongs to Vi.')).toBeInTheDocument();
    expect(within(sheet).getByRole("button", { name: "Apply to draft" })).toBeDisabled();
    await userEvent.clear(aliases);
    const name = within(sheet).getByRole("textbox", { name: /Source name/ });
    await userEvent.clear(name);
    await userEvent.type(name, "Dad");
    expect(within(sheet).getByText(`"Dad" is a relative form of address, not a character's name.`)).toBeInTheDocument();
    expect(within(sheet).getByRole("button", { name: "Apply to draft" })).toBeDisabled();
  });

  it("shows a character the stored glossary calls Mom without refusing to read it", async () => {
    serve(workspace([], { version: 1, characters: [{ name: "Mom", target: "Mẹ" }] }));
    show("/series/1/glossary?section=characters");
    const card = await screen.findByRole("region", { name: "Mom" });
    expect(within(card).getByText("Mẹ")).toBeInTheDocument();
    await userEvent.click(within(card).getByRole("button", { name: "Edit Mom" }));
    expect(within(await screen.findByRole("dialog", { name: "Edit Mom" })).getByText(/relative form of address/)).toBeInTheDocument();
  });

  it("refuses a name another character already has", async () => {
    serve(workspace());
    show("/series/1/glossary?section=characters");
    await userEvent.click(await screen.findByRole("button", { name: "Add character" }));
    const sheet = await screen.findByRole("dialog", { name: "Add character" });
    await userEvent.type(within(sheet).getByRole("textbox", { name: /Source name/ }), "vi");
    expect(await within(sheet).findByText("There is already a character called vi.")).toBeInTheDocument();
    expect(within(sheet).getByRole("button", { name: "Apply to draft" })).toBeDisabled();
  });

  it("renames a character in both places: the old card goes and the new one is written, in one Save", async () => {
    serve(workspace());
    show("/series/1/glossary?section=characters");
    await userEvent.click(await screen.findByRole("button", { name: "Edit Vi" }));
    const sheet = await screen.findByRole("dialog", { name: "Edit Vi" });
    const name = within(sheet).getByRole("textbox", { name: /Source name/ });
    await userEvent.clear(name);
    await userEvent.type(name, "Violet");
    await userEvent.click(within(sheet).getByRole("button", { name: "Apply to draft" }));
    await screen.findByText("Saving flags 5 episodes stale.");
    await save();
    await waitFor(() => expect(real()).toHaveLength(1));
    expect(real()[0]!.delete_cards).toEqual(["Vi"]);
    expect(real()[0]!.cards?.map((card) => card.name)).toEqual(["Violet"]);
    expect(real()[0]!.doc.characters.map((item) => item.name)).toEqual(["Violet", "Caitlyn"]);
  });

  it("deletes the Voice and the Name from the draft, and the Save carries both", async () => {
    serve(workspace());
    show("/series/1/glossary?section=characters");
    await userEvent.click(await screen.findByRole("button", { name: "Delete Vi" }));
    expect(screen.queryByRole("region", { name: "Vi" })).not.toBeInTheDocument();
    expect(await screen.findByText("Saving flags 5 episodes stale.")).toBeInTheDocument();
    expect(real()).toEqual([]); // not before Save
    await save();
    await waitFor(() => expect(real()).toHaveLength(1));
    expect(real()[0]!.delete_cards).toEqual(["Vi"]);
    expect(real()[0]!.doc.characters.map((item) => item.name)).toEqual(["Caitlyn"]);
  });

  it("deletes a character that has only a voice", async () => {
    serve(workspace([{ name: "Mara", speech: "Quiet" }]));
    show("/series/1/glossary?section=characters");
    await userEvent.click(await screen.findByRole("button", { name: "Delete Mara" }));
    expect(await screen.findByText("Saving flags 5 episodes stale.")).toBeInTheDocument();
    await save();
    await waitFor(() => expect(real()).toHaveLength(1));
    expect(real()[0]!.delete_cards).toEqual(["Mara"]);
  });

  it("shows the refusal of the worker when the one request fails, and keeps the draft", async () => {
    serve(
      workspace([vi], doc, {
        "/api/series/9/glossary/bulk?lang=vi": (body: Record<string, unknown> | null) =>
          body?.dry_run === true
            ? { body: { ok: true, saved: false, version: null, stale_now: 0, stale_after: 5, would_stale: 5 } }
            : { status: 400, body: { error: "card.speech: expected text" } },
      }),
    );
    show("/series/1/glossary?section=characters");
    await userEvent.click(await screen.findByRole("button", { name: "Edit Vi" }));
    const sheet = await screen.findByRole("dialog", { name: "Edit Vi" });
    await userEvent.type(within(sheet).getByRole("textbox", { name: "Speech" }), "!");
    await userEvent.click(within(sheet).getByRole("button", { name: "Apply to draft" }));
    await screen.findByText("Saving flags 5 episodes stale.");
    await save();
    expect((await screen.findAllByText("card.speech: expected text")).length).toBeGreaterThan(0);
    expect(within(screen.getByRole("region", { name: "Vi" })).getByText("Blunt, street slang!")).toBeInTheDocument();
  });

  it("says the worker keeps nothing of a series it has not seen", async () => {
    serve({ ...base, "/api/catalog/series/1": { body: seriesPage([episode(1)], { series_id: null }) } });
    show("/series/1/glossary?section=characters");
    expect(await screen.findByText(/keeps nothing for this series yet/)).toBeInTheDocument();
  });

  it("groups multi-stage forms of address by partner with episode windows", async () => {
    const stagedDoc = {
      ...doc,
      address_rules: [
        { a: "Powder", b: "Vi", a_to_b: "tôi–cô", b_to_a: "tôi–em", from: "S02E01" },
        { a: "Vi", b: "Powder", a_to_b: "chị–em", b_to_a: "em–chị", until: "S02E01" },
      ],
    };
    serve(workspace([vi], stagedDoc));
    show("/series/1/glossary?section=characters");
    const card = await screen.findByRole("region", { name: "Vi" });
    expect(within(card).getByText("with Powder:")).toBeInTheDocument();
    expect(within(card).getByText("until S02E01: chị–em / em–chị")).toBeInTheDocument();
    expect(within(card).getByText("from S02E01: tôi–em / tôi–cô")).toBeInTheDocument();
  });
});

describe("the bar and what it can undo", () => {
  it("asks before it throws a draft away, and a Cancel keeps it", async () => {
    serve(workspace());
    show("/series/1/glossary?section=characters");
    await userEvent.click(await screen.findByRole("button", { name: "Delete Caitlyn" }));
    await userEvent.click(screen.getByRole("button", { name: "Discard" }));
    const ask = await screen.findByRole("dialog", { name: "Discard 1 change?" });
    await userEvent.click(within(ask).getByRole("button", { name: "Keep editing" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
    expect(screen.queryByRole("region", { name: "Caitlyn" })).not.toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "Discard" }));
    await userEvent.click(within(await screen.findByRole("dialog", { name: "Discard 1 change?" })).getByRole("button", { name: "Discard" }));
    expect(await screen.findByRole("region", { name: "Caitlyn" })).toBeInTheDocument();
    expect(screen.getByText("No changes.")).toBeInTheDocument();
    expect(real()).toEqual([]);
  });

  it("marks a row the draft added or changed, on the row itself", async () => {
    serve(workspace());
    show("/series/1/glossary");
    await userEvent.click(await screen.findByRole("button", { name: "Add term" }));
    const row = screen.getByRole("region", { name: "Term 1" });
    await userEvent.type(within(row).getByRole("textbox", { name: "Source" }), "Hextech");
    await userEvent.type(within(row).getByRole("textbox", { name: "Target" }), "Hextech");
    expect(within(screen.getByRole("region", { name: "Term 1" })).getByText("New")).toBeInTheDocument();
  });
});

describe("Relations (UX 4.2)", () => {
  const rel = {
    version: 1,
    characters: [{ name: "Malcolm" }, { name: "Lois" }, { name: "Reese" }],
    address_rules: [
      { a: "Malcolm", b: "Lois", a_to_b: "con–mẹ" },
      { a: "Reese", b: "Malcolm", a_to_b: "em–anh", b_to_a: "anh–em" },
      { a: "Malcolm", b: "Mom", a_to_b: "con–mẹ" },
    ],
  };

  async function open() {
    serve(workspace([], rel));
    show("/series/1/glossary?view=relations");
    return screen.findByRole("region", { name: "Focus character" });
  }
  const lastDry = () => bulk().filter((body) => body.dry_run === true).at(-1) as Body & { doc: typeof rel };

  it("lists who can be the focus with the number of their pairs, and shows the first one's pairs both ways", async () => {
    const chips = within(await open());
    expect(chips.getByRole("button", { name: "Malcolm · 3 ⚠" })).toHaveAttribute("aria-pressed", "true");
    expect(chips.getByRole("button", { name: "Lois · 1" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Malcolm's relationships" })).toBeInTheDocument();
    const pair = screen.getByRole("region", { name: "Relation: Malcolm ⇄ Lois" });
    expect(within(pair).getByRole("textbox", { name: "Malcolm calls Lois" })).toHaveValue("con–mẹ");
    expect(within(pair).getByRole("textbox", { name: "Lois calls Malcolm" })).toHaveValue("");
    expect(within(pair).getByText("Window: Whole series")).toBeInTheDocument();
    // a pair written with the focus character second reads from their side
    const reese = screen.getByRole("region", { name: "Relation: Malcolm ⇄ Reese" });
    expect(within(reese).getByRole("textbox", { name: "Malcolm calls Reese" })).toHaveValue("anh–em");
    expect(within(reese).getByRole("textbox", { name: "Reese calls Malcolm" })).toHaveValue("em–anh");
    expect(within(screen.getByRole("region", { name: "Relation: Malcolm ⇄ Mom" })).getByRole("note")).toHaveTextContent('"Mom" is a generic form of address');
  });

  it("edits a direction in the same draft the List edits, with a preset, and counts it", async () => {
    await open();
    const pair = screen.getByRole("region", { name: "Relation: Malcolm ⇄ Lois" });
    await userEvent.click(within(pair).getByRole("button", { name: "em–cô for Malcolm calls Lois" }));
    expect(within(pair).getByRole("textbox", { name: "Malcolm calls Lois" })).toHaveValue("em–cô");
    expect(await screen.findByText("Saving flags 2 episodes stale.")).toBeInTheDocument();
    expect(lastDry().doc.address_rules[0]).toEqual({ a: "Malcolm", b: "Lois", a_to_b: "em–cô" });
    expect(within(screen.getByRole("region", { name: "Relation: Malcolm ⇄ Lois" })).getByText("Edited")).toBeInTheDocument();
  });

  it("suggests the way back with Auto-mirror, says it is a guess, and never writes over what is there", async () => {
    await open();
    const lois = screen.getByRole("region", { name: "Relation: Malcolm ⇄ Lois" });
    await userEvent.click(within(lois).getByRole("button", { name: "Auto-mirror Malcolm ⇄ Lois" }));
    expect(within(lois).getByRole("textbox", { name: "Lois calls Malcolm" })).toHaveValue("mẹ–con");
    expect(within(lois).getByText(/Suggested by Auto-mirror: check it/)).toBeInTheDocument();
    // once the other direction says something, there is nothing to mirror into
    expect(within(lois).queryByRole("button", { name: /Auto-mirror/ })).not.toBeInTheDocument();
    expect(within(screen.getByRole("region", { name: "Relation: Malcolm ⇄ Reese" })).queryByRole("button", { name: /Auto-mirror/ })).not.toBeInTheDocument();
    // typing over the suggestion makes it the admin's own
    await userEvent.type(within(lois).getByRole("textbox", { name: "Lois calls Malcolm" }), "!");
    expect(within(screen.getByRole("region", { name: "Relation: Malcolm ⇄ Lois" })).queryByText(/Suggested by Auto-mirror/)).not.toBeInTheDocument();
  });

  it("adds a partner and deletes a pair, in the draft", async () => {
    await open();
    await userEvent.type(screen.getByRole("textbox", { name: "Add partner" }), "Stevie");
    await userEvent.click(screen.getByRole("button", { name: "Add partner" }));
    const added = await screen.findByRole("region", { name: "Relation: Malcolm ⇄ Stevie" });
    expect(within(added).getByRole("textbox", { name: "Malcolm calls Stevie" })).toHaveValue("");
    await userEvent.click(screen.getByRole("button", { name: "Delete Malcolm ⇄ Mom" }));
    expect(screen.queryByRole("region", { name: "Relation: Malcolm ⇄ Mom" })).not.toBeInTheDocument();
    // The new pair says nothing yet: the worker would refuse it, so it is not counted or saved, and Save says why instead of failing.
    expect(await screen.findByText(/Say how Malcolm and Stevie address each other to save/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Save" })).toBeDisabled();
    await waitFor(() => expect(bulk().length).toBeGreaterThan(0));
    expect(bulk().every((body) => body.doc.address_rules.every((rule) => `${rule.a}|${rule.b}` !== "Malcolm|Stevie"))).toBe(true);
    expect(lastDry().doc.address_rules.map((rule) => `${rule.a}|${rule.b}`)).toEqual(["Malcolm|Lois", "Reese|Malcolm"]);

    // One way is enough: the pair joins the count and Save works again.
    const stevie = screen.getByRole("region", { name: "Relation: Malcolm ⇄ Stevie" }); // the rows were drawn again after the delete
    await userEvent.type(within(stevie).getByRole("textbox", { name: "Malcolm calls Stevie" }), "anh–em");
    expect(await screen.findByText("Saving flags 2 episodes stale.")).toBeInTheDocument();
    expect(lastDry().doc.address_rules.map((rule) => `${rule.a}|${rule.b}`)).toEqual(["Malcolm|Lois", "Reese|Malcolm", "Malcolm|Stevie"]);
    expect(screen.getByRole("button", { name: "Save" })).toBeEnabled();
  });

  it("switches the focus, and keeps the draft when going back to the List", async () => {
    const chips = within(await open());
    await userEvent.click(chips.getByRole("button", { name: "Reese · 1" }));
    expect(screen.getByRole("heading", { name: "Reese's relationships" })).toBeInTheDocument();
    await userEvent.click(within(screen.getByRole("region", { name: "Relation: Reese ⇄ Malcolm" })).getByRole("button", { name: "Delete Reese ⇄ Malcolm" }));
    await userEvent.click(screen.getByRole("tab", { name: "List" }));
    await userEvent.click(await screen.findByRole("tab", { name: "Forms of address (2)" }));
    expect(screen.getByText(/Unsaved · 1 change/)).toBeInTheDocument();
  });
});

describe("Scope on the rows", () => {
  const scope = {
    lang: "vi", unit_id: 502, season: 1, episode: 2, version: 2, scope_known: true, unknown_reason: "", tmdb_cast: "cached",
    cast: [{ name: "Vi", source: "facts" }, { name: "Powder", source: "tmdb" }],
    terms: [{ source: "Enforcer", active: true, reason: "in_window" }, { source: "Later", active: false, reason: "outside_window" }],
    address_rules: [
      { a: "Vi", b: "Powder", start: null, active: true, reason: "both_in_cast", missing: [] },
      { a: "Vi", b: "Hal", start: null, active: false, reason: "not_in_cast", missing: ["Hal"] },
    ],
    characters: [],
  };
  const withScope = {
    version: 1,
    terms: [{ source: "Enforcer", target: "Cảnh vệ" }, { source: "Later", target: "Sau" }],
    address_rules: [
      { a: "Vi", b: "Powder", a_to_b: "chị–em" },
      { a: "Vi", b: "Hal", a_to_b: "tôi–anh" },
    ],
  };

  it("shows what the episode keeps out of its prompt fainter, and hides it with Only active", async () => {
    serve(workspace([], withScope, { "/api/series/9/glossary/scope?lang=vi&unit_id=502": { body: scope } }));
    show("/series/1/glossary?scope=S01E02");
    const later = await screen.findByRole("region", { name: "Term 2" });
    expect(later.closest("[data-outside]")).not.toBeNull();
    expect(screen.getByRole("region", { name: "Term 1" }).closest("[data-outside]")).toBeNull();
    expect(screen.getByText("Outside S01E02: not in its prompt")).toBeInTheDocument();

    await userEvent.click(screen.getByRole("checkbox", { name: /Only active in S01E02 \(2\)/ }));
    expect(screen.queryByRole("region", { name: "Term 2" })).not.toBeInTheDocument();
    expect(screen.getByRole("region", { name: "Term 1" })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("tab", { name: "Forms of address (2)" }));
    expect(screen.getByRole("region", { name: "Form of address 1" })).toBeInTheDocument();
    expect(screen.queryByRole("region", { name: "Form of address 2" })).not.toBeInTheDocument();
  });

  it("does the same for a pair in Relations", async () => {
    serve(workspace([], withScope, { "/api/series/9/glossary/scope?lang=vi&unit_id=502": { body: scope } }));
    show("/series/1/glossary?view=relations&scope=S01E02");
    const outside = await screen.findByRole("region", { name: "Relation: Vi ⇄ Hal" });
    expect(outside.closest("[data-outside]")).not.toBeNull();
    expect(screen.getByRole("region", { name: "Relation: Vi ⇄ Powder" }).closest("[data-outside]")).toBeNull();
  });
});

import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { sent, serve, show } from "../../test/render";
import { base, cue, cues, episode } from "../../test/unit-fixtures";

const sample = (n: number, text: string) => ({ n, start: n * 10, end: n * 10 + 2, timecode: `00:00:${n}0`, text });

const voice = (label: string, overrides = {}) => ({
  label,
  cues: 12,
  seconds: 65,
  name: label,
  named: false,
  auto_name: "",
  manual: null,
  votes: [],
  unsure: false,
  split: 0,
  by_voice: 0,
  samples: [sample(3, "Where were you?")],
  ...overrides,
});

const twoPeople = { votes: [{ name: "Malcolm", count: 12 }, { name: "Reese", count: 12 }] };

const page = (voices: unknown[], overrides = {}) => ({
  track: true,
  enabled: true,
  voices,
  cast: ["Hal", "Lois", "Malcolm", "Reese"],
  uncovered: 0,
  pipeline_version: "v1",
  created_at: 1,
  min_votes: 2,
  min_share: 0.5,
  ...overrides,
});

const media = (state: string, reason = "") => ({ state, reason, bytes: 0, duration: 0, job_id: "" });

const match = (overrides = {}) => ({
  track: true,
  vectors: true,
  available: false,
  lines: 12,
  confirmed: 0,
  named: 0,
  differs: 0,
  unclear: 0,
  total: 12,
  by_you: 0,
  by_picture: 0,
  unnamed: 12,
  version: null as number | null,
  changed_lines: null as number | null,
  applied: 0,
  changed: false,
  cast: ["Hal", "Lois", "Malcolm", "Reese"],
  people: [],
  portraits: [],
  recognised: [],
  ask: [],
  check: [],
  groups: [],
  unplaced: [] as unknown[],
  ...overrides,
});

// The voices nobody answered and the faces were not sure of, as the server lists them.
const unplacedOf = (speakers: unknown) =>
  (speakers as { voices: ReturnType<typeof voice>[] }).voices
    .filter((v) => v.auto_name === "" && v.manual === null && !v.unsure && v.split === 0)
    .map((v) => ({ label: v.label, lines: v.cues, unnamed: v.cues, matched: 0, likely: [] }));

const routes = (speakers: unknown, extra: Parameters<typeof serve>[0] = {}) => ({
  ...base,
  // No flow by default: the tests of the cards see only the cards.
  "/api/units/7/voice-match": { body: match({ track: false, unplaced: unplacedOf(speakers) }) },
  "/api/units/7": { body: episode() },
  "/api/units/7/cues?lang=vi&offset=0&limit=50": { body: cues([cue(1)]) },
  "/api/units/7/speakers": { body: speakers },
  "/api/units/7/media": { body: media("ready") },
  ...extra,
});

const card = (label: string) => screen.findByRole("region", { name: `Voice ${label}` });
const answers = (region: HTMLElement, label: string) => within(within(region).getByRole("group", { name: `Answer for ${label}` }));

afterEach(() => {
  vi.restoreAllMocks();
  sessionStorage.clear();
});

describe("Speakers tab: Who is this voice?", () => {
  it("shows the people the faces saw, with a picture each, and offers only them", async () => {
    serve(routes(page([voice("S1", twoPeople)])));
    show("/unit/7/speakers");
    const first = await card("S1");
    expect(within(first).getByText("This voice may be two people.")).toBeInTheDocument();
    expect(within(first).getAllByText("12 times")).toHaveLength(2);
    const buttons = answers(first, "S1")
      .getAllByRole("button")
      .map((button) => button.textContent);
    expect(buttons).toEqual(["Malcolm", "Reese", "More than one person", "Leave unnamed", "Other cast…"]);
  });

  it("shows only the voices it could not place, and all of them on request", async () => {
    serve(
      routes(
        page([
          voice("S1", { name: "Hal", named: true, auto_name: "Hal", votes: [{ name: "Hal", count: 35 }] }),
          voice("S2", { name: "Lois", named: true, manual: "Lois" }),
          voice("S3"),
        ]),
      ),
    );
    show("/unit/7/speakers");
    await card("S3");
    expect(screen.queryByRole("region", { name: "Voice S1" })).not.toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Voices we couldn't place (1)" })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Show all 3 voices" }));
    expect(within(await card("S1")).getByText("Named by the faces")).toBeInTheDocument();
    expect(within(await card("S2")).getByText("Set by you")).toBeInTheDocument();
  });

  it("answers with one tap and leaves the card where it is", async () => {
    let current = page([voice("S1", twoPeople)]);
    serve(
      routes(current, {
        "/api/units/7/speakers": () => ({ body: current }),
        "/api/units/7/speakers/S1": () => {
          current = page([voice("S1", { ...twoPeople, name: "Reese", named: true, manual: "Reese" })]);
          return { body: current };
        },
      }),
    );
    show("/unit/7/speakers");
    const first = await card("S1");
    await userEvent.click(answers(first, "S1").getByRole("button", { name: "Reese" }));
    await waitFor(() => expect(sent("/api/units/7/speakers/S1")).toEqual([{ name: "Reese" }]));
    expect(await screen.findByText("Set by you")).toBeInTheDocument();
    expect(answers(await card("S1"), "S1").getByRole("button", { name: "Reese" })).toHaveAttribute("aria-pressed", "true");
  });

  it("sends Not sure, and the answer can be taken back", async () => {
    let current = page([voice("S1", twoPeople)]);
    serve(
      routes(current, {
        "/api/units/7/speakers": () => ({ body: current }),
        "/api/units/7/speakers/S1": (body) => {
          current = page([voice("S1", { ...twoPeople, unsure: body !== null })]);
          return { body: current };
        },
      }),
    );
    show("/unit/7/speakers");
    await userEvent.click(answers(await card("S1"), "S1").getByRole("button", { name: "Leave unnamed" }));
    expect(await screen.findByText("Left unnamed")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Back to automatic" }));
    await waitFor(() => expect(sent("/api/units/7/speakers/S1")).toEqual([{ unsure: true }, null]));
  });

  it("finds someone else in the cast, or takes a typed name", async () => {
    serve(routes(page([voice("S1", twoPeople)]), { "/api/units/7/speakers/S1": { body: page([voice("S1", twoPeople)]) } }));
    show("/unit/7/speakers");
    const first = await card("S1");
    await userEvent.click(within(first).getByRole("button", { name: "Other cast…" }));
    const cast = within(within(first).getByRole("group", { name: "Cast for S1" }));
    expect(cast.queryByRole("button", { name: "Malcolm" })).not.toBeInTheDocument(); // voted: already above
    await userEvent.type(within(first).getByLabelText("Find a name for S1"), "lo");
    await userEvent.click(cast.getByRole("button", { name: "Lois" }));
    expect(within(first).queryByRole("group", { name: "Cast for S1" })).not.toBeInTheDocument(); // an answer closes it
    const other = async () => {
      await userEvent.click(within(first).getByRole("button", { name: "Other cast…" }));
      expect(within(first).getByLabelText("Find a name for S1")).toHaveValue("");
      return within(within(first).getByRole("group", { name: "Cast for S1" }));
    };
    const again = await other();
    await userEvent.type(within(first).getByLabelText("Find a name for S1"), "Francis ");
    await userEvent.click(again.getByRole("button", { name: "Use “Francis”" }));
    await userEvent.click((await other()).getByRole("button", { name: "Same person, no name" }));
    await waitFor(() => expect(sent("/api/units/7/speakers/S1")).toEqual([{ name: "Lois" }, { name: "Francis" }, { name: "" }]));
  });

  it("splits a voice line by line, and a second tap gives the line back", async () => {
    const lines = (name: string | null) => ({ label: "S1", lines: [{ ...sample(4, "I said maybe."), name, by_voice: null }] });
    serve(
      routes(page([voice("S1", twoPeople)]), {
        "/api/units/7/speakers/S1/cues": { body: lines(null) },
        "/api/units/7/speakers/S1/cues/4": (body) => ({ body: lines(body ? String(body.name) : null) }),
      }),
    );
    show("/unit/7/speakers");
    await userEvent.click(within(await card("S1")).getByRole("button", { name: "More than one person" }));
    const line = within(await screen.findByRole("group", { name: "Line 4" }));
    await userEvent.click(line.getByRole("button", { name: "Reese" }));
    await waitFor(() => expect(line.getByRole("button", { name: "Reese" })).toHaveAttribute("aria-pressed", "true"));
    await userEvent.click(line.getByRole("button", { name: "Reese" }));
    await waitFor(() => expect(sent("/api/units/7/speakers/S1/cues/4")).toEqual([{ name: "Reese" }, null]));
  });

  it("does not take the card away while its lines are being told apart", async () => {
    let named: string | null = null;
    const lines = () => ({ label: "S1", lines: [{ ...sample(4, "I said maybe."), name: named, by_voice: null }] });
    serve(
      routes(page([voice("S1", twoPeople)]), {
        "/api/units/7/speakers": () => ({ body: page([voice("S1", { ...twoPeople, split: named ? 1 : 0 })]) }),
        "/api/units/7/speakers/S1/cues": () => ({ body: lines() }),
        "/api/units/7/speakers/S1/cues/4": () => {
          named = "Reese";
          return { body: lines() };
        },
      }),
    );
    show("/unit/7/speakers");
    await userEvent.click(within(await card("S1")).getByRole("button", { name: "More than one person" }));
    await userEvent.click(within(await screen.findByRole("group", { name: "Line 4" })).getByRole("button", { name: "Reese" }));
    await waitFor(() => expect(sent("/api/units/7/speakers").length).toBeGreaterThan(1));
    await waitFor(() => expect(screen.getByRole("region", { name: "Voice S1" })).toBeInTheDocument());
  });

  it("plays the line of a Listen button from the preview video", async () => {
    const play = vi.spyOn(HTMLMediaElement.prototype, "play").mockResolvedValue(undefined);
    serve(routes(page([voice("S1")])));
    show("/unit/7/speakers");
    const listen = within(await card("S1")).getByRole("button", { name: "▶ Listen 1" });
    await waitFor(() => expect(listen).toBeEnabled());
    await userEvent.click(listen);
    expect(play).toHaveBeenCalled();
    const video = screen.getByLabelText("Preview video") as HTMLVideoElement;
    expect(video.getAttribute("src")).toBe("/api/units/7/media/review.mp4");
    expect(video.currentTime).toBeCloseTo(29.8);
    const pause = vi.spyOn(HTMLMediaElement.prototype, "pause").mockImplementation(() => undefined);
    await userEvent.click(screen.getByRole("button", { name: "Hide video" }));
    expect(pause).toHaveBeenCalled();
    expect(screen.queryByRole("button", { name: "Hide video" })).not.toBeInTheDocument();
  });

  it("opens the lines at the first tap on a card shown by Show all", async () => {
    serve(
      routes(page([voice("S1"), voice("S2", { ...twoPeople, split: 1 })]), {
        "/api/units/7/speakers/S2/cues": { body: { label: "S2", lines: [{ ...sample(4, "I said maybe."), name: "Reese", by_voice: null }] } },
      }),
    );
    show("/unit/7/speakers");
    await card("S1");
    await userEvent.click(screen.getByRole("button", { name: "Show all 2 voices" }));
    const second = await card("S2");
    expect(within(second).getByText("1 line has its own name.")).toBeInTheDocument();
    await userEvent.click(within(second).getByRole("button", { name: "More than one person" }));
    expect(await screen.findByRole("group", { name: "Line 4" })).toBeInTheDocument();
    expect(await card("S2")).toBe(second); // the same card, where it was
  });

  it("offers to prepare the preview video when there is none", async () => {
    serve(
      routes(page([voice("S1")]), {
        // The first call reads the state; the second is the tap on "Prepare video".
        "/api/units/7/media": () => ({ body: media(sent("/api/units/7/media").length < 2 ? "absent" : "queued") }),
      }),
    );
    show("/unit/7/speakers");
    expect(within(await card("S1")).getByRole("button", { name: "▶ Listen 1" })).toBeDisabled();
    await userEvent.click(await screen.findByRole("button", { name: "Prepare video" }));
    expect(await screen.findByText(/preview video is being prepared/)).toBeInTheDocument();
  });

  it("says why there are no voices: no track yet, or the feature is off", async () => {
    serve(routes(page([], { track: false })));
    show("/unit/7/speakers");
    expect(await screen.findByText(/found when the episode is translated with Detect speakers on/)).toBeInTheDocument();
  });

  it("points at Settings when Detect speakers is off", async () => {
    serve(routes(page([], { track: false, enabled: false })));
    show("/unit/7/speakers");
    expect(await screen.findByText(/Detect speakers is off\. Turn it on under Settings/)).toBeInTheDocument();
  });

  const asked = (n: number, suggestions = ["Malcolm"]) => ({ ...sample(n, `Line ${n}`), label: "S1", name: "Malcolm", suggestions });
  const person = (name: string, episode = false, cast = false) => ({ name, episode, cast });
  const pictures = (region: ParentNode) => [...region.querySelectorAll("img")].map((img) => img.getAttribute("src"));
  const ask = (...ns: number[]) => ({ name: "Malcolm", confirmed: 0, lines: ns.map((n) => asked(n)) });
  const confirmed = () => ({ body: { label: "S1", lines: [] } });
  const flow = (view: () => unknown, extra: Parameters<typeof serve>[0] = {}) =>
    serve(routes(page([voice("S1")]), { "/api/units/7/voice-match": () => ({ body: view() }), ...extra }));
  const region = (name: string) => screen.findByRole("region", { name });
  const button = (name: string) => screen.getByRole("button", { name });

  it("asks about a person, folds the answered card, and ends on the result", async () => {
    let current = match({ ask: [ask(2, 4)] });
    flow(() => current, {
      "/api/units/7/speakers/S1/cues/2": confirmed,
      "/api/units/7/speakers/S1/cues/4": () => {
        current = match({ available: true, by_you: 9, unnamed: 3, changed: false });
        return confirmed();
      },
    });
    show("/unit/7/speakers");
    expect(await screen.findByText("0 of 1 people")).toBeInTheDocument();
    await userEvent.click(button("All correct"));
    expect(await screen.findByText("1 of 1 people")).toBeInTheDocument();
    expect(screen.queryByRole("region", { name: "Is this Malcolm?" })).not.toBeInTheDocument();
    expect(screen.getByText(/2 lines confirmed/)).toBeInTheDocument();
    expect(sent("/api/units/7/speakers/S1/cues/4")).toEqual([{ name: "Malcolm" }]);
    await userEvent.click(button("Change Malcolm"));
    expect(await region("Is this Malcolm?")).toBeInTheDocument();
    await userEvent.click(button("Close"));
    expect(screen.getByText("9 of 12 lines named")).toBeInTheDocument();
    await userEvent.click(button("Continue"));
    expect(await screen.findByText("9 named by you or by voice")).toBeInTheDocument();
    expect(screen.getByText("3 without a name (translated without a speaker hint)")).toBeInTheDocument();
  });

  it("checks one fixed round: the app says who it thinks, and nothing is added", async () => {
    let current = match({ available: true, check: [asked(2), asked(4)] });
    flow(() => current, {
      "/api/units/7/speakers/S1/cues/2": () => {
        current = match({ available: true, check: [asked(4), asked(6)] });
        return confirmed();
      },
      "/api/units/7/speakers/S1/cues/4": confirmed,
    });
    show("/unit/7/speakers");
    expect(await screen.findByText("Check 1 of 2")).toBeInTheDocument();
    const first = await region("Check line 2");
    expect(within(first).getByText("We think this is Malcolm")).toBeInTheDocument();
    await userEvent.click(within(first).getByRole("button", { name: "Correct" }));
    expect(await screen.findByText("Check 2 of 2")).toBeInTheDocument();
    expect(screen.queryByRole("region", { name: "Check line 6" })).not.toBeInTheDocument();
    await userEvent.click(within(await region("Check line 4")).getByRole("button", { name: "Correct" }));
    expect(await screen.findByText("Check done")).toBeInTheDocument();
    expect(button("Check 1 more")).toBeInTheDocument();
  });

  it("answers a group where the picture and the voice disagree with one tap", async () => {
    const group = { label: "S1", picture: "Hal", voice: "Lois", count: 14, lines: [asked(2), asked(4)] };
    flow(() => match({ available: true, groups: [group] }), {
      "/api/units/7/voice-match/group": { body: match({ available: true }) },
    });
    show("/unit/7/speakers");
    const card = await region("Hal or Lois?");
    expect(within(card).getByText("14 lines: the picture says Hal, the voice sounds like Lois")).toBeInTheDocument();
    await userEvent.click(within(card).getByRole("button", { name: "Lois" }));
    expect(await within(card).findByText("✓ Lois")).toBeInTheDocument();
    expect(sent("/api/units/7/voice-match/group")).toEqual([{ label: "S1", voice: "Lois", name: "Lois" }]);
  });

  it("applies the names on the way into the result, and can take them back", async () => {
    let current = match({ available: true, changed: true, check: [asked(2)] });
    flow(() => current, {
      "/api/units/7/speakers/S1/cues/2": confirmed,
      "/api/units/7/voice-match": (_body, method) => {
        if (method === "POST") current = match({ available: true, applied: 9 });
        if (method === "DELETE") current = match({ available: true, changed: true });
        return { body: current };
      },
    });
    show("/unit/7/speakers");
    await userEvent.click(within(await region("Check line 2")).getByRole("button", { name: "Correct" }));
    await screen.findByText("Check done");
    await userEvent.click(button("Continue"));
    await userEvent.click(await screen.findByRole("button", { name: "Undo matching" }));
    expect(await screen.findByRole("button", { name: "Use these names" })).toBeInTheDocument();
  });

  it("leads from a translated episode to the price of a retranslation, or keeps it", async () => {
    flow(() => match({ available: true, version: 2, changed_lines: 37 }), {
      "/api/units/7/retranslate": { body: { ok: true, estimate_only: true, range: null, estimate: { jobs: 1, cues: 12, calls: 3, calls_left_today: null, paused_until: null, minutes: null, finish_at: null, extract_calls: 0, extract_model: "" } } },
    });
    show("/unit/7/speakers");
    expect(await screen.findByText("37 lines changed speaker since v2")).toBeInTheDocument();
    expect(sent("/api/units/7/retranslate")).toEqual([]);
    await userEvent.click(button("Retranslate episode…"));
    await waitFor(() => expect(sent("/api/units/7/retranslate")).toEqual([{ lang: "vi", estimate_only: true }]));
    await userEvent.click(await screen.findByRole("button", { name: "Cancel" }));
    await userEvent.click(await screen.findByRole("button", { name: "Keep current translation" }));
    expect(screen.getByText(/Done\. The names are used/)).toBeInTheDocument();
  });

  it("no longer says Done once the matching is undone", async () => {
    let current = match({ available: true, applied: 5, version: 2, changed_lines: 4 });
    flow(() => current, {
      "/api/units/7/voice-match": (_body, method) => {
        if (method === "DELETE") current = match({ available: true, changed: true, version: 2, changed_lines: 4 });
        return { body: current };
      },
    });
    show("/unit/7/speakers");
    await userEvent.click(await screen.findByRole("button", { name: "Keep current translation" }));
    await userEvent.click(button("Undo matching"));
    expect(await screen.findByRole("button", { name: "Use these names" })).toBeInTheDocument();
    expect(screen.queryByText(/Done\. The names are used/)).not.toBeInTheDocument();
  });

  it.each([
    [0, "Nothing changed since v2"],
    [null, "Can't compare with v2"],
  ])("says so when %s lines changed", async (changed, text) => {
    flow(() => match({ version: 2, changed_lines: changed }));
    show("/unit/7/speakers");
    expect(await screen.findByText(text)).toBeInTheDocument();
  });

  it("comes back to the same round after leaving the page", async () => {
    flow(() => match({ available: true, check: [asked(2), asked(4)] }), { "/api/units/7/speakers/S1/cues/2": confirmed });
    const view = show("/unit/7/speakers");
    await userEvent.click(within(await region("Check line 2")).getByRole("button", { name: "Correct" }));
    await screen.findByText("Check 2 of 2");
    view.unmount();
    show("/unit/7/speakers");
    expect(await screen.findByText("Check 2 of 2")).toBeInTheDocument();
  });

  it("offers to find the voices again for a track without them", async () => {
    flow(() => match({ vectors: false }), { "/api/units/7/voice-match/detect": { body: { job_id: "speakers:7", queued: true } } });
    show("/unit/7/speakers");
    await userEvent.click(await screen.findByRole("button", { name: "Find voices again" }));
    expect(await screen.findByText(/Queued\./)).toBeInTheDocument();
  });

  it("takes someone else for a line, and Skip puts the person away", async () => {
    flow(() => match({ ask: [ask(2)] }), { "/api/units/7/speakers/S1/cues/2": confirmed });
    show("/unit/7/speakers");
    const line = await screen.findByRole("group", { name: "Ask about line 2" });
    await userEvent.click(within(line).getByRole("button", { name: "Someone else…" }));
    const dialog = await screen.findByRole("dialog", { name: "Who speaks line 2?" });
    await userEvent.type(within(dialog).getByLabelText("Name the speaker of line 2"), "Francis");
    await userEvent.click(within(dialog).getByRole("button", { name: "Use" }));
    await waitFor(() => expect(sent("/api/units/7/speakers/S1/cues/2")).toEqual([{ name: "Francis" }]));
    expect(await screen.findByText(/1 line confirmed/)).toBeInTheDocument();
    await userEvent.click(button("Change Malcolm"));
    await userEvent.click(button("Close"));
    expect(screen.getByText(/1 line confirmed/)).toBeInTheDocument();
  });

  it("stops All correct at the first line that fails, and says why", async () => {
    flow(() => match({ ask: [ask(2, 4)] }), {
      "/api/units/7/speakers/S1/cues/2": { status: 400, body: { error: "no such line" } },
      "/api/units/7/speakers/S1/cues/4": confirmed,
    });
    show("/unit/7/speakers");
    await userEvent.click(await screen.findByRole("button", { name: "All correct" }));
    expect(await screen.findByText("no such line")).toBeInTheDocument();
    expect(sent("/api/units/7/speakers/S1/cues/4")).toEqual([]);
  });

  it("offers only the three suggestions on a line, each with the picture there is", async () => {
    const view = match({
      check: [asked(2, ["Malcolm", "Sheriff #1", "Farmer"])],
      portraits: [person("Farmer", true), person("Sheriff #1", false, true), person("Malcolm", true, true), person("Lois", true, true), person("Joe")],
    });
    flow(() => view);
    show("/unit/7/speakers");
    const line = await region("Check line 2");
    await userEvent.click(within(line).getByRole("button", { name: "Change…" }));
    expect(within(line).getAllByRole("button").map((b) => b.getAttribute("aria-label") ?? b.textContent)).toEqual([
      "Listen to line 2", "Correct", "Change…", "Malcolm", "Sheriff #1", "Farmer", "Someone else…",
    ]);
    // The face of the episode first, the actor's picture when there is none.
    expect(pictures(line).slice(1)).toEqual([
      "/api/units/7/media/portrait?name=Malcolm&source=episode",
      "/api/units/7/media/portrait?name=Sheriff+%231&source=cast",
      "/api/units/7/media/portrait?name=Farmer&source=episode",
    ]);
    await userEvent.click(within(line).getByRole("button", { name: "Someone else…" }));
    const dialog = await screen.findByRole("dialog", { name: "Who speaks line 2?" });
    expect(within(dialog).getByRole("img", { name: "Lois, cast picture" })).toBeInTheDocument();
    expect(within(dialog).getByRole("button", { name: "Joe" })).toBeInTheDocument();
  });

  it("shows who was recognized and takes a sample back", async () => {
    const sampleOf = { ...sample(5, "I'm home."), unit_id: 3, label: "S4", episode: "Show.S01E01.en" };
    flow(() => match({ available: true, recognised: [{ name: "Hal", samples: [sampleOf] }] }), {
      "/api/units/3/speakers/S4/cues/5": { body: { label: "S4", lines: [] } },
    });
    show("/unit/7/speakers");
    expect(await screen.findByText("1 person recognized from earlier episodes")).toBeInTheDocument();
    await userEvent.click(button("Review"));
    await userEvent.click(button("Remove sample 5 of Hal"));
    await waitFor(() => expect(sent("/api/units/3/speakers/S4/cues/5")).toEqual([null]));
  });

  it("plays a sample from the episode it was confirmed in", async () => {
    const played = vi.spyOn(HTMLMediaElement.prototype, "play").mockImplementation(() => Promise.resolve());
    const sampleOf = { ...sample(5, "I'm home."), unit_id: 3, label: "S4", episode: "Show.S01E01.en" };
    flow(() => match({ available: true, recognised: [{ name: "Hal", samples: [sampleOf] }] }), {
      "/api/units/3/media": { body: media("ready") },
    });
    show("/unit/7/speakers");
    await screen.findByText("1 person recognized from earlier episodes");
    await userEvent.click(button("Review"));
    await userEvent.click(await screen.findByRole("button", { name: "Listen to sample 5 of Show.S01E01.en" }));
    expect(screen.getByLabelText("Preview video")).toHaveAttribute("src", "/api/units/3/media/review.mp4");
    expect(played).toHaveBeenCalled();
  });

  it("says on a line that its name came from the voice", async () => {
    serve(
      routes(page([voice("S1", twoPeople)]), {
        "/api/units/7/speakers/S1/cues": { body: { label: "S1", lines: [{ ...sample(4, "I said maybe."), name: null, by_voice: "Reese" }] } },
      }),
    );
    show("/unit/7/speakers");
    await userEvent.click(within(await card("S1")).getByRole("button", { name: "More than one person" }));
    expect(await screen.findByText(/by voice: Reese/)).toBeInTheDocument();
  });

  it("warns when many lines have no voice", async () => {
    serve(routes(page([voice("S1")], { uncovered: 0.4 })));
    show("/unit/7/speakers");
    expect(await screen.findByText(/40% of the lines have no voice/)).toBeInTheDocument();
  });
});

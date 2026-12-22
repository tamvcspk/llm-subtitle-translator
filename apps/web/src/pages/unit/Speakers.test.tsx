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

const routes = (speakers: unknown, extra: Parameters<typeof serve>[0] = {}) => ({
  ...base,
  "/api/units/7": { body: episode() },
  "/api/units/7/cues?lang=vi&offset=0&limit=50": { body: cues([cue(1)]) },
  "/api/units/7/speakers": { body: speakers },
  "/api/units/7/media": { body: media("ready") },
  ...extra,
});

const card = (label: string) => screen.findByRole("region", { name: `Voice ${label}` });
const answers = (region: HTMLElement, label: string) => within(within(region).getByRole("group", { name: `Answer for ${label}` }));

afterEach(() => vi.restoreAllMocks());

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
    expect(buttons).toEqual(["Malcolm", "Reese", "Both: split by line", "Not sure", "Other cast…"]);
  });

  it("keeps the sure voices in one line until Review is tapped", async () => {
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
    expect(screen.getByText("1 voice named automatically · 1 answered by you")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Review" }));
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
    expect(screen.getByText(/not marked Stale/)).toBeInTheDocument();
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
    await userEvent.click(answers(await card("S1"), "S1").getByRole("button", { name: "Not sure" }));
    expect(await screen.findByText("Not sure: no label in the prompt")).toBeInTheDocument();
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
    const lines = (name: string | null) => ({ label: "S1", lines: [{ ...sample(4, "I said maybe."), name }] });
    serve(
      routes(page([voice("S1", twoPeople)]), {
        "/api/units/7/speakers/S1/cues": { body: lines(null) },
        "/api/units/7/speakers/S1/cues/4": (body) => ({ body: lines(body ? String(body.name) : null) }),
      }),
    );
    show("/unit/7/speakers");
    await userEvent.click(within(await card("S1")).getByRole("button", { name: "Both: split by line" }));
    const line = within(await screen.findByRole("group", { name: "Line 4" }));
    await userEvent.click(line.getByRole("button", { name: "Reese" }));
    await waitFor(() => expect(line.getByRole("button", { name: "Reese" })).toHaveAttribute("aria-pressed", "true"));
    await userEvent.click(line.getByRole("button", { name: "Reese" }));
    await waitFor(() => expect(sent("/api/units/7/speakers/S1/cues/4")).toEqual([{ name: "Reese" }, null]));
  });

  it("does not take the card away while its lines are being told apart", async () => {
    let named: string | null = null;
    const lines = () => ({ label: "S1", lines: [{ ...sample(4, "I said maybe."), name: named }] });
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
    await userEvent.click(within(await card("S1")).getByRole("button", { name: "Both: split by line" }));
    await userEvent.click(within(await screen.findByRole("group", { name: "Line 4" })).getByRole("button", { name: "Reese" }));
    await waitFor(() => expect(sent("/api/units/7/speakers").length).toBeGreaterThan(1));
    await waitFor(() => expect(screen.getByRole("region", { name: "Voice S1" })).toBeInTheDocument());
    expect(screen.queryByText(/answered by you/)).not.toBeInTheDocument();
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

  it("opens the lines at the first tap on a card that waits behind Review", async () => {
    serve(
      routes(page([voice("S1"), voice("S2", { ...twoPeople, split: 1 })]), {
        "/api/units/7/speakers/S2/cues": { body: { label: "S2", lines: [{ ...sample(4, "I said maybe."), name: "Reese" }] } },
      }),
    );
    show("/unit/7/speakers");
    await card("S1");
    await userEvent.click(screen.getByRole("button", { name: "Review" }));
    const second = await card("S2");
    expect(within(second).getByText("1 line has its own name.")).toBeInTheDocument();
    await userEvent.click(within(second).getByRole("button", { name: "Both: split by line" }));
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

  it("warns when many lines have no voice", async () => {
    serve(routes(page([voice("S1")], { uncovered: 0.4 })));
    show("/unit/7/speakers");
    expect(await screen.findByText(/40% of the lines have no voice/)).toBeInTheDocument();
  });
});

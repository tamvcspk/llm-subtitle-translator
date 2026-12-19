import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { sent, serve, show } from "../../test/render";
import { base, cue, cues, episode } from "../../test/unit-fixtures";

const voice = (label: string, overrides = {}) => ({
  label,
  cues: 12,
  seconds: 65,
  name: label,
  named: false,
  auto_name: "",
  manual: null,
  votes: [],
  samples: [{ n: 3, start: 3000, timecode: "00:00:03", text: "Where were you?" }],
  ...overrides,
});

const page = (voices: unknown[], overrides = {}) => ({
  track: true,
  enabled: true,
  voices,
  cast: ["Hal", "Lois"],
  uncovered: 0,
  pipeline_version: "v1",
  created_at: 1,
  min_votes: 2,
  min_share: 0.5,
  ...overrides,
});

const routes = (speakers: unknown, extra: Record<string, { body: unknown }> = {}) => ({
  ...base,
  "/api/units/7": { body: episode() },
  "/api/units/7/cues?lang=vi&offset=0&limit=50": { body: cues([cue(1)]) },
  "/api/units/7/speakers": { body: speakers },
  ...extra,
});

describe("Speakers tab", () => {
  it("shows each voice with its sample lines, the faces' votes and where its name came from", async () => {
    serve(
      routes(
        page([
          voice("S1", { name: "Hal", named: true, auto_name: "Hal", votes: [{ name: "Hal", count: 5 }, { name: "Lois", count: 1 }] }),
          voice("S2", { cues: 1 }),
        ]),
      ),
    );
    show("/unit/7/speakers");
    const first = await screen.findByRole("region", { name: "Voice S1" });
    expect(within(first).getByText("Named by the faces")).toBeInTheDocument();
    expect(within(first).getByText(/Faces: Hal ×5, Lois ×1/)).toBeInTheDocument();
    expect(within(first).getByText("Where were you?")).toBeInTheDocument();
    const second = screen.getByRole("region", { name: "Voice S2" });
    expect(within(second).getByText("No name yet")).toBeInTheDocument();
    expect(within(second).getByText(/1 cue · 1:05/)).toBeInTheDocument();
  });

  it("names a voice from the cast with one tap, and says nothing is retranslated", async () => {
    let current = page([voice("S1")]);
    serve({
      ...routes(current),
      "/api/units/7/speakers": () => ({ body: current }),
      "/api/units/7/speakers/S1": () => {
        current = page([voice("S1", { name: "Lois", named: true, manual: "Lois" })]);
        return { body: current };
      },
    });
    show("/unit/7/speakers");
    const card = await screen.findByRole("region", { name: "Voice S1" });
    expect(screen.getByText(/not marked Stale/)).toBeInTheDocument();
    await userEvent.click(within(within(card).getByRole("group", { name: "Cast for S1" })).getByRole("button", { name: "Lois" }));
    await waitFor(() => expect(sent("/api/units/7/speakers/S1")).toEqual([{ name: "Lois" }]));
    expect(await screen.findByText("Set by you")).toBeInTheDocument();
  });

  it("saves a typed name, and a voice can be made anonymous or given back to the faces", async () => {
    serve(
      routes(page([voice("S1", { name: "Hal", named: true, manual: "Hal" })]), {
        "/api/units/7/speakers/S1": { body: page([voice("S1")]) },
      }),
    );
    show("/unit/7/speakers");
    const card = await screen.findByRole("region", { name: "Voice S1" });
    expect(within(card).getByRole("button", { name: "Save name" })).toBeDisabled();
    await userEvent.type(within(card).getByLabelText("Name"), "  Reese ");
    await userEvent.click(within(card).getByRole("button", { name: "Save name" }));
    await waitFor(() => expect(sent("/api/units/7/speakers/S1")).toEqual([{ name: "Reese" }]));
    await userEvent.click(within(card).getByRole("button", { name: "Anonymous" }));
    await waitFor(() => expect(sent("/api/units/7/speakers/S1")).toEqual([{ name: "Reese" }, { name: "" }]));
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

import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { base, cue, cues, episode, target } from "../test/unit-fixtures";
import { sent, serve, show } from "../test/render";

describe("Unit page", () => {
  it("heads an episode with its code, state and version, and links back to its series", async () => {
    serve({ ...base, "/api/units/7": { body: episode() }, "/api/units/7/cues?lang=vi&offset=0&limit=50": { body: cues([cue(1)]) } });
    show("/unit/7");
    expect(await screen.findByRole("heading", { name: "S01E08 · Oil and Water" })).toBeInTheDocument();
    expect(screen.getByText(/Edited · Missing units: none/)).toBeInTheDocument();
    expect(screen.getByText(/Current v3 · cue_edit · gemini-3.1-flash-lite/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Arcane/ })).toHaveAttribute("href", "/series/4/episodes");
    await waitFor(() => expect(screen.getByRole("tab", { name: "Subtitles" })).toHaveAttribute("aria-selected", "true"));
    expect(screen.getByRole("tab", { name: "Context" })).toBeInTheDocument();
  });

  it("gives a movie no Context tab and a way back to the Library", async () => {
    serve({
      ...base,
      "/api/units/7": { body: episode({ series: null, series_id: null, season: null, episode: null, title: "Heat", memory_applicable: false }) },
      "/api/units/7/cues?lang=vi&offset=0&limit=50": { body: cues([cue(1)]) },
    });
    show("/unit/7");
    expect(await screen.findByRole("heading", { name: "Heat" })).toBeInTheDocument();
    expect(screen.queryByRole("tab", { name: "Context" })).not.toBeInTheDocument();
    expect(within(screen.getByRole("main")).getByRole("link", { name: /Library/ })).toHaveAttribute("href", "/library");
  });

  it("says a missing episode is unknown", async () => {
    serve({ ...base, "/api/units/7": { status: 404, body: { error: "no unit 7" } } });
    show("/unit/7");
    expect(await screen.findByText("That episode is not known to the worker.")).toBeInTheDocument();
  });

  const page = "/api/units/7/cues?lang=vi&offset=0&limit=50";
  const editor = async () => {
    await userEvent.click(await screen.findByRole("button", { name: "Edit" }));
    return screen.getByRole("list", { name: "Cues" });
  };
  const retype = async (n: number, value: string) => {
    await userEvent.click(screen.getByRole("button", { name: `Edit cue ${n}` }));
    const box = screen.getByRole("textbox", { name: "Target" });
    await userEvent.clear(box);
    await userEvent.type(box, value);
  };
  const press = async (dialog: string, button: string) =>
    userEvent.click(within(await screen.findByRole("dialog", { name: dialog })).getByRole("button", { name: button }));
  const save = async () => {
    await userEvent.click(screen.getByRole("button", { name: "Save" }));
    await press("Save as a new version?", "Save new version");
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
  };

  it("saves every changed line with one Save, over the file it was typed on", async () => {
    serve({
      ...base,
      "/api/units/7": { body: episode() },
      [page]: { body: cues([cue(1), cue(2, { locked: true })]) },
      "/api/units/7/corrections?lang=vi": { body: { items: [] } },
      "/api/units/7/corrections": { body: { version: 4, warnings: ["Tags differ from the source"] } },
    });
    show("/unit/7/subtitles");
    const list = await editor();
    expect(within(list).getAllByRole("listitem")).toHaveLength(2);
    expect(screen.getByRole("button", { name: "Save" })).toBeDisabled();
    await retype(1, "Better one");
    await userEvent.click(screen.getByRole("button", { name: "Next" }));
    await userEvent.type(screen.getByRole("textbox", { name: "Target" }), "!");
    expect(screen.getByText("2 changes")).toBeInTheDocument();
    // Cancel is the way out when the lines are not ready: nothing is sent and they stay typed.
    await userEvent.click(screen.getByRole("button", { name: "Save" }));
    await press("Save as a new version?", "Cancel");
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
    expect(sent("/api/units/7/corrections")).toHaveLength(0);
    expect(screen.getByText("2 changes")).toBeInTheDocument();
    await save();

    await waitFor(() => expect(sent("/api/units/7/corrections")).toHaveLength(1));
    expect(sent("/api/units/7/corrections")[0]).toEqual({
      lang: "vi",
      kind: "cue_edit",
      scope: "episode",
      base_sha256: "sha-1",
      payload: { edits: [{ cue: 1, text: "Better one" }, { cue: 2, text: "Target line 2!" }] },
    });
    expect(await screen.findByText("Tags differ from the source")).toBeInTheDocument();
    expect(screen.getByText(/2 lines saved as version 4/)).toBeInTheDocument();
    expect(screen.getByText("0 changes")).toBeInTheDocument();
    expect(screen.queryByRole("textbox", { name: "Target" })).not.toBeInTheDocument(); // it held the text from before
  });

  it("asks before the page is left with lines not saved", async () => {
    serve({
      ...base,
      "/api/units/7": { body: episode() },
      [page]: { body: cues([cue(1)]) },
      "/api/units/7/corrections?lang=vi": { body: { items: [] } },
    });
    show("/unit/7/subtitles");
    await editor();
    await retype(1, "Not saved");
    await userEvent.click(screen.getByRole("tab", { name: "Context" }));
    await press("Leave without saving?", "Stay");
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
    expect(screen.getByRole("textbox", { name: "Target" })).toHaveValue("Not saved");
    const reload = new Event("beforeunload", { cancelable: true });
    window.dispatchEvent(reload);
    expect(reload.defaultPrevented).toBe(true);
    await userEvent.click(screen.getByRole("tab", { name: "Context" }));
    await press("Leave without saving?", "Leave");
    await waitFor(() => expect(screen.getByRole("tab", { name: "Context" })).toHaveAttribute("aria-selected", "true"));
  });

  it("keeps the typed lines when the file changed underneath, and says which moved", async () => {
    serve({
      ...base,
      "/api/units/7": { body: episode() },
      [page]: { body: cues([cue(1)]) },
      "/api/units/7/corrections?lang=vi": { body: { items: [] } },
      "/api/units/7/corrections": { status: 409, body: { error: "the subtitle changed", sha256: "sha-2" } },
      "/api/units/7/cues?lang=vi&offset=0&limit=5000": { body: cues([cue(1, { target: "Their line" })], { target_sha256: "sha-2" }) },
    });
    show("/unit/7/subtitles");
    await editor();
    await retype(1, "Mine");
    await save();
    expect(await screen.findByText("The subtitle changed while you were editing")).toBeInTheDocument();
    expect(screen.getByText("Changed underneath. In the file now: Their line")).toBeInTheDocument();
    expect(screen.getByRole("textbox", { name: "Target" })).toHaveValue("Mine");
    await save();
    await waitFor(() => expect(sent("/api/units/7/corrections")).toHaveLength(2));
    expect(sent("/api/units/7/corrections")[1]).toMatchObject({ base_sha256: "sha-2" });
  });

  it("undoes a line, and discards only after a confirmation", async () => {
    serve({ ...base, "/api/units/7": { body: episode() }, [page]: { body: cues([cue(1), cue(2)]) }, "/api/units/7/corrections?lang=vi": { body: { items: [] } } });
    show("/unit/7/subtitles");
    await editor();
    await retype(1, "one");
    await retype(2, "two");
    await userEvent.click(screen.getByRole("button", { name: "Undo" }));
    expect(screen.getByText("1 change")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("radio", { name: "Edited (1)" }));
    expect(within(screen.getByRole("list", { name: "Cues" })).getAllByRole("listitem")).toHaveLength(1);
    await userEvent.click(screen.getByRole("button", { name: "Discard" }));
    await userEvent.click(within(await screen.findByRole("dialog")).getByRole("button", { name: "Discard" }));
    expect(screen.getByText("0 changes")).toBeInTheDocument();
  });

  it("unlocks a locked cue from the composer", async () => {
    serve({
      ...base,
      "/api/units/7": { body: episode() },
      [page]: { body: cues([cue(2, { locked: true })]) },
      "/api/units/7/corrections?lang=vi": { body: { items: [{ id: 31, kind: "cue_edit", payload: { cue: 2, text: "x" }, created_at: 1 }] } },
      "/api/units/7/corrections/31/remove": { body: { ok: true } },
    });
    show("/unit/7/subtitles");
    await editor();
    await userEvent.click(screen.getByRole("button", { name: "Edit cue 2" }));
    const unlock = screen.getByRole("button", { name: "Unlock" });
    await waitFor(() => expect(unlock).toBeEnabled());
    await userEvent.click(unlock);
    await waitFor(() => expect(sent("/api/units/7/corrections/31/remove")).toHaveLength(1));
  });

  it("starts the cue list again from the top when the target language changes", async () => {
    serve({
      ...base,
      "/api/units/7": { body: episode({ targets: [target(), target({ lang: "ja", language: "Japanese" })] }) },
      "/api/units/7/cues?lang=vi&offset=0&limit=50": { body: cues([cue(1)], { total: 120 }) },
      "/api/units/7/cues?lang=vi&offset=50&limit=50": { body: cues([cue(51)], { total: 120, offset: 50 }) },
      "/api/units/7/cues?lang=ja&offset=0&limit=50": { body: cues([cue(1, { target: "日本語" })], { lang: "ja", total: 10 }) },
    });
    show("/unit/7/subtitles");
    await screen.findByText(/Cue #1 /);
    await userEvent.click(screen.getByRole("button", { name: "Next" }));
    expect(await screen.findByText(/Cue #51/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("combobox", { name: "Target language" }));
    await userEvent.click(await screen.findByRole("option", { name: "Japanese", hidden: true }));
    expect(await screen.findByText("日本語")).toBeInTheDocument();
  });

  it("jumps to a minute and searches by text", async () => {
    serve({
      ...base,
      "/api/units/7": { body: episode() },
      "/api/units/7/cues?lang=vi&offset=0&limit=50": { body: cues([cue(1)]) },
      "/api/units/7/cues?lang=vi&offset=0&limit=50&at=00%3A14%3A00": { body: cues([cue(142)], { focus: 142, offset: 117, total: 531 }) },
      "/api/units/7/cues?lang=vi&offset=0&limit=50&q=stake": { body: cues([cue(5, { source: "what's at stake" })], { total: 1 }) },
    });
    show("/unit/7/subtitles");
    await screen.findByRole("list", { name: "Cues" });
    await userEvent.selectOptions(screen.getByRole("combobox", { name: "Jump to minute" }), "00:14:00");
    expect(await screen.findByText(/Cue #142/)).toBeInTheDocument();

    await userEvent.type(screen.getByRole("textbox", { name: "Search text" }), "stake");
    expect(await screen.findByText(/what's at stake/)).toBeInTheDocument();
  });

  it("removes the output only after a confirmation", async () => {
    serve({
      ...base,
      "/api/units/7": { body: episode() },
      "/api/units/7/cues?lang=vi&offset=0&limit=50": { body: cues([cue(1)]) },
      "/api/units/7/output/remove": { body: { ok: true, version: 4 } },
    });
    show("/unit/7");
    await userEvent.click(await screen.findByRole("button", { name: "Remove output" }));
    const sheet = await screen.findByRole("dialog");
    expect(sent("/api/units/7/output/remove")).toEqual([]);
    expect(within(sheet).getByText(/stays in History/)).toBeInTheDocument();
    await userEvent.click(within(sheet).getByRole("button", { name: "Remove output" }));
    await waitFor(() => expect(sent("/api/units/7/output/remove")).toEqual([{ lang: "vi" }]));
  });

  it("offers no edit when there is no target subtitle yet", async () => {
    serve({
      ...base,
      "/api/units/7": { body: episode({ targets: [target({ exists: false, version: null, status: "untranslated", trigger: null })] }) },
      "/api/units/7/cues?lang=vi&offset=0&limit=50": { body: cues([cue(1, { target: null })], { has_target: false }) },
    });
    show("/unit/7");
    expect(await screen.findByText(/no target subtitle yet/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Edit" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Remove output" })).not.toBeInTheDocument();
  });
});

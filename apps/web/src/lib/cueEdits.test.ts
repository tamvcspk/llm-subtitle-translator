import { describe, expect, it } from "vitest";
import { cue } from "../test/unit-fixtures";
import { NO_EDITS, emptyLine, rebase, withChange } from "./cueEdits";

describe("cue edits not saved yet", () => {
  it("keeps the base of the first line and forgets a line typed back", () => {
    let draft = withChange(NO_EDITS, 1, { text: "a", row: cue(1) }, "s1");
    draft = withChange(draft, 2, { text: "b", row: cue(2) }, "s2");
    expect(draft.base).toBe("s1");
    draft = withChange(draft, 1, { text: "Target line 1", row: cue(1) }, "s2");
    expect(Object.keys(draft.edits)).toEqual(["2"]);
    expect(withChange(draft, 2, undefined, "s2")).toEqual(NO_EDITS);
  });

  it("names the empty line that cannot be saved", () => {
    expect(emptyLine(withChange(NO_EDITS, 3, { text: "  ", row: cue(3) }, "s"))).toBe(3);
  });

  it("lays the typed lines over a changed file and marks the ones that moved", () => {
    let draft = withChange(NO_EDITS, 1, { text: "mine", row: cue(1) }, "s1");
    draft = withChange(draft, 2, { text: "same now", row: cue(2) }, "s1");
    draft = withChange(draft, 3, { text: "kept", row: cue(3) }, "s1");
    const next = rebase(draft, [cue(1, { target: "theirs" }), cue(2, { target: "same now" }), cue(3)], "s9");
    expect(next.base).toBe("s9");
    expect(next.edits["1"]).toMatchObject({ text: "mine", moved: true });
    expect(next.edits["2"]).toBeUndefined();
    expect(next.edits["3"]).toMatchObject({ text: "kept", moved: false });
  });
});

import { describe, expect, it } from "vitest";
import type { GlossaryScope } from "../api/types";
import { isOutside, scopeOfRule, scopeOfTerm } from "./scope";

const scope = {
  terms: [{ source: "Kyber", active: true, reason: "in_window" }, { source: "Later", active: false, reason: "outside_window" }],
  address_rules: [
    { a: "Hal", b: "Lois", start: null, active: false, reason: "not_in_cast", missing: ["Hal"] },
    { a: "Hal", b: "Lois", start: "S02E01", active: true, reason: "both_in_cast", missing: [] },
  ],
} as unknown as GlossaryScope;

describe("what the Scope X-ray said about a row of the draft", () => {
  it("finds a term by its source, whatever the case", () => {
    expect(scopeOfTerm(scope, { source: " kyber " })?.active).toBe(true);
    expect(isOutside(scopeOfTerm(scope, { source: "LATER" }))).toBe(true);
  });

  it("finds a form of address by its pair, either way round, and its start", () => {
    expect(isOutside(scopeOfRule(scope, { a: "Lois", b: "Hal" }))).toBe(true);
    expect(isOutside(scopeOfRule(scope, { a: "Hal", b: "Lois", from: "s02e01" }))).toBe(false);
    expect(scopeOfRule(scope, { a: "Hal", b: "Lois", from: "S03E01" })).toBeUndefined();
  });

  it("says nothing about a row the saved glossary does not have, or when no episode is chosen", () => {
    expect(scopeOfTerm(scope, { source: "New one" })).toBeUndefined();
    expect(isOutside(scopeOfTerm(scope, { source: "New one" }))).toBe(false);
    expect(scopeOfTerm(null, { source: "Kyber" })).toBeUndefined();
    expect(scopeOfRule(null, { a: "A", b: "B" })).toBeUndefined();
  });
});

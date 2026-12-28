import type { VoiceMatch, VoiceMatchGroup, VoiceMatchLine } from "../api/types";

/**
 * The review of the voices as one flow with an end (FR-23.8, UX 6.10.5): a few people, one round of checking, the result.
 * What is asked is fixed when a step starts, so that an answer never brings a new question.
 */

export const PEOPLE = 5;
export const QUESTIONS = 5;
export const GROUPS = 3;

export type Step = "people" | "check" | "result";
export type Person = VoiceMatch["ask"][number];
export type Question =
  | { kind: "group"; key: string; group: VoiceMatchGroup }
  | { kind: "line"; key: string; line: VoiceMatchLine };

export interface Flow {
  step: Step;
  people: Person[];
  questions: Question[];
  /** The name given, by question key: a line (`l12`) or a group. */
  answers: Record<string, string>;
  skipped: string[];
}

export const lineKey = (n: number) => `l${n}`;
export const groupKey = (group: VoiceMatchGroup) => `g:${group.label}:${group.voice}`;

/** The groups where picture and voice disagree come first, then the least certain lines. */
export function pickQuestions(view: VoiceMatch, answers: Record<string, string>): Question[] {
  const groups: Question[] = view.groups
    .map((group) => ({ kind: "group" as const, key: groupKey(group), group }))
    .filter((question) => !(question.key in answers))
    .slice(0, GROUPS);
  const lines: Question[] = view.check
    .map((line) => ({ kind: "line" as const, key: lineKey(line.n), line }))
    .filter((question) => !(question.key in answers));
  return [...groups, ...lines].slice(0, QUESTIONS);
}

export function personDone(person: Person, flow: Pick<Flow, "answers" | "skipped">): boolean {
  return flow.skipped.includes(person.name) || person.lines.every((line) => lineKey(line.n) in flow.answers);
}

/** Where to begin: a step with nothing to ask is passed over. */
export function startFlow(view: VoiceMatch): Flow {
  const people = view.ask.slice(0, PEOPLE);
  const questions = people.length > 0 ? [] : pickQuestions(view, {});
  const step: Step = people.length > 0 ? "people" : questions.length > 0 ? "check" : "result";
  return { step, people, questions, answers: {}, skipped: [] };
}

/** Kept while the browser tab lives, so that leaving the page and coming back finds the same round. */
export function loadFlow(key: string): Flow | null {
  try {
    const saved: unknown = JSON.parse(sessionStorage.getItem(key) ?? "null");
    return saved && typeof saved === "object" && "step" in saved ? (saved as Flow) : null;
  } catch {
    return null;
  }
}

export function saveFlow(key: string, flow: Flow): void {
  try {
    sessionStorage.setItem(key, JSON.stringify(flow));
  } catch {
    // Without storage the round starts again after leaving the page.
  }
}

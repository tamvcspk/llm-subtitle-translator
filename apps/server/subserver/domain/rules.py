"""The rules that apply to one episode: glossary file + episode corrections (FR-4, FR-11.2).

Pure functions, no I/O. The result feeds the prompt (``PromptContext``) and, through ``hash``,
decides whether a stored translation is still current: a translation whose ``glossary_hash`` differs
from the one computed now was made with different rules and is shown as stale (FR-5.5, FR-5.6).
Cue edits are deliberately outside the hash; they are locked output, not rules.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field, replace
from typing import Any

from subcore import glossary as g
from subcore import srt
from subcore.style import CharacterCard, Style, cards_present, language_style, resolve_style

from .ports import Correction

RULE_KINDS = ("term", "address", "note")


@dataclass(frozen=True)
class StyleLayers:
    """The stored layers of style that apply to one episode (FR-18.1), lowest first: the series' preset, the series
    (or movie), this episode, and the series' character cards. The language layer is not stored, so it is not here."""

    preset: Style | None = None
    series: Style | None = None
    unit: Style | None = None
    cards: tuple[CharacterCard, ...] = ()

    def fingerprint(self) -> dict[str, Any]:
        """What changes the rules hash: the stored layers and every card of the series, empty parts left out so that
        an episode with no style keeps the hash it had before P12."""
        parts: dict[str, Any] = {}
        for name in ("preset", "series", "unit"):
            layer = getattr(self, name)
            if layer is not None and not layer.is_empty():
                parts[name] = layer.to_doc()
        if self.cards:
            parts["cards"] = [c.to_doc() for c in sorted(self.cards, key=lambda c: c.name.casefold())]
        return parts


@dataclass
class UnitRules:
    glossary: g.Glossary = field(default_factory=g.Glossary)
    active_rules: list[g.ActiveRule] = field(default_factory=list)
    extra_sections: list[tuple[str, str]] = field(default_factory=list)
    locked: dict[int, str] = field(default_factory=dict)  # cue ordinal -> hand-edited text (FR-11.2.4)
    hash: str = ""
    style: Style = field(default_factory=Style)  # the effective style of the episode, every layer laid on the others
    voices: list[CharacterCard] = field(default_factory=list)  # the cards of the characters the dialogue names
    style_hash: str = ""  # of the effective style and voices: what a call record says about the style
    timings: dict[int, tuple[int, int]] = field(default_factory=dict)  # cue ordinal -> hand-set times (P22f)

    def for_window(self, window: list[int]) -> UnitRules:
        """The same rules for a part of the episode that is sent on its own, numbered again from 1 (the trial of a
        style): ``window`` lists the original ordinals in order. The rules were built on the whole source, so a timed
        address rule and a cue edit keep their place; only their ordinals move. The hash is the whole episode's."""

        def moved(ordinal: int | None) -> int | None:
            # The new ordinal of the first cue of the window at or after ``ordinal`` (past the end when none is).
            return None if ordinal is None else 1 + sum(1 for n in window if n < ordinal)

        active = []
        for item in self.active_rules:
            first, last = moved(item.from_cue), moved(item.until_cue)
            if (last is not None and last <= (first or 1)) or (first is not None and first > len(window)):
                continue  # the rule ends before the window starts, or starts after it ends
            active.append(replace(item, from_cue=first, until_cue=last))
        position = {original: new for new, original in enumerate(window, start=1)}
        locked = {position[n]: text for n, text in self.locked.items() if n in position}
        return replace(self, active_rules=active, locked=locked)


def _term(payload: dict[str, Any]) -> g.Term:
    aliases = payload.get("aliases") or []
    return g.Term(
        source=str(payload["source"]).strip(),
        target=str(payload["target"]).strip(),
        aliases=tuple(str(a).strip() for a in aliases if str(a).strip()),
        locked=bool(payload.get("locked", True)),  # a correction exists to be obeyed
        note=str(payload.get("note") or "").strip(),
    )


def _address(payload: dict[str, Any]) -> g.AddressRule:
    return g.AddressRule(
        a=str(payload["a"]).strip(),
        b=str(payload["b"]).strip(),
        a_to_b=str(payload.get("a_to_b") or "").strip(),
        b_to_a=str(payload.get("b_to_a") or "").strip(),
        note=str(payload.get("note") or "").strip(),
    )


def _supersede(active: list[g.ActiveRule], rule: g.AddressRule, from_cue: int | None) -> list[g.ActiveRule]:
    """A correction for a pair replaces the file's rules for that pair from ``from_cue`` on."""
    pair = {rule.a.casefold(), rule.b.casefold()}
    kept: list[g.ActiveRule] = []
    for current in active:
        if {current.rule.a.casefold(), current.rule.b.casefold()} != pair:
            kept.append(current)
        elif from_cue is not None:
            ends = current.until_cue if current.until_cue is not None and current.until_cue < from_cue else from_cue
            if (current.from_cue or 1) < ends:
                kept.append(replace(current, until_cue=ends))
    return kept


def build_rules(
    glossary: g.Glossary,
    *,
    season: int | None,
    episode: int | None,
    corrections: list[Correction] | None = None,
    cues: list[srt.Cue] | None = None,
    lang: str = "",
    styles: StyleLayers | None = None,
) -> UnitRules:
    """Merge the glossary with an episode's active corrections and lay its style layers on each other.

    ``cues`` (the source) places timed address rules, validates cue edits and decides which character cards the
    dialogue names; without it the result is still good for hashing and for term/note rules.

    The hash covers the glossary, the corrections and the stored style layers with all the series' cards: a change
    in any of them marks the translations made without it stale (FR-18.6). It does not cover few-shot examples, which
    change with every cue an admin fixes (ADR-14 point 9), nor the language layer, which belongs to the prompt version.
    """
    styles = styles or StyleLayers()
    scoped = glossary.for_episode(season, episode)
    active = scoped.active_address_rules(season, episode, cues)
    terms = list(scoped.terms)
    rules = list(scoped.address_rules)
    notes: list[str] = []
    locked: dict[int, str] = {}
    timings: dict[int, tuple[int, int]] = {}
    fingerprint: list[Any] = []

    for correction in corrections or []:
        kind, payload = correction.kind, correction.payload
        if kind == "term":
            term = _term(payload)
            terms = [t for t in terms if t.source.casefold() != term.source.casefold()] + [term]
            fingerprint.append(["term", payload])
        elif kind == "address":
            rule = _address(payload)
            from_cue = payload.get("from_cue")
            from_cue = int(from_cue) if from_cue not in (None, "") else None
            active = _supersede(active, rule, from_cue) + [g.ActiveRule(rule, from_cue, None)]
            rules.append(rule)
            fingerprint.append(["address", payload])
        elif kind == "note":
            text = str(payload.get("text") or "").strip()
            if text:
                notes.append(text)
                fingerprint.append(["note", text])
        elif kind == "cue_edit":
            ordinal = int(payload["cue"])
            if cues is not None:
                if not 1 <= ordinal <= len(cues) or cues[ordinal - 1].text != payload.get("source_text", cues[ordinal - 1].text):
                    continue  # the source changed under the edit: it no longer describes this cue
            locked[ordinal] = str(payload["text"])
            if "start_ms" in payload:
                timings[ordinal] = (int(payload["start_ms"]), int(payload["end_ms"]))

    merged = replace(scoped, terms=tuple(terms), address_rules=tuple(rules))
    sections = [("Corrections for this episode", "\n".join(f"- {text}" for text in notes))] if notes else []
    # The language is not part of the rules: a translation is already keyed by its language, and a stored glossary
    # gets ``target_lang`` written into it on its first save (``Glossaries._normalised``). Hashing it made every
    # translation of a series stale after an upgrade although nobody changed a rule (R12-1, ADR-14: old hashes hold).
    payload: list[Any] = [g.dumps(replace(scoped, target_lang="")), fingerprint]
    stored = styles.fingerprint()
    if stored:  # absent without style, so the hash of an episode that has none is what it was before P12
        payload.append(stored)
    digest = hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()

    effective = resolve_style([language_style(lang), styles.preset, styles.series, styles.unit])
    voices = cards_present(styles.cards, [c.text for c in cues]) if cues is not None else list(styles.cards)
    style_digest = hashlib.sha256(json.dumps(
        [effective.to_doc(), [c.to_doc() for c in voices]], ensure_ascii=False, sort_keys=True,
    ).encode("utf-8")).hexdigest()
    return UnitRules(merged, active, sections, locked, digest, effective, voices, style_digest, timings)


def correction_position(season: int | None, episode: int | None, cue: srt.Cue | None) -> g.Position | None:
    """Story position for a ``forward`` rule: the episode, plus the cue's start when one is given."""
    if season is None or episode is None:
        return None
    if cue is None:
        return g.Position(season, episode, 0, False)
    return g.Position(season, episode, cue.start_ms, True)


_TIME = re.compile(r"^\s*(?:(\d+):)?(\d{1,2}):(\d{1,2})(?:[.,](\d{1,3}))?\s*$")


def parse_time_ms(text: str) -> int:
    """``00:23:10``, ``23:10`` or ``1:02:03.5`` as read off a player, in milliseconds."""
    match = _TIME.match(str(text))
    if not match:
        raise ValueError(f"expected a time like 00:23:10, got {text!r}")
    hours, minutes, seconds, frac = match.groups()
    return ((int(hours or 0) * 60 + int(minutes)) * 60 + int(seconds)) * 1000 + int((frac or "0").ljust(3, "0"))


def format_ms(ms: int) -> str:
    seconds, milli = divmod(max(0, int(ms)), 1000)
    hours, rest = divmod(seconds, 3600)
    minutes, seconds = divmod(rest, 60)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"

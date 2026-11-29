"""Answers of the Style page's routes (``api/style_api.py``): a style, genre presets, character cards, the trial of a style."""
from __future__ import annotations

from typing import Literal

from . import Answer, maybe
from .common import StyleImpact


class Style(Answer):
    """Every field is optional: an axis left out inherits from the layer below (language < preset < series < episode < card)."""

    formality: Literal["casual", "neutral", "formal"] = maybe()
    tone: str = maybe()
    profanity: Literal["keep", "soften", "remove"] = maybe()
    localization: Literal["literal", "balanced", "adapt"] = maybe()
    dialect: Literal["north", "south", "neutral"] = maybe()
    honorifics: Literal["keep", "translate"] = maybe()
    max_cps: int = maybe()
    max_line_length: int = maybe()
    max_lines: int = maybe()
    allow_condense: bool = maybe()
    notes: str = maybe()


class Preset(Answer):
    id: str
    name: str
    genres: list[str]
    style: Style
    builtin: bool


class CardAddress(Answer):
    to: str
    form: str


class CharacterCard(Answer):
    """The Voice of a character (UX §6.3): how they speak and where their style differs from the series'."""

    name: str
    aliases: list[str] = maybe()
    speech: str = maybe()
    address: list[CardAddress] = maybe()
    """Older cards may hold ``(to, form)`` pairs; the form never writes them (the glossary's Forms of address do)."""
    catchphrases: list[str] = maybe()
    samples: list[str] = maybe()
    style: Style = maybe()
    always: bool = maybe()


class OwnerHeader(Answer):
    id: int
    title: str


class StyleOverview(Answer):
    """``GET /api/series/{id}/style`` (names the owner under ``series``) and ``GET /api/movies/{id}/style`` (under ``movie``)."""

    series: OwnerHeader = maybe()
    movie: OwnerHeader = maybe()
    lang: str
    preset: str
    style: Style
    effective: Style
    """What is in force once the language and the preset are laid under the owner's own style."""
    presets: list[Preset]
    cards: list[CharacterCard]
    """The voice of each character that has one (``PUT …/cards``)."""


class StyleSuggestions(Answer):
    """The genres TMDB gives the series, and the presets that fit them, best first."""

    genres: list[str]
    presets: list[Preset]


class PresetsAnswer(Answer):
    items: list[Preset]


class PresetSaved(Preset):
    """An edited preset, with what the edit flags stale (``owners`` is how many series and movies use it). With
    ``dry_run`` only the counts come back (``PresetImpact``)."""

    ok: bool
    saved: bool
    stale_now: int
    stale_after: int
    would_stale: int
    owners: int


class PresetImpact(StyleImpact):
    """A dry run, or a delete of a preset: the counts only."""

    owners: int


class CardSaved(StyleImpact):
    card: CharacterCard


class CardDeleted(Answer):
    ok: bool
    stale_now: int
    stale_after: int
    would_stale: int


class CharacterSaved(StyleImpact):
    """``PUT …/characters``: the Name and the Voice written together (or only counted, with ``dry_run``). The counts are one
    set over both halves, so an episode both reach is counted once."""


class GlossaryBulkSaved(StyleImpact):
    """``PUT …/glossary/bulk``: the glossary, the cards written and the cards deleted in one transaction, or only counted with
    ``dry_run``. One set of stale episodes over all of it. A ``409`` (``{"error", "version"}``) says the stored glossary is
    at another version than ``base_version``; nothing was written, a ``dry_run`` included."""

    version: int | None
    """The glossary's version after the save; ``null`` for a ``dry_run``."""


class ScopeCast(Answer):
    name: str
    source: Literal["tmdb", "facts"]
    """Who listed the name: TMDB's cast (as the cache remembers it) or the story facts of the episodes read."""


class ScopeTerm(Answer):
    source: str
    """The term's source text, which names it in the glossary."""
    active: bool
    reason: Literal["in_window", "outside_window"]


class ScopeAddressRule(Answer):
    a: str
    b: str
    start: str | None
    """``S01E06`` (or with a time) when the rule has a start, so two rules of one pair can be told apart."""
    active: bool
    reason: Literal["outside_window", "both_in_cast", "not_in_cast", "no_cast_info"]
    missing: list[str]
    """With ``not_in_cast``: the side or sides of the rule that the cast does not have."""


class ScopeCharacter(Answer):
    name: str
    active: bool
    """Always ``true``: every character is listed in the prompt; the cast only filters forms of address."""
    reason: Literal["in_cast", "not_in_cast", "no_cast_info"]


class GlossaryScope(Answer):
    """``GET …/glossary/scope``: what of the saved glossary reaches the prompt of one episode, and why (Scope X-ray). The same
    filters a job builds its prompt with; no network, no model."""

    lang: str
    unit_id: int
    season: int | None
    episode: int | None
    version: int
    """The glossary's version this was read at (``0`` when there is none), to compare with the draft's base."""
    scope_known: bool
    """``false`` when the episode's cast is not known: then every rule applies, as it does in a job."""
    unknown_reason: Literal["", "memory_off", "no_cast"]
    """Why the cast is not known: story memory is off for the series, or no facts or TMDB cast are stored yet."""
    tmdb_cast: Literal["", "cached", "partial", "not_cached", "no_id", "no_key"]
    """How much of TMDB's cast the worker remembers for this series and episode (``""`` when story memory is off and nothing was
    looked up). ``not_cached``, ``partial`` and ``no_id`` mean a job may see a larger cast than this one; ``no_key`` is what a
    job sees too. The X-ray never fetches it: a translation does."""
    cast: list[ScopeCast]
    terms: list[ScopeTerm]
    address_rules: list[ScopeAddressRule]
    characters: list[ScopeCharacter]


class UnitStyleAnswer(Answer):
    """``GET /api/units/{id}/style``: the episode's own override, the layer above the series'."""

    style: Style


class UnitStyleSaved(StyleImpact):
    style: Style


class PreviewRow(Answer):
    n: int
    source: str
    current: str | None
    """What the current translation says; ``null`` when there is none."""
    preview: str


class StylePreview(Answer):
    """The trial of a style: sample cues translated with a style that need not be saved. Writes nothing."""

    ok: bool
    unit_id: int
    lang: str
    model: str
    rows: list[PreviewRow]
    effective: Style
    voices: list[str]
    tokens_in: int
    tokens_out: int
    bundle_hash: str
    style_hash: str

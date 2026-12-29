"""Suggestions and the Review inbox (P13; SPEC FR-4.4, FR-11.1, FR-11.1.5; ARCHITECTURE section 3.6).

Every generator (facts, story memory, the feedback loop, research) hands the service a list of :class:`Proposal`; the
service is the one place that stores them, decides which are new, applies the ones that are accepted and undoes them.
A source has no review logic of its own: ``source`` is only a label on the row.

* **Fingerprint and identity.** The fingerprint is the hash of ``(series, language, kind, normalised content)``. The
  *identity* (``suggestion_keys``) is only what the glossary keys the entry by (a term's source, a pair of characters,
  a character's name), blind to the wording a model gave it. A series keeps one decision per identity, so what was
  rejected is never proposed again however it is worded and what was accepted is skipped (FR-11.1.4).
* **Accepting** writes the entry into the glossary in the database (a character also writes its card, in the same
  transaction) through the same documents the Glossary page saves, and says how many translations that makes stale
  (``rules.py`` hashes, the same ``impact_units`` the Glossary page uses). It never retranslates (FR-5.6).
* **auto_accept** (``auto_accept_terms`` / ``auto_accept_address_rules`` / ``auto_accept_characters``) goes through
  the same accept; the row is marked ``auto_accepted`` and shows in the history, where it can be undone.
* **Undo** puts back exactly what the accept replaced, and only while the glossary still has the entry as it was
  written: a later edit is never overwritten.

``LookupError`` means "not found", ``ValueError`` means "bad request" (the HTTP layer maps them to 404 and 400).
"""

from __future__ import annotations

import hashlib
import json
import re
import threading
from dataclasses import dataclass, field, replace
from typing import Any, Callable
from urllib.parse import urlparse

from subcore import glossary as g
from subcore.memory import is_generic_address
from subcore.suggest import collapse_stages
from subcore.style import CharacterCard, StyleError

from ..domain.config import SUGGESTION_BOOL_CONFIG_KEYS
from .library import Library, Owner
from ..domain.ports import (
    SUGGESTION_ACCEPTED, SUGGESTION_PENDING, SUGGESTION_REJECTED, SUGGESTION_STATUSES, Suggestion, Telemetry,
)
from ..adapters.store import Store
from ..domain.suggestion_keys import identity_key
from ..adapters.telemetry import NULL

SOURCES = ("facts", "memory", "feedback", "research")
KINDS = ("term", "address_rule", "character")
SECTION = {"term": "terms", "address_rule": "address_rules", "character": "characters"}
AUTO_SETTING = {
    "term": "auto_accept_terms", "address_rule": "auto_accept_address_rules", "character": "auto_accept_characters",
}
MIN_INDEPENDENT_SOURCES = 2  # FR-4.4: a term is applied by itself only when this many independent sources agree
MAX_LISTED = 1000
_LANG = re.compile(r"^[A-Za-z0-9_-]{1,32}$")


@dataclass(frozen=True)
class Proposal:
    """What a generator proposes: a kind, its content, and why (cues with timecodes, or URLs of a research answer)."""

    kind: str
    payload: dict[str, Any]
    evidence: tuple[Any, ...] = ()
    sources: tuple[str, ...] = ()
    display_id: int = 0  # the Search Suggestions of the search it came from (``Store.search_display_add``), research only


@dataclass(frozen=True)
class ProposeReport:
    added: int = 0
    auto_accepted: int = 0
    pending_already: int = 0  # the same content is waiting in the inbox
    accepted_before: int = 0
    rejected_before: int = 0  # the admin said no to exactly this: it is not proposed again
    in_glossary: int = 0  # the glossary already says it
    invalid: tuple[str, ...] = field(default=())
    failed_to_apply: tuple[str, ...] = field(default=())

    def to_json(self) -> dict[str, Any]:
        return {
            "added": self.added, "auto_accepted": self.auto_accepted, "pending_already": self.pending_already,
            "accepted_before": self.accepted_before, "rejected_before": self.rejected_before,
            "in_glossary": self.in_glossary, "invalid": list(self.invalid), "failed_to_apply": list(self.failed_to_apply),
        }


def normalise(kind: str, payload: Any) -> dict[str, Any]:
    """The content of a suggestion as the glossary would store it, or a ``ValueError`` naming what is wrong. A
    character may carry the card of its voice (``card``); an ``address_rule`` may carry a ``stages`` list (P18f) and
    optional ``change_from`` marker."""
    if kind not in KINDS:
        raise ValueError(f"kind must be one of {', '.join(KINDS)}")
    if not isinstance(payload, dict):
        raise ValueError("payload must be an object")
    try:
        if kind == "character":
            entry = {k: v for k, v in payload.items() if k != "card"}
            doc = g.to_doc(g.from_doc({"characters": [entry]}))["characters"][0]
            card = payload.get("card")
            if card is not None:
                if not isinstance(card, dict):
                    raise ValueError("card must be an object")
                doc = {**doc, "card": CharacterCard.from_doc({**card, "name": doc["name"]}, "card").to_doc()}
            return _without_generic_aliases(doc)
        if kind == "address_rule" and payload.get("stages") is not None:
            raw_stages = payload.get("stages")
            if not isinstance(raw_stages, list) or not raw_stages:
                raise ValueError("stages must be a non-empty list")
            a = str(payload.get("a") or "").strip()
            b = str(payload.get("b") or "").strip()
            if not a or not b:
                raise ValueError("address_rules[0]: missing required field 'a' or 'b'")
            cleaned: list[dict[str, Any]] = []
            for st in raw_stages:
                if not isinstance(st, dict):
                    raise ValueError("each stage must be an object")
                row = g.to_doc(g.from_doc({"address_rules": [{**st, "a": a, "b": b}]}))["address_rules"][0]
                cleaned.append({k: v for k, v in row.items() if k not in ("a", "b")})
            merged = collapse_stages(cleaned)
            change_from = str(payload.get("change_from") or "").strip()
            note = str(payload.get("note") or "").strip()
            if len(merged) == 1:
                out = {"a": a, "b": b, **merged[0]}
                if note and not out.get("note"):
                    out["note"] = note
                return out
            out = {
                "a": a, "b": b,
                **({"a_to_b": merged[0]["a_to_b"]} if merged[0].get("a_to_b") else {}),
                **({"b_to_a": merged[0]["b_to_a"]} if merged[0].get("b_to_a") else {}),
                "stages": merged,
            }
            if note:
                out["note"] = note
            if change_from:
                out["change_from"] = change_from
            return out
        section = SECTION[kind]
        clean = {k: v for k, v in payload.items() if not (kind == "address_rule" and k == "change_from")}
        return g.to_doc(g.from_doc({section: [clean]}))[section][0]
    except (g.GlossaryError, StyleError) as exc:
        raise ValueError(str(exc)) from None


def _without_generic_aliases(doc: dict[str, Any]) -> dict[str, Any]:
    """A character suggestion without forms of address among its other names, in the entry and in its card (D-02, R19-2).
    The language of the dialogue is not known here: the English table is the fallback ``is_generic_address`` uses."""
    def kept(holder: dict[str, Any]) -> dict[str, Any]:
        aliases = [a for a in holder.get("aliases") or [] if not is_generic_address(str(a))]
        rest = {k: v for k, v in holder.items() if k != "aliases"}
        return {**rest, "aliases": aliases} if aliases else rest

    out = kept(doc)
    if isinstance(doc.get("card"), dict):
        out["card"] = kept(doc["card"])
    return out


def _fold_text(value: Any) -> Any:
    if isinstance(value, str):
        return " ".join(value.split()).casefold()
    if isinstance(value, list):
        return [_fold_text(v) for v in value]
    if isinstance(value, dict):
        return {k: _fold_text(v) for k, v in value.items()}
    return value


def fingerprint(series_id: int, lang: str, kind: str, payload: dict[str, Any]) -> str:
    """Hash of what a suggestion says, blind to case and spacing: ``Anh`` and ``anh `` are the same proposal."""
    text = json.dumps([series_id, lang, kind, _fold_text(payload)], sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


_SECOND_LEVEL = frozenset({"co", "com", "org", "net", "gov", "edu", "ac", "or", "ne", "go"})  # as in ``bbc.co.uk``


def source_host(source: Any) -> str:
    """The site a research source belongs to: the registered domain of its host, so ``www.``, a language subdomain
    (``fr.wikipedia.org``), a path, a port, a scheme and its absence all name the same place. Text that is not a URL
    is its own place (folded). Empty for nothing."""
    text = " ".join(str(source or "").split())
    if not text:
        return ""
    try:
        host = (urlparse(text if "//" in text else "//" + text).hostname or "").strip(".").lower()
    except ValueError:
        host = ""
    if not host or " " in text and "//" not in text:  # prose, not an address
        return text.casefold()
    labels = host.split(".")
    if len(labels) <= 2 or all(label.isdigit() for label in labels):  # a bare name, a domain, an IPv4 address
        return host
    if len(labels[-1]) == 2 and labels[-2] in _SECOND_LEVEL:
        return ".".join(labels[-3:])
    return ".".join(labels[-2:])


def independent_sources(sources: Any) -> int:
    """How many different sites a research answer came from (FR-4.4): two pages of one site, ``www.`` or another
    language edition of it are one source, not two."""
    return len({host for host in (source_host(item) for item in (sources or ()) if isinstance(item, str)) if host})


def _pair_key(a: Any, b: Any) -> tuple[str, str]:
    low, high = sorted((" ".join(str(a or "").split()).casefold(), " ".join(str(b or "").split()).casefold()))
    return (low, high)


def _identity(kind: str, entry: dict[str, Any]) -> tuple[str, ...]:
    """What makes two entries of a glossary the same one. Address rules match by unordered pair (P18f)."""
    if kind == "term":
        return (str(entry["source"]).casefold(), str(entry.get("from") or ""))
    if kind == "address_rule":
        return _pair_key(entry["a"], entry["b"])
    return (str(entry["name"]).casefold(),)


def _expand_address_rules(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """Turn a pair-level ``address_rule`` payload (flat or multi-stage) into the glossary rule entries it writes."""
    if isinstance(payload.get("stages"), list) and payload["stages"]:
        a, b = payload["a"], payload["b"]
        return [{"a": a, "b": b, **{k: v for k, v in st.items() if k not in ("a", "b")}} for st in payload["stages"]]
    return [{k: v for k, v in payload.items() if k not in ("change_from", "stages")}]


@dataclass
class _Folded:
    """The glossary document and the cards of one owner and language after some suggestions are laid on them."""

    doc: dict[str, Any]
    cards: dict[str, CharacterCard]  # by casefolded name
    records: list[dict[str, Any]]  # per suggestion: what it replaced and what it wrote (the undo record)
    cards_changed: bool = False

    @property
    def unchanged(self) -> bool:
        return all(r.get("noop") for r in self.records)


class SuggestionService:
    def __init__(
        self,
        store: Store,
        library: Library,
        *,
        settings_source: Callable[[], dict[str, Any]] | None = None,
        telemetry: Telemetry | None = None,
    ) -> None:
        self.store, self.library = store, library
        self._settings = settings_source or (lambda: {})
        self.telemetry: Telemetry = telemetry or NULL
        self._lock = threading.RLock()  # a glossary is read, changed and written back: one change at a time
        # The generator the admin can ask for by hand (P14, ``FactsProposer``); wired by the composition root.
        self.generator: Any = None
        # What the admin's own corrections suggest (P15, ``FeedbackProposer``); also wired by the composition root.
        self.feedback: Any = None
        # The web research the admin can ask for by hand (P16, ``Researcher``); wired by the composition root too.
        self.researcher: Any = None

    def research(
        self, series_id: int, lang: str, *, estimate_only: bool = False, auto_accept: bool | None = None,
    ) -> dict[str, Any]:
        """Look the terms of a series up on the web (``POST /api/suggestions/research``). ``estimate_only`` says what a run
        would ask and cost, without a call. Otherwise the run is a ``research`` job: the queue makes it under the day's quota
        and the breaker, and the answer is the job (an open one for the same series and language is not made twice).
        ``auto_accept`` is the Estimate box's tick for this run only."""
        if self.researcher is None:
            raise ValueError("no research step is wired into this worker")
        if not _LANG.match(lang or ""):
            raise ValueError(f"invalid language code {lang!r}")
        self.library.series_owner(series_id)  # LookupError for a series that is not there
        if estimate_only:
            return self.researcher.estimate(series_id, lang)
        blocked = self.researcher.blocked(series_id, lang)
        if blocked:
            raise ValueError(self.researcher.explain(blocked))
        job_id, created = self.researcher.request(series_id, lang, auto_accept=auto_accept)
        return {"ok": True, "job_ids": [job_id], "queued": 1 if created else 0, "merged": 0 if created else 1}

    def from_edits(self, series_id: int, lang: str) -> dict[str, Any]:
        """Look for what the admin keeps correcting in this series (``POST /api/suggestions/from-edits``). It spends no
        model call, so it runs at once and answers with what it found."""
        if self.feedback is None:
            raise ValueError("no feedback loop is wired into this worker")
        if not _LANG.match(lang or ""):
            raise ValueError(f"invalid language code {lang!r}")
        return self.feedback.run(series_id, lang)

    def generate(self, series_id: int, lang: str, *, estimate_only: bool = False) -> dict[str, Any]:
        """Ask the facts generator for proposals (``POST /api/suggestions/generate``). ``estimate_only`` says what a run
        would ask, without a call. Otherwise the run is a ``suggest`` job: the queue makes it under the day's quota and
        the breaker, and the answer is the job (an open one for the same series and language is not made twice)."""
        if self.generator is None:
            raise ValueError("no proposal generator is wired into this worker")
        if not _LANG.match(lang or ""):
            raise ValueError(f"invalid language code {lang!r}")
        self.library.series_owner(series_id)  # LookupError for a series that is not there
        if estimate_only:
            return self.generator.estimate(series_id, lang)
        job_id, created = self.generator.request(series_id, lang)
        return {"ok": True, "job_ids": [job_id], "queued": 1 if created else 0, "merged": 0 if created else 1}

    # -- proposing ----------------------------------------------------------------------------------------
    def propose(
        self, series_id: int, lang: str, proposals: list[Proposal], *, source: str, auto_accept: bool | None = None,
    ) -> ProposeReport:
        """Store what a generator found. Content already waiting, already decided, or already in the glossary is
        skipped; what is new waits as ``pending`` unless ``auto_accept`` for its kind applies it at once. ``auto_accept``
        (``None`` = what Settings say) is the admin's choice for this run only; it can switch the setting off or on, but a
        term still needs two independent sources either way (FR-4.4)."""
        if source not in SOURCES:
            raise ValueError(f"source must be one of {', '.join(SOURCES)}")
        if not _LANG.match(lang or ""):
            raise ValueError(f"invalid language code {lang!r}")
        owner = self.library.series_owner(series_id)
        counts = dict.fromkeys(("added", "auto_accepted", "pending_already", "accepted_before", "rejected_before", "in_glossary"), 0)
        invalid: list[str] = []
        failed: list[str] = []
        for number, proposal in enumerate(proposals):
            try:
                payload = normalise(proposal.kind, proposal.payload)
            except ValueError as exc:
                invalid.append(f"proposal {number}: {exc}")
                continue
            digest = fingerprint(series_id, lang, proposal.kind, payload)
            key = identity_key(proposal.kind, payload)
            is_pair_change = proposal.kind == "address_rule" and bool(payload.get("change_from"))
            # What the series decided about this entry holds however the model worded it this time (R13-6),
            # except a pair-change proposal (P18f) may follow an already-accepted base rule for that pair.
            known = self.store.suggestion_by_identity(series_id, lang, key) or self.store.suggestion_by_fingerprint(series_id, lang, digest)
            if known is not None and not (is_pair_change and known.status == SUGGESTION_ACCEPTED and known.fingerprint != digest):
                counts[{SUGGESTION_PENDING: "pending_already", SUGGESTION_ACCEPTED: "accepted_before"}.get(known.status, "rejected_before")] += 1
                continue
            probe = _blank(series_id, lang, proposal.kind, source)
            with self._lock:
                folded = self._fold(owner, lang, [(probe, payload)])
                if folded.unchanged:
                    counts["in_glossary"] += 1
                    continue
                replaces_existing_address = proposal.kind == "address_rule" and (
                    is_pair_change or bool(folded.records and folded.records[0].get("before"))
                )
                if proposal.kind == "address_rule":
                    # Merge any legacy per-stage pending cards of the same pair into this single pair card (P18f).
                    self.store.suggestion_drop_pending_pair(series_id, lang, payload["a"], payload["b"])
                stored = self.store.suggestion_add(
                    series_id, lang, proposal.kind, source, digest, payload, list(proposal.evidence), list(proposal.sources),
                    identity=key, display_id=proposal.display_id, allow_after_accepted=is_pair_change,
                )
            if stored is None:  # raced with another proposal of the same content
                counts["pending_already"] += 1
                continue
            counts["added"] += 1
            # R18-5 (FR-4.3): never auto-accept an address_rule that would overwrite existing pair rules in the glossary.
            if not replaces_existing_address and self._auto(stored, auto_accept):
                try:
                    self.accept(stored.id, auto=True)
                    counts["auto_accepted"] += 1
                except (ValueError, LookupError) as exc:  # it stays pending: the admin decides
                    failed.append(f"suggestion {stored.id}: {exc}")
        report = ProposeReport(**counts, invalid=tuple(invalid), failed_to_apply=tuple(failed))
        self.telemetry.event(
            "suggestions.proposed", reason=f"a {source} generator proposed {len(proposals)} item(s) for {owner.title}",
            source=source, series=owner.title, lang=lang, **{k: v for k, v in report.to_json().items() if isinstance(v, int)},
        )
        return report

    def set_address(self, series_id: int, lang: str, a: str, b: str, a_to_b: str, b_to_a: str) -> None:
        """The admin's own address rule for a pair that has none, written while reviewing (P22d). Not a suggestion: nothing
        waits in the inbox, the rule goes into the glossary like an accepted one."""
        if not (str(a_to_b).strip() or str(b_to_a).strip()):
            raise ValueError("write how at least one of them addresses the other")
        payload = normalise("address_rule", {"a": a, "b": b, "a_to_b": a_to_b, "b_to_a": b_to_a})
        owner = self.library.series_owner(series_id)
        with self._lock:
            folded = self._fold(owner, lang, [(_blank(series_id, lang, "address_rule", "memory"), payload)])
            if not folded.unchanged:
                self._commit(owner, lang, folded, note="console")

    def _auto(self, suggestion: Suggestion, override: bool | None = None) -> bool:
        key = AUTO_SETTING[suggestion.kind]
        enabled = override if override is not None else self._settings().get(key, SUGGESTION_BOOL_CONFIG_KEYS[key])
        if not (enabled is True or str(enabled).strip().lower() in ("1", "true", "on")):
            return False
        if suggestion.kind == "term":  # FR-4.4: only when independent sources agree
            return independent_sources(suggestion.sources) >= MIN_INDEPENDENT_SOURCES
        if suggestion.kind == "address_rule" and suggestion.payload.get("change_from"):
            return False  # R18-5: a change proposal for an existing pair always waits for the admin
        return True

    # -- reading ------------------------------------------------------------------------------------------
    def listing(
        self, *, series_id: int | None = None, status: str | None = None, source: str | None = None,
        lang: str | None = None, limit: int = 500,
    ) -> dict[str, Any]:
        """Suggestions grouped by series, with how many each status has (``counts``) and each series' own pending count."""
        if status is not None and status not in SUGGESTION_STATUSES:
            raise ValueError(f"status must be one of {', '.join(SUGGESTION_STATUSES)}")
        if source is not None and source not in SOURCES:
            raise ValueError(f"source must be one of {', '.join(SOURCES)}")
        limit = max(1, min(int(limit), MAX_LISTED))
        titles = {s.id: s.title or s.key for s in self.store.list_series()}
        items = [
            self._view(s, titles)
            for s in self.store.suggestions(series_id=series_id, status=status, source=source, target_lang=lang, limit=limit)
        ]
        return {"items": items, **self._counts(titles)}

    def summary(self) -> dict[str, Any]:
        """What the badge on the nav shows: the pending total and how many each series has."""
        titles = {s.id: s.title or s.key for s in self.store.list_series()}
        return self._counts(titles)

    def _counts(self, titles: dict[int, str]) -> dict[str, Any]:
        counts = dict.fromkeys(SUGGESTION_STATUSES, 0)
        pending: list[dict[str, Any]] = []
        for row in self.store.suggestion_counts():
            counts[row.status] = counts.get(row.status, 0) + row.count
            if row.status == SUGGESTION_PENDING:
                pending.append({"series_id": row.series_id, "series": titles.get(row.series_id, ""), "pending": row.count})
        return {"counts": counts, "pending": counts[SUGGESTION_PENDING], "series": pending}

    @staticmethod
    def _view(s: Suggestion, titles: dict[int, str]) -> dict[str, Any]:
        return {
            "id": s.id, "series_id": s.series_id, "series": titles.get(s.series_id, ""), "lang": s.target_lang,
            "kind": s.kind, "source": s.source, "payload": s.payload, "evidence": s.evidence, "sources": s.sources,
            "status": s.status, "auto_accepted": s.auto_accepted, "decided_at": s.decided_at, "created_at": s.created_at,
            "undoable": s.status == SUGGESTION_ACCEPTED and bool(s.applied) and not s.applied.get("noop"),
            "edited": "edited_from" in s.applied,
            "search_display_id": s.display_id or None,
        }

    def search_display(self, display_id: int) -> dict[str, Any]:
        """The Search Suggestions of a research search (``GET /api/suggestions/search/{id}``): HTML of Google's, unchanged."""
        found = self.store.search_display(int(display_id))
        if found is None:
            raise LookupError(f"no search suggestions {display_id}")
        return {"id": found.id, "series_id": found.series_id, "lang": found.target_lang, "html": found.html, "queries": found.queries, "created_at": found.created_at}

    def _get(self, suggestion_id: int) -> Suggestion:
        found = self.store.suggestion(int(suggestion_id))
        if found is None:
            raise LookupError(f"no suggestion {suggestion_id}")
        return found

    # -- deciding -----------------------------------------------------------------------------------------
    def accept(
        self, suggestion_id: int, *, payload: Any = None, dry_run: bool = False, auto: bool = False,
    ) -> dict[str, Any]:
        """Apply a pending suggestion (``payload`` is the content as the admin edited it). ``dry_run`` only says how
        many translations accepting would make stale."""
        with self._lock:
            suggestion = self._get(suggestion_id)
            if suggestion.status != SUGGESTION_PENDING:
                raise ValueError(f"this suggestion was already {suggestion.status}")
            clean = normalise(suggestion.kind, suggestion.payload if payload is None else payload)
            owner = self.library.series_owner(suggestion.series_id)
            folded = self._fold(owner, suggestion.target_lang, [(suggestion, clean)])
            impact = self._impact(owner, suggestion.target_lang, folded)
            if dry_run:
                return {"ok": True, "saved": False, "unchanged": folded.unchanged, **impact}
            # the history says who made the change (FR-10.6.5): Research's auto accept, or the admin in Triage
            self._commit(owner, suggestion.target_lang, folded, note="research" if auto else "triage")
            applied = dict(folded.records[0])
            if clean != suggestion.payload:
                applied["edited_from"] = suggestion.payload
            decided = self.store.suggestion_decide(suggestion.id, SUGGESTION_ACCEPTED, payload=clean, applied=applied, auto=auto)
        self.telemetry.event(
            "suggestion.accepted" if not auto else "suggestion.auto_accepted",
            reason=(
                f"the {suggestion.source} generator's {suggestion.kind} was applied to the glossary of {owner.title}"
                + (" by auto_accept" if auto else "") + "; translations made without it are flagged stale, not redone"
            ),
            suggestion=suggestion.id, series=owner.title, lang=suggestion.target_lang, suggestion_kind=suggestion.kind,
            source=suggestion.source, edited=clean != suggestion.payload, stale=impact["would_stale"],
        )
        return {"ok": True, "saved": True, "unchanged": folded.unchanged, "suggestion": self._view(decided, {owner.id: owner.title}), **impact}

    def reject(self, suggestion_id: int) -> dict[str, Any]:
        """Say no: the row stays so the same content is never proposed again (FR-11.1.4)."""
        with self._lock:
            suggestion = self._get(suggestion_id)
            if suggestion.status != SUGGESTION_PENDING:
                raise ValueError(f"this suggestion was already {suggestion.status}")
            decided = self.store.suggestion_decide(suggestion.id, SUGGESTION_REJECTED)
        series = self.store.get_series(decided.series_id)
        self.telemetry.event(
            "suggestion.rejected", reason="the admin rejected a suggestion; the same content is not proposed again",
            suggestion=decided.id, series=series.title if series else "", suggestion_kind=decided.kind, source=decided.source,
        )
        return {"ok": True, "suggestion": self._view(decided, {decided.series_id: series.title if series else ""})}

    def undo(self, suggestion_id: int, *, dry_run: bool = False) -> dict[str, Any]:
        """Put back what accepting replaced and return the suggestion to the inbox. Refused when the glossary (or the
        card) was changed after the accept, so a later edit is never overwritten."""
        with self._lock:
            suggestion = self._get(suggestion_id)
            if suggestion.status != SUGGESTION_ACCEPTED:
                raise ValueError("only an accepted suggestion can be undone")
            owner = self.library.series_owner(suggestion.series_id)
            lang, applied = suggestion.target_lang, suggestion.applied
            if not applied or applied.get("noop"):  # it changed nothing: there is nothing to put back
                if not dry_run:
                    self.store.suggestion_decide(suggestion.id, SUGGESTION_PENDING)
                return {"ok": True, "saved": not dry_run, "stale_now": 0, "stale_after": 0, "would_stale": 0}
            doc = g.to_doc(self.library.glossaries.load(owner.kind, owner.key, lang))
            section, before = applied["section"], list(applied.get("before") or [])
            after_list = list(applied["after_list"]) if "after_list" in applied else [applied["after"]]
            items = list(doc.get(section) or [])
            if not after_list or any(entry not in items for entry in after_list):
                raise ValueError("the glossary no longer has this entry as it was accepted; change it on the Glossary page")
            first_at = min(items.index(entry) for entry in after_list)
            remaining = list(items)
            for entry in after_list:
                remaining.remove(entry)
            doc[section] = [*remaining[:first_at], *before, *remaining[first_at:]]
            if not doc[section]:
                del doc[section]
            cards = {c.name.casefold(): c for c in self.library.styles.cards(owner.kind, owner.key)} if self.library.styles else {}
            card_write: tuple[str, dict[str, Any], str | None] | None = None
            card_delete: str | None = None
            part = applied.get("card")
            if part and not part.get("noop"):
                name = part["name"]
                now = cards.get(name.casefold())
                if now is None or now.to_doc() != part["after"]:
                    raise ValueError(f"the card of {name} was changed after it was accepted; change it on the Characters page")
                if part.get("before") is None:
                    card_delete = now.name
                    del cards[name.casefold()]
                else:
                    card_write = (name, part["before"], None)
                    cards[name.casefold()] = CharacterCard.from_doc(part["before"], "card")
            folded = _Folded(doc=doc, cards=cards, records=[], cards_changed=bool(part and not part.get("noop")))
            impact = self._impact(owner, lang, folded)
            if dry_run:
                return {"ok": True, "saved": False, **impact}
            if card_write is None and card_delete is None:
                self.library.glossaries.save_doc(owner.kind, owner.key, lang, doc, note="undo suggestion")
            else:
                self.library.glossaries.write_character(
                    owner.kind, owner.key, lang, glossary_doc=doc, card=card_write, delete_card=card_delete,
                    note="undo suggestion",
                )
            decided = self.store.suggestion_decide(suggestion.id, SUGGESTION_PENDING)
        self.telemetry.event(
            "suggestion.undone", reason="the admin undid an accepted suggestion; it is back in the inbox",
            suggestion=suggestion.id, series=owner.title, suggestion_kind=suggestion.kind, stale=impact["would_stale"],
        )
        return {"ok": True, "saved": True, "suggestion": self._view(decided, {owner.id: owner.title}), **impact}

    def bulk(
        self, series_id: int, *, lang: str | None = None, expect: Any = None, dry_run: bool = False,
    ) -> dict[str, Any]:
        """Accept every pending suggestion of ONE series (optionally one language) in one pass per language: fold once,
        count impact once, write the glossary once, while keeping an individual undo record on each suggestion (P18b).
        ``expect`` is the number the admin saw and confirmed: if the inbox has changed since, nothing is applied.
        ``dry_run`` uses the same folding and impact path and writes nothing."""
        events: list[Suggestion] = []
        with self._lock:
            owner = self.library.series_owner(series_id)
            pending = self.store.suggestions(
                series_id=series_id, status=SUGGESTION_PENDING, target_lang=lang or None, limit=MAX_LISTED * 10,
            )
            if not dry_run:
                if expect is None:
                    raise ValueError("expect is required: send the number of suggestions the admin confirmed")
                try:
                    expected = int(expect)
                except (TypeError, ValueError):
                    raise ValueError("expect must be a number") from None
                if expected != len(pending):
                    raise ValueError(f"the list changed: {len(pending)} are pending now, not {expected}; nothing was applied")
            totals = {"stale_now": 0, "stale_after": 0, "would_stale": 0}
            done = 0
            failed: list[dict[str, Any]] = []
            for language in sorted({s.target_lang for s in pending}):
                batch = [s for s in pending if s.target_lang == language]
                valid: list[tuple[Suggestion, dict[str, Any]]] = []
                for s in batch:
                    try:
                        valid.append((s, normalise(s.kind, s.payload)))
                    except (ValueError, LookupError) as exc:
                        if not dry_run:
                            failed.append({"id": s.id, "error": str(exc)})
                if not valid:
                    continue
                try:
                    folded = self._fold(owner, language, valid)
                    impact = self._impact(owner, language, folded)
                    if not dry_run:
                        self._commit(owner, language, folded, note="triage")
                except (ValueError, LookupError) as exc:
                    if dry_run:
                        raise
                    # R18-8: a commit/validation failure in one language records its items in `failed`
                    # instead of aborting after earlier languages already committed.
                    for s, _ in valid:
                        failed.append({"id": s.id, "error": str(exc)})
                    continue
                for key, value in impact.items():
                    totals[key] += value
                if dry_run:
                    continue
                for (s, clean), record in zip(valid, folded.records):
                    self.store.suggestion_decide(s.id, SUGGESTION_ACCEPTED, payload=clean, applied=dict(record), auto=False)
                    done += 1
                    events.append(s)
        if dry_run:
            return {"ok": True, "saved": False, "count": len(pending), **totals}
        for s in events:
            # R18-9: omit batch-level `stale` from per-item events so telemetry does not multiply it by N.
            self.telemetry.event(
                "suggestion.accepted",
                reason=(
                    f"the {s.source} generator's {s.kind} was applied to the glossary of {owner.title}"
                    "; translations made without it are flagged stale, not redone"
                ),
                suggestion=s.id, series=owner.title, lang=s.target_lang, suggestion_kind=s.kind,
                source=s.source, edited=False, bulk=True,
            )
        if done:
            self.telemetry.event(
                "suggestions.bulk_accepted",
                reason=f"the admin accepted {done} pending suggestion(s) for {owner.title}",
                series=owner.title, count=done, stale=totals["would_stale"], failed=len(failed),
            )
        return {
            "ok": not failed, "saved": True, "count": done, "failed": failed, "series": owner.title,
            "would_stale": totals["would_stale"],
        }

    # -- laying suggestions on a glossary ----------------------------------------------------------------------
    def _fold(self, owner: Owner, lang: str, items: list[tuple[Suggestion, dict[str, Any]]]) -> _Folded:
        """The owner's glossary document and cards with ``items`` laid on them in order. Nothing is written."""
        doc = g.to_doc(self.library.glossaries.load(owner.kind, owner.key, lang))
        styles = self.library.styles
        cards = {c.name.casefold(): c for c in styles.cards(owner.kind, owner.key)} if styles else {}
        records: list[dict[str, Any]] = []
        cards_changed = False
        for suggestion, payload in items:
            kind = suggestion.kind
            section = SECTION[kind]
            existing = list(doc.get(section) or [])
            if kind == "address_rule":
                pair = _pair_key(payload["a"], payload["b"])
                new_rules = _expand_address_rules(payload)
                before = [e for e in existing if _pair_key(e["a"], e["b"]) == pair]
                record: dict[str, Any] = {
                    "section": section, "before": before, "after_list": new_rules,
                    **({"after": new_rules[0]} if len(new_rules) == 1 else {}),
                }
                if before == new_rules:
                    record["noop"] = True
                else:
                    doc[section] = [e for e in existing if _pair_key(e["a"], e["b"]) != pair] + new_rules
                records.append(record)
                continue
            entry = {k: v for k, v in payload.items() if k != "card"}
            before = [e for e in existing if _identity(kind, e) == _identity(kind, entry)]
            if kind == "character" and len(before) == 1:  # the fields the proposal says; what the admin wrote stays (R13-3)
                entry = {**before[0], **entry}
            card_doc = payload.get("card")
            if kind == "character":
                # One list of other names, in the Name and in the Voice alike (P19b, D-04), so the card never loses what the glossary knows
                entry, card_doc = _sync_aliases(
                    entry, card_doc, cards.get(str(entry["name"]).casefold()), owner.source_lang,
                )
            record = {"section": section, "before": before, "after": entry}
            if before == [entry]:
                record["noop"] = True
            else:
                doc[section] = [e for e in existing if _identity(kind, e) != _identity(kind, entry)] + [entry]
            if card_doc is not None:
                prior = cards.get(str(entry["name"]).casefold())
                if prior is not None:  # a card the admin already has keeps its other fields (and its own spelling of the name)
                    card_doc = CharacterCard.from_doc({**prior.to_doc(), **card_doc, "name": prior.name}, "card").to_doc()
                part: dict[str, Any] = {
                    "name": prior.name if prior else entry["name"], "before": prior.to_doc() if prior else None,
                    "after": card_doc,
                }
                if prior is not None and prior.to_doc() == card_doc:
                    part["noop"] = True
                else:
                    cards[str(entry["name"]).casefold()] = CharacterCard.from_doc(card_doc, "card")
                    cards_changed = True
                    record.pop("noop", None)
                record["card"] = part
            records.append(record)
        return _Folded(doc=doc, cards=cards, records=records, cards_changed=cards_changed)

    def _impact(self, owner: Owner, lang: str, folded: _Folded) -> dict[str, int]:
        """How many translations of the owner the folded state would make stale: the same count the Glossary and
        Characters pages show before they save."""
        candidate = g.from_doc(folded.doc)
        layers = None
        if folded.cards_changed:
            cards = tuple(folded.cards.values())
            layers = lambda unit: replace(self.library.style_layers(unit), cards=cards)  # noqa: E731
        return self.library.impact_units(owner.units, lang, glossary=candidate, layers=layers)

    def _commit(self, owner: Owner, lang: str, folded: _Folded, *, note: str) -> None:
        """Write one or more accepted suggestions: the glossary document and any changed character cards, together."""
        if folded.unchanged:
            return
        card_writes: dict[str, tuple[str, dict[str, Any], str | None]] = {}
        for record in folded.records:
            part = record.get("card")
            if part and not part.get("noop"):
                card_writes[str(part["name"]).casefold()] = (part["name"], part["after"], None)
        if card_writes:
            self.library.glossaries.write_character(
                owner.kind, owner.key, lang, glossary_doc=folded.doc, cards=list(card_writes.values()), note=note,
            )
        else:
            self.library.glossaries.save_doc(owner.kind, owner.key, lang, folded.doc, note=note)


def _sync_aliases(
    entry: dict[str, Any], card_doc: dict[str, Any] | None, prior: CharacterCard | None, lang: str | None = None,
) -> tuple[dict[str, Any], dict[str, Any] | None]:
    """The other names of a character, one list for both of its halves: the union of what the glossary entry, the card
    the suggestion brings and the card already stored say, written to the entry and to the card (when there is one).
    A character with no Voice gets no card made for it. A form of address ("Mom") is never an alias, whichever of the
    three says it (R19-2: a card stored before P19b can hold one, and copying it would make ``Names`` read every "Mom" as
    this character); ``lang`` is the language of the dialogue."""
    names: list[str] = []
    for source in (entry.get("aliases") or [], (card_doc or {}).get("aliases") or [], prior.aliases if prior else ()):
        for alias in source:
            alias = str(alias).strip()
            if (
                alias and not is_generic_address(alias, lang) and alias.casefold() not in {n.casefold() for n in names}
                and alias.casefold() != str(entry["name"]).casefold()
            ):
                names.append(alias)
    if not names:
        entry = {k: v for k, v in entry.items() if k != "aliases"}
        if card_doc is not None and card_doc.get("aliases"):
            card_doc = {k: v for k, v in card_doc.items() if k != "aliases"}
        return entry, card_doc
    entry = {**entry, "aliases": names}
    if card_doc is not None or prior is not None:
        card_doc = {**(card_doc if card_doc is not None else prior.to_doc()), "aliases": names}
    return entry, card_doc


def _blank(series_id: int, lang: str, kind: str, source: str) -> Suggestion:
    """A suggestion that is not stored, to ask what laying it on a glossary would do."""
    return Suggestion(id=0, series_id=series_id, target_lang=lang, kind=kind, source=source, fingerprint="", payload={})

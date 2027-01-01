# Unreleased

- **P23a: follow what you asked for.** One line per episode instead of counting jobs: a step bar on the episode's page, an
  `In progress` button and sheet on every page (it replaces the Running/Requested/Waiting line) and up to three lines on
  the Library. Confirming a translation leads to where it can be watched; `Stop` ends the whole request of an episode.
  The menu's `Review` is now `Suggestions` (`#/review` redirects). New routes `GET /api/progress`,
  `GET /api/units/{id}/progress`, `POST /api/units/{id}/stop`; `POST /api/jobs` answers `unit_ids`. A `Stop` that
  waits for the running call says so.
- Tabs that do not fit one row wrap instead of scrolling sideways; "Left out" lines read reason first, count after.
- Watch player: plays one line and stops by default (`Line`), with `Repeat` and `All` beside it; previous and next line buttons that play their line; controls on the top and bottom edges over one shade each.
- **A real player on `Watch`.** Controls on the picture and a full screen that keeps the translation, the flag button and the
  lines around. The flag button shows whether the line is flagged and takes the flag off; a flag pressed late can be moved to
  the line before. Keyboard: Space, arrows, `M`, `F`. New web dependency: `media-chrome`.
- **Voice matching is stricter.** A line is named by its voice from a similarity of 0.35 (was 0.25): fewer lines get a
  name, and fewer get the wrong one.
- **P22f: fix on the player.** Edit mode on `Subtitles` shows a small video that repeats the line being edited, lists the
  `Flagged` lines, and retimes a line with `Set from player`, ±0.1 s and ±1 s (or by dragging on the waveform on a wide
  screen). A retimed line keeps its times through later translations. A corrected line between two named speakers can become
  an address rule, followed by the Translate box for the lines concerned. The `Watch` tab can say who speaks a line.
- **P22e: Watch.** An episode has a `Watch` tab: the preview video with the translation over it, a timeline coloured by speaker,
  the lines following the player (tap one to repeat it) and `Flag line` with a reason. Flags change no file and cost no call.
  Schema version 5 (`flags`).
- **P22d: review first, then translate.** The Estimate box of a translation has a second choice, `Review first, then translate`:
  it prepares the preview video, the voices, the story facts and suggestions, and translates nothing. The episode then has a
  `Review` tab (voices, who talks to whom, new names and terms) that ends in the usual Translate box. Schema version 4
  (`preparations`); new routes `/api/prepare` and `/api/units/{id}/prepare`.
- **P22c3: who speaks, as one flow with an end.** The Speakers tab now goes People → Check → Result: a few people to confirm,
  one round of at most five questions that does not grow, then how many lines changed speaker with `Retranslate episode…` or
  `Keep current translation`. Voices nobody could place are a secondary list. A voice with a named line no longer leaves `S1`
  beside it in the prompt, sung cues are not asked about, and lines where picture and voice disagree are answered as a group.
  Schema version 3 (`speaker_cue_names.sample`). No model call until you confirm a retranslation.
- **P22c2: name lines by voice.** On the Speakers tab, confirm a few lines per person and the app names the other lines that
  clearly sound like them (no model call); look at the counts, `Apply`, and `Undo matching` takes it back. Confirmed lines serve
  the other episodes of the series. The speaker engine now answers a voice vector per cue (new engine image and pipeline version:
  episodes analyzed before need `Find voices again`). Schema version 2 (`speaker_vectors`, `speaker_matches`). The voice
  vectors are biometric data and stay in `/state`.
- **P22c2: pictures beside names.** A line asked about offers at most three people, each with a picture (the face cut from the
  episode, else the actor's TMDB picture, else initials). `Someone else…` opens a sheet with a big picture of everyone of the
  episode. New route `GET /api/units/{id}/media/portrait`; the server fetches TMDB pictures, the browser does not.
- **One baseline schema.** Nothing was released yet, so the 22 migrations are one script (schema version 1). A database of an
  earlier build is refused at start-up; it is backed up and converted once, by a script outside the repository.
- **P22c: "Who is this voice?".** The Speakers tab shows, for each voice the faces were not sure of, a picture of each person they saw,
  three lines to hear from the preview video, and one tap to answer: one of those people, `Both: split by line` (each line gets its own
  name), `Not sure` (the lines go to the prompt with no speaker label), or someone else from the cast. Sure voices wait behind one line.
  New table `speaker_cue_names` and column `speaker_names.unsure`.
- **P22b: review media made by the app.** A new `media` job makes, for an episode, a small copy of the video (H.264 540p), its waveform and a
  picture per cue, after each translation (`media_prep`, also `on_open` or `off`), served behind the sign-in with `Range`
  (`/api/units/{id}/media/...`). No model call. It runs in a new **CPU lane** beside the translations, with speaker detection, so neither waits
  for the other. **ffmpeg is now in the image by default**, and compose mounts a cache at `/cache` (not in backups; cleaned by
  `media_cache_days` and `media_cache_max_gb`). The speaker engine now also returns a picture of each voted person (new pipeline version, so
  tracks are made again). The first player in the console is the `Listen` button of P22c.
- **Every Save of edited lines is now its own version.** `Save` asks first (`Save as a new version?`) and leaving the page with lines not saved
  asks too. The setting `edit_coalesce_minutes` is gone: edits are no longer merged into the previous version.
- **Fixes from the P22 browser test:** the composer no longer shows the old text after a Save; a voice card that waits behind `Review` opens its
  lines at the first tap; `Other cast…` closes after an answer; the preview video takes less of the screen.
- **P22a: edit many subtitle lines, save once.** `Edit` on the Subtitles tab opens every line for editing, with the line being typed in a
  composer at the bottom (Prev, Next, Done), then **Undo**, **Discard** and one **Save** that makes one version. Lines not saved yet survive
  leaving the tab or signing in again. If the file changed meanwhile nothing is written (`409`) and the typed lines are kept and marked.
  The cue sheet (**Edit cue**) is gone. Times, cue ranges and story positions are picked (minute, episode) instead of typed; segmented
  controls are no longer stretched; a long cast on the Speakers tab is searched.
- **P22 design.** Review next to picture and sound: SPEC FR-23, UX 6.10. Media, voices card, Prepare and Watch are not built yet.

- **Fix: a half-open breaker no longer locks a model for ever.** If the worker stopped in the middle of the trial call (a restart, a crash, a
  lease that ran out), the model stayed `half open · not usable` and every job waited behind a trial nobody was making (seen on the homeserver:
  8 days, 208 failures, a job queued with no reason). The sweep now opens the breaker again, with no rest, when no running job holds the trial,
  and says so in an event `breaker.trial_released`.

- **Speaker engine image and setup guide.** The engine image now builds (`mediapipe` 0.10.21, `onnxruntime` 1.20.1 replace a version that does not exist),
  and `apps/speaker-engine/README.md` lists where to download each model, the folder layout and the `config.yaml` edit. First run on a real
  series: good for the normal case; known failed case (no male/female voice distinction) is noted in `docs/design/P21-NOTES.md` section 12.

- **P21b and P21c (speaker names, and labels in the prompt).** A translation can now tell the model who speaks each cue.
  - *Where names come from.* The worker sends the engine the episode's TMDB cast (guest stars included) with their pictures (the engine
    fetches them from `image.tmdb.org` only); the engine matches the faces that move their lips while a voice speaks and returns votes. A
    voice takes the faces' name when it has `speaker_min_votes` (2) and `speaker_min_share` (0.5) of its votes; the others stay `S1`, `S2`...
    The face stage is optional: with no face models the engine still answers with voices. Nothing is added to Review or the glossary.
  - *The Speakers tab* (episode and movie pages, after Context): each voice with its name and where the name came from, the face votes, a few
    of its lines with timecodes, a box and the episode's cast to name it, **Anonymous**, and **Back to automatic**. Names are kept per speaker
    track (`speaker_names`, migration 20) and used by the next translation; they never make a translation Stale. `GET /api/units/{id}/speakers`,
    `PUT` and `DELETE /api/units/{id}/speakers/{label}`.
  - *In the prompt.* A bundle with labels is version 4 and carries a `speaker` beside each cue; the request gives it as `{"i", "speaker", "text"}`
    and the system prompt gains a short "Speaker labels" section. An episode with no labels is bundled, hashed and rendered exactly as
    before. A translation with labels is never served from a cached one without.
  - *Fix.* The `speaker_*` settings saved in the console did not reach the running worker (P21a); they do now.
  - *Settings.* `speaker_min_votes` and `speaker_min_share` under Story and style.
  - *Not done.* The engine has not run on a real episode, its image is not built, and the pronoun judge (O10) has not been measured again with
    real labels. See `docs/DECISIONS.md` D-14.

- **P21a (speaker detection: engine, job, anonymous labels).** Who speaks each cue is found from the audio by an optional side container
  (`apps/speaker-engine`: pyannote on the CPU; it never sees subtitle text and makes no model call; image `…-speaker-engine`, built by its
  own workflow, model mounted at `/models` by you). The worker side is the port `SpeakerEngine` (an HTTP adapter and a fake), the job
  kind `speakers`, the table `speaker_tracks` (migration 19; immutable, keyed by the subtitle's sha256, the media's size and
  modification time and the engine's pipeline version) and a Clean-up group for old tracks (`retention_speakers_days`, 90).
  - *No button.* **Detect speakers** is a setting (`speaker_enabled`, on by default but only effective when the engine says `ready`;
    Settings shows the switch off with the reason in words otherwise). A translation of an episode with no track queues a `speakers` job
    that runs first (`Waiting · speakers`) for at most `speaker_wait_minutes` (30, provisional until measured on the homeserver VM; 0 =
    queue it, never wait), then goes on without labels. A source that is gone, a video that cannot be found or an engine that fails never
    stops the translation.
  - *Price.* The Translate / Retranslate box adds `Detect speakers: N episodes · ~X min CPU · 0 calls` for the episodes that would run it;
    it is not part of the calls or of `Time`.
  - *Settings and API.* `speaker_engine_url` (Connections, with the engine's state), `speaker_enabled`, `speaker_wait_minutes` (Story and
    style), `retention_speakers_days` (Maintenance); `GET /api/speakers/status`; Activity names the job `Detect speakers · series ·
    episode`. Labels do not reach the prompt yet (P21c) and a voice has no name yet (P21b).
  - *Note.* The media fingerprint is `size:mtime`; the SPEC also names the duration, which the worker does not know without reading the
    file.

- **Folder tabs inside the Glossary tab.** The stretched segmented controls (`View`, the List's sections, `Cards · Matrix Grid`, Triage's
  `Deck · List · History` and the movie glossary's `View`) are folder tabs: each is as wide as its words, the chosen one is framed and
  opens into the content, and on a narrow screen a long label wraps onto a second line instead of being cut off.
- **P20b and P20c (the Glossary tab's Deck, Timeline and Matrix Grid).**
  - *Triage Deck (P20b):* one card at a time in the order Characters → Forms of address → Terms, four thumb buttons (≥ 48 px) and the keys
    `A` accept, `E` edit, `R` reject, `Space` skip, `Z` undo. Skip is only for this visit and calls nothing. One key press is one decision
    (a held key does nothing more), `Z` still works after the last card, `Space` on a focused button presses that button, and `Accept all (N)`
    counts the series' pending suggestions from the summary; the cards an Accept all took are hidden at once.
  - *Timeline (P20c):* `GET /api/series/{id}/memory/events` lists the relationship moments of the stored facts at confidence 0.8 or better
    (cue numbers, no disk read, no model call); with `?unit_id=` it names one episode and adds the time of each cue, read from that one
    source subtitle and cached by its modification time. The Glossary tab's `Timeline` view shows each pair as a lane of stages over the
    story, `Changed pairs` first, with a season zoom and `📍` pins; a pin opens its time and cuts the stage there. `Split stage`, `Move
    boundary…` and `Remove stage` edit the forms of address in the one draft (Save counts the episodes it flags Stale; nothing is retranslated).
  - *Matrix Grid (P20c):* from 1024 px the Relations view can switch from Cards to a grid of the main cast; a cell is what the row character
    calls the column character, a tap opens the pair, an empty cell makes it in the draft.
  - *After the first browser run:* a stage cannot start at or before the first episode (`S00E01` used to make a stage the strip could not
    draw); Enter in the position boxes splits or moves, and focus rests on the lane's name afterwards, not on `Remove stage`; an older
    `Accepted … Undo` notice loses its button once the card was decided again; `Edit` on a proposal with several stages writes out the
    stages the boxes do not edit.
  - *After the code review:* the Timeline's `Zoom` and `Episode` boxes are there for a series of one season too; the note after `Move
    boundary…` says which episodes' forms change and that only those already translated are flagged Stale; a pin's time is given only when
    the source subtitle is still the one the facts were read from (else the pin offers the start of its episode), and a time between two
    seconds keeps its `.mmm`; a failed read of a pin's time says so instead of "the source subtitle is not there"; an episode the catalog
    lists twice counts once on the axis; a pin button's name holds the words it shows (`S01E06 · cue 4: enemy`); the note of a boundary move
    goes when the draft is discarded; the button of a pair's only stage is named `Delete the only stage of …`, like the word it shows; a pin closed and opened again does not ask the server for its episode's
    times a second time (kept for five minutes, dropped when the story memory changes); the `×` of a pin panel and of a note is a 44 px target.

- **P20a (server and the glossary editor): one Save, a glossary that is never saved over, and a Scope X-ray.**
  - *One Save:* `PUT /api/series/{id}/glossary/bulk` (and `/api/movies/{unit_id}/glossary/bulk`) writes the glossary, the cards written and
    the cards deleted in one transaction and counts **one** set of stale episodes. It takes `base_version`, the glossary version the draft
    was made on, and answers `409 {"error", "version"}` when the stored one differs, also for a `dry_run`; the check is inside the write's
    transaction, so two writers cannot both pass. The older `PUT …/glossary`, `PUT …/characters` and `POST …/cards/delete` stay.
  - *Glossary editor:* Terms and Forms of address now count and save through that route. When Research, Triage, another tab or a restore
    changes the glossary while a draft is open (checked every 60 s, on focus, and when a count or a Save is refused with `409`), the change
    is merged under the draft by a three-way merge (`lib/glossaryMerge.ts`): entries only one side changed, or two sides changed in
    different fields, merge and a "Glossary updated" notice names who wrote them; an entry both changed the same way round (or one removed
    and one changed) is a conflict card with `Keep mine` / `Take theirs`, and Save stays off until none is left. A Save is never made on
    top of a newer glossary.
  - *One Glossary tab:* the Series page has four tabs (`Episodes · Style · Glossary · Context`); Glossary has a `View` switch (`Terms & rules ·
    Characters · Triage (N)`, `?view=`) and the old `#/series/{id}/characters` and `/suggestions` addresses land on the same thing inside it.
    A `Scope` picker (`?scope=S02E04`) shows `N of M rules reach this episode · cast K` from `GET …/glossary/scope`, and `Why these?` lists
    every entry with its reason. Leaving a draft with unsaved changes for Triage asks (`Stay`, `Discard & open Triage`, `Save & open Triage`;
    Save is off while a conflict is open), the bar says how many suggestions wait, and a Save refused with a `409` is sent once more by
    itself when the merge left no conflict and the count the admin saw has not changed.
  - *One draft for everything:* the List (Characters, Terms, Forms of address) and the new Relations view edit one draft of the glossary
    and the character cards, written by one Save (`cards[]` and `delete_cards[]` of `PUT …/glossary/bulk`, counted as one set of stale
    episodes). Cards are merged by name like any entry, so Research or Triage writing a card while a draft is open no longer loses either
    side. A row says `Conflict`, `Updated`, `New` or `Edited`; the "Glossary updated" notice has `Details`; a decided conflict stays as one
    line with `Undo` until Save; the bar has chips (`Unsaved · N changes`, `⚠ K conflicts left`, `N pending suggestions →`) and asks before
    `Discard`. With a Scope chosen, rows the episode keeps out of its prompt are fainter and `Only active in …` hides them. Relations picks
    a focus character, shows each pair both ways (`self–other`) with presets and an Auto-mirror that only suggests, never over a box that
    says something. A movie has the List and Relations too. The Characters page's own save is gone (`PUT …/characters` stays for scripts).
  - *Who changed it:* a glossary history line has `source` (`research | triage | console | import | restore | copy`; a line from before
    this change keeps `suggestion`, shown as "another source"). Research's auto accept writes `research`, an accept or Accept all in Triage
    writes `triage`.
  - *Scope X-ray (server):* `GET /api/series/{id}/glossary/scope?lang=&unit_id=` says, for each term, form of address and character of
    the saved glossary, whether it reaches the prompt of that episode and why, with the cast and where it came from (`facts` or `tmdb`
    as the cache remembers it), using the same filters a job builds its prompt with. No network, no model. `Metadata.cached_cast` is the
    new read-only port method; `subcore.translate.scope.explain_rules` gives the reasons.
  - *Same series, same cast, for a job and for the X-ray:* the catalog now keeps the IMDb id Bazarr lists for a series next to the TVDB id
    (`catalog_items.imdb_id`, migration 18, filled by the next sync). A job and the X-ray find the series on TMDB through one function
    (TVDB id first, IMDb id when TMDB does not know the TVDB one) and the job takes the ids from the catalog before it asks Bazarr, so a
    series Bazarr lists with an IMDb id only no longer has a cast in a job and none in the X-ray. The reply has `tmdb_cast`; when TMDB's
    cast was not fetched yet (a translation fetches it) the sheet and the line say the cast may be larger in a job.
  - *Relations:* a new pair with no form of address yet stays in the draft but is neither counted nor saved (the worker refuses it), Save
    says why, and `Save & open Triage` is off until it is filled or deleted.
  - *Fixes:* a Save refused with `409` is no longer sent again by itself after the admin settles the conflicts that followed; a name in
    `delete_cards` is trimmed before it is counted and deleted.

- **P19: clean characters, a shorter prompt, visible models and a safe Bootstrap.**
  - *Characters:* "Mom", "Dad", "Sir" and the like are no longer character names or aliases (`subcore.memory.address`, read-time, stored
    facts untouched, so no translation turns stale and nothing is extracted again); an entry that declares another as its alias merges
    inside one episode (`Mom (aka Lois)` + `Lois` is one Lois, `Ida (aka Mom)` stays Ida). Extraction prompt `x4` asks for proper
    names and `senior: <name>|equal`; `x3` facts are still read (`FACTS_VERSIONS`). Glossary characters take `aliases`.
  - *Prompt (`p19-1`, bundle version 3):* the bundle carries the episode's `cast` (TMDB `aggregate_credits` and `guest_stars` through
    `Metadata.cast`, else the facts); a form-of-address rule is listed only when both people are in it, a pair the glossary has a rule
    for is not printed again in *Relationship state* or in a character voice, and old story summaries are condensed from the fourth on.
    The Estimate box counts the new condensing calls (`summarize_calls`).
  - *Other names of a character (P19b UI):* the Characters sheet has one `Aliases` box in the Name part; Save writes the list to the glossary
    entry and, for a character that has a Voice, to the card (never a card made for an alias alone); a form of address typed as a name or
    an alias, or a name another character owns, is refused on the form, while a glossary that already holds "Mom" is read as it is and
    warned about on its rule. Forms of address fold aliases into the character's name (grouping, *Written via alias*, *Clean up
    duplicates*, *Conflicting stages*); accepting a `character` suggestion writes its aliases to both halves (`Also: …` on the card).
    `PUT …/characters` takes `dry_run` and counts the Name and the Voice as one set (an episode both reach was counted twice).
  - *Models by task (P19a):* Settings group *2. Translation* now holds every model box (Memory and Summarize moved up from group 5),
    each empty box says what it runs on (`Same as Default (gemini-3.8-flash)`), *Active models by task* lists the seven roles
    (`GET /api/settings` also answers them as `task_models`) and a changed default model warns about the tasks that will follow it.
    Every estimate names the model of its calls (`Estimate.model`: `Translate (est.): 16 calls · model`, `Judge (est.)`), shows
    `Total calls (est.)` when two or more groups of calls are made, and the Context tab's Extract facts box names `extract_model`.
  - *Safe Bootstrap (P19d, D-07):* the held count and the first episodes are the ones the policy can really ask for (a source subtitle
    is needed; an ignored, removed, failed or cancelled episode takes no place), counted per language (`held_by_lang`, `no_source`).
    The yellow box says the state it is in (suggestions waiting, a job running, Story memory off, nothing to review) and **Continue** is
    **Auto-request remaining N…**: it opens an estimate (episodes, calls and models, the day's cap, an orange warning when the glossary
    is empty) and Confirm lets the series go and asks for the rest at once, for that series only and in the background (`started`).
    **Hold again** (only when it would hold something: `relockable`) can also pull back the policy's jobs that have not started
    (result `bootstrap_hold`); letting it go again asks for exactly those, and neither the policy's rule D4 nor the daily cap counts them.
  - *Code review fixes (R19-1..R19-10, D-08):*
    - Story memory off: no cast is fetched and every form-of-address rule stays in the prompt; the episode's cast and description are
      read lazily, after the skip checks, and only when memory is on (`TranslationAttempt.run`). The cast is part of `context_hash`
      (only when there is one, so older hashes are unchanged). `TmdbMetadata` asks Bazarr once per job for `/api/series` and `/api/episodes`.
    - Estimates: retranslate, variant and retry count the condensing calls too (`Condense story`, `Total calls (est.)`), and the count
      comes from the same rule that builds the context (`condensing_calls`), including a story over its token budget. Condensing starts
      when more than K older episodes pile up behind the K latest (FR-5.8 now says so).
    - Prompt: a form of address is dropped from *Relationship state* only when it is listed in the Glossary and covers the episode from
      its start; `Names` never merges two separate glossary characters or a shared surname or first name that fits several people.
    - Spelling: a facts name that is one letter or two away from exactly one TMDB cast name (`Carolyn` → `Caroline Miller`) is read as
      that person, unless the glossary already has the name (criterion 25d, narrow form). Changing `PROMPT_VERSION` turns nothing stale and
      reuses no cache (criterion 25h reworded).
    - Aliases: "Mom" and its kind are filtered out of a card's aliases when they are copied into the glossary and from a suggestion's
      payload; saving a character or a card refuses a *newly added* generic or owned alias with a 400, while a glossary that already
      holds one is saved as it is. Editing a character suggestion in Review checks its name the same way as the Characters form.
    - Console: Clean up duplicates keeps rules it does not merge exactly as written and says *merges* only on the rules it folds;
      deleting a character counts the card that goes with it, so one with only a Voice has a number; letting a series go reads the
      library again after 2 s, when the jobs exist; with two or more target languages held the price box says `Translations to release`
      and `By language 99 vi + 21 fr`; an empty Default model is refused (`Choose a model`) instead of showing `—` and being filled in by the worker.
  - *P19-0 measurement fix (subcore CLI):* `subcore render-prompt --bundle` and `translate --bundle` dropped the bundle's `cast`, so the
    form-of-address scope (FR-5.11) was not applied on the CLI path; the worker was not affected. Unit test in `test_bundle_cli.py`.

## 1.0.0-rc.2 (2026-11-25)
Second release candidate: Phase 18 (P18a–P18f) UX round 1–2 fixes, disk I/O reduction, pair-level address proposals with hysteresis, and P18 code review fixes (R18-1..R18-10).

- **P18 (P18a–P18f): UX round 1–2 fixes, pair-level address proposals and disk I/O reduction.**
  - *Disk I/O & polling (P18a):* `Library.impact_units` skips `modified_outside` file hashing; read-only status views (`unit_summary`) use stat-trusted checks (`trusting_stat=True`), while overwrite paths in `TranslationVersions` still hash for real. `StoryMemory` caches source subtitle SHA-256 by `(mtime_ns, size)` and uses a stat-only fast path during `gap_wait` instead of re-hashing earlier episodes every 5 minutes. `JobRequests.plan` caches `iterdir` per folder per pass. Review cards no longer fire per-card `dry_run` requests on mount (impact is fetched only when expanding *"Affected translations"* or opening Edit), deciding a card never invalidates other cards' impact queries, `refetchOnWindowFocus` is off for heavy queries, and `useSeriesUnits` / `useSeriesPage` poll slowly when no job is running on the series.
  - *Review parallel accept & single-pass bulk (P18b):* `Review` tracks busy ids in a `Set` and uses `mutateAsync` with independent per-item notices/errors so rapid clicks never cancel or drop each other. `SuggestionService.bulk` folds all valid proposals of a language into the glossary once, writes once, and counts stale impact once while keeping per-item undo records. Bulk and Edit sheets show explicit progress messages while counting affected translations.
  - *Multi-episode Translate / Retranslate (P18c):* `POST /api/jobs` adds `mode: "auto"` (forbidden for automatic jobs) so *"Translate selected"* plans missing episodes as `translate` and already-translated episodes as `retranslate` (preserving previous files as versions). `EstimateSheet` displays the two-group breakdown (`translate_total` / `retranslate_total`) with reasons and requires an explicit *"Overwrite M translation(s)"* confirmation step before creating retranslate jobs.
  - *Pair-level address proposals with hysteresis (P18f):* `subcore.suggest` (`s4`, extract prompt unchanged at `x3`) emits one `address_rule` proposal per unordered character pair, separating fixed base roles (majority across all episodes; blood kinship never splits into stages) from mutable intimacy/standing with hysteresis (`>= 2` episodes per side, no bounce-back, or high-confidence turning event), asks the model once per pair, and collapses adjacent identical stages. `suggestion_keys.identity` for `address_rule` is `(low, high)` without `from`; `Glossary.with_address_rule` and `merge` treat `(A, B)` and `(B, A)` symmetrically; accepting replaces all rules for that pair (and undo restores them all); accepted pairs with a newer sturdy change point generate a `change_from` proposal; regenerating merges legacy pending per-stage rows.
  - *Glossary & Characters UX (P18d):* `OwnerGlossary` splits into a `Terms (n) | Forms of address (n)` segmented control with a filter box, groups address rules by unordered pair sorted by `from`, offers a *"Clean up duplicates (N)"* button (saved through normal versioned glossary save), and pins the Save/Discard + impact bar sticky at the bottom when dirty. `Characters` groups forms of address by partner and renders each stage's `from–until` window.
  - *Navigation & Series Suggestions tab (P18e):* the top `Library` nav remembers the last visited `/library`, `/series/…`, or `/unit/…` path in `sessionStorage` and returns to `/library` when tapped while already in the Library area; Home search and filter sync to `?q=&filter=` and restore scroll position; the Series page adds a `Suggestions` tab (with pending badge) rendering the filtered Review inbox inline.
  - *P18 code review fixes (R18-1..R18-10):* multi-stage pairs send stage 0's relation/standing as the base instead of whole-series majority (R18-1); `_is_kinship_pair` requires `family` to be the plurality (or top tie with kinship detail) so one stray episode never overrides `romantic` (R18-2); unconfirmed/collapsed/skipped `change_from` items and rejected pairs are remembered in `suggestion_skips`/`held_changes` so repeat runs make 0 calls (R18-3); start-up `_fill_suggestion_identities` migrates legacy 3-part `address_rule` identities to 2-part pair keys (R18-4); `change_from` and any `address_rule` replacing existing glossary rules never auto-accept (R18-5); existing rule start coverage and `exclude_changes` compare by `(season, episode)` rather than exact timecode string (R18-6); `dedupeAddressRules` preserves `from`/`until` bounds and only merges contiguous windows (R18-7); `bulk` isolates per-language commit/validation failures into `failed` instead of aborting after earlier languages committed (R18-8) and reports the batch stale total once on `suggestions.bulk_accepted` without repeating it on each per-item event (R18-9); `useRefreshSuggestions` marks cached `suggestion-impact` queries stale with `refetchType: "none"` (R18-10).

## 1.0.0-rc.1 (2026-11-24)
First release candidate: every phase of PLAN.md (P0 to P17) is done. It is for real use and feedback; 1.0.0 follows.

- **Review of P15 to P17 (the findings of the code review in PLAN.md): the ones that were real are fixed.** *HTTP and
  security:* a folder beside the console's build folder with the same beginning (`static-x`) can no longer be read through a
  `..` path (R15d-1); a session cookie that is refreshed is signed with the secret that checked the old one, so a password
  change in between cannot give the old session a new cookie (R15d-2); every error message passes the redactor (R15d-3); the
  upload of a backup is capped at 10 MiB, a member of a backup that unpacks to more than that is refused, the download is
  `no-store` (R15d-5); logout no longer waits for the database on the event loop (R15d-6); a failed `COMMIT` leaves no open
  transaction on the shared connection (R15c-1). *Contract:* `retranslate`, `variant` and `judge` refuse an `estimate_only`
  or `again` that is not a boolean (a queued job is not an estimate), restore and copy of a glossary no longer say that `lang`
  is required in the query (the console sends it in the body), `API_NEVER_IMPORTS` covers the whole `jobs` layer, the
  boundary test reads `__init__.py` too, and `doccheck` no longer takes `store/auth.py` for `services/auth.py`. *Queue:* a job
  of the strong tier never goes back to the default model, and a hard job goes up to a strong model that is only resting and
  waits there instead of failing (R17-1); a task model the provider does not know (memory, research, judge) makes its job wait
  a time instead of being sent round again on every tick, and the unknown model named is the one the call was made on
  (R15-3, R16-1); the judge's quota and outages no longer rest the translation models (R15-3); a request for what is in line
  lifts it by id and can no longer make a job with an empty payload (R17-2); the choice of a second research request reaches
  the job already in line (R16-8). *Research:* a `403` of the search tool is a failed search, not a refused key (R16-6); two
  passages with the same words are two passages (R16-3); the research budget does not count the tries the provider turned
  away (R16-2); a redirect to another redirect is not a page (R16-5); a search display older than two years is not served and
  one that nothing points at is dropped (R16-4). *Versions:* a cue edit keeps `memory_hash`, `context_complete` and
  `missing_units` of the translation, and a revert its `memory_hash` (R17-3); an adopted candidate undoes the cue edits it does
  not contain (R17-4); a cue edit is credited to the job that wrote the text, not to an unadopted variant (R15-4); a refused
  retranslation writes no correction (R17-5); an empty list of edits is refused (R17-7); an A/B verdict is recorded once it has
  been acted on (R15-9); the four Estimate boxes of a single episode count the story-fact reads that come first (R15g-1).
  *Insights:* a job that also read story facts is named after its translation prompt (R15-1); a short window after a long rest
  no longer leaves days that are never rolled up (R15-2); the escalation rates are over jobs that ended (R15-5); a range
  retranslation counts only the cues it translated in the review (R15-6); two languages edited on one day are two edits
  (R15-10); a golden set copy that was closed meanwhile no longer writes the old series to the clipboard (R15-11).
- **P17: the large files are split, with no change in behaviour.** `apps/web/src/api/queries.ts` (1226 lines) is now one file per
  area under `api/queries/` (`core`, `catalog`, `jobs`, `units`, `corrections`, `style`, `glossary`, `settings`, `memory`,
  `suggestions`, `research`, `insights`, `keys`, and the internal `refresh`) and `queries.ts` re-exports them, so no page
  import changed; a test keeps the list of names. The comment of `useSuggestionImpact` that sat above `useSearchSuggestions`
  is back on its own hook. `services/units.py` (1160 lines) keeps `UnitService` with the lookups every action shares and
  inherits five mixins (`unit_corrections`, `unit_requests`, `unit_versions`, `unit_context`, `unit_glossary`);
  `parse_time_ms` and `format_ms` moved to `domain/rules.py`. `jobs/queue.py` (993 lines) keeps the lifecycle of `JobQueue` and
  inherits `EnqueueMixin` (`enqueue.py`), `ReportMixin` (`queue_report.py`) and `EndingsMixin` (`endings.py`); the pure
  checks are in `skip_rules.py` and still reachable from `jobs.queue`. `domain/ports.py` re-exports its record types from
  `records.py` and `library_records.py`. `pages/Insights.tsx` is a page of 109 lines over the blocks in `pages/insights/`.
  All tests, `openapi.json` and the generated types are unchanged.
- **P16: Research grounding (FR-7).** The worker can look up on the web how the names and terms of a series are written in the
  target language, and put what the web backs in Review. A **Research terms (N)** card sits at the top of a series' Glossary
  tab: `N` is the number of terms two or more episodes share that the glossary and Review do not have yet; the button opens
  the Estimate box (terms, the two calls, the search and read models, the series' budget before and after, calls left today,
  and a tick *Auto-accept terms with 2+ independent sources* for that run) and **Confirm** queues one `research` job. A strip
  under the button follows it: Stop while it runs, *Open Review →* when it found something, Retry after a failure. With the new
  setting `research_enabled` (off by default) a translation that has read new facts leaves one such job behind, above the
  translations still waiting for the series and whatever `auto_request` says, so one click on Translate series can run from
  episode 1 to the end with the terms applied on the way. Its failure, its spent search quota and its budget never fail or
  delay a translation: a search that runs out of quota makes only the research job wait and leaves the translation model's
  breaker and quota alone. `research_max_calls_per_series` (default 10, `0` = no cap) counts the research calls of a series over
  its whole life from the new `llm_calls.series_id` (migration 16), so clearing finished jobs does not give it back; a run
  stops before the call that would pass it (event `research.budget_reached`). A provider with no search tool (OpenAI-compatible)
  queues nothing and says *Web research requires Gemini*. A term the web backs with two different sites is applied by itself
  when `auto_accept_terms` is on (the one switch; Undo is in Review's History), otherwise it waits. Review shows each proposal's
  sources as the sites they are on (`wikipedia.org`, `fandom.com`), each a link that opens in a new tab. How the sources are
  found, from one live Gemini call on 2026-11-23: the grounding link is a redirect of Google's whose title is the page's site,
  so the worker follows it one hop (`RedirectResolver`, only Google's redirect host) and keeps the page's own address, or the
  site's name when that fails; a link the model writes is never a source. New: `POST /api/suggestions/research`, job kind
  `research`, `subcore.research`, `LLMRequest.web_search` and `LLMResponse.grounding_sources`/`search_queries`/`cited_text`,
  `QueueJob.stored_series_id` and `report`. Not done: checking on real corrections that research improves proper names.
- **Google's Search Suggestions are shown with research results (P16).** Google's terms for Grounding with Google Search want
  its "Search Suggestions" shown with what the search gave, unchanged. The worker now keeps the HTML of each search call as it
  came (`LLMResponse.search_suggestions`; table `search_displays`, migration 17, with the queries; rows older than two years,
  the longest the terms allow, are dropped when a new one is written), and a research suggestion in Review, pending or
  decided, shows it in a sandboxed frame (no script, links open in a new tab). New: `GET /api/suggestions/search/{id}`,
  `search_display_id` on a suggestion. Settings → Translation notes the terms (own application, shown to the admin only;
  Google keeps prompts and output 30 days). Open, and written down for the operator: whether following Google's redirect
  link to the page's address (`RedirectResolver`) is within the terms, and whether measuring research on real corrections is.
- **The Translate estimate counts the fact reads (P15g, FR-15.5.1).** With story memory on, a job reads the facts of every
  earlier episode that has none yet, and of itself, before it translates; the Estimate box now says so: an **Extract facts**
  row (`N calls · <memory model>`) under the translation calls, each episode counted once for the whole request (episodes 2
  and 3 of a series ask for 3, not 5), and the time estimate includes them. Memory off for the series, or facts already
  stored for the current source and prompt version, count 0. `estimate` of `POST /api/jobs` carries `extract_calls` and
  `extract_model`.
- **Research flow settled before P16 (design docs only, no code).** SPEC v0.20 decision #28: research runs as its own
  `research` job, queued after a job extracts new facts when `research_enabled` is on (independent of `auto_request`), ahead
  of the episodes still waiting to translate, and never stops a translation; `auto_accept_terms` (still on by default) is the
  only auto-accept switch; the per-series budget counts `llm_calls` by a new `series_id` column; a live Gemini call checks
  the shape of the grounding sources before the parser is written. New phase P15g: the Translate estimate counts the extract
  calls a job makes inline. FR-7.5, FR-7.6, FR-15.5.1, criteria 23f–g and 24k; ARCHITECTURE v0.20 §3.5, UX.md v0.21.
- **Insights follows the wireframe (5b).** The page is laid out as Quality, By model and prompt version (one row per pair, with
  the share of cues read too fast and lines too long), Style A/B scores (under ten comparisons it says "Too few comparisons to
  conclude"), Queue, quota and cost, Reliability, Daily and Your corrections; from 1024 px the lists are tables. Quality says
  ▼ better or ▲ worse than the window before (`previous` in `GET /api/metrics`). New figures: quota pauses (days the daily
  quota stopped the queue), breaker opens, job success rate, retries per episode, calls by task, research cost, episodes per
  day, and the cues corrected per series and language (`corrections`). **Golden set** is a button that opens a bottom sheet
  with Download and Copy; a language with no corrected cue has both buttons off. The three new counts begin on the day this
  worker first ran; an earlier day reads 0.
- **P15f: one architecture document, and skills and agents by role. Nothing a user sees changes.** `docs/ARCHITECTURE.md` is
  rewritten as the system is built (layers, module reference, how a request and a job travel, the subsystems, and the
  **Seams** and **Invariants** that used to be copied into `AGENTS.md`); `docs/design/ARCHITECTURE.md` keeps the ADRs and the
  design not built yet (research, P16) and a table saying where each old section went. `AGENTS.md` is down to the general
  rules, the commands and links. New skills `backend-dev`, `frontend-dev`, `designer`, `architect`; new agents `qa`
  (read-only, matches the criteria of SPEC section 6 to tests) and `designer` (edits the design docs only); `test-plan` has a
  part C that cross-checks the criteria; `implement-phase` points to the right skill by role. `scripts/doccheck.py` also fails
  when `AGENTS.md`, a skill or an agent names a repository path that is not there. The query strings of `apps/web` are no
  longer written by hand: `src/api/route.ts` builds a URL from a route of the OpenAPI document, so a path parameter or a query
  name the server does not read stops the build (`test_openapi.py` keeps the series and movie routes reading the same query) (`routeUrl`, `apiGet`, `ownerUrl`; the 22 calls of `queries.ts` that built a
  path or a query now use it, and so does the golden-set link of Insights).
- **P15e: the types of the web console are generated from the server (ADR-18, part 3). Nothing a user sees changes.** Every
  route that answers JSON now has a pydantic model of its answer (`api/answers`, one module a page); the models are exported
  to `docs/openapi.json` (`python -m subserver.api.openapi`, no server needed), and `apps/web` generates
  `src/api/schema.gen.ts` from it (`npm run gen:api`, `openapi-typescript` 7.13.0, a dev dependency). `types.ts` is now only
  the names the screens use plus the shapes only the UI has; the hand-written copies of the answers (and the loose ones in
  `queries.ts`) are gone. A model documents and does not run: a route still sends what its use case returned, so no answer
  can fail because of its model. What keeps a model true is `tests/test_answer_contract.py`: it starts the real worker on
  seeded data, calls every route and checks each answer strictly against the model of its route (a field the model does not
  name, a number sent as text, a field that should be there and is not); the last test fails for a route with no model or no
  case. CI fails when `docs/openapi.json` is not what the code says (`tests/test_openapi.py`, and `--check` in the Python
  job) and when generating the types again changes them (the `web` job). The document says what the console really answers
  (`{"error": "..."}` with a 4xx, never FastAPI's 422). Making the models showed where the hand-written types were loose:
  `bazarr_id` is text, not a number; the counts of the queue always have `cancelled`; a provider's health names its
  `provider`; test fixtures were missing fields the worker always sends (now complete). `docs/API.md` says what a field
  means and leaves the list of fields to the document. The document also carries the query parameters of every route
  (55) and the meaning of each field (the comment above it in the generated TypeScript), and `queries.ts` takes the answer
  type of a call from the route's path in the document (`AnswerOf<"/api/…", "get">`), so a call cannot name a route the
  server does not have.
- **P15d: the console's HTTP server is FastAPI (ADR-18, part 2). The API, the sign-in and the console look the same.** `http.server`
  and `ConsoleHandler` are gone: the app (`api/web.py`) runs under uvicorn in the worker's own process, on the same port, and
  the queue worker, the catalog sync and the daily maintenance start in its lifespan. The auth gate is now an ASGI middleware
  (`api/security.py`) in front of every path, the static files included, with the same rules (session cookie, Basic Auth,
  lockout, same-origin check on cookie writes; `GET /login` and `POST /api/auth/login` stay the only open requests). Every
  route is a real route of the app (`app.routes` is the list; the tests take it from there), served by the same pure routers
  as before, so statuses and payloads did not move: the same 1,100 requests were sent to the old and the new server over
  copies of one database and only timestamps differed. Differences: an unknown `GET /api/...` is now a `404`
  `{"error": "not found"}` instead of the console's page; the response header names are lower-case; no `Server` header; a
  method a route does not have is a `405` instead of `501`. New dependencies of the server (not of `subcore`): `fastapi`,
  `uvicorn`; `httpx2` for tests. Handlers still run synchronously, on the thread pool, over the one `Store`; the new tests send
  parallel requests while another thread writes to it. Every request body has a pydantic model (`api/schemas.py`): unknown fields pass, a body that does not fit is a `400` that names the field (`estimate_only: Input should be a valid boolean`), and a flag that makes a call spend (`estimate_only`) must be a real boolean (`"true"` used to fall through to the call that spends). The body is still read as JSON whatever its `Content-Type`. `app.openapi()` describes every route and body; response schemas come with P15e.
- **P15c: `subserver/` is organised in layers (ADR-18, part 1). Nothing a user sees changes.** The ~60 flat modules are now
  five packages, `domain/` (pure decisions and the port types), `services/` (use cases), `jobs/` (the queue and the handlers
  that run a job), `adapters/` (Bazarr, TMDB, HTTP client, providers, settings, log, telemetry, the SQLite store) and `api/`
  (the HTTP handler and its routers); `runtime.py` stays on top. `store.py` (~2000 lines) is the package `adapters/store/`:
  the connection and the migrations, then one mixin per group of tables behind the same `Store`. Only imports changed: no
  behaviour, HTTP route, database schema or image layout (`/app/subserver`). The old flat paths are gone, with no alias.
  `tests/test_core_boundary.py` now checks the direction of imports by package instead of a hand-kept list of modules, and
  `scripts/doccheck.py` reads every layer. The server suite has the same tests plus the new boundary and doccheck ones.
- **P15b: the docs follow the code again; a script checks it.** `scripts/doccheck.py` (standard library only) fails when a
  `subserver` module or a `subcore` module is not named in `docs/ARCHITECTURE.md`, or an `/api/*` route in the code is not
  in `docs/API.md`; the server suite runs it (`tests/test_doccheck.py`) and the `ci-check` skill lists it. `docs/ARCHITECTURE.md`
  now covers every module, the jobs that read (F7), suggestions and the Review inbox, Insights and the judge, and the
  `subcore` engine, and no longer mentions `FileJobQueue`. `docs/API.md` documents `POST /api/queue/cancel` (an older route, kept)
  and spells out the movie routes it had abbreviated. README, `docs/DEVELOPMENT.md` and the design docs say what exists now
  (Insights, golden set, judge, the pull model); the `implement-phase` and `upstream-sync` skills no longer mention the removed
  Bazarr script. `PLAN.md` states match their sections (P2, P12, P12b, P13, P14). No code that runs changed.
- **Fixes from the P15 code review (the judge).** A judge job run again after a stop, quota pause or restart no longer asks
  twice for the cues it already judged (`again` skips the verdicts of the same job). Verdicts are written straight to the
  database, not through the best-effort telemetry sink, and the stored and live texts are compared through the same
  redaction. Turning the judge off now also stops a job already in line (`skipped-judge-off`). `again` while a judge job is
  open is refused with a reason instead of being silently merged. A job is sized to `max_calls_per_job` (no budget error
  half way; the rest is asked in the next job). The Compare page looks every minute, not every 4 s, while the job waits for
  the day's quota. Review refreshes the impact of a card again when its accept failed.
- **Fixes from the P15 browser test.** The series name in Review and in Insights' "Your corrections" linked to
  `/series/<worker id>/glossary`, but a series page is addressed by the catalog's id: it now goes through the catalog (plain text
  when the catalog has no row). Accepting or rejecting a suggestion no longer asks the worker for the impact of the suggestion
  just decided (a 400 in the console). A term proposed from your edits keeps the source word's spelling (`Mom`, not `mom`).
  `preview.ps1 -Live` sets `job_settle_seconds` to 0 so the first job does not wait ten minutes.
- **P15: Insights and the feedback loop (FR-19.5, FR-19.6; criteria 17h, 20 a-d).** Measure before you change a prompt or a style.
  - **Insights page and `GET /api/metrics?days=`.** The worker's figures from its own records: queue depth and wait, calls
    today against the limits, the share of calls answered 429 and 503, escalation and rescue, tokens and cost per episode,
    latency, and for quality the repair rate, **the share of cues you corrected**, retranslations and reverts, cues read too
    fast or with a line too long, all by model and by prompt version, plus the style trials (A/B) added up by style and prompt
    version. A rate with nothing to divide by is shown as a dash, never 0 %. The figures are rolled up per UTC day into the
    new table `metrics_daily` (migration 15), so cleaning up old events does not forget them.
  - **`translation.finished` events say how many cues the model was asked for and what the review found, by kind**
    (`cues`, `review`), and a cue-edit signal names the job that wrote the cue: the corrected cue is blamed on the prompt
    version that wrote it.
  - **A cue edit keeps what the machine wrote** (`before_text` in its correction), through later edits of the same cue.
    Corrections made before this have none and are left out of the feedback loop; the golden set has them all.
  - **What you keep correcting becomes a suggestion.** The same swap of one to three words in three different corrected
    cues that share a word of the source is proposed as a term (source *Your edits*) with those cues as evidence, after each
    cue edit (`suggest_from_edits`, default on) or on **Look at my edits**. No model call; it is never applied by itself.
    `POST /api/suggestions/from-edits`.
  - **A golden set per series and language** (`GET /api/series/{id}/golden?lang=`, **Download golden set** on Insights): the
    cues you corrected. `subcore compare file.srt --bundle a.json --bundle b.json --golden golden.json` scores both
    configurations on exactly those cues (`golden: exact cues`, `golden: similarity`); an entry whose source line changed is
    left out. The way to use it is in [docs/QUALITY.md](docs/QUALITY.md).
  - **Not done:** the per-style split of translation calls (a call records only the hash of its style).
  - **The LLM judge on a candidate (FR-18.8), off by default.** On a variant in Compare, **Ask the judge** (after its price)
    queues a `judge` job: a model reads the current text and the variant cue by cue and says which serves a viewer better
    (meaning, then natural speech, then fit; length, formality and being first are no reason). Its advice shows under each
    cue (`Judge prefers the variant: tighter wording`) and as a tally; it never ticks a cue for you, never edits one and never
    counts in a style's score (it is a `judge` quality signal, not `ab`). Which text is shown first is fixed per cue and mixed,
    so neither side always has the first place. Thirty cues a call, at most 300 a job, each batch kept when it returns, through
    the one queue (quota, `max_calls_per_job`, the breaker, Stop). Settings `judge_enabled` (off) and `judge_model`
    (blank = Default model; a stronger model judges better). `POST /api/units/{id}/versions/{v}/judge`.
  - **Fixed: a switch turned off in Settings did not reach the running worker** for `suggest_from_facts`, `auto_accept_terms`,
    `auto_accept_address_rules`, `auto_accept_characters` and `suggest_from_edits`: the runtime settings did not carry them, so
    the worker always read each one's default (the page saved them and showed them off, and the worker kept acting as if on).
- **Review wave W6: the old queue settles safely, and the Library page reads less (F8, R10-2, R10-5, R10-9).**
  - **A refusal of the old queue is written down before what held it goes (R10-2).** The start-up used to delete the script's
    `rejected` rows first and record the Ignored decision after, and moved the folders even when it could not (no library, a
    job that could not be placed): a crash or a broken job turned a "no" into Missing, and the item could be translated. Now the
    decision comes first; one that cannot be written yet keeps its row and its `rejected/` folder (which is not moved) and is
    tried again at the next start-up, with a warning that counts them.
  - **Files the script left in `pending/` are not run (R10-5, D5).** On upgrade every unapproved file there became a queued job
    and spent quota. They are Missing again, the start-up logs how many (and `queue.imported` carries `unrequested`); request
    them in Library when you want them. An admin's own request or a retranslation still waiting there is a job as before.
  - **A page of the Library reads the version history in a few queries (R10-9).** `label()` asked for the current version, the
    newest status and a full read of the target file for every episode and language, again every few seconds. A series page
    now reads the history of all its files at once, shares the glossary, style and memory reads between its episodes, stats a
    file once, and does not hash it again while its size and time are unchanged. What decides an overwrite still hashes the file.
- **Review wave W5: long work is a job (F7, D7).** One step per line below.
  - **7a: what every kind of job shares.** The time limit, the call budget (`max_calls_per_job`, `max_calls_per_day`) and
    the table that maps a provider's typed failure to the queue's classes moved out of `TranslationAttempt` into
    `provider_guard.py`; `QueueWorker.run_job` runs a job by its `kind`. A job row now says its `kind` (`GET /api/queue`).
    A job that reads no subtitle has nothing to settle, never goes to the strong model and is not counted in Model layers.
  - **7b: Extract facts is one job per episode.** `POST /api/units/{id}/context/extract` only queues (`job_ids`, `queued`,
    `merged`, `skipped`); the queue reads under the day's quota and the breaker, Stop works between episodes, and a restart
    loses nothing. The price box has one **Confirm** (no **Run in background**); the Context card shows "Reading S01E02 · 2
    more in line" with **Stop reading**; Activity lists "Extract facts · Series · S01E02".
  - **7c: Look for proposals is one job per series and language, and a translation only leaves one behind (R14-4).**
    `POST /api/suggestions/generate` only queues (`job_ids`, `queued`, `merged`); `estimate_only` still answers at once. After a
    translation read new facts, `after_facts` no longer runs the three calls inside that job (they used its time, its
    `max_calls_per_job` and the day's budget): it queues one `suggest` job for the series (origin `facts`, the lowest class, not
    the policy's, so it never counts against `auto_request_daily_cap`), and N translations of a series leave one. A job that
    stops midway (quota, outage) keeps what each finished kind stored and asks only for the rest when it runs again.
  - **7d: `BackgroundTasks` is gone.** `background.py`, `tasks_api.py`, `/api/tasks`, the `background` flag, the Background work
    card and **Run in background** are removed: the queue is the one place long work waits, with the day's quota, the
    breaker, Stop and a restart. A reading job a person stops or that fails is an ordinary job: **Retry**, **Retry all
    failed** and the price box count it (one call for an extract job, up to three for a suggest job) and Activity names it
    ("Extract facts · Series · S01E02", "Look for proposals · Series · vi"); it has no job spec to export.
  - **7e: the attempt is harder to misuse (R12-9, R11-10).** A variant is refused when the attempt has no version history or no
    library (it could be written over the target, or translated in the wrong style, without a word). The overview, title and
    story sections are masked before the bundle is gathered, so the bundle is serialised once and no longer rebuilt through
    JSON and YAML; a key that still reaches it by another field is masked in the text and the bundle read back from it.
- **Review wave W4: who may make a job, and how the catalog is read (R10-1, R10-3, R10-4, R10-6 to R10-9, R14-2, R14-3).**
  - **The policy leaves a failed or cancelled request alone (R10-1, D4).** A job made by `auto_request` that failed was put
    back in line at every sync (attempts reset, raised to the interactive class, quota spent, `auto_request_daily_cap`
    ignored), and one the admin cancelled was made again. Now the policy never retries or repeats a request whose last
    finished job failed or was cancelled; the Library shows `Failed` and waits for the admin, whose own request retries it.
    The cancel is remembered until clean-up deletes the finished job.
  - **`capped` is what the cap held back (R10-4)**, not what `enqueue` skipped for another reason.
  - **Sync now answers at once (R10-7).** `POST /api/catalog/sync` only wakes the background loop and returns the status with
    `"requested": true` (it no longer returns `auto_requested`); the read and the policy run in that loop, and two passes of
    the policy can no longer overlap and add up past the cap.
  - **A real shrink can be accepted (R10-6, D3).** When the guard set a read aside the status carries `shrink: {listed,
    dropped}`; Activity shows **Accept smaller library**, which says how many items go and sends `accept_shrink: true` for
    that one read.
  - **`POST /api/enqueue` is gone (R10-8)**: it skipped Ignored, the estimate, `GST_ONLY_PATHS` and the duplicate check, and
    brought back a subtitle the admin removed. The Library's request is the one way (`POST /api/jobs`).
  - **`auto_request_bootstrap` counts episodes that still need a translation (R14-2).** With episodes 1-2 already subtitled
    elsewhere and an empty glossary, nothing was ever requested; now the first N missing ones are, and episodes the worker
    already translated keep their place so the wait does not walk through the series.
  - **Reading never writes (R14-3).** `GET /api/series/{id}/memory`, polled by the page, used to create a unit for every
    catalog episode. The Context tab now `POST`s `…/memory/adopt` once when it opens.
  - **Bazarr lists are read to the end (R10-3).** A short page in the middle of a list (a proxy or server cap) no longer
    cuts it when Bazarr gave a `total`; what was cut used to be marked gone.
  - **Less work per cycle (R10-9).** A sync that finds nothing new writes no row (`synced_at` of an item is now when it last
    changed), the policy off everywhere does not walk the library, and a series page reads its units and jobs once instead of
    per item and language.
- **Review wave W3: who a suggestion is, and a generator that does not lose or repeat its calls (R13-1 to R13-6, R12-5).**
  Schema 14 (migration at start-up, idempotent).
  - **Two sources are two sites (R13-1).** `auto_accept_terms` counted `fandom.com/wiki/Foo` and `fandom.com/wiki/Bar`, or
    `en.` and `fr.wikipedia.org`, as independent, so one site could apply a term by itself. Sources now count by registered
    domain (`suggestions.source_host`: scheme, `www.`, port, path and language subdomain do not make another one).
  - **A decision holds however the model words it (R13-6, D2).** A suggestion has an *identity* (term source, pair of
    characters either way round, character name; `from` included): rejected proposals no longer come back with a different
    `note` or `target`. Filled for every older row at start-up, decided ones included; the fingerprint stays. **Visible change:**
    a second proposal about an entry that is already pending is reported as `pending_already`, not stored beside it.
  - **Accepting a character no longer replaces the admin's card (R13-3).** The voice is merged field by field into the card
    and the glossary entry that exist (the fields the proposal says win, the rest stays, the card keeps its spelling of the
    name), and Undo restores them exactly. A character that already has a card is not proposed at all.
  - **A card is not read from the future (R13-2).** A character's role, age, relations and evidence come only from the facts
    up to the episode where it qualified (its second one), since a card applies to every episode. `SUGGEST_PROMPT_VERSION` is
    `s3` (the model no longer gets `appears_in`).
  - **A failed step keeps the paid ones (R13-4).** Address rules, terms and characters are stored one kind at a time; a
    provider error in a later step propagates typed and the earlier proposals are in the inbox ("N proposal(s) found before it
    are in the inbox"). Running again asks only about what is left.
  - **Candidates that cannot be answered stop heading the list (R13-5).** What the inbox holds and what the model had no usable
    answer for (kept 7 days in `suggestion_skips`, per prompt version) is taken out before each kind's limit, so it no longer
    starves the candidates behind it or gets asked after every job.
  - **A rename onto another card is refused (R12-5)** with the card's name (`400`), before its impact is counted and before
    half of a character is written; it used to be a `500` that rolled back the glossary half too.
- **Review wave W2: the CLI and the bundle, then one matcher (R11-1 to R11-9, R12-2, R12-4, R12-10).** `subcore` only; the
  worker's behaviour changes in one place (below).
  - **A Gemini key is no longer sent to another host (R11-1).** `--api-key-env` defaults per provider: `GEMINI_API_KEY` for
    `gemini`, `OPENAI_COMPAT_API_KEY` for `openai_compat`. If you ran `--provider openai_compat` on the Gemini variable, set the
    new one (or `--api-key-env`).
  - **A bundle keeps its hash when it is run (R11-3, D6).** A bundle written without a provider no longer records `model: ""` and
    `max_output_tokens: 65536`; it leaves them out, and so does its hash, until you set them (`--model`, `--max-output-tokens`).
    The provider that runs it supplies them, so the file's hash, the report's and the run's are the same, and a provider with a
    small output limit plans smaller parts instead of being told 65536. Bundles the worker writes always carry both: no hash
    changes. A hand-written bundle with `"repair_rounds": "2"` or `"from_cue": "5"` is refused at load with the field named, not
    in the middle of a paid run (R11-7).
  - **`--target` over a bundle** drops the bundle's display name of the old language (R11-2); the `fake` provider writes the
    bundle's language (R11-9); the bundle is read once per run (R11-9).
  - **`validate`** takes `--bundle` or `--season/--episode`, so a term that starts at S02E05 is not demanded of S01E01 (R11-4).
  - **`compare`** builds both providers before the first paid run, says it will bill, shows the first result when the second side
    fails and exits 1 (R11-5). Bad key file, non-UTF-8 bundle or glossary: `error: …`, exit 2, no traceback, no key path (R11-6).
  - **Reports (R11-8):** only the subtitle needs `--force`; the report of a run is replaced atomically; a report that cannot be
    written says the subtitle is safe. A report named with `--report` still needs `--force`.
  - **One matcher, `subcore.matching` (R12-2, R12-10).** Names in Chinese, Japanese, Korean and Thai are found inside a line
    (`田中さん`), and a name of four letters or more is found with up to two letters of ending (`Hobbit` in `Hobbits`). A short
    name stays strict (`Tom` is not `Tommy`). The glossary filter of a big glossary, character cards, the locked-term check and
    the console's matches use it. **Effect on the worker:** a series with more than 50 terms now lists these extra terms in the
    prompts, and a locked term is demanded in more lines; `PROMPT_VERSION` is unchanged, so no translation turns stale.
  - **`render-prompt` shows what is sent (R12-4)**: both go through `engine.compose_request`. The first request of each part
    already used the whole source as its context, so no difference was found; a test now locks it for several parts, a filtered
    glossary and a kept cue.
- **Review wave W1: hashes and "how many will go stale" (R12-1, R12-3, R12-6, R12-7, R12-8).**
  - **The language is no longer in the rules hash (R12-1, D1).** The store writes `target_lang` into every glossary it saves,
    and the hash covered it, so a glossary imported from a YAML without that line changed the hash of every translation of the
    series. The hash now ignores `target_lang`; an episode with an empty glossary hashes as it did since P3 (a pinned test).
    **One-time effect:** translations made on the dev server between P12 and this change carry the old hash and show as stale
    once; retranslate them or leave them. Nothing is retranslated by itself.
  - **One place counts what a change flags (R12-6, R12-7).** `Library.impact_units` is the only count. Editing or deleting a
    preset, restoring or copying a glossary now say how many translations they flag, and take `dry_run`
    (`PUT /api/style/presets/{id}`, `POST …/presets/{id}/delete`, `POST …/glossary/restore`, `POST …/glossary/copy`). A style,
    a card, a preset and an episode's style apply to every language, so their count is over every language (before, the
    episode's style counted only its first language). The Glossary History and Copy sheets show the count live before Restore and
    Copy can be pressed.
  - **An adopted variant is not stale at once (R12-8).** A variant is made with its own style layers; adopting it stamps the
    version with the hash of the rules now stored, so "Use this version" no longer shows Stale.
  - **The trial of a style builds the rules a job builds (R12-3).** The rules come from the whole source and are then numbered
    for the sample window, so an address correction from cue 240 or a cue edit lands on the right line.
- **P14 follow-ups (from the first trial on the dev server).**
  - **Extract facts for the episodes you pick.** The Context tab has a tick box on each episode that has a source subtitle and no
    facts, **Extract ticked (N)** and **Clear ticks**; `POST /api/units/{id}/context/extract` takes `unit_ids` and reads exactly
    those episodes (before, it always read every missing episode up to the one asked).
  - **Run in background.** Extract facts (and `POST /api/suggestions/generate`) take `background: true`: the answer is a task
    (`subserver/background.py`, `/api/tasks`), one at a time, in memory only. The price box has **Confirm** (stay and watch the
    progress) and **Run in background** (close at once); Activity has a **Background work** card with progress, the reason a task
    failed and **Stop** (a running task stops before its next episode; what it read stays stored). Translation, retry and
    retranslation already queue jobs and answer at once, so their boxes did not wait.
  - **See the facts of an episode.** `GET /api/units/{id}/facts` and a **Show** button on each episode of the Context tab:
    summary, characters, relationships (with the model's quote and cue), terms.
  - **Better proposals.** A name that lists several people ("Malcolm, Reese and Dewey") is no longer a character, a card or one
    side of an address rule. A pair's relationship only changes stage on a second reading or a confident one (≥ 0.7), so one
    misread episode between two equal ones no longer makes two periods. Address rules say why in their note (`why`), the two
    directions must agree, and an unclear hierarchy gets the neutral form (prompt `suggest-s2`; the extraction prompt `x3` is
    unchanged, so no facts are read again).
- **Fixes found while preparing the P14 trial (from a first look at the console with real data).**
  - Context tab of a series said "No episodes yet" when its subtitles had been translated before (no job, so no unit).
    `UnitService.adopt_catalog_episodes` now makes a unit for every episode the catalog lists, with the source subtitle it
    picks, whenever the Context data is read (idempotent; `source_languages` is wired by `worker.py`).
  - An episode whose target subtitle was made elsewhere (`external`) now has **Retranslate** (through Estimate; the old file
    is kept as a version first) instead of a bare View link.
  - Settings → Connections: a stored key now shows in its box (`••••8a56 · type to replace`) and a key that works has a check
    beside its name instead of the word "ok".
- **P14: proposals from story facts.**
  - New `subcore.suggest` (pure): from the facts of the episodes in story order it finds the pairs whose relationship the facts
    show (one `address_rule` candidate per stretch of the story, with `from`/`until` at the cue where it turned, and the cue,
    its timecode and its text as evidence), the proper names in two or more episodes that the glossary lacks (`term`) and the
    characters in two or more episodes (`character` with a card). One cheap call per kind turns them into the target
    language's forms; an unusable answer costs only that kind. Timecodes and cue numbers are never sent to the model.
  - New `subserver/proposals.py` (`FactsProposer`): gathers the facts, source cues, glossary and what the inbox holds, and hands
    `Proposal`s to `SuggestionService` (`source` `facts` or `memory`); what the inbox has in any status is not asked about
    again, so a rejected proposal is not paid for twice. It runs after a job extracted facts (published first, errors swallowed:
    it never fails or loses a job) and on request: `POST /api/suggestions/generate` (`estimate_only` for the call count).
  - Setting `suggest_from_facts` (default on). Facts give no research sources, so `auto_accept_terms` never applies them.
  - The call record of these calls has prompt version `suggest-s1` (`s2` after the follow-ups above). `StoryMemory.plan` reports which units it extracted.
- **P13: suggestions and the Review inbox.**
  - New table `suggestions` (migration 13: `source`, `fingerprint`, `UNIQUE(series_id, target_lang, fingerprint)`) and
    `SuggestionService` (`subserver/suggestions.py`): `propose` (skips what waits, was decided or the glossary already says),
    `accept` (optionally after an edit), `reject`, `undo`, and `bulk` for one series with the confirmed count. Accepting writes
    the glossary in the database (a character with its voice writes the card in the same transaction) and counts the
    translations it flags stale with the number the Glossary page uses; nothing is retranslated. A rejected suggestion is not
    proposed again; every `source` (`facts`, `memory`, `feedback`, `research`) goes through the same code.
  - API: `GET /api/suggestions`, `GET /api/suggestions/summary`, `POST /api/suggestions/{id}/accept|reject|undo`,
    `POST /api/suggestions/bulk` (all with `dry_run` where they write). See `docs/API.md`.
  - Settings: `auto_accept_terms` (on; a term is applied only when two independent sources agree), `auto_accept_address_rules`
    and `auto_accept_characters` (off). An applied suggestion shows in the history marked *Auto* and can be undone.
  - **Bootstrap of `auto_request`** (`bootstrap.py`, setting `auto_request_bootstrap`, default 2): a series with nothing approved
    yet gets only its first episodes from the policy; the rest stay Missing with the reason *Waiting for glossary review* until
    the suggestions are reviewed or the admin presses **Continue** (`PUT /api/catalog/series/{id}/bootstrap`). The admin's own
    requests are never held. Targets carry `reason`, the series page `series.bootstrap`.
  - Console: **Review** page (`#/review`, grouped by series: evidence with cue and timecode, the live count of translations
    accepting would flag stale, Accept · Edit · Reject, Accept all in series with the number and the count before it, History
    with Undo), a nav entry with a badge of the pending ones (hidden until the machine has proposed something), the
    Continue notice on the series page, and the three `auto_accept_*` switches and `auto_request_bootstrap` in Settings.
- **Code review of P12b: fixes, and the default target language is now Vietnamese.**
  - Defaults: `DEFAULT_TARGET_LANGUAGES` is `vi` (Vietnamese) instead of `zh`, and so are the "no target on the job" fallbacks
    (`target_output_path`, the queue and the translation attempt) and the legacy `GST_TARGET_LANGUAGE` default. A worker that
    already has target languages saved keeps them; Vietnamese is also in the bundled language list used when Bazarr cannot be read.
  - Corrections: switching the kind (Note, Cue edit, …) clears what was typed, so a note can no longer land as a cue's new text.
  - Subtitles: the page starts again when the target language changes; Prev/Next in the cue sheet keep a half-written line.
  - Style form: the live impact is debounced on stable text (it used to re-render every 400 ms for as long as it was open).
  - Settings: a save starts its group again from what the worker stored (a blank path row or a trailing space is gone) and
    forgets the kept draft; a series with no target language says so instead of spinning in Glossary, Characters and Style.
  - **Characters are saved atomically**: `PUT /api/series/{id}/characters` (and the movie form) writes the Name (glossary) and
    the Voice (card), or deletes the card with the Name rewritten, in one transaction after validating both.
  - `PUT /api/units/{id}/style` no longer guesses `vi` when there is no `lang` and no translation: it asks for `lang`.
  - `GET /api/queue` resolves the titles of every job in one query (it used to read two rows per unit on every poll).
  - Origin check: it understands a proxy that rewrites `Host` (`X-Forwarded-Host`), and with `CONSOLE_COOKIE_SAMESITE=none`,
    where it is the only CSRF guard, a write with no `Origin` must say `Sec-Fetch-Site: same-origin`.
  - Removed the leftover `Debug.test.tsx` and the unused `Placeholder` page.
- **The console is now the React app; the old vanilla-JS console is removed (P12b).** The Docker image serves the build of
  `apps/web` as `/app/static` (it no longer carries `apps/server/static/`, nor a `static-next` copy). `login.html` moved to
  `apps/web/public/` and stays the one self-contained page served without a session; a test now walks a build-shaped folder
  file by file and checks every other file answers `302`/`401` without one. Removed with the old pages: `GET /api/wanted`,
  `GET /api/scan`, `POST /api/enqueue-scan` and the `scan_limit` setting (an old backup that still holds it restores, the key
  is ignored), plus the code only they used (`list_wanted_items`, `scan_source_subtitles`, `ConsoleActions.enqueue_found`).
  `scripts/start-local.ps1` runs the build in `apps/web/dist` (it was still pointing at `apps/worker`).
- **Console in an iframe of another site: `CONSOLE_COOKIE_SAMESITE`.** The session cookie stays `SameSite=Strict` by default,
  which works while Organizr and the console share a site. With `CONSOLE_COOKIE_SAMESITE=none` it is `SameSite=None; Secure`
  behind HTTPS (a proxy that sends `X-Forwarded-Proto: https`) and `SameSite=Lax` over plain HTTP, where a browser would
  drop `None`. The login, the sliding refresh, the sign-out and a password change all set it the same way. The `Origin`
  check on writes is then the only CSRF guard; a test shows a write from another site is still refused.
- **P12b: Backups and Logs in `apps/web`** (`#/backups`, `#/logs`, reached from Settings → Maintenance). Backups: **Create
  backup** (keys are left out unless "Include keys" is ticked), **Import backup…** from a zip (a question first, the file is
  sent as it is, and the answer says the settings you had are kept in the `pre-import` backup), and the list with a download
  link the server serves. Logs: the tail of the worker's log, filtered by level (this level and worse) and by a search of the
  line and its trace, refreshed every ten seconds, with **Clear logs** behind a confirmation. With these every screen of the
  P12b order exists in `apps/web`.
- **P12b: Settings in `apps/web`** (`#/settings`). Seven folding groups (Connections and Translation open), each with its own
  Save and *Unsaved changes*; a Save sends only the keys of its group and the page shows what the worker answered. Fields
  follow the types and limits of UX Appendix B: a number below its minimum is refused before it is sent, the two numbers the
  worker keeps as text stay text, `log_level` and `log_prompt_bodies` are choices, models come from the provider's list (Strong,
  Research, Memory and Summarize can be emptied), the quota's midnight is a time zone. **Connections:** Bazarr's address, five
  keys (last four characters and status; paste a new one, or **Test** the stored or the typed one), Gemini or
  OpenAI-compatible with its Base URL. **Translation** lists the source and target languages (add from Bazarr's list; one of
  each stays ticked); **Library** has the media roots; **Maintenance** has **Clean up now** (a preview, then Confirm) and the
  way to Backups and Logs; **Security** changes the password. A half-filled group is kept in `sessionStorage` while the
  person signs in again (never a typed key) and forgotten once it is saved or put back by hand.
- **P12b: Activity in `apps/web`** (`#/activity`). Providers (state, usable, failures, reason, until), Model layers (done and
  failed per model, escalated, and how many days back the counts reach), the catalog with **Sync now**, and the jobs in five
  tabs named **Requested · Running · Waiting · Failed · Done** with the real count on each (the list holds the latest 100 and
  says so). A job is named by its series, episode and language (an older one by its subtitle file) and links to its episode;
  a running job shows `translating 120/340`, a waiting one what it waits for (`quota`, `provider`, `context (needs S01E04)`,
  …) and when it tries again, a failed one the last line of its error. **Cancel** and **Stop** act at once; **Retry**,
  **Retry all failed** and **Request that episode** go through the price box; **Export job spec** is a server link plus Copy.
  Backend: each job of `GET /api/queue` carries `title` and `label`; `POST /api/queue/retry` takes `job_ids` or `all` to
  retry for real (`{ok, count, skipped}`); `POST /api/queue/request-prerequisites` takes `estimate_only`.
- **P12b: Context of a series in `apps/web`, and Story memory in its header.** The header of a series now has **Story memory**
  (Default / On / Off) and **Specials after** (`S02E05`, checked before it is sent), saved together with **Apply**, which
  appears only when one of them changed ("Existing translations are never redone"). The **Context** tab
  (`#/series/:id/context`) lists the episodes in story order with `Source ✓ · Facts ✗`, each linking to the episode's own
  Context tab, says how many have a source subtitle but no facts and offers **Extract facts (N episodes)** through a price box
  (N model calls with the memory model); one `POST /api/units/{id}/context/extract` from the last episode that lacks facts
  reads them all, and the box then says which episode was read, which failed and which had no source. It says when story
  memory is off for the series (its own switch, or the global one it follows). No API change.
- **P12b: Glossary and Characters in `apps/web`, and Movie Glossary.** The **Glossary** tab of a series
  (`#/series/:id/glossary`) edits Terms (source, target, Locked, note, From/Until episode) and Forms of address (A calls B, B
  calls A, From/Until) as cards; fields the form does not edit (aliases, the characters, `style`) are sent back as they were.
  "Saving flags N episodes stale." is counted live from a dry run and **Save** asks only when N > 0; a glossary the worker
  refuses shows the path it names (`terms[0].from: …`) and keeps Save off. Bottom sheets: **History** (Restore asks first),
  **Copy from another series** (Merge or Replace), **Import YAML** (paste or choose a file, live impact, a broken file is
  refused with its path, an empty text cannot be imported) and **Export YAML** (a server link plus **Copy YAML**; if the
  clipboard is blocked the text is selected instead). The **Characters** tab (`#/series/:id/characters`) shows one card per
  character: **Name** (an entry of the glossary's `characters`) and **Voice** (the character card), forms of address read only
  with a link to the glossary. Add/Edit writes both halves (two requests, the impact is the sum; a half is written only when it
  exists or was filled in), Delete removes the voice and then the name. A movie's **Movie Glossary →** link in the Unit header
  opens `#/unit/:id/glossary` (no From/Until, no Copy). Backend: `GET /api/series/{id}/glossary.yaml?lang=` and
  `GET /api/movies/{unit_id}/glossary.yaml?lang=` serve the saved glossary as a file download (`Content-Disposition`), so the
  console never needs a `blob:` link.
- **P12b: Compare in `apps/web`** (`#/unit/:id/compare/:version`). The current translation against a candidate, cue by cue,
  differing cues only by default ("48 of 342"), a "Pick variant" box on each, and a sticky bar ("Selected 12 from variant, 330 kept
  from current"). **Apply picked cues** records a verdict on every differing cue (picked: variant, the rest: current) and
  writes the picked ones as cue edits; **Use this version** takes the whole candidate and, for a variant, ticks "Also apply this
  variant's style to the series" by default, listing what the variant sets and counting the stale episodes from a dry run of
  `adopt` before anything is saved. A version that is no longer a candidate can only be looked at.
- **P12b: Style in `apps/web`, for a series, a movie and one episode.** One form (`StyleForm`) with every axis at **Inherit**
  ("Inherit · now Neutral", read from `effective`), Tone as free text, Dialect, Honorifics, Fast dialogue, the three limits and
  Notes behind **More**, and a Preset with the TMDB suggestion ("Apply Drama"). The line "Saving flags N episodes stale." is
  counted live from a dry run (debounced; "Checking…" meanwhile) and **Save** asks once, only when N > 0 ("Nothing is
  retranslated"). **Try 20 lines (≈ 1 call)** shows Source, Now and With this style (no Now column for a series nothing is
  translated in) and writes nothing; **Compare on a whole episode** asks the price of a variant job first and ends as a
  Candidate in History. The tab of a movie is its own style; the tab of an episode is its override
  ("Overrides the series style for this episode only", Clear episode override). Backend: `PUT /api/units/{id}/style` now takes
  `dry_run` and `lang` and answers the stale count for that episode.
- **P12b: episode and movie page in `apps/web`, Subtitles tab.** `#/unit/:id` has the shared header (code and title, state,
  `Missing units`, current version, model and time, a warning for a file changed outside the worker, **Remove output** behind a
  confirmation sheet), a target-language choice when there are several, and the tabs (a movie has no Context). Subtitles lists
  source and target cue by cue, 50 to a page, with search, **Jump to** a player time, the lock badge, and **Edit cue** in a
  bottom sheet (Prev/Next, Save locks the cue, Unlock, warnings after saving). **Corrections** adds a term, a form of address, a
  note or a cue edit (scope Episode, From here on or Whole series for the first two; a wider scope says how many translations
  it flags stale, nothing is retranslated) and lists and removes the episode's own. **Retranslate** takes the whole episode, a
  cue range or a time range, the corrections to attach, shows "Will overwrite N cues and keep M locked", and goes through the
  Estimate box (`estimate_only` on `POST /api/units/{id}/retranslate`) before it queues anything. **History** lists every
  version (Current and Candidate badges, variant label, range, model, tokens), with **Diff** (read only when asked), **Restore**
  and **Use this version** behind a confirmation sheet; Compare links to a page that is still a placeholder. **Context** shows
  the story memory the translation used, what a new one would get, "Changed" and the missing earlier episodes (read only).
  Only the episode's Style tab is still a placeholder. Back link
  goes to the episode's series, found from the catalog.
- **P12b: Series page, Episodes tab in `apps/web`.** Header with title, target language and Auto-request (saved at once);
  one row per episode with its label (`Missing · Waiting · quota`, `Translated · Stale`, …), the reason under it (resume time,
  error, `v2 · model · 2d ago`, "File changed outside the worker") and one button: Translate, Cancel, Stop, Retry, Request that
  episode, Open Connections, Retranslate, Improve, History, View, Translate again, Stop ignoring. Translate season, whole
  series and the ticked episodes all go through the Estimate box, Retry too (`/api/queue/retry` with `estimate_only`); Cancel,
  Stop and Ignore cost nothing and do not. Status chips follow `?status=` (the Home "View failed" link). Not yet: Restore (use
  History on the episode page, later), the Candidate badge, Memory and Specials after in the header (they come with Context).
  The API reads one more field: each target of `GET /api/catalog/series/{id}` carries `job_info` (job id, progress, resume time,
  error, the earlier episodes a context wait is for). Client: a 4xx answer is not retried.
- **P12b: Home in `apps/web`.** Search by title (ignores case and accents), the five chips, one next-action button per row
  (View failed, Translate missing or Improve), empty, no-match and error states, and Sync now. **Translate missing** goes
  through the shared Estimate box: it asks for the price first (`estimate_only`) and makes jobs only on Confirm. Routes are
  `#/library`, `#/series/:id/*` and `#/unit/:id/*` (the last two are placeholders). Still not served.
- **P12b: `apps/web`, the new console's frame (not served yet).** TypeScript, React 19, Vite, Mantine, React Router in hash
  mode, TanStack Query and Tabler icons, all bundled (fonts included, no CDN), with Vitest, ESLint and a lockfile
  (`npm ci`). The shell is there: Library, Activity and Settings in the nav (the screens are placeholders), the global
  banners (a refused key or unknown model, a catalog that Bazarr could not refresh with **Sync now**), the status strip
  and the blocking *Your session expired* overlay. The Dockerfile has a Node build stage and puts the result in
  `/app/static-next`; `/app/static` is still the old console and nothing serves the new one until its main path is done.
  `login.html` now sends a person back to the `#hash` they were on (only a fragment is accepted). CI has a Web job and
  Dependabot watches npm. The server also gives `.woff2` files their own content type.
- **P12b backend: cost before you spend, and "Use this version" keeps the style.** `estimate_only: true` now works on
  `POST /api/queue/retry` (one job, a list, or `all` for Retry All Failed), `POST /api/units/{id}/variant` and
  `POST /api/units/{id}/retranslate` (a range costs its own cues); the answer has the same `estimate` as a bulk request and
  nothing is queued, saved or called. `POST …/versions/{v}/adopt` (and `…/choose` with a whole-episode win) takes
  `apply_style` to keep the variant's preset and style as the series' (or the movie's) own in one request, and `dry_run` to
  count first how many other translations that would flag stale; nothing is retranslated.
- **P12b backend: a movie has its own glossary, style and character cards** (`/api/movies/{unit_id}/glossary`, `…/glossary/history`,
  `…/glossary/restore`, `…/style`, `…/style/preview`, `…/cards`, `…/cards/delete`; `docs/API.md`). They are the stored rows of
  owner `movies/<movie key>`, so nothing reaches a series, and the stale count is for the movie's one unit. Before this a movie
  could only get glossary terms through corrections.
- **P12b backend: `GET /api/catalog` adds `failed` and `ignored`** per series and for movies, per target language (for the
  Failed and Ignored chips of the new Home). They equal what the labels of the series page add up to. The `Failed` label is now
  read by (unit, language) instead of by the file-path key, so a request whose files were renamed (Sonarr) still shows its
  earlier failure. A failed retranslation already counted before (it shares the key of a normal job); a failed variant, which
  has its own kind, still does not.
- **P12: style profile, glossary in the database, trial of a style, variants (FR-18, ADR-14).** **Upgrade note:** glossaries
  moved from `series/<key>/glossary.<lang>.yaml` into `app.db`. At the first start the worker reads those files into the
  database once and leaves them where they are; **from then on editing a file changes nothing**: use the Glossary page
  (a form, with the YAML as an import/export tab) or copy `app.db` to back it up (console backups do not hold the database).
  Every save keeps what it replaced in a history with *Restore*, which replaces `backups/glossary/`; `retention_glossary_keep`
  now counts those rows and the cleanup no longer touches a leftover `backups/glossary/` folder. A glossary can be copied from
  another series (a copy, not a link). **Style** (new page per series, `#style/<series>/<lang>`): formality, tone, swearing,
  idioms, dialect, anime honorifics and subtitle limits (characters per second, line length, lines per cue), in layers that
  override each other field by field: the language (built in), a genre **preset** (sitcom, drama, anime, documentary, kids;
  yours to edit or clone; suggested from TMDB's genres), the series, an episode, and **character cards** (how a character talks
  and addresses others, catchphrases, sample lines; used in an episode whose dialogue names them). The glossary still beats
  every layer in the prompt. Changing a style, a preset in use or a card flags the translations made without it as stale and
  retranslates nothing; **Check** counts first. **Try this style** translates about twenty sample lines, or the cues you
  name, with the form as it stands (saved or not), next to what the episode has now, and writes nothing. **Compare on a whole
  episode** queues a `variant` job that keeps the episode translated with another style as a candidate; the Compare page shows both
  line by line, records which you prefer as `ab` quality signals (by style and prompt version), and can turn your picks into cue
  edits or adopt the whole candidate. **Example lines**: cues you corrected elsewhere in the series that look like the ones
  being translated are shown to the model, within `few_shot_budget_tokens` (600, 0 = off); they are in the bundle and its hash but
  not in the rules hash, so fixing one cue never marks a series stale. A glossary with more than `glossary_filter_threshold`
  (50) terms lists in each request only the terms its lines use; forms of address and character cards are never trimmed. A
  version made by retranslating a range now says the range (`params`) and is stamped with the rules of the whole episode, so only
  the other episodes stay stale. Bundle version 2 (style and voices; a version-1 bundle still runs) and prompt version `p12-1`: every
  translation made before is *not* flagged stale by the new prompt, but a new translation uses it. Schema 12 (`glossaries`,
  `glossary_history`, `style_profiles`, `character_cards`, `translations.params_json`). New endpoints: `GET|PUT /api/series/{id}/style`,
  `GET /api/series/{id}/style/suggestions`, `POST /api/series/{id}/style/preview`, `PUT /api/series/{id}/cards`,
  `POST /api/series/{id}/cards/delete`, `GET /api/style/presets` (+ `PUT`, `clone`, `delete`), `GET|PUT /api/units/{id}/style`,
  `POST /api/units/{id}/variant`, `GET /api/units/{id}/versions/{v}/compare`, `POST /api/units/{id}/versions/{v}/choose`,
  `GET /api/series/{id}/glossary/history`, `POST /api/series/{id}/glossary/restore|copy`; `GET|PUT /api/series/{id}/glossary` now
  carry a `doc` beside the `yaml`.
- **P11: bundle and declarative CLI (FR-21, ADR-16).** The worker gathers one bundle per translation (`subserver/gather.py`) and the engine runs only bundles. `subcore.bundle` is plain data with a `bundle_version` and a `bundle_hash`, and `render(bundle)` is the one place the prompt is built, so the worker and the CLI send the same bytes. Every job keeps the bundle of its latest attempt (schema 11: table `job_bundles`, swept with its job by every delete and by clean-up, so queue queries never read it), and **Export job spec** (`GET /api/jobs/{id}/spec`, a queue row action) downloads it. A key that reached the text (a pasted overview, say) is masked before the model, the call records and the spec see it, so the spec reproduces the run. Every translation call records its `bundle_hash` (NFR-12), and the job snapshot names it. The `subcore` CLI gained `bundle`, `render-prompt` (no provider is built), `validate` (exit 1 on review errors) and `compare` (two bundles, or one against a golden set: a table of numbers, no model judging). `translate` takes `--bundle`, writes a report JSON beside the output, and reads the API key from the flag, the environment or `--api-key-file`, in that order. Worker and CLI share the review (`translate/review.py`): count, tags, locked terms, line length, reading speed and untranslated cues. `subcore` imports neither the worker nor SQLite (test-enforced). Old bundles without the optional fields still run.
- **Structure rename (P0e).** No behaviour change. `apps/worker` is now `apps/server`, the Python package `gst_worker` is `subserver`, and the workspace member `llm-subtitle-worker` is `llm-subtitle-server`. The image keeps `/app/worker.py`, `/app/static` and all environment variables; only `/app/gst_worker` became `/app/subserver`, so a bind-mounted override of that folder (not a normal setup) needs the new path.
- **P10: Bazarr is read, not pushed (FR-14, FR-15.4-15.6, ADR-10).** **Upgrade note:** nothing is translated by
  itself any more. The worker now *pulls* the library from Bazarr's API (series, episodes, movies, their subtitles
  and the languages Bazarr lists as missing) every `catalog_sync_interval` seconds (300) and on **Sync now**, and
  keeps it as a cache; a read never creates a job. A read that fails, times out, comes back empty or lists more than
  `catalog_shrink_guard` percent (20) fewer items is set aside: the catalog stays as it was and Library says when it
  was last read, with the warning. Library now browses everything Bazarr lists and shows, for each language of each
  item, a state worked out on reading: Missing, Translated, Edited, External, Outside profile, with Removed, Stale,
  Requested, Running, Waiting (reason), Failed and Ignored. You request a translation of an item, a selection, a
  season or a series (`POST /api/jobs`, `mode` `fill` or `replace`); a request for more than one job shows an
  estimate (jobs, cues, model calls, what is left of `max_calls_per_day`, the time at the recent pace) and asks you
  to confirm, and asking again for the same item makes no second job, even after Sonarr renamed the files (an item
  is identified by Bazarr's id; a waiting job follows its files). **Ignore** says "do not translate this language
  of this item". **Auto-request** (`auto_request`, off by default; per series on/off on its Library page;
  `auto_request_daily_cap`) makes jobs by itself, after an accepted read, for what Bazarr lists as missing, except
  Ignored or Removed items, items with a job and anything outside `GST_ONLY_PATHS`; its jobs have origin `policy`
  and never bring back a subtitle you removed. If you relied on the Bazarr script translating everything, turn
  Auto-request on, for one series first. **Removed:** `gst_enqueue.sh` and Bazarr's post-processing command (see
  docs/BAZARR.md for taking it out), the `/bazarr-postprocess` mount, `GST_MAX_PENDING`, `admission_mode`, the
  `held` and `rejected` job states, the Queue → Held and Rejected tabs and `/api/queue/held|rejected|approve|
  reject|restore`. At the first start the old queue settles once, idempotently: `pending`, `deferred` and
  `processing` files become jobs, `done` and `failed` become history, **held** jobs are dropped (the item is Missing
  again) and **rejected** ones become Ignored; the old folders move to `queue.migrated/`. New endpoints:
  `GET /api/catalog`, `/api/catalog/status`, `/api/catalog/series/{id}`, `/api/catalog/movies`,
  `POST /api/catalog/sync`, `PUT /api/catalog/series/{id}/policy`, `POST /api/catalog/ignore|unignore`,
  `POST /api/jobs`. Schema 10 (`catalog_items`, `catalog_state`, `unit_decisions`, `series.auto_request`).
- **P9: file clean-up (FR-13).** The worker now deletes what it made for itself and no longer needs, once a day
  (with the backup check) and on **Clean up now** on the Backups page, which shows a preview and asks first. Four
  new settings, live at once, `0` switching a group off: `retention_done_days` (30; done, skipped and cancelled job
  rows), `retention_failed_days` (90), `retention_versions_keep` (5: the stored copies of older subtitle versions,
  keeping the current one, the first one and the newest N) and `retention_glossary_keep` (20 backups per series and
  language); leftover `.*.tmp` files older than a day in the queue and data folders always go. A version whose
  copy was deleted stays in History as **pruned**: it cannot be restored or compared, and restoring it answers
  `400` with the reason. Never touched: media folders (a leftover beside a subtitle is only listed), jobs that are
  not finished or held, rejected jobs, current versions, story memory, the database. `POST /api/cleanup` takes
  `{"dry_run": ...}` and previews unless it says `false`; a dry run and the real run after it report the same
  numbers. `model_layers` in `GET /api/status` now carries `window` (how far back finished jobs are kept). The
  summary is logged without names or subtitle text.
- **P8: jobs and versions in SQLite (FR-15, FR-17, ADR-11, ADR-12).** A translation job is now a row of the `jobs`
  table, not a JSON file. The worker claims one job atomically (`BEGIN IMMEDIATE`), orders them by class
  (interactive > retranslate > auto), round-robin per series, with aging, and skips jobs whose model cannot be
  called now. Leases with heartbeat recover a crashed job on the next start (`max_crashes`, then `failed` with
  reason `crashed`). A provider failure never fails a job: it waits with a reason (`quota`, `provider`, `context`,
  `settle`, `rate`) and the console shows it. A per-(provider, model) breaker opens after `breaker_threshold`
  failures in a row and rests 300, 900, 1800, 3600 s, with one trial call when the rest is over. A refused key
  (`AuthError`) or an unknown model parks the jobs until the setting changes. `max_calls_per_job` and
  `max_calls_per_day` cap the model calls. A provider's content refusal (`Blocked`, new in subcore) is a kind
  of `BadOutput` and fails the job with the reason after one escalation. The queue folders of 0.x are imported
  once into the table and moved to `queue.migrated/`; `gst_enqueue.sh` is unchanged and still drops its files
  into `pending/`, which the worker takes into the table each tick until P10. The console has a Stop button for a
  running job and a "Request earlier episodes" button for a job waiting on story facts.
  Versions (FR-16): a result that cannot go on disk safely (the file appeared while the job ran, the subtitle
  changed under a replace job, the source changed) is kept as a `candidate`, and "Use this version" publishes
  it. Deleting the subtitle from the console keeps a `removed` version (restorable by revert) and the episode
  is not requested again automatically. Publishing is announced before the rename and settled at start-up.
  A hand-edited file is kept once as an `external` version. Consecutive cue edits within
  `edit_coalesce_minutes` are one version. The Bazarr rescan after a change runs in the background with retries.
  Schema 9. ADR-12: the application's own SQLite is no longer behind ports (`AuthRepo`, `UsageLog`,
  `VersionRepo`, `MemoryRepo`, `CatalogRepo`, `SettingsRepo`, `TelemetryRepo` are gone); core code takes `Store`
  and its tests run on `Store(":memory:")`. A start-up check no longer turns a media share that is not mounted
  into removed subtitles. Not done yet: the Library label "Removed" (the flag is in
  the API, the console badge is not), and the CI run on GitHub.
- Fix: with `job_settle_seconds` at 0 a job no longer waits when its subtitle's modification time is a few
  milliseconds ahead of the clock (Windows rounds file times up).
- **P7: a second provider, `openai_compat` (FR-9.1-9.3, ADR-3).** The models can now run on any server that speaks
  the OpenAI chat completions API: OpenRouter, Ollama, LM Studio, vLLM, OpenAI. Set `llm_provider` to
  `openai_compat` and `llm_base_url` (for example `http://ollama:11434/v1`) in the settings (or `LLM_PROVIDER` and
  `LLM_BASE_URL`, used until something is saved); the change is live at once. The key is a stored key of provider
  `openai_compat` (field `openai_compat_api_key`, `POST /api/keys`, or the first-run seed `LLM_API_KEY`), tried in
  order like the Gemini keys, marked `invalid` when the server refuses it, and never logged; a server of your own
  needs none. **Test** on the key lists the server's models, and the model dropdown shows them. Set `gst_model`
  and `gst_fallback_model` to the server's own model names when you switch (the defaults are Gemini models).
  The adapter (`subcore.providers.openai_compat`, standard library only) streams, never follows redirects,
  and turns 401/403, 404, 402/`insufficient_quota`, 429, 5xx, timeouts and empty or non-JSON answers into the
  typed errors. A server that cannot do structured output is asked for JSON mode, then for JSON through the
  prompt alone, and every cue is still validated and repaired as with Gemini. New settings: `llm_provider`,
  `llm_base_url`, `llm_max_input_tokens`, `llm_max_output_tokens` (what the server's model allows),
  `summarize_model` and `research_model` (FR-9.3: a model for each task, each falling back to `gst_model`).
  `subcore translate --provider openai_compat --base-url ... --model ...` tries it by hand. Gemini stays the
  default and nothing changes for it. Not done: choosing the provider per model, the Settings page for it (use
  `POST /api/settings` until the UI redesign), a trial against a real Ollama or OpenRouter.
- **P6: settings and API keys in the database (FR-20, ADR-13).** Settings and the Bazarr, TMDB and
  Gemini keys now live in `app.db` (schema 7: `settings`, `api_keys`) instead of `/state/config.json`, and a
  change is live at once, with no restart: the running worker adopts it when it is saved. A saved value beats
  the environment variable (`BAZARR_URL`, `GST_MODEL`), which beats the default; paths, the port and the
  console account stay in the environment and the console cannot write them. **On the first start** the old
  `config.json` is imported once (a value already stored is kept, the removed `gst` options are left out) and
  the keys of that file, or else of `GEMINI_API_KEY*`, `TMDB_API_KEY` and `BAZARR_API_KEY`, become stored keys,
  once: changing the variables later changes nothing, so the keys in `.env` are only a first-run seed. The
  old file is left in place and no longer read. Keys have a label, a status (`ok`, `invalid`, `exhausted`) and
  a last-used time; `GET/POST /api/keys`, `PUT /api/keys/{id}`, `POST /api/keys/{id}/test` and `/remove` manage
  them, and the API returns only the last four characters of a key (nothing for a key under 12 characters).
  A Gemini key the provider refuses (`AuthError`, now also recognised from Google's 400
  `API_KEY_INVALID`) is marked `invalid`, passed over (the second key takes over), and Settings and the
  dashboard warn; pasting a new key, or **Test** on one that works, reopens it and the next call uses it
  (until P8, a job that met the refusal still fails and is retried by hand). A model the provider does not
  know (`ModelNotFound`, HTTP 404) is a typed error and a warning on Settings, not a key problem. **Backups no
  longer hold any API key** (nor the console account): the zip carries the saved settings; "Include the API
  keys" on the Backups page (`{"include_keys": true}`) adds `config/api_keys.json` for a manual backup, with a
  warning; scheduled backups never do; an import never restores the console account. The database file is
  created with mode `0600`. New `subcore.providers.ModelNotFound`. `/api/settings` gains `*_last4`, `*_status`
  and `key_warnings`. No change to the queue format or `gst_enqueue.sh`.
- **P5: event log and measurement (FR-19, NFR-11).** The worker now leaves a trace of what it decides
  and what it asks the model, in the database (schema 6) and in files, so "why did this episode not
  run?" has an answer and later changes to prompts, models or styles can be measured. (1) **Events**:
  every decision (skip with its reason, claim, model chosen, escalation, deferral, quota pause, publish,
  version, revert, cue edit, settings saved) is one row with the job or unit and a sentence of reason,
  also written to `worker.log` as one JSON line; `GET /api/events` reads them. (2) **Call records**:
  `llm_calls` also keeps the prompt version, glossary hash, call kind (translate, repair, split), part,
  HTTP status, finish reason, attempt number, cues repaired and an estimated cost. (3) **Quality signals**:
  a cue edit (before and after), a revert, a retranslation request, and every problem the validator found
  in a reply, repaired or not. (4) **Bodies**: the prompt and answer of each call go to
  `logs/llm/<day>.<n>.jsonl` (gzipped once closed) under `log_prompt_bodies` (`all`, `sample`, `errors`,
  `off`), cut to `log_body_max_bytes`, and bounded by `log_max_mb` and `log_retention_days`; the index in
  the database says "rotated" once a file is gone. Settings has a new *Logging and measurement* card;
  `log_level` takes effect when saved. Keys, passwords, cookies and `Authorization` headers are removed
  from the log, events, bodies and job error files by one shared filter. Recording is best effort on its own
  thread: a full disk or a locked database drops the record and never fails or delays a job. `subcore`'s
  `CallLog` gained the call kind, part, attempt, HTTP status, finish reason and the request and answer;
  `TranslationResult.issues` lists the validator's findings. No change to the queue format,
  `gst_enqueue.sh` or job behaviour.
- **Roadmap renumbered in execution order (docs only).** `PLAN.md` now lists the unfinished phases as
  one linear sequence, P5 to P16 (logging, settings and keys in the database, the `openai_compat`
  provider, jobs and versions in SQLite, file cleanup, Bazarr catalog pull, bundle and CLI, style
  profile, suggestions and the Review inbox, suggestions from facts, Insights, research). File cleanup
  (FR-13) moved out of P0d into its own phase, P9. `docs/design/SPEC.md` and `ARCHITECTURE.md` are v0.11:
  one `suggestions` table and one Review inbox for every source of suggestions, research kept as a
  required v1 feature but built last, and new acceptance criteria 21 to 23. No code changed.
- **Fixes from the first real Bazarr trial.** A translated subtitle was written with mode 0600 (the
  private mode of the temporary file), so Bazarr and media servers running as another user could not
  read it; it now keeps the mode of the file it replaces, or 0644, and a worker running as root gives it
  the owner of the folder. The Bazarr rescan after a translation now waits up to 180 s (Bazarr answers only
  after scanning the whole series: 31 s for 150 episodes, which outlasted the 20 s default and timed out on
  all ten jobs of the second trial); a rescan that still fails no longer fails a job whose subtitle is
  already written, and is logged as a warning.
- **P0d part 2: hold mode and job approval (FR-12).** New setting `admission_mode`
  (`auto`, the default, behaves as before; `hold`). In `hold`, the worker sets the jobs the
  Bazarr script queues aside as *held*: no model call, no quota. Queue → Held (sidebar badge,
  grouped by series, works on a phone) approves one job, the selected ones, a series or all, or
  rejects them; a rejected job is remembered so the script and scans do not queue it again, and can
  be restored. Approved jobs still skip a language that appeared meanwhile. Jobs made in the console
  are never held, and switching the mode does not move jobs already waiting or held. New API:
  `GET /api/queue/held`, `GET /api/queue/rejected`, `POST /api/queue/approve|reject|restore`;
  `/api/queue` gains `held` and `rejected`. `gst_enqueue.sh` and the job file format are unchanged
  (jobs written by the worker get an `admission` field).
- **P0d part 1 (in progress): worker ports.** Internal refactor, no behaviour change: the
  media manager port (`MediaLibrary`) now also answers "is the target still missing" and
  runs the Bazarr rescan, and a new `Metadata` port (TMDB descriptions) is passed into
  `process_job` from the composition root. Settings changed in the console now reach the
  Bazarr rescan after a subtitle edit too (before, that rescan used the URL and key the
  worker started with). Queue format, `gst_enqueue.sh`, schema and HTTP API unchanged.
  The HTTP handler moved from `worker.py` to `gst_worker/web.py` and the settings loader to
  `gst_worker/settings.py` (both still importable from `worker`); enqueueing a picked subtitle
  or a scan result is now a use case in `ConsoleActions`.
- **P0c: console login form.** Browsers now sign in at `/login` (cookie session,
  Sign out in the sidebar); Basic Auth keeps working for scripts. The account is
  created from `CONSOLE_USER`/`CONSOLE_PASSWORD` on the first run and stored as a
  scrypt hash (schema 4, table `auth`); from then on the stored account wins and the
  password is changed in Settings (this signs out every other session).
  `CONSOLE_PASSWORD_RESET=1` overwrites it after a forgotten password. Five wrong
  logins lock an address for five minutes. Sessions are signed cookies (secret in
  `app.db`, schema 5) that survive a restart and end on a password change or
  reset. **Upgrade note:** changing `CONSOLE_PASSWORD` and restarting no longer
  changes the password.
- **P4: story memory (off by default).** Before an episode is translated the worker
  can read the source subtitles of the episodes before it and tell the model who the
  characters are, how each pair stands to each other and what happened lately, so
  forms of address follow the story even when Bazarr delivers a season pack out of
  order. Facts come from source subtitles only (never from translations), are kept
  per subtitle hash, and an episode never sees the facts of a later one: episode 6
  translated first still knows episodes 1-5, episode 1 translated afterwards knows
  nothing of 2-6. When an earlier episode has no subtitle yet the job waits
  (`memory_gap_wait_seconds`, default 30 minutes, re-checked every 5), then
  translates marked `incomplete` and names the missing episodes; when facts of an
  earlier episode change or the missing episode arrives, the later translations are
  flagged `stale` (never retranslated automatically). New **Context** tab on the
  Episode page (what the translation used, what a new one would get, a per-series
  On/Off switch, where specials sit in the story, "Read facts now"), a **Story
  memory** card in Settings (`memory_enabled`, `memory_gap_wait_seconds`,
  `memory_model`, `memory_recent_episodes`, `memory_budget_tokens`), and
  `GET /api/units/{id}/context`, `POST /api/units/{id}/context/extract`,
  `GET/PUT /api/series/{id}/memory`. `uv run subcore memory ep01.srt ep02.srt ...`
  prints the extracted facts and the running relationship state with timecodes, to
  judge extraction quality on a series you know before switching memory on. The
  Checked against Gemini on six episodes each of three real series: the extraction
  prompt now says a fiancé or spouse is `romantic` (it called them `family`) and
  names the exact relationship ("mother and son", "son-in-law and father-in-law")
  because `family` alone cannot tell a parent from a sibling; names like "Ted" and
  "Ted Mosby" are merged into one character when that is unambiguous, but two
  characters of one episode never are; a doubtful reading does not overturn a clear
  one; and the command retries a busy model instead of stopping. The
  database moves to schema 3 (new `facts`, `summaries_cache`, `context_snapshots`
  tables); older databases upgrade in place.
- **Two model layers, light by default.** The default model is now
  `gemini-3.1-flash-lite` and the *strong model* (setting `gst_fallback_model`,
  default `gemini-3.5-flash`) only takes a job the default cannot finish: output
  that stays invalid after repair and splitting now moves the job to the strong
  model once (before, it failed at once); an outage or a spent daily quota still
  hands the job over as before. A job that was escalated records
  `escalated_from` and `escalation_reason`; `/api/status` has `model_layers`
  (finished jobs per model, and how many escalated jobs the strong model rescued)
  so the split can be judged and dropped if it does not pay (clear the strong
  model in Settings to run one model). Existing `config.json` files keep the
  models they already saved.
- **Translate only what Bazarr still misses, and never the whole library.**
  A target language now counts as present when *any* sibling subtitle of that
  video is in it (`Name.vi.hi.srt`, `Name.vi.ass`, ...; a forced-only track does
  not), not only the exact file the worker would write; this applies to the
  Bazarr script, console enqueue, the media scan and the worker. Before a job
  spends a model call the worker asks Bazarr whether the language is still in the
  item's `missing_subtitles`; if Bazarr says it is not, the job ends as
  `skipped-not-wanted` (if Bazarr cannot answer, the files decide). New guards for
  trying the worker against a real Bazarr, read by the worker and by
  `gst_enqueue.sh` (set them in both containers): `GST_ONLY_PATHS` (comma
  separated folders; nothing outside them is queued or translated) and
  `GST_MAX_PENDING` (most jobs waiting or running at once; `0` is no cap).
  Explicit retranslations are not affected.
- **P3: Library, Episode and Glossary pages in the console.** The worker now knows
  which series, episode or movie each job is (Bazarr ids, falling back to the file
  name) and lists them under **Library** with a status per target language:
  `current`, `stale` (the glossary or the episode's corrections changed after the
  translation was made; only flagged, never retranslated automatically),
  `incomplete`, `untranslated`. The **Episode** page shows source and translation
  side by side, jumps to a player time (`00:23:10`) or searches both texts, and
  works on a phone. A cue can be corrected by hand (applied at once as a new
  version, no model call, then locked: later retranslations keep it byte for byte),
  or a rule can be added from it: `term`, `address` (forms of address) or `note`,
  scoped to this episode (stored in `app.db`), from this episode onward, or the
  whole series (both written to the series glossary YAML). **Retranslate** redoes
  the whole episode, a cue range or a time range (the whole source is still sent as
  context, only the range is requested), ahead of automatic jobs, with the rules
  you choose. **History** lists every version with a cue-level diff and one-click
  restore. **Glossary** edits a series' YAML with validation, an atomic write, a
  backup of the previous file and a count of translations a save would make stale.
  New endpoints are in `docs/API.md`; glossary terms accept `from`/`until`.
  The worker reads `DATA_DIR/series/<key>/glossary.<lang>.yaml` for every job.
  **Upgrade notes:** `app.db` migrates to schema 2 on start (adds series, units,
  corrections; existing versions are kept but only appear in Library once their
  episode is translated again). A glossary file that is not valid YAML now stops
  the job with the reason instead of translating without it.
- Settings: removed the options that have had no effect since P2 (`gst_batch_size`,
  `gst_retry_batch_size`, `gst_skip_upgrade`, `gst_quiet`, `gst_progress_log`,
  `gst_thoughts_log`, `gst_token_report`, `gst_top_p`, `gst_top_k`,
  `gst_thinking_level`, `gst_no_streaming`, `gst_context_size`). Saving settings
  drops them from `config.json`. The nav item "Library scan" is now "Media scan".
- **P2: the worker now translates in-process with `subcore` instead of the `gst`
  CLI.** `gemini-srt-translator` is no longer a dependency. Provider errors are
  typed (daily quota, rate limit/overload, rejected key) rather than parsed from
  CLI output. Calls are paced per API key (`LLM_RPM`, `LLM_TPM`, `LLM_RPD`;
  default 10 RPM unless paid quota is enabled), `429`/`503` retry with backoff,
  jitter and `retry-after`, a second API key takes over when the first is spent,
  and a job has a 30 minute watchdog (`JOB_TIMEOUT_SECONDS`).
  **Upgrade notes:** a failed translation now restarts from the beginning (no
  `.partial`/`.progress` resume). The Settings options `gst_batch_size`,
  `gst_retry_batch_size`, `gst_top_p`, `gst_top_k`, `gst_thinking_level`,
  `gst_context_size` and the logging/streaming switches no longer have any effect.
- New SQLite store `app.db` (in `DATA_DIR`, default the state volume) records
  every published subtitle version and every model call. A result is reused
  without a model call when the source, model, temperature and description are
  unchanged. Every version has a copy in `backups/subtitles/`; a retranslate keeps
  hand-edited files as backups first and a revert restores any version exactly.
  Automatic jobs still never overwrite an existing target.
- Removed `scripts/update_upstream.py`; Dependabot now watches `google-genai`.

# 2026-11-12
- `subcore` now detects a model that attaches translations to the wrong cue
  number (seen with `gemini-3.1-flash-lite`: all ids present, text shifted by
  2–4 cues for hundreds of cues). Digit/name anchors and a sliding length
  profile flag the shifted region, which is re-requested through the normal
  repair rounds; a drift that survives them only adds a warning.
- `subcore` default Gemini model is `gemini-3.5-flash` (`gemini-2.5-flash` is
  closed to new API users).

# 2026-11-11
- Added mandatory HTTP Basic Auth for the web console and API (P0b, NFR-5).
  Set `CONSOLE_USER` and `CONSOLE_PASSWORD`; requests without matching
  credentials get `401`, and with credentials unset the console answers `503`
  with instructions while the queue worker keeps running. `CONSOLE_AUTH=off`
  opts out (warning logged at start). **Upgrade note:** existing deployments
  must add the two variables or the console stays locked.
- Added the `subcore` engine (P1, library + CLI only; the worker still runs `gst`):
  SRT parsing/validation/atomic write, a typed-error provider layer (Gemini via
  google-genai, plus a network-free fake), a translator that plans parts at
  silences, sends `{i, text}` only (never timecodes), and repairs just the
  invalid cues (2 rounds, then split), and YAML glossaries with locked terms and
  timed address rules. `subcore translate file.srt --glossary g.yaml` translates
  by hand. NOTICE now carries the MIT attribution for the prompt rules adapted
  from gemini-srt-translator.
- Converted the repository to a uv workspace (P0, no behavior change): the
  worker moved to `apps/worker/` (`llm-subtitle-worker`), a new `subcore`
  engine skeleton lives in `packages/subcore/`. The Docker image installs only
  the worker and keeps the `/app/worker.py`, `/app/gst_worker`, `/app/static`
  runtime layout. CI runs each member's tests separately.
- Fork housekeeping: the default image is now
  `ghcr.io/tamvcspk/llm-subtitle-translator:latest` (compose, `.env.example`,
  README, configuration docs); Dependabot PRs are assigned to the fork owner.

# 2026-09-07
- Centralized queue lifecycle transitions, recovery, retry metadata, quota
  admission, and error-file cleanup in the queue module; the worker supplies
  the translation execution callback.
- Unified translator checkpoint and partial-output handling for execution and
  queue progress snapshots. Added lifecycle and producer-protocol coverage.
- Added log level and text filters, live refresh, follow-latest, collapsible
  error details, filtered download, and explicit current-log clearing.
- Centralized logging in `gst_worker/logs.py` with UTC timestamps, bounded
  reads, rotation, and structured log API responses.
- Removed obsolete single-language helpers and worker re-exports; tests now import
  domain modules directly. Removed legacy batch-profile migration and log API
  `lines` / local-timestamp compatibility. Explicit batch sizes are preserved.
- Removed array-form `targets.json` support; use the object format containing
  `source_languages` and `target_languages`.
- Added subtitle and language context, elapsed time, and readable retry times
  to worker job logs.

# 2026-08-17
- Classified Gemini daily quota and provider-unavailable failures instead of
  treating every `gst` exit 130 as a subtitle-content retry.
- Added deferred queue retries for `503` responses and a persisted 24-hour
  circuit breaker for daily quota exhaustion.
- Changed translation batches to two levels, `500` and `300`, while retaining
  `gemini-flash-latest` as the default model.

# 2026-07-23
- Fixed the dependency constraint test so compatible Dependabot 3.x update PRs
  do not fail CI when the minimum version changes.

# 2026-07-21
- Migrated dependency management from `requirements.txt` and pip to
  `pyproject.toml`, uv, and a reproducible `uv.lock`.
- Upgraded gemini-srt-translator to 3.6.1.
- Added a manual upstream dependency update script.
- Added daily Dependabot dependency update pull requests.
- Added CI checks for the locked environment, test suite, Python compilation,
  and the upstream `gst` CLI.

# 2026-07-01
- Upgraded gemini-srt-translator to 3.5.9 for improved upstream FFmpeg handling
  and correct interrupted-translation exit codes.

# 2026-06-24
- Upgraded gemini-srt-translator to 3.5.8 for upstream package upgrade fixes.

# 2026-06-23
- Added the Docker sidecar worker and Bazarr post-processing enqueue script.
- Added the web console for status, wanted items, local scans, queue, settings,
  logs, backups, and connection tests.
- Added multi-source and multi-target language support using Bazarr's language
  API.
- Added scheduled backups every 7 days with 30-day retention.
- Added secret masking and connection tests for Bazarr, Gemini, and TMDB.
- Added the Gemini model selector and gemini-srt-translator CLI settings.
- Added gemini-srt-translator 3.5.7 token report support.
- Added recommended translation tuning defaults and a configurable 10-minute
  queue settle window.
- Added optional TMDB translation context and Bazarr scan refreshes.
- Added the optional FFmpeg Docker build flag; FFmpeg is disabled by default
  because Bazarr performs subtitle extraction.
- Added project documentation, MIT license, contribution guide, and security
  notes.
- Split backend helpers into modules for config, subtitle paths, queue, Bazarr
  API, TMDB descriptions, translation execution, backups, and HTTP handling.
- Removed the unused Token Stats setting from the web console and translation
  command.
- Fixed the Docker web port mapping to consistently use `6789:6789`.

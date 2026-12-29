"""The schema of the application's own SQLite, one script per version (``PRAGMA user_version``).

Version 1 is the baseline: nothing was released before it, so it creates the whole schema at once. From the first release on,
append a script and never edit one that shipped.
"""

from __future__ import annotations

MIGRATIONS: tuple[str, ...] = (
    """
    -- Every version of every subtitle the app published (FR-16). trigger: auto | retranslate | revert | external,
    -- origin: machine | edit | revert | external | import, status: current | superseded | candidate | removed | pruned.
    -- ``publishing`` = 1 is set before the file is renamed into place, so a crash in between is settled at start-up.
    CREATE TABLE translations (
        id INTEGER PRIMARY KEY,
        output_path TEXT NOT NULL,
        source_path TEXT NOT NULL DEFAULT '',
        source_sha256 TEXT NOT NULL DEFAULT '',
        target_lang TEXT NOT NULL DEFAULT '',
        version INTEGER NOT NULL,
        stored_path TEXT NOT NULL,
        sha256 TEXT NOT NULL,
        context_hash TEXT NOT NULL DEFAULT '',
        trigger TEXT NOT NULL,
        parent_version INTEGER,
        status TEXT NOT NULL,
        model TEXT NOT NULL DEFAULT '',
        tokens_in INTEGER NOT NULL DEFAULT 0,
        tokens_out INTEGER NOT NULL DEFAULT 0,
        created_at REAL NOT NULL,
        unit_id INTEGER,
        glossary_hash TEXT NOT NULL DEFAULT '',
        context_complete INTEGER NOT NULL DEFAULT 1,
        memory_hash TEXT NOT NULL DEFAULT '',
        missing_units_json TEXT NOT NULL DEFAULT '[]',
        origin TEXT NOT NULL DEFAULT '',
        publishing INTEGER NOT NULL DEFAULT 0,
        edited_at REAL NOT NULL DEFAULT 0,
        job_id TEXT NOT NULL DEFAULT '',
        params_json TEXT NOT NULL DEFAULT '{}',
        UNIQUE (output_path, version)
    );
    CREATE INDEX translations_cache ON translations (source_sha256, target_lang, context_hash);
    CREATE INDEX translations_unit ON translations (unit_id);
    CREATE UNIQUE INDEX translations_one_current ON translations (output_path) WHERE status = 'current';
    -- One row per model call (FR-19.5, ADR-15).
    CREATE TABLE llm_calls (
        id INTEGER PRIMARY KEY,
        job_id TEXT NOT NULL DEFAULT '',
        provider TEXT NOT NULL,
        model TEXT NOT NULL,
        task TEXT NOT NULL,
        tokens_in INTEGER NOT NULL,
        tokens_out INTEGER NOT NULL,
        latency_ms INTEGER NOT NULL,
        outcome TEXT NOT NULL,
        at REAL NOT NULL,
        kind TEXT NOT NULL DEFAULT '',
        prompt_version TEXT NOT NULL DEFAULT '',
        bundle_hash TEXT NOT NULL DEFAULT '',
        style_hash TEXT NOT NULL DEFAULT '',
        glossary_hash TEXT NOT NULL DEFAULT '',
        batch INTEGER NOT NULL DEFAULT 0,
        http_status INTEGER,
        finish_reason TEXT NOT NULL DEFAULT '',
        retries INTEGER NOT NULL DEFAULT 0,
        repairs INTEGER NOT NULL DEFAULT 0,
        cost_est REAL NOT NULL DEFAULT 0,
        series_id INTEGER
    );
    CREATE INDEX llm_calls_at ON llm_calls (at);
    CREATE INDEX llm_calls_job ON llm_calls (job_id);
    CREATE INDEX llm_calls_series ON llm_calls (series_id, task);
    -- The library (P3). memory: '' (follow the global setting) | on | off, stale_policy: flag | ignore.
    CREATE TABLE series (
        id INTEGER PRIMARY KEY,
        key TEXT NOT NULL UNIQUE,
        title TEXT NOT NULL DEFAULT '',
        bazarr_id TEXT NOT NULL DEFAULT '',
        stale_policy TEXT NOT NULL DEFAULT 'flag',
        created_at REAL NOT NULL,
        memory TEXT NOT NULL DEFAULT '',
        specials_after TEXT NOT NULL DEFAULT '',
        auto_request TEXT NOT NULL DEFAULT '',
        bootstrap_released INTEGER NOT NULL DEFAULT 0
    );
    CREATE TABLE units (
        id INTEGER PRIMARY KEY,
        series_id INTEGER REFERENCES series(id),
        movie_key TEXT,
        season INTEGER,
        episode INTEGER,
        title TEXT NOT NULL DEFAULT '',
        media_type TEXT NOT NULL DEFAULT '',
        bazarr_id TEXT NOT NULL DEFAULT '',
        video_path TEXT NOT NULL DEFAULT '',
        source_path TEXT NOT NULL DEFAULT '',
        source_code TEXT NOT NULL DEFAULT '',
        source_language TEXT NOT NULL DEFAULT '',
        created_at REAL NOT NULL,
        updated_at REAL NOT NULL
    );
    CREATE UNIQUE INDEX units_episode ON units (series_id, season, episode) WHERE series_id IS NOT NULL;
    CREATE UNIQUE INDEX units_movie ON units (movie_key) WHERE movie_key IS NOT NULL;
    CREATE TABLE unit_outputs (
        unit_id INTEGER NOT NULL REFERENCES units(id),
        target_lang TEXT NOT NULL,
        target_language TEXT NOT NULL DEFAULT '',
        output_path TEXT NOT NULL,
        PRIMARY KEY (unit_id, target_lang)
    );
    -- kind: term | address | note | cue_edit (scope: the episode only).
    CREATE TABLE corrections (
        id INTEGER PRIMARY KEY,
        unit_id INTEGER NOT NULL REFERENCES units(id),
        target_lang TEXT NOT NULL,
        kind TEXT NOT NULL,
        payload_json TEXT NOT NULL,
        created_at REAL NOT NULL,
        active INTEGER NOT NULL DEFAULT 1
    );
    CREATE INDEX corrections_unit ON corrections (unit_id, target_lang);
    -- Story memory (P4): immutable per (unit, source sha256, extraction prompt version).
    CREATE TABLE facts (
        id INTEGER PRIMARY KEY,
        unit_id INTEGER NOT NULL REFERENCES units(id),
        source_sha256 TEXT NOT NULL,
        prompt_version TEXT NOT NULL,
        model TEXT NOT NULL DEFAULT '',
        json TEXT NOT NULL,
        facts_hash TEXT NOT NULL,
        tokens_in INTEGER NOT NULL DEFAULT 0,
        tokens_out INTEGER NOT NULL DEFAULT 0,
        created_at REAL NOT NULL,
        UNIQUE (unit_id, source_sha256, prompt_version)
    );
    CREATE TABLE summaries_cache (
        id INTEGER PRIMARY KEY,
        series_id INTEGER NOT NULL REFERENCES series(id),
        up_to_unit INTEGER NOT NULL,
        input_hash TEXT NOT NULL UNIQUE,
        text TEXT NOT NULL,
        created_at REAL NOT NULL
    );
    CREATE TABLE context_snapshots (
        memory_hash TEXT PRIMARY KEY,
        sections_json TEXT NOT NULL,
        created_at REAL NOT NULL
    );
    -- The single console account, password_hash is "scrypt$N$r$p$salt$hash". session_secret rotates when it is written.
    CREATE TABLE auth (
        id INTEGER PRIMARY KEY CHECK (id = 1),
        user TEXT NOT NULL,
        password_hash TEXT NOT NULL,
        updated_at REAL NOT NULL,
        session_secret TEXT NOT NULL DEFAULT ''
    );
    -- The event log, the quality signals and the index of kept prompt bodies (ADR-15).
    CREATE TABLE events (
        id INTEGER PRIMARY KEY,
        at REAL NOT NULL,
        level TEXT NOT NULL,
        kind TEXT NOT NULL,
        job_id TEXT NOT NULL DEFAULT '',
        unit_id INTEGER,
        reason TEXT NOT NULL DEFAULT '',
        data_json TEXT NOT NULL DEFAULT '{}'
    );
    CREATE INDEX events_job ON events (job_id, id);
    CREATE INDEX events_unit ON events (unit_id, id);
    CREATE INDEX events_kind ON events (kind, id);
    CREATE INDEX events_at ON events (at);
    CREATE TABLE llm_bodies (
        call_id INTEGER PRIMARY KEY REFERENCES llm_calls(id),
        file TEXT NOT NULL,
        byte_offset INTEGER NOT NULL,
        byte_length INTEGER NOT NULL,
        rotated INTEGER NOT NULL DEFAULT 0
    );
    CREATE INDEX llm_bodies_file ON llm_bodies (file);
    CREATE TABLE quality_signals (
        id INTEGER PRIMARY KEY,
        at REAL NOT NULL,
        kind TEXT NOT NULL,
        unit_id INTEGER,
        version INTEGER,
        cue INTEGER,
        before_text TEXT NOT NULL DEFAULT '',
        after_text TEXT NOT NULL DEFAULT '',
        meta_json TEXT NOT NULL DEFAULT '{}'
    );
    CREATE INDEX quality_signals_kind ON quality_signals (kind, id);
    CREATE INDEX quality_signals_unit ON quality_signals (unit_id, id);
    CREATE INDEX quality_signals_at ON quality_signals (at);
    -- Console settings and API keys (ADR-13). Setting keys that start with "_" belong to the worker.
    CREATE TABLE settings (
        key TEXT PRIMARY KEY,
        value_json TEXT NOT NULL,
        updated_at REAL NOT NULL
    );
    CREATE TABLE api_keys (
        id INTEGER PRIMARY KEY,
        provider TEXT NOT NULL,
        label TEXT NOT NULL DEFAULT '',
        value TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'ok',
        last_used_at REAL,
        updated_at REAL NOT NULL
    );
    CREATE INDEX api_keys_provider ON api_keys (provider, id);
    -- The one queue (ADR-11). ``key`` is what at most one open job may hold per ``kind``, ``lease_until`` is on the monotonic
    -- clock of the running process, prio: interactive 200, retranslate 100, auto 0, tier: '' or 'strong'.
    CREATE TABLE jobs (
        id INTEGER PRIMARY KEY,
        job_id TEXT NOT NULL UNIQUE,
        key TEXT NOT NULL,
        kind TEXT NOT NULL DEFAULT 'publish',
        mode TEXT NOT NULL DEFAULT 'fill',
        origin TEXT NOT NULL DEFAULT 'manual',
        prio INTEGER NOT NULL DEFAULT 0,
        state TEXT NOT NULL,
        wait_reason TEXT NOT NULL DEFAULT '',
        series_key TEXT NOT NULL DEFAULT '',
        unit_id INTEGER,
        target_lang TEXT NOT NULL DEFAULT '',
        tier TEXT NOT NULL DEFAULT '',
        not_before REAL NOT NULL DEFAULT 0,
        attempts INTEGER NOT NULL DEFAULT 0,
        lease_until REAL,
        cancel_requested INTEGER NOT NULL DEFAULT 0,
        base_version INTEGER,
        source_sha256 TEXT NOT NULL DEFAULT '',
        snapshot_json TEXT NOT NULL DEFAULT '{}',
        payload_json TEXT NOT NULL DEFAULT '{}',
        result TEXT NOT NULL DEFAULT '',
        error TEXT NOT NULL DEFAULT '',
        created_at REAL NOT NULL,
        updated_at REAL NOT NULL,
        started_at REAL,
        finished_at REAL
    );
    CREATE INDEX jobs_state ON jobs (state, not_before);
    CREATE INDEX jobs_series ON jobs (series_key, started_at);
    CREATE INDEX jobs_key ON jobs (key);
    CREATE UNIQUE INDEX jobs_open ON jobs (key, kind) WHERE state IN ('queued', 'running', 'waiting');
    CREATE INDEX jobs_unit ON jobs (unit_id, target_lang);
    -- model '*' is the provider as a whole (a refused key), state: closed | open | half_open | exhausted | invalid.
    CREATE TABLE provider_health (
        provider TEXT NOT NULL,
        model TEXT NOT NULL,
        state TEXT NOT NULL DEFAULT 'closed',
        failures INTEGER NOT NULL DEFAULT 0,
        level INTEGER NOT NULL DEFAULT 0,
        until REAL NOT NULL DEFAULT 0,
        reason TEXT NOT NULL DEFAULT '',
        updated_at REAL NOT NULL,
        PRIMARY KEY (provider, model)
    );
    -- The library as Bazarr lists it (ADR-10), identified by (kind, bazarr_id), never by a path.
    CREATE TABLE catalog_items (
        id INTEGER PRIMARY KEY,
        kind TEXT NOT NULL,
        bazarr_id TEXT NOT NULL,
        parent_id INTEGER,
        series_key TEXT NOT NULL DEFAULT '',
        season INTEGER,
        episode INTEGER,
        title TEXT NOT NULL DEFAULT '',
        video_path TEXT NOT NULL DEFAULT '',
        tvdb_id TEXT NOT NULL DEFAULT '',
        subtitles_json TEXT NOT NULL DEFAULT '[]',
        missing_json TEXT NOT NULL DEFAULT '[]',
        synced_at REAL NOT NULL,
        gone_at REAL,
        imdb_id TEXT NOT NULL DEFAULT '',
        UNIQUE (kind, bazarr_id)
    );
    CREATE INDEX catalog_parent ON catalog_items (parent_id);
    CREATE TABLE catalog_state (
        id INTEGER PRIMARY KEY CHECK (id = 1),
        synced_at REAL NOT NULL DEFAULT 0,
        attempted_at REAL NOT NULL DEFAULT 0,
        status TEXT NOT NULL DEFAULT '',
        warning TEXT NOT NULL DEFAULT '',
        items INTEGER NOT NULL DEFAULT 0
    );
    CREATE TABLE unit_decisions (
        unit_id INTEGER NOT NULL REFERENCES units(id),
        target_lang TEXT NOT NULL,
        decision TEXT NOT NULL,
        at REAL NOT NULL,
        PRIMARY KEY (unit_id, target_lang)
    );
    -- The bundle of a job's latest attempt (FR-21.2): its own table, because it is hundreds of KB.
    CREATE TABLE job_bundles (
        job_id TEXT PRIMARY KEY,
        bundle_hash TEXT NOT NULL,
        bundle_json TEXT NOT NULL
    );
    -- Glossaries, style profiles and character cards (ADR-14). An owner is (owner_kind, owner_key): a series or a movie.
    CREATE TABLE glossaries (
        id INTEGER PRIMARY KEY,
        owner_kind TEXT NOT NULL,
        owner_key TEXT NOT NULL,
        lang TEXT NOT NULL,
        doc_json TEXT NOT NULL,
        rules_hash TEXT NOT NULL DEFAULT '',
        version INTEGER NOT NULL DEFAULT 1,
        updated_at REAL NOT NULL,
        UNIQUE (owner_kind, owner_key, lang)
    );
    CREATE TABLE glossary_history (
        id INTEGER PRIMARY KEY,
        glossary_id INTEGER NOT NULL REFERENCES glossaries(id),
        version INTEGER NOT NULL,
        doc_json TEXT NOT NULL,
        note TEXT NOT NULL DEFAULT '',
        at REAL NOT NULL,
        UNIQUE (glossary_id, version)
    );
    CREATE TABLE style_profiles (
        id INTEGER PRIMARY KEY,
        scope TEXT NOT NULL,
        scope_id TEXT NOT NULL,
        doc_json TEXT NOT NULL,
        version INTEGER NOT NULL DEFAULT 1,
        updated_at REAL NOT NULL,
        UNIQUE (scope, scope_id)
    );
    CREATE TABLE character_cards (
        id INTEGER PRIMARY KEY,
        owner_kind TEXT NOT NULL,
        owner_key TEXT NOT NULL,
        name TEXT NOT NULL COLLATE NOCASE,
        doc_json TEXT NOT NULL,
        version INTEGER NOT NULL DEFAULT 1,
        updated_at REAL NOT NULL,
        UNIQUE (owner_kind, owner_key, name)
    );
    -- What the generators propose (FR-4.4). ``fingerprint`` is the content, ``identity`` what it is about.
    CREATE TABLE suggestions (
        id INTEGER PRIMARY KEY,
        series_id INTEGER NOT NULL REFERENCES series(id),
        target_lang TEXT NOT NULL,
        kind TEXT NOT NULL,
        source TEXT NOT NULL,
        fingerprint TEXT NOT NULL,
        payload_json TEXT NOT NULL,
        evidence_json TEXT NOT NULL DEFAULT '[]',
        sources_json TEXT NOT NULL DEFAULT '[]',
        auto_accepted INTEGER NOT NULL DEFAULT 0,
        status TEXT NOT NULL DEFAULT 'pending',
        applied_json TEXT NOT NULL DEFAULT '{}',
        decided_at REAL NOT NULL DEFAULT 0,
        created_at REAL NOT NULL,
        identity TEXT NOT NULL DEFAULT '',
        display_id INTEGER,
        UNIQUE (series_id, target_lang, fingerprint)
    );
    CREATE INDEX suggestions_status ON suggestions (status, series_id);
    CREATE INDEX suggestions_identity ON suggestions (series_id, target_lang, identity);
    CREATE TABLE suggestion_skips (
        series_id INTEGER NOT NULL REFERENCES series(id),
        target_lang TEXT NOT NULL,
        identity TEXT NOT NULL,
        prompt_version TEXT NOT NULL,
        at REAL NOT NULL,
        PRIMARY KEY (series_id, target_lang, identity)
    );
    -- Insights per UTC day, the rows of day '0000-00-00' are markers, not figures.
    CREATE TABLE metrics_daily (
        day TEXT NOT NULL,
        name TEXT NOT NULL,
        labels_json TEXT NOT NULL DEFAULT '{}',
        value REAL NOT NULL DEFAULT 0,
        PRIMARY KEY (day, name, labels_json)
    );
    -- Google's "Search Suggestions" HTML, kept as sent. AUTOINCREMENT: the page caches a chip by id.
    CREATE TABLE search_displays (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        series_id INTEGER NOT NULL REFERENCES series(id),
        target_lang TEXT NOT NULL,
        html TEXT NOT NULL,
        queries_json TEXT NOT NULL DEFAULT '[]',
        created_at REAL NOT NULL
    );
    -- Who speaks each cue (FR-22.5): immutable, keyed by what it was made from.
    CREATE TABLE speaker_tracks (
        id INTEGER PRIMARY KEY,
        unit_id INTEGER NOT NULL REFERENCES units(id),
        source_sha256 TEXT NOT NULL,
        media_fingerprint TEXT NOT NULL,
        pipeline_version TEXT NOT NULL,
        cues_json TEXT NOT NULL,
        clusters_json TEXT NOT NULL,
        uncovered REAL NOT NULL DEFAULT 0,
        duration REAL NOT NULL DEFAULT 0,
        created_at REAL NOT NULL,
        UNIQUE (unit_id, source_sha256, media_fingerprint, pipeline_version)
    );
    CREATE INDEX speaker_tracks_unit ON speaker_tracks (unit_id, created_at);
    -- What the admin called a voice of a track (FR-22.6, FR-23.4). name '' is anonymous on purpose, ``unsure`` = "Not sure".
    CREATE TABLE speaker_names (
        track_id INTEGER NOT NULL REFERENCES speaker_tracks(id),
        label TEXT NOT NULL,
        name TEXT NOT NULL,
        updated_at REAL NOT NULL,
        unsure INTEGER NOT NULL DEFAULT 0,
        PRIMARY KEY (track_id, label)
    );
    -- The folder of review files of an episode in the cache (FR-23.3): the files are disposable.
    CREATE TABLE media_assets (
        unit_id INTEGER PRIMARY KEY REFERENCES units(id),
        media_fingerprint TEXT NOT NULL,
        prep_version TEXT NOT NULL,
        bytes INTEGER NOT NULL DEFAULT 0,
        duration REAL NOT NULL DEFAULT 0,
        created_at REAL NOT NULL,
        opened_at REAL NOT NULL
    );
    -- The pictures the engine cut for each voted person, kept with the track, not in the cache.
    CREATE TABLE speaker_faces (
        track_id INTEGER NOT NULL REFERENCES speaker_tracks(id),
        label TEXT NOT NULL,
        name TEXT NOT NULL,
        position INTEGER NOT NULL,
        jpeg BLOB NOT NULL,
        PRIMARY KEY (track_id, label, name, position)
    );
    -- A name for one cue of a voice that is two people, it beats the voice's.
    CREATE TABLE speaker_cue_names (
        track_id INTEGER NOT NULL REFERENCES speaker_tracks(id),
        n INTEGER NOT NULL,
        name TEXT NOT NULL,
        updated_at REAL NOT NULL,
        PRIMARY KEY (track_id, n)
    );
    """,
    """
    -- The voice of single cues (P22c2, FR-23.8): float32, unit length. ``embedding`` names the model that made them.
    ALTER TABLE speaker_tracks ADD COLUMN embedding TEXT NOT NULL DEFAULT '';
    CREATE TABLE speaker_vectors (
        track_id INTEGER NOT NULL REFERENCES speaker_tracks(id),
        n INTEGER NOT NULL,
        vector BLOB NOT NULL,
        PRIMARY KEY (track_id, n)
    );
    -- Names the match by voice gave and the admin applied. Never a sample: samples are ``speaker_cue_names``.
    CREATE TABLE speaker_matches (
        track_id INTEGER NOT NULL REFERENCES speaker_tracks(id),
        n INTEGER NOT NULL,
        name TEXT NOT NULL,
        updated_at REAL NOT NULL,
        PRIMARY KEY (track_id, n)
    );
    """,
    """
    -- ``sample`` 0: a name given to a group of lines at once (P22c3, D-28). It names the lines but is no sample of the voice.
    ALTER TABLE speaker_cue_names ADD COLUMN sample INTEGER NOT NULL DEFAULT 1;
    """,
    """
    -- "Review first, then translate" (P22d, FR-23.5): the jobs it asked for and the page the admin is on. No job waits for it.
    CREATE TABLE preparations (
        unit_id INTEGER NOT NULL REFERENCES units(id),
        lang TEXT NOT NULL,
        step TEXT NOT NULL DEFAULT '',
        job_ids TEXT NOT NULL DEFAULT '[]',
        started_at REAL NOT NULL,
        PRIMARY KEY (unit_id, lang)
    );
    """,
    """
    -- A line marked while watching (P22e, FR-23.6). It changes no file and no prompt.
    CREATE TABLE flags (
        unit_id INTEGER NOT NULL REFERENCES units(id),
        lang TEXT NOT NULL,
        n INTEGER NOT NULL,
        reason TEXT NOT NULL DEFAULT '',
        created_at REAL NOT NULL,
        PRIMARY KEY (unit_id, lang, n)
    );
    """,
)

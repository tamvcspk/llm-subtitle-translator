# Configuration

## Environment Variables

Copy `.env.example` to `.env` and edit values for your host.

| Variable | Required | Default | Description |
| --- | --- | --- | --- |
| `CONSOLE_USER` | First run | empty | User name of the console account. Only seeds the account on the first run (or under `CONSOLE_PASSWORD_RESET`). |
| `CONSOLE_PASSWORD` | First run | empty | Initial password. Stored only as a scrypt hash in `app.db`; after that the password is changed in Settings and this variable is ignored. Never stored in `config.json`, never returned by the API. |
| `CONSOLE_PASSWORD_RESET` | No | empty | Set to `1` together with `CONSOLE_USER` / `CONSOLE_PASSWORD` and restart to overwrite the stored account (forgotten password). Remove it afterwards: while it is set, every restart resets the account again. |
| `CONSOLE_AUTH` | No | empty | Set to `off` to disable authentication. Any other value keeps it on. |
| `CONSOLE_COOKIE_SAMESITE` | No | empty (`strict`) | `none` lets the console run in an iframe of another site (see "Console Authentication"). Anything else is `strict`. |
| `GEMINI_API_KEY` | First run | empty | Primary Gemini API key. **Seeds the stored key on the first run only**; afterwards keys are managed in the web console and this variable is ignored (see [Settings and API keys](#settings-and-api-keys)). |
| `GEMINI_API_KEY1` | First run | empty | Alias for the primary Gemini key (seed). |
| `GEMINI_API_KEY2` | First run | empty | Optional second key (seed); used when the first key's quota is exhausted or the first key is refused. |
| `LLM_PROVIDER` | No | `gemini` | `gemini` or `openai_compat` (an OpenAI-compatible server). Used until a provider is saved in Settings (a saved value wins). See [Second provider](#second-provider-openai-compatible). |
| `LLM_BASE_URL` | No | empty | Base URL of the OpenAI-compatible server, for example `http://ollama:11434/v1` or `https://openrouter.ai/api/v1`. Used until one is saved in Settings. |
| `LLM_API_KEY` | First run | empty | Seed for the first `openai_compat` key (`OPENAI_API_KEY` is the same). Leave it empty for a server that needs no key. |
| `TMDB_API_KEY` | First run | empty | Seed for the TMDB key (movie/show/episode descriptions). |
| `BAZARR_URL` | Yes | `http://bazarr:6767` | Bazarr base URL from inside the worker container. Used while no Bazarr URL is saved in the console. |
| `BAZARR_API_KEY` | First run | empty | Seed for the Bazarr key. With no stored key and no seed, the worker reads Bazarr's own `config.yaml`. |
| `INSTALL_FFMPEG` | No | `true` | Image build flag: ffmpeg makes the review media. Built with `false` the console says `media_unavailable` and everything else works. |
| `CACHE_DIR` | No | `/cache` when mounted, else `STATE_DIR/cache` | Where review media goes (its `media/` subfolder). Disposable and never in a backup. |
| `MEDIA_CACHE_DIR` | No | `/opt/docker/gemini-srt-translator-bazarr-cache` | Compose: the host folder mounted as `/cache`. |
| `GST_BAZARR_IMAGE` | No | `ghcr.io/tamvcspk/llm-subtitle-translator:latest` | Image used by `docker compose pull` and `docker compose up`. |
| `MEDIA_ROOT` | Yes | `/mnt/data` | Host media directory mounted as `/media`. |
| `BAZARR_CONFIG_DIR` | Yes | `/opt/docker/bazarr/config` | Host Bazarr config directory. |
| `BAZARR_POSTPROCESS_DIR` | Upgrade only | `/opt/docker/bazarr/postprocess` | Host folder whose `queue/` subfolder an older worker used. Mounted as `/queue` only so the first start after the upgrade can settle that queue into the database once; Bazarr's post-processing script is gone. |
| `WORKER_STATE_DIR` | Yes | `/opt/docker/gemini-srt-translator-bazarr` | Worker state, config, logs, and cache. |
| `GST_MODEL` | No | `gemini-3.1-flash-lite` | Default Gemini model, used until a model is saved in Settings (a saved value wins). |
| `GST_ONLY_PATHS` | No | empty | Comma-separated folders. When set, nothing outside them is requested, queued or translated: it limits your own requests and the `auto_request` policy alike. A guard for trying the worker against a real Bazarr. |
| `GST_BATCH_SIZE` | No | `500` | Ignored since the worker translates with `subcore`, which plans parts itself. |
| `GST_RETRY_BATCH_SIZE` | No | `300` | Ignored, see `GST_BATCH_SIZE`. |
| `LLM_RPM` | No | `10` (`0` with `gst_paid_quota`, and `0` with `openai_compat`) | Requests per minute per API key; `0` means unlimited. Only Gemini's free tier has a default limit. |
| `LLM_TPM` | No | `0` | Estimated input tokens per minute per API key; `0` means unlimited. |
| `LLM_RPD` | No | `0` | Requests per rolling 24 hours per API key; `0` means unlimited. When reached, that key counts as out of daily quota. |
| `JOB_TIMEOUT_SECONDS` | No | `1800` | Watchdog for one translation job (minimum 60). |
| `DATA_DIR` | No | `STATE_DIR` | Where `app.db` and `backups/subtitles/` (subtitle versions) live. |
| `DB_PATH` | No | `DATA_DIR/app.db` | SQLite database path. |
| `GST_TARGET_LANGUAGE` | No | `Vietnamese` | Legacy fallback when a job has no target language. |
| `WORKER_SLEEP_SECONDS` | No | `15` | Delay between queue polling cycles. |
| `HTTP_TIMEOUT_SECONDS` | No | `20` | Timeout for Bazarr and TMDB HTTP calls. |

## Console Authentication

There is one console account and two ways in: the login form at `/login`
(browsers, cookie session) and HTTP Basic Auth (scripts, `curl -u user:password`).
Every request needs one of them, except `GET /login` and `POST /api/auth/login`.

- First run: with `CONSOLE_USER` and `CONSOLE_PASSWORD` set, the account is
  created in `app.db` (password as a scrypt hash). From then on the stored
  account wins and the variables are ignored, so changing `CONSOLE_PASSWORD`
  and restarting does nothing.
- Change the password in **Settings → Console password** (current password
  required, at least 8 characters). Every other session is signed out, and
  scripts must use the new password.
- Forgot it: set `CONSOLE_PASSWORD_RESET=1` with the new `CONSOLE_USER` /
  `CONSOLE_PASSWORD`, restart once, then remove the flag (a warning is logged
  while it is set).
- No stored account and the variables not both set (and no `CONSOLE_AUTH=off`):
  the console and API answer `503` with instructions. The queue worker keeps
  processing jobs, and an error is logged at every start.
- `CONSOLE_AUTH=off`: no authentication, with a warning logged at every start.
  Use only on a trusted network.
- Five wrong logins in a row from one address (form, Basic Auth and password
  change count together) lock that address for five minutes (`429`).
- The session cookie is `HttpOnly`, `SameSite=Strict`, gets `Secure` behind a
  proxy that sends `X-Forwarded-Proto: https`, and expires after 7 days without
  use. It is a signed token (HMAC under a secret stored in `app.db`), so
  sessions survive a worker restart; changing or resetting the password rotates
  the secret and ends every session. Signing out also blocks that cookie until
  the worker restarts. Writes made with a cookie must carry a matching `Origin`.
- **In an iframe of Organizr.** `SameSite=Strict` works while Organizr and the console are on the **same site** (the same
  host, a different port is still the same site). On another host Safari does not send the cookie into the frame and every
  call answers `401`. Set `CONSOLE_COOKIE_SAMESITE=none` and put the console behind HTTPS with a proxy that sends
  `X-Forwarded-Proto: https`: the cookie is then `SameSite=None; Secure`. Over plain HTTP a browser refuses
  `SameSite=None`, so the cookie falls back to `SameSite=Lax` (no better than `Strict` across sites). With `none` the
  `Origin` check on writes is the only guard against a request from another site; it refuses a write whose `Origin` is not
  the console's own host. This is read from the environment at start, never from Settings.

Credentials are compared in constant time and are never logged. Bazarr does not call the worker
(the worker pulls from Bazarr), so Bazarr needs no credentials. Neither the form nor Basic Auth is encrypted; keep
the port on the LAN or place a TLS reverse proxy in front.

The Docker web port is fixed as `6789:6789` in `docker-compose.yml` so the
container listen port and host port stay aligned.

`MEDIA_ROOT`, `BAZARR_CONFIG_DIR`, `BAZARR_POSTPROCESS_DIR`, and
`WORKER_STATE_DIR` are host paths. The container sees them as `/media`,
`/bazarr-config`, and `/state`.

## Container Runtime Variables

These variables have container-safe defaults and normally do not need to be set,
including with direct `docker run`. Override them only when you intentionally
change the container paths or web bind address.

| Variable | Default in container | Description |
| --- | --- | --- |
| `BAZARR_CONFIG_PATH` | `/bazarr-config/config.yaml` | Bazarr config file used as a fallback source for the Bazarr API key. |
| `QUEUE_DIR` | `/queue` | Where an older worker kept its queue as folders. Read **once** at start-up: what it holds settles into the database and the folders move to `queue.migrated/`. Nothing else uses it. |
| `STATE_DIR` | `/state` | Base state directory for config, logs, cache, and backups. |
| `LOG_DIR` | `/state/logs` | Worker log directory. |
| `APP_CONFIG_PATH` | `/state/config.json` | The settings file of versions before P6. Read **once**, on the first start with the database, to import its values and keys; never written afterwards. |
| `POSTPROCESS_TARGETS_PATH` | `/state/postprocess/targets.json` | A leftover: the language list the old Bazarr script read. Still written and kept in backups; nothing reads it. |
| `TMDB_CACHE_PATH` | `/state/cache/tmdb_cache.json` | TMDB metadata cache file. |
| `WEB_HOST` | `0.0.0.0` | Web console bind address inside the container. |
| `WEB_PORT` | `6789` | Web console port inside the container. |

Equivalent `docker run` skeleton:

```bash
docker run -d \
  --name gemini-srt-translator-bazarr \
  --restart unless-stopped \
  -p 6789:6789 \
  -e CONSOLE_USER=admin \
  -e CONSOLE_PASSWORD='choose-a-password' \
  -v /mnt/data:/media \
  -v /opt/docker/bazarr/config:/bazarr-config:ro \
  -v /opt/docker/gemini-srt-translator-bazarr:/state \
  ghcr.io/tamvcspk/llm-subtitle-translator:latest
```

This starts with default settings. Open the web console to enter Bazarr, Gemini,
and TMDB settings. If you want to preload environment variables, create the env
file first and add `--env-file /opt/docker/gemini-srt-translator-bazarr/.env`
to the command.

When `BAZARR_URL` points to another container by name, add `--network` so Docker
DNS can resolve that name. If the worker is not on Bazarr's Docker network, use
a LAN URL in `BAZARR_URL`.

## Remote Image Updates

The published image is built by GitHub Actions and pushed to GitHub Container
Registry. Standard update flow:

```bash
docker compose pull
docker compose up -d
```

For non-Compose deployments:

```bash
docker pull ghcr.io/tamvcspk/llm-subtitle-translator:latest
docker rm -f gemini-srt-translator-bazarr 2>/dev/null || true
# run the docker run command again with the same env and volume options
```

The workflow also publishes immutable `sha-<commit>` tags. Use one of those tags
instead of `latest` when you want a pinned rollback target.

## Settings and API keys

Settings and API keys live in the SQLite database (`app.db`, tables `settings` and `api_keys`), not in a file
(FR-20). The web console edits them and a change is **live at once**: the running worker adopts it when it is
saved, with no restart.

**Order of precedence** for a setting: the value saved in the console, then the environment variable, then the
default. Only a few settings have an environment variable (`BAZARR_URL`, `GST_MODEL`, `LLM_PROVIDER`,
`LLM_BASE_URL`, `LLM_RPM`, `LLM_TPM`, `LLM_RPD`); a setting you clear in the console falls back to it.

**The environment holds the configuration of the process itself**: paths (`STATE_DIR`, `QUEUE_DIR`, `DATA_DIR`,
`DB_PATH`, `LOG_DIR`, ...), the web address and port, and the console account (`CONSOLE_USER`,
`CONSOLE_PASSWORD`). These are read when the worker starts and are never stored in the settings table, and the
console cannot change them.

**First start with the database** (an upgrade from a version that kept `/state/config.json`):

- The values in `config.json` are imported into `settings` once. A value already in the table is kept, and
  importing is never repeated, so editing the old file later changes nothing. The file is left in place and is
  no longer read; you can delete it. Options of the removed `gst` CLI are dropped.
- The keys in `config.json` (and, for a field it leaves empty, the `GEMINI_API_KEY*`, `TMDB_API_KEY` and
  `BAZARR_API_KEY` variables) become rows of `api_keys`, once. Afterwards the database wins: a changed or removed
  variable does not overwrite or bring back a key. To change a key, use the console.

**API keys.** Each key has a provider (`gemini`, `openai_compat`, `bazarr`, `tmdb`), a label, a status and the time
it was last used. The Settings page edits them through four fields (Bazarr, TMDB, Gemini 1, Gemini 2); the key of
the second provider has its own field in the settings API (`openai_compat_api_key`); `/api/keys` works on every
stored key. The status is `ok`, `invalid` or `exhausted`:

- A Gemini key the provider refuses (HTTP 401/403, or 400 with the reason `API_KEY_INVALID`) becomes `invalid`:
  it is passed over, the next key takes over, and Settings and the dashboard show a warning. With no usable key
  left, jobs fail with a message that says the keys were refused (from P8 they wait instead).
- Pasting a new key into the same field, or **Test** on a key that works, sets it back to `ok`; the next call
  uses it.
- A model the provider does not know (HTTP 404) is a warning about the model setting, not about a key.
- Runtime uses the first two usable Gemini keys (oldest first) and every usable key of `openai_compat`, in the
  order they were added; the next key takes over when one is refused or its quota is spent.

**Protection.** The API returns only the last four characters of a key (and nothing for a key shorter than 12
characters). Keys are filtered from the log, events, prompt bodies and job error files. The database file is
created with mode `0600`. Keys are not encrypted in the database: the worker has to read them back, and a key
stored beside the database would add little. **Backups** hold no key unless asked to (see [Backup](#backup)).

### Settings

Saved settings with their defaults (the Settings page shows the same fields; keys are not part of this list):

```json
{
  "source_languages": [
    {"code": "en", "language": "English", "enabled": true}
  ],
  "target_languages": [
    {"code": "vi", "language": "Vietnamese", "enabled": true}
  ],
  "media_roots": ["/media"],
  "bazarr_url": "",
  "gst_model": "gemini-3.1-flash-lite",
  "gst_fallback_model": "gemini-3.5-flash",
  "gst_paid_quota": false,
  "gst_temperature": "0.7",
  "gst_thinking_budget": "2048",
  "gst_no_thinking": false,
  "llm_provider": "gemini",
  "llm_base_url": "",
  "llm_max_input_tokens": 128000,
  "llm_max_output_tokens": 8192,
  "research_model": "",
  "research_enabled": false,
  "research_max_calls_per_series": 10,
  "judge_enabled": false,
  "judge_model": "",
  "job_settle_seconds": 600,
  "memory_enabled": false,
  "memory_model": "",
  "summarize_model": "",
  "memory_gap_wait_seconds": 1800,
  "memory_budget_tokens": 8000,
  "memory_recent_episodes": 3,
  "log_level": "INFO",
  "log_prompt_bodies": "all",
  "log_body_max_bytes": 262144,
  "log_max_mb": 500,
  "log_retention_days": 30,
  "events_retention_days": 90,
  "llm_cost_in_per_mtok": 0.0,
  "llm_cost_out_per_mtok": 0.0,
  "retention_done_days": 30,
  "retention_failed_days": 90,
  "retention_versions_keep": 5,
  "retention_glossary_keep": 20,
  "retention_speakers_days": 90,
  "media_prep": "on_translate",
  "media_cache_days": 14,
  "media_cache_max_gb": 20,
  "speaker_enabled": true,
  "speaker_engine_url": "",
  "speaker_wait_minutes": 30,
  "speaker_min_votes": 2,
  "speaker_min_share": 0.5,
  "few_shot_budget_tokens": 600,
  "glossary_filter_threshold": 50
}
```

The enabled source and target languages decide which subtitle a request translates from and into.

The public settings API returns each key field as `**********` plus `*_configured`,
`*_last4` and `*_status`, never the stored value. Saving `**********` (or an empty
field) keeps the stored key.

## Second provider (OpenAI-compatible)

Gemini is the default. Any server that speaks the OpenAI *chat completions* API can run the models instead
(FR-9.1): OpenRouter, Ollama, LM Studio, vLLM, OpenAI itself. Switch in Settings (or the settings API); it is live
at once, and the next call goes to the new provider. One provider serves everything at a time: both model layers
and every task.

- `llm_provider`: `gemini` (default) or `openai_compat`.
- `llm_base_url`: the address up to `/v1`, for example `http://ollama:11434/v1`. An address ending in
  `/chat/completions` is accepted too. It must start with `http://` or `https://` and carry no user name or
  password. Redirects are never followed, because the key would go with them.
- The key: add it like any other (`openai_compat_api_key` in the settings form, or `POST /api/keys` with
  `"provider": "openai_compat"`). **A server of your own needs none**: with no key stored, requests go without
  an `Authorization` header. **Test** on the key asks the server for its model list (`GET {base}/models`).
- The model names are the server's own (`llama3.1:8b`, `qwen/qwen3-32b`). The defaults of `gst_model` and
  `gst_fallback_model` are Gemini models: **when you switch provider, set both**, or clear the strong model
  (`None`) to run one model. A name the server does not know shows as a warning in Settings and fails the job
  with that explanation; it never marks the key invalid.
- `llm_max_input_tokens` (default `128000`) and `llm_max_output_tokens` (default `8192`): the server cannot say what
  its model allows, so set the real limits. The output limit decides how an episode is cut into parts; a small
  local model wants `4096` or less.
- Structured output degrades by capability. The worker first asks for a JSON schema; a server that answers 400/422
  to it is asked for plain JSON mode, then for JSON through the prompt alone, and the choice is remembered for that
  server and model until the worker restarts. Every reply is checked cue by cue as with Gemini, so a weaker server
  costs more repair calls, not wrong subtitles.
- Limits: `LLM_RPM`, `LLM_TPM`, `LLM_RPD` apply per key; with `openai_compat` they default to unlimited. A `429`
  without a quota code is a rate limit (retried with backoff, honouring `Retry-After`); `insufficient_quota` and
  `402` (out of credit) count as spent quota: that model is paused for 24 hours, exactly as when Gemini's daily
  quota is spent. The job waits until the reset (P8: a breaker per model, see `breaker_threshold`).
- Gemini-only features stay with Gemini: `web_search` (the research task, P16) is not offered by this adapter,
  and the thinking-token settings do nothing here.

## Translation Options

The Settings page saves these options:

- `gst_model`: the default model, a light one (`gemini-3.1-flash-lite`) that
  translates every job. Selected from `/api/gemini-models`.
- `gst_fallback_model`: the *strong model* (`gemini-3.5-flash` by default); the
  Settings page calls it "Strong model". A job moves to it when the default
  model cannot finish it: its output stays invalid after repair and splitting
  (a hard job; tried once, then the job fails), the default model stays
  unavailable (`503`) through every delayed retry, or its daily quota is
  exhausted (each Gemini model has its own). The translation starts again on the
  strong model. Choose *None* (empty) to run a single model. A value equal to
  `gst_model` is stored as empty. `/api/status` `model_layers` shows how often
  jobs escalate and how many the strong model finishes; if few escalate or it
  rescues few, drop the layer.
- `research_model`: model of the web search of **Research terms** (FR-7, P16); blank uses `gst_model`. It must be a Gemini model
  that can use the Google Search tool; the call that reads the search's answer runs on the Memory model (`extract` task).
  An OpenAI-compatible provider has no search tool, so research is off with it (never an error).
- `research_enabled` (default **off**): after a translation job has read new facts, the worker queues one `research` job for the
  series if two or more episodes share a name or term the glossary and Review do not have yet and the budget allows, whatever
  `auto_request` says. The job outranks the translations still waiting for the series, so a term applied by itself is there
  for the episodes after it, and its failure, its quota or its budget never fails or delays a translation. Off, only the
  **Research terms** button on the series' Glossary tab (priced in the Estimate box) does it.
  The search is Google's Grounding with Google Search, under its terms: use it only in this application, for yourself; Review
  shows Google's *Search Suggestions* with the proposals it made and they are kept two years at most; Google keeps the prompts
  (series title and terms) and the answers for 30 days. Do not give other people access to research results.
- `research_max_calls_per_series` (default **10**, `0` = no cap): the calls of the `research` task one series may use over its
  whole life (a run is two: the search and the read). It is counted from the call records, not from the job list, so clearing
  finished jobs does not give it back. A run that would pass it stops first (event `research.budget_reached`), and the button
  says *Research budget reached for this series* until you raise it. Terms the web has no form for are asked about again after
  seven days; a term already in Review (any status) never is.
- `judge_enabled` (default **off**) and `judge_model`: the LLM judge on a candidate in Compare (P15, FR-18.8). Off, the Compare
  page shows nothing about it and `POST /api/units/{id}/versions/{v}/judge` answers `400`: every use spends model calls (a
  call per 30 differing cues, through the one queue, so `max_calls_per_day` and the breaker apply; the price is shown before
  anything is queued). `judge_model` is the model of the `judge` task; blank uses `gst_model`. A stronger model than the one that
  translated judges better, and the same model judging its own work is the weakest setting. The judge only advises: its
  verdicts are `judge` quality signals, never an A/B score and never an edit.
- `gst_paid_quota`: removes the default free-tier request limit (`LLM_RPM`).
- `gst_temperature`: model temperature.
- `gst_thinking_budget`, `gst_no_thinking`: thinking token budget, applied only
  to Gemini 2.5 models; newer models keep their own default.
- `job_settle_seconds`: queue settle window before a new job can run. Default
  is `600` seconds so Bazarr has time to finish extracting other embedded
  subtitles from the same media file.
- `breaker_threshold` (default `3`, min `1`): consecutive rate-limit or
  unavailable errors, after the retries inside one call, that open the breaker of
  a model. An open breaker rests 300, 900, 1800, then 3600 seconds, then one trial
  call; a job waiting on it does not fail.
- `max_crashes` (default `3`): a job found running after this many restarts is
  failed with reason `crashed`.
- `max_calls_per_job` (default `20`, `0` = no cap): model calls one job may make.
  Reaching it fails the job with the reason.
- `max_calls_per_day` (default `0`, no cap): model calls all jobs may make in one UTC
  day. Reaching it makes jobs wait until the next UTC midnight. Turn it on with a paid key.
- `transient_retry_seconds` (default `30`): how soon a job runs again after one failure
  that did not open the breaker.
- `edit_coalesce_minutes` (default `10`, min `0`): cue edits made closer than this to the
  previous edit are one `edit` version (FR-16.7). `0` makes every save its own version.
- `quota_reset_tz` (default `America/Los_Angeles`): the zone whose midnight resets a
  daily quota. Gemini counts days in Pacific time; check it against the provider's
  documentation before relying on it (SPEC section 8).
- `auto_request` (default off), `auto_request_daily_cap` (default `0`, no cap), `catalog_sync_interval` (default
  `300` seconds, `0` = only on **Sync now**), `catalog_shrink_guard` (default `20` percent, `0` = no guard): see
  [The library and auto-request](#the-library-and-auto-request).

## The library and auto-request

The worker **pulls** the library from Bazarr (series, movies, episodes, their subtitles and the languages Bazarr
still lists as missing) and keeps it as a cache; Bazarr needs no post-processing command and no shared folder.
Library browses that cache. Reading it never creates a job. These settings are live without a restart:

- `catalog_sync_interval`: seconds between reads (default `300`). `0` turns the periodic read off; **Sync now** in
  Library always works. Nothing is read while there is no Bazarr API key.
- `catalog_shrink_guard`: percent. A read that lists this much fewer items than the last accepted one, comes back
  empty, fails or times out is **set aside**: the catalog stays as it was, Library shows when it was last read and
  the warning, and the policy does not act on it. A half-started Bazarr therefore cannot make everything look
  translated. `0` turns the percentage check off (failures and empty answers are still set aside).
- `auto_request` (default **off**): when on, after each accepted read every item Bazarr lists as missing a target
  language gets a `fill` job with origin `policy`, unless it is Ignored, was removed by you, already has a job, or
  lies outside `GST_ONLY_PATHS`. A series can override it on its Library page (`on`, `off`, or follow this setting).
  Turn it on for one series first: a whole library at once spends a lot of quota.
- `auto_request_daily_cap` (default `0`, no cap): most jobs the policy may create per UTC day. What is over stays
  Missing and is tried again after the next read.
- `auto_request_bootstrap` (default `2`, `0` = no wait): a series with **nothing approved yet** (no glossary with anything
  in it, no character card, no suggestion decided) gets only this many first episodes (story order, specials last) from the
  policy, among the episodes that have a source subtitle and that the policy could ask for (an ignored or removed one, or
  one whose last job failed or you cancelled, takes no place). The rest stay Missing with the reason *Waiting for glossary
  review*, and the series page says so, in the state it is really in (suggestions waiting, a job running, Story memory off, or
  nothing to review). It is let go when you press **Auto-request remaining N…** and confirm the estimate (it asks for the rest at once,
  for that series), or when something was approved and nothing is left waiting in Review (or every suggestion was decided).
  **Hold again** (on a series you let go with nothing approved) holds it once more and, if you tick it, pulls back the policy's
  jobs that have not started (not the first episodes', not yours); letting it go again asks for them once more. Your own
  requests are never held back.

A request you make in Library is not limited by the cap. A request for more than one job shows an estimate first
(jobs, cues, model calls, what is left of `max_calls_per_day`, the time at the recent pace) and asks you to confirm.

## Review and auto-accept

The machine proposes terms, forms of address and characters; they wait in **Review** until you decide, and accepting
writes the glossary (see [API](API.md#review-suggestions-for-the-glossary-and-the-character-cards)). Settings → *Story and
style*, live without a restart:

- `suggest_from_facts` (default **on**): when a translation job has just read the facts of an episode (story memory on), the
  worker looks in the facts of that series for forms of address, proper names in two or more episodes and characters, and puts
  them in Review as `pending`. It is at most three cheap calls (the `extract` task: the Memory model, else the Default model;
  counted in the call records as prompt `suggest-…`), made after the translation is published, and an error in it never fails
  or delays the job. Anything already in Review (in any status) or in the glossary is not asked about again, so a run over
  unchanged facts costs nothing. Off, only `POST /api/suggestions/generate` (your own request) does it.
- `suggest_from_edits` (default **on**): after you edit a cue, the worker looks in the cues you have corrected in that series
  for a word you keep swapping for another (the same change in three or more different cues, which share a word of the
  source) and puts it in Review as a `term` suggestion of source *Your edits*. It reads the database and asks no model, so
  it costs nothing and never fails the edit. Off, only `POST /api/suggestions/from-edits` (the **Look at my edits** button
  on Insights) does it. It is never applied by itself: a suggestion made from your edits has no research sources.
- `auto_accept_terms` (default **on**): a `term` is applied the moment it is proposed, but only when two independent sources
  (different sites: the registered domain, so two pages of Wikipedia are one) agree on it. Only research cites sources, so a term
  from the facts or from your edits always waits; the Research box has a tick that overrides this for one run. It is the one
  switch for research too: there is no separate research auto-accept.
- `auto_accept_address_rules` (default **off**): who calls whom how is your decision.
- `auto_accept_characters` (default **off**).

An applied suggestion stays in the Review history, marked *Auto*, and can be undone while the glossary still has the entry as
it was written. Review keeps what you rejected (a few bytes per suggestion) so it is not proposed again: the clean-up never
deletes suggestions.

## Logging and Measurement

The worker keeps a trace of what it decides and what it asks the model, so you can answer
"why did this episode not run?" and later tell which prompt or model did better. Settings →
*Logging and measurement* (all take effect when saved, no restart):

- `log_level` (`DEBUG`, `INFO`, `WARNING`, `ERROR`; default `INFO`): the level of
  `worker.log`, and the lowest level of event that is recorded. Subtitle text appears in the
  log only at `DEBUG`. Each event is also one JSON line in the log (`EVENT {...}`).
- `log_prompt_bodies` (`all` default, `sample`, `errors`, `off`): which model calls keep their
  prompt and answer. `errors` keeps failed calls only; `sample` keeps failed calls and one in
  ten; `off` writes no body file at all. The call record itself (tokens, latency, outcome,
  prompt version, ...) is always kept.
- Bodies are JSONL files in `$DATA_DIR/logs/llm/` (`<day>.<n>.jsonl`, gzipped once closed),
  one line per call. A line is cut to `log_body_max_bytes` (default `262144`, at least `1024`)
  by shortening its longest text; `log_max_mb` (default `500`) and `log_retention_days`
  (default `30`) bound the folder: the oldest closed files are deleted past either limit, and
  `0` turns that limit off. Disk use is also bounded because a file is closed at a quarter of
  `log_max_mb` (at most 16 MiB).
- `events_retention_days` (default `90`; `0` keeps events forever): older rows of the event
  log are deleted.
- `llm_cost_in_per_mtok`, `llm_cost_out_per_mtok` (default `0`): the price of a million input
  and output tokens, in your currency, used only to fill `cost_est` on each call record.
  `0` leaves the estimate at zero.

Keys, passwords, cookies and `Authorization` headers are removed from the log, the events, the
bodies and error text. A key is recognized by its value (the configured ones) and by its shape
(`AIza...`, `Bearer ...`, `Cookie:`, `password=...`); prompt bodies skip the `password=` rule
because dialogue may say it. Recording is best effort: a full disk or a locked database drops
the record (counted in `GET /api/events` `telemetry.dropped`) and never fails a job.

## Story Memory

Off by default. When on, the worker reads the source subtitles of the episodes before
the one being translated and gives the model a short, deterministic summary of the story
so far: who the characters are, how each pair stands to each other, what the last few
episodes were about. It exists so forms of address (especially in Vietnamese) follow the
story even when Bazarr delivers a season pack out of order. Turn it on after checking the
extraction on a series you know: `uv run subcore memory ep01.srt ep02.srt ... --title Show`
prints the facts and the running relationship state per episode.

- `memory_enabled`: the global switch. A series overrides it on its Episode page
  (Context tab) with *On* or *Off*.
- `memory_gap_wait_seconds` (default `1800`): when an earlier episode has no source
  subtitle yet, the job waits this long (checking every 5 minutes) and then translates with
  the story incomplete (`incomplete` in the Library). `0` never waits. A manual retranslation
  never waits.
- `memory_model`: model that reads facts (task `extract`) and makes suggestions from them; blank uses `gst_model`. A cheaper model is fine.
- `summarize_model`: model that condenses old summaries (task `summarize`); blank uses `memory_model`, then
  `gst_model`.
  Both are chosen in group *2. Translation* of Settings, beside the other model boxes, where an empty box says which model it
  runs on and the table *Active models by task* lists all seven (`GET /api/settings` answers it as `task_models`). Changing the
  default model while some box is empty is warned about there: those tasks follow it.
- `memory_recent_episodes` (default `3`) and `memory_budget_tokens` (default `8000`): the
  summaries of that many latest earlier episodes are given in full; when the whole story
  would exceed the budget, older summaries are condensed by one model call (cached).
- Cost: one extraction call per episode the first time it is needed (cached by the sha256 of
  its subtitle and the extraction prompt version), so the first translated episode of a
  100-episode series reads up to 99 earlier ones. Quota applies as usual: a spent daily
  quota pauses the queue and the facts already read are kept. Use the per-series switch to
  keep long series off.
- Specials (season 0) see the story after the episode set under *Specials see the story
  after* (blank: the end of season 1); their own facts never enter the main storyline.
- A translation is flagged `stale` when the facts of an earlier episode changed or a missing
  one arrived. Nothing is retranslated automatically.

The options of the old `gst` CLI (`gst_batch_size`, `gst_retry_batch_size`,
`gst_skip_upgrade`, `gst_quiet`, `gst_progress_log`, `gst_thoughts_log`,
`gst_token_report`, `gst_top_p`, `gst_top_k`, `gst_thinking_level`,
`gst_no_streaming`, `gst_context_size`) are gone: they had no effect since the
worker translates in-process. An old `config.json` that still contains them is
accepted; the importer leaves them out.

## Speaker detection (P21a, P21b)

Which voice speaks each cue is found from the audio by an optional sidecar container, `speaker-engine` (pyannote on CPU, no
subtitle text, no model call; its image is `apps/speaker-engine`). The worker only asks it over HTTP; with no engine nothing
changes.

- `speaker_enabled` (default `true`): detect speakers. It only takes effect when the engine reports `ready`; Settings shows the
  switch off with the reason otherwise (no engine address, model not downloaded, engine not answering). There is no button:
  a translation of an episode that has no speaker track first queues one `speakers` job (shown as `Waiting · speakers`) and
  starts when it is done.
- `speaker_engine_url` (default empty): the engine's address, e.g. `http://speaker-engine:8765`. It must see the same
  `/media/...` paths as the worker.
- `speaker_wait_minutes` (default `30`, `0` = queue the detection but never wait for it): how long a translation waits for its
  track. After that it translates without labels. The default is provisional until measured on the homeserver VM.
- `speaker_min_votes` (default `2`, at least 1) and `speaker_min_share` (default `0.5`, 0 to 1): when the engine could match faces
  to the episode's TMDB cast, a voice takes the faces' name automatically if that name has at least this many votes and this share
  of all the voice's votes (a tie names nobody); other voices stay `S1`, `S2`... They are read when a translation is made, so
  changing them needs no new detection. A name set on the episode's Speakers tab beats them.
- `retention_speakers_days` (default `90`, `0` = keep): see File Clean-up.

A track is keyed by the subtitle's sha256, the media file's size and modification time and the engine's pipeline version, so
a new subtitle, a replaced video or a new engine makes a new track and the old one ages out.

## Review media (P22b)

To watch and listen while reviewing, the worker makes for an episode a small copy of the video (H.264 540p, AAC, about
1 Mbps, so roughly 150 to 200 MB for 22 minutes), the peaks of its sound and one picture per cue, with ffmpeg, from the
media file it only reads. No model call. The `media` job runs in the CPU lane, beside the translations and one at a time
with speaker detection. How long it takes on the homeserver VM is not measured yet.

- `media_prep` (default `on_translate`): `on_translate` makes them after each published translation, `on_open` only when
  asked for, `off` never. The console has no player yet (P22c); today the files are reached through the API.
- `media_cache_days` (default `14`, `0` = keep): a folder nobody opened for this long is deleted.
- `media_cache_max_gb` (default `20`, `0` = no limit): beyond it, the folders opened longest ago go first.

## What Gets Translated

Only a language that is still missing. A job is dropped, with no model call, when:

- the exact target file already exists, or any sibling subtitle of the same video
  is already in that language (`Name.vi.hi.srt`, `Name.vi.ass`, ...; forced-only
  tracks do not count). The language is matched by its code in the file name;
- Bazarr itself no longer lists the language in the item's `missing_subtitles`
  (checked when the job starts, for jobs that carry Bazarr ids; if Bazarr cannot
  answer, the files above decide). The job ends as `skipped-not-wanted`;
- the folder is not under `GST_ONLY_PATHS`, when that is set.

An explicit retranslation, cue edit or revert is never dropped by these rules.

### Trying the worker against a real Bazarr

Bazarr may report hundreds of items as missing (a 929-episode backlog is normal), and the worker reads all of
them into its catalog. Nothing is translated until you request it or turn on `auto_request`. For a first real run,
confine the worker to one folder, request one episode by hand in Library, and only then turn `auto_request` on for
that one series:

```bash
GST_ONLY_PATHS=/media/Series/One Test Show   # only this folder is ever requested or translated
```

Raise or remove it once the first results look right. Check the Queue page before leaving it unattended.

## Glossaries, styles and Data Directory

`DATA_DIR` (default: `STATE_DIR`) holds machine-owned data:

```text
app.db                                   versions, library, corrections, glossaries, styles, character cards
backups/subtitles/                       a copy of every published subtitle version
series/<key>/glossary.<lang>.yaml        old series glossaries, read once at the first start of this version
movies/<key>/glossary.<lang>.yaml        old movie glossaries, read once as well
```

Since P12 the **glossary, the style and the character cards are in `app.db`** and are edited on the console (Glossary,
Style): the database is the single source of truth, and YAML is only the exchange format (the Glossary page's YAML tab
imports and exports it). At the first start of this version the worker reads every `glossary.<lang>.yaml` under
`series/` and `movies/` into the database once, and **leaves the files where they are**; a file that does not read is
named in the log and skipped (paste it into the YAML tab once it is fixed). Editing those files afterwards changes
nothing. Every save keeps what it replaced in the glossary's history (on the Glossary page, under *History and
copying*), which replaces the old `backups/glossary/` folder; a folder left by an older version is no longer touched by
cleanup and can be deleted by hand. A console backup holds settings only, not the database (see [Backup](#backup)), so
copy `app.db` to keep your glossaries, styles and character cards: the old YAML files no longer follow your edits.

`<key>` is `tvdb-<id>` when Bazarr knows the TVDB id, else `bazarr-<series id>`,
else a slug of the title. A glossary applies to one series and one target
language. The exchange format looks like this:

```yaml
terms:
  - source: Kyber crystal
    target: tinh thể Kyber
    locked: true        # the target must appear whenever the source does
    from: S01E03        # optional window, episode granularity; until: is exclusive
characters:
  - name: Alice
    gender: f
address_rules:
  - a: Alice
    b: Bob
    a_to_b: em–anh      # how Alice addresses Bob
    from: S01E06 00:32:10
```

A save of a glossary that is not valid is refused naming the offending path. A stored glossary that no longer reads
(a hand-edited database) stops translation jobs for that series with the reason in the job error; restore an earlier
version on the Glossary page and retry. A translation never silently runs without its glossary.

The `style:` line of a glossary is the free-text note from before P12. It is still read and sent to the model; the
Style page replaces it with a form.

### Style profile (P12)

A style is a set of axes (formality, tone, swearing, idioms, dialect, anime honorifics) and subtitle limits
(characters per second, line length, lines per cue), set in layers: the target language (built in), the series' genre
preset, the series, an episode, and a character's card, each layer overriding the one below field by field. The glossary
always wins over every layer. Five presets (sitcom, drama, anime, documentary, kids) are stored at the first start and are
yours to edit or clone; the Style page suggests one from TMDB's genres (a TMDB key is needed).

Changing a style, a preset in use, or a card marks the translations made without it **stale** and retranslates nothing.
Example lines (lines you corrected elsewhere in the same series that look like the ones being translated) are *not* part
of that: they change with every cue you fix, so they reach the prompt and the bundle hash but never make a translation
stale.

| Setting | Default | Meaning |
|---|---|---|
| `few_shot_budget_tokens` | 600 | Tokens the example lines may take in a prompt. `0` turns them off. |
| `glossary_filter_threshold` | 50 | With more terms than this, each request lists only the terms its lines mention. Forms of address and character cards are never trimmed by words. `0` never trims. |

Both are live (Settings → Style and glossary) and both are recorded in the bundle of a job, so "Export job spec" shows
what was sent.

## File Clean-up

The worker makes files for itself and, left alone, would keep them for ever. Once a day (with the backup check, and
once soon after a start-up that finds the last run more than a day old) and on **Clean up now** on the Backups page, it
deletes the following. Every window is a setting (Settings → Clean-up, live at once); `0` switches that group off.

| Group | What goes | Setting (default) |
|---|---|---|
| Finished jobs | `done`, `skipped` and `cancelled` job rows older than the window | `retention_done_days` (30) |
| Failed jobs | `failed` job rows older than the window | `retention_failed_days` (90) |
| Subtitle versions | the stored copy in `backups/subtitles/` of every version of a target file except its current version, its first version and the newest N | `retention_versions_keep` (5) |
| Glossary history | earlier states of a glossary (database rows) beyond the newest N of each series and language; the current glossary is never in the history | `retention_glossary_keep` (20) |
| Speaker tracks | a speaker track (P21a) older than the window that is not the newest of its episode | `retention_speakers_days` (90) |
| Review media | the folder of an episode nobody opened for the window, then the oldest until the cache fits; what a crash left half written | `media_cache_days` (14), `media_cache_max_gb` (20) |
| Temporary files | `.*.tmp` left by a crash in `QUEUE_DIR` and `DATA_DIR`, older than a day | always on |

A deleted version copy leaves its line in the subtitle's History, marked **pruned**; it can no longer be restored or
compared, and the page says so. The current version and the first one always keep their copy.

What it never touches: any file in a media folder (a `.tmp` left beside a subtitle is listed on the Backups page and in
the answer of `POST /api/cleanup`, not deleted: the folders in `media_roots` and the folder of every target subtitle are
protected even when they lie inside the data or queue folder), a job that is not finished (queued, running, waiting),
the Ignored decisions, the catalog, the current version of any subtitle, the story memory, the glossaries, styles and
character cards themselves, the database, backup zips and log files (those keep their own limits).

Finished jobs are also what the dashboard's model statistics (`model_layers`) count, so they reach back only as far as
`retention_done_days` and `retention_failed_days`; the status answer says so. Look at them, and at whether the strong
model earns its place, before shortening those windows. The run writes one summary line to the log (group, files, rows,
bytes; no file names and no subtitle text) and a `cleanup.run` event.

## Backup

The web console has a manual `Backup Now` action. The worker also creates a
scheduled backup every 7 days and deletes backup zip files older than 30 days.
It writes zip archives to:

```text
/opt/docker/gemini-srt-translator-bazarr/backups
```

Each zip contains:

```text
backup.json
config/config.json            the saved settings, without any API key
config/api_keys.json          only when the backup was made with "Include the API keys"
postprocess/targets.json      a leftover of Bazarr's old script; nothing reads it
```

A backup **holds no API key** unless you tick *Include the API keys in this backup* on the Backups page (or send
`{"include_keys": true}` to `POST /api/backups`); a file made that way is plain text, so keep it as private as the
keys. Scheduled backups never include keys. Neither the console account (user and password hash) nor any other part
of the database is in a backup.

The UI can download backup zip files and import a selected backup zip. Import replaces the saved settings with the
backup's, adds the keys of the backup when it has them (a key the worker already has is not duplicated), and
writes `postprocess/targets.json`. It never restores the console account, creates a `pre-import` backup first
(without keys), and does not restore queue files, logs, or caches. A backup made before P6 carries its keys inside
`config/config.json`; import uses them only for a key field that is empty now.

Because a backup holds no key, back up the database too (it holds the keys, the account and the history) when you
need to move the worker to a new host:

```bash
/opt/docker/gemini-srt-translator-bazarr/.env
/opt/docker/gemini-srt-translator-bazarr/app.db
/opt/docker/gemini-srt-translator-bazarr/backups
```

`/state/logs` is useful for troubleshooting but is runtime state, not required configuration.

## Languages

The settings page loads source and target choices from Bazarr's
`/api/system/languages` endpoint.

`code` controls filenames. `language` is the language name sent to the model.

Output examples:

```text
Episode.en.srt -> Episode.zh.srt
Episode.ja.srt -> Episode.zh.srt
Episode.zh.srt -> Episode.en.srt
```

## Command-Line Modes

The default command starts both the web console and the worker loop:

```bash
python /app/worker.py
```

Other modes:

```bash
python /app/worker.py --once
python /app/worker.py --worker-only
python /app/worker.py --no-worker
```

`--once` is useful for tests or one-shot cron-style operation.

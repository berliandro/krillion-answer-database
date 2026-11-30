# Krillion — load time + API mechanics discovery roadmap

**Status:** ACTIVE — execution pending.
**Created:** 2026-11-30
**Owner:** Main session, primary worktree.
**Source:** user approved all four proposals verbatim on 2026-11-30.

---

## Phase 1 — Compress + cache the static snapshots

**WHY**: Every first visit downloads `search-data.json` (368 KB) plus `search-index.json`
(166 KB) uncompressed — about 534 KB of JSON to parse before the first query. That is the
largest remaining load-time cost now that index construction is gone.

**How it works**: Emit gzip/Brotli variants at build time, serve them with `Content-Encoding`
and `Vary: Accept-Encoding`, and add `<link rel=preload as=fetch>` for the index so it downloads
in parallel with the HTML. Versioned filenames let you set `Cache-Control: immutable`, so repeat
visits transfer zero bytes.

### Steps
1. Extend `scripts/build_search_index.py` and the site builders to write `.gz` / `.br` siblings
   of `search-index.json` and `search-data.json` into root, `krillion/` and `webapp/`.
2. Add a small static-server helper (or hosting rule) that negotiates `Accept-Encoding` and
   sets `Content-Encoding` + `Vary: Accept-Encoding`.
3. Add `<link rel=preload as=fetch href=search-index.json>` to `site-template.html` only when
   the file exists; keep the existing fallback path intact.
4. Measure transfer bytes and first-query latency before/after with command output.
5. Verify `python tests/run_all.py` and `python scripts/build.py verify`, commit and push.

---

## Phase 2 — Cache the bridge's `/api/all` payload

**WHY**: `/api/all` is ~922 KB and is re-serialized on every request. The userscript fetches it
once per install, but every bridge restart or reinstall pays that cost again, and the replay
harness fetches it repeatedly.

**How it works**: Cache the serialized bytes keyed by the manifest `etag`; support
`If-None-Match` → `304 Not Modified`; gzip the response. The in-memory bank data is already
cached, so this only removes the JSON re-encode and transfer.

### Steps
1. Add an etag-keyed byte cache in `injection/bridge.py` for the `/api/all` response body.
2. Add conditional-GET handling: if `If-None-Match` equals the current etag, send 304 with no body.
3. Gzip the response when the client accepts it, with `Vary: Accept-Encoding`.
4. Verify with `curl -H 'If-None-Match: <etag>'` showing 304 and timing before/after.
5. Restart the bridge, run tests + build verify, commit and push.

---

## Phase 3 — Read-only API-surface mapper

**WHY**: Every useful endpoint so far was found manually — `/deal`, `/answers`, `/blitz/lineup`,
`/blitz/results`, the `s/k` shift token, the `m` parameter, `mode: endless`. There is no
systematic record of what the public API exposes or how it behaves.

**How it works**: A probe script walks an allowlist of read-only `/api/krillion/*` and
`/api/krillion/blitz/*` paths with parameter matrices, records status codes and response shapes,
and classifies `200 / 400 / 403 / 404 / 425`. It never submits answers, joins paid modes, or
mutates game state — it only reads public surfaces, as the existing harvest scripts do.

### Steps
1. Add `scripts/api_mapper.py` with an explicit read-only endpoint allowlist and parameter matrix.
2. Honour `425.wait` with rate-limit-aware pacing; no concurrent bursts beyond the configured cap.
3. Write `data/api_surface.json` with endpoint, params, status, shape summary, and a diff against
   the known endpoint list.
4. Review findings manually; do not wire any newly found endpoint into production code in this phase.
5. Run tests + build verify, commit and push.

---

## Phase 4 — Cooldown-window profiler

**WHY**: The game exposes a shared ~65-second limiter via `425.wait`, and harvest throughput
depends entirely on timing bursts inside that window. Guessing has cost us whole expired races.

**How it works**: Sample the `wait` values per endpoint and room, build a distribution, and derive
the optimal burst schedule. Feed that into `scripts/scheduled_harvest.js` so the 6-hour job gets
maximum answers per cycle without tripping the limiter.

### Steps
1. Add `scripts/cooldown_probe.py` sampling `425.wait` per endpoint/room with bounded concurrency.
2. Log samples to `data/cooldown_samples.json`; compute p50/p95 and recommended burst size.
3. Update `scripts/scheduled_harvest.js` pacing from the measured distribution.
4. Verify answers-per-cycle improves with command output; run tests + build verify, commit and push.

---

## Completion criteria

- All four phases implemented with command output evidence.
- `python tests/run_all.py` and `python scripts/build.py verify` pass after each phase.
- `HEAD == origin/main` after every commit/push.
- No game-state mutations from the mapper or profiler; public read-only endpoints only.
- No policy regressions: near-duplicate banks stay separate; other-player answers remain in the
  separate Krillocity archive.
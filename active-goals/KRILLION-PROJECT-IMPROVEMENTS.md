# Krillion — project improvement roadmap (brainstorm → implementation plan)

**Status:** ACTIVE — implementation plan pending execution.
**Created:** 2026-11-29
**Owner:** Main session; work in the primary worktree unless a phase needs isolation.
**Source:** user asked for a brainstorm, then asked for the explanation to be written here and set as a goal.

---

## Scope and ordering

Five ideas, in the order I recommend executing them:

1. Scheduled harvest job (recommended)
2. Deterministic replay harness (recommended)
3. Two-stage search index (recommended)
4. SQLite-WASM + FTS5 build artifact (less recommended)
5. New-wording discovery feed (less recommended)

The first prevents data loss, the second removes reliance on live rooms, and the third is the largest
but only worth doing once the first two are stable. Ideas 4 and 5 are held until measured need.

---

## 1. Scheduled harvest job

**WHY**: Coverage is manual and stops as soon as I stop the run. The game keeps adding races and
prompt wordings, so the archive goes stale. The 5 absent prompts are direct proof: their Krillocity
races existed, but results expired before I captured them. A scheduled job turns harvesting from an
event into a habit.

**How it works**: A cron-style automation discovers the newest race numbers, runs the existing
harvester against them, and appends to the same JSONL files the importer already reads. The game's
~65 s rate limit is respected by parsing HTTP 425 `wait` and sleeping. Everything downstream is
idempotent: JSONL dedupes by `(room, race, slot, answer)`, `krillion_db.py import` is idempotent,
and the site builders overwrite static snapshots deterministically. Other-player answers go only to
the separate Krillocity archive — the graded bank is never touched.

### Implementation steps

1. **Race discovery** — call `/api/krillion/blitz/results?room=race2-1&race=N&m=N:join`; a response
   with `rows.length > 0` is a live race (this is how I found 106238/106239). Extract `shift.s` and
   `shift.k` from that response.
2. **Harvest** — run `node scripts/harvest_krillocity_others.js --rooms 1000 --races <new list>
   --concurrency 12` with the fresh shift. Use batches of ~5 POSTs; an earlier test with 38 parallel
   POSTs had 59 connection failures.
3. **Wording harvest** — run `scripts/harvest_krillocity_prompts.js` with the same shift so new
   on-screen wordings get their own rows, not just answers.
4. **Pipeline** — `python scripts/krillion_db.py import` → `python scripts/build_static.py` →
   `python scripts/build_krillion_site.py` → `python scripts/build.py verify`. Record `inserted=` /
   `demoted=` from the importer output.
5. **Automate** — create a scheduled job (every 6 hours) with a shell action, log to a file, and
   commit only when counts change. Never retry aggressively on 425; respect the returned wait.
6. **Verify** — compare `data/krillocity_answers.jsonl` and `data/krillocity_prompts.jsonl` line
   counts before/after, run `python tests/run_all.py`, confirm `HEAD == origin/main`.

---

## 2. Deterministic replay harness

**WHY**: Every live validation has required a real browser, a real bridge, and a real room. That is
slow and flaky — the Edge profile repeatedly went offline, and the all-six-tier run only happened
after many attempts. The logs already contain the exact inputs: prompts, answers, points, states, and
race pools.

**How it works**: Extract one race from the logs into a fixture, inject the shipped userscript into a
minimal DOM stub with a fake clock, serve the recorded `/api/answers` and `/api/krillocity-race-pool`
responses, then record every `submitAnswer()` call. Assert that the submitted sequence maps to the
bridge's point values in strictly descending order.

### Implementation steps

1. **Fixture extractor** — add `scripts/make_replay_fixture.py` reading `injection/data/evidence.jsonl`,
   `injection/data/bot_log.jsonl`, `data/krillocity_answers.jsonl`, and
   `data/krillocity_pool_use.jsonl`; filter by race/room key; write `tests/fixtures/race-<id>.json`
   with prompt, pool, and expected submit order.
2. **DOM stub** — add `tests/replay.js` implementing only what the userscript touches: `querySelector`,
   the `HTMLInputElement.value` setter, `dispatchEvent`, `MutationObserver`, `GM_getValue`/
   `GM_setValue`/`GM_xmlhttpRequest`, `setTimeout`.
3. **Drive the script** — load the real `injection/krillion-autofill.user.js`, set autoplay on, serve
   `/api/answers` and `/api/krillocity-race-pool` from the fixture.
4. **Assert** — capture submissions with a `submitAnswer()` hook, map each answer to its pool points,
   assert descending order, all expected answers present, refusals/duplicates skipped.
5. **Regression fixtures** — hidden duplicate `p.kr-prompt`, refusal-line lingering, nq-key
   collisions, and the six-tier beef prompt (100×10, 85×10, 60×10, 30×10, 15×10, 10×5).
6. **Wire into the suite** — register in `tests/run_all.py` MODULES (or a guarded shell step that
   skips cleanly when Node is absent).
7. **Verify** — command output showing the replayed point sequence and `python tests/run_all.py` pass.

---

## 3. Two-stage search index

**WHY**: The custom matcher is semantically excellent (36/36 on the paraphrase set) but it is a
*scorer*, not an index — it compares a query against every candidate. With 127k full-DB rows that
work is wasted on obviously unrelated prompts. MiniSearch is tiny (~6 kB) and fast for prefix/lexical
filtering, while Fuse.js has the best typo recall (~90%) but scans linearly. The standard pattern is
to use the cheap index first and the expensive scorer only on its survivors.

**How it works**: Stage 1 is an inverted index over normalized question tokens returning roughly 20
candidates. Stage 2 runs the existing IDF/normalization/negation-guard matcher on those 20 only.
Optionally Fuse.js runs *scoped to those 20* to recover typos. The semantic layer stays authoritative,
so quality does not regress — only the candidate set shrinks.

### Implementation steps

1. **Build the index at build time** — add `scripts/build_search_index.py` reading question texts from
   `data/krillion_full.db`, normalizing with `scripts/paraphrase_match.py`, writing a compact
   token→question posting list to `search-index.json`.
2. **Choose the library deliberately** — the repo is dependency-free, so prefer porting the existing
   Python inverted index to a small JS module in `site-template.html`. If a dependency is acceptable,
   use MiniSearch for stage 1 and Fuse.js scoped to the top 20 for stage 2.
3. **Wire stage 2** — reuse the matcher already mirrored in the generated sites; pass it only the
   candidate slice. Keep negation tokens and quote-aware matching intact.
4. **Apply to all three sites** — edit only `site-template.html` and per-builder config strings, then
   regenerate with `python scripts/build_static.py` and `python scripts/build_krillion_site.py`.
5. **Verify** — `python scripts/paraphrase_match.py` still 36/36; `python scripts/eval_paraphrase.py`
   loses no rank-1 hits; measure p50/p95 latency and first-load bytes; `python scripts/build.py verify`.

---

## 4. SQLite-WASM + FTS5 build artifact (held)

**WHY**: Measured ~1,800× faster than `LIKE` on a 20k-document corpus, with real BM25 ranking and
tunable weights. It is the right tool if the full DB ever needs interactive browse/filter rather than
one-answer lookup. Held because the current search DB is small and already fast, and the WASM runtime
costs ~335–406 kB gzipped.

**How it works**: Build a static `.sqlite` with an **external-content** FTS5 table (postings only, text
read back from the content table, so the index doesn't duplicate the corpus), load it once in a Web
Worker, query with `MATCH ... ORDER BY bm25()`. Queries stay in the worker so the UI thread never
blocks.

### Implementation steps

1. Add `scripts/build_fts_db.py` — content table plus FTS5 virtual table with `content='...'`,
   `content_rowid`, and correct triggers (delete trigger must pass **old** column values or the index
   corrupts).
2. `VACUUM`, emit `full-fts.sqlite` as a static asset with a hash-derived cache-busted filename.
3. Add `webapp/fts-worker.js` using official SQLite WASM; load the database once, keep it in worker
   memory.
4. Feature-detect, fall back to the current matcher if WASM/Workers are unavailable.
5. Measure transfer size, worker cold start, query latency; enable only for the full-DB page if the
   numbers beat the current 0.14 ms inverted index.

---

## 5. New-wording discovery feed (held)

**WHY**: Live rooms surface on-screen wordings the archive has never seen. There are 10,220 logged
aliases, but only the 468 game-graded groups were ever reviewed. That is a large review backlog with
no interface.

**How it works**: Collect observed wordings into a review queue, group them by normalized tokens, and
present proposed canonical links as **suggestions only**. Nothing reaches matching until a human
approves it — aliases stay log-only by default, preserving the project's core policy.

### Implementation steps

1. Add `scripts/build_wording_queue.py` reading `data/krillocity_prompts.jsonl` and
   `injection/data/aliases.jsonl`, grouping by normalized token sets and scoring proposed links by
   shared bank answers.
2. Write `data/wording_review_queue.json` with `status: pending` per group.
3. Add a small static review page with approve/reject buttons; decisions append to a local JSON (or
   open a GitHub issue), not to the matcher.
4. On approval regenerate `data/krillocity_canonical.json` via `scripts/build_krillocity_canonical.py`
   and record the decision in `injection/CHANGELOG.md`.
5. Verify unapproved entries change nothing: `python tests/run_all.py` and byte-identical
   `data/alias_rewrites.json` before approval.

---

## Policy guards (unchanged)

- No play-score demotions; only the game's graded bank can demote.
- No aliases added to matching from single observations; near-duplicate banks stay separate.
- Other-player answers go only to the separate Krillocity archive, never the graded 100-point DB.
- Verify with `python tests/run_all.py`, `python scripts/build.py verify`, and `HEAD == origin/main`.

---

## Held-items decision (2026-11-29)

- **Item 4, SQLite-WASM + FTS5: HELD.** The shipped matcher already narrows candidates with an
  inverted posting index (166 KB prebuilt, 6,161 questions, 2,092 tokens) and the full suite
  reports 43/43 recall@10. A ~335-406 kB WASM runtime plus a 2 MB FTS database would raise
  first-load cost without a measured query-latency win at this corpus size.
- **Item 5, New-wording discovery feed: HELD.** The harvest phase now discovers new races and
  wordings automatically into `data/krillocity_prompts.jsonl`; a review UI is premature until
  that feed shows an unreviewed backlog that affects answer resolution.

Both remain valid future work and are not abandoned.

# Policy review — 2026-11-30

**User directive:** remove the ban on play-score demotions; review all standing policies
because circumstances have changed; recommend work focused on load time and exploit discovery.

## What changed

The old rule #1 in `injection/DECISIONS.md` forbade demoting a 100-point answer from a play
score. That guard is **removed**. `scripts/config.py` now defines
`DEMOTION_AUTHORITATIVE_MODES = BANK_AUTHORITATIVE_MODES | PLAY_AUTHORITATIVE_MODES`, and
`derive.is_bank_authoritative()` accepts both bank and play/score modes for removal records.
Only `action in REMOVAL_ACTIONS` still qualifies — non-removal records are rejected.

Consequence to be aware of: the game's AI grades unknown answers inconsistently, so a single
low play score can now demote a genuinely rare answer. The repository's `corrections.jsonl` is
currently empty, so nothing changed on import. Reviewers should prefer several corroborating
observations before writing a play-based correction.

## Review of every standing policy

| # | Policy | Original purpose | Verdict 2026-11-30 | Reason |
| --- | --- | --- | --- | --- |
| 1 | No play-score demotions | AI grading inconsistent | **REMOVED** | User directive; data has changed |
| 2 | Never pin aliases from single observations | Avoid false merges | **KEEP, with existing approval path** | 468 graded groups were explicitly approved; 10,220 raw aliases remain log-only |
| 3 | Allow fetching missing prompts | Fill archive gaps | **KEEP** | Rate-limited, deduped, `KRILLION_NO_FETCH` escape hatch |
| 4 | Pause auto-enter on multiple banks | Prevent wrong-bank demotions | **REVISE** | With #1 removed the demotion risk is gone; Krillocity race mode safely drains a ranked pool. Keep manual choice for Classic |
| 5 | Other players' answers out of the archive | AI grades them inconsistently | **REVISE** | They now live in the separate Krillocity archive and feed race pools only — never the graded 100-point bank |
| 6 | Log by state, not by frame | Avoid noisy telemetry | **KEEP** | Still the basis of `STATES.md` and event tagging |
| 7 | Ignore shared board head outside Classic | Other players' points pollute scores | **KEEP** | Still correct; unrelated to demotion policy |
| 8 | One indexed DB, caching not sharding | Speed without complexity | **KEEP, extended** | Prebuilt 166 KB posting index now removes runtime index construction |
| 9 | Answer-lookup GETs retry forever | Don't miss a 5-second room | **REVISE** | Add a bounded path for race mode so a dead bridge cannot starve the bot; keep forever-retry for Classic |
| 10 | Near-duplicate banks stay separate | Preserve distinct games | **KEEP** | Still enforced in derive/verify |
| 11 | "Process the log" is the standing workflow | Repeatable data pipeline | **KEEP** | Now also records held-items decisions |

## Enforcement points changed

- `scripts/config.py` — new `PLAY_AUTHORITATIVE_MODES` and `DEMOTION_AUTHORITATIVE_MODES`
- `scripts/derive.py` — `is_bank_authoritative()` uses the union; `is_demotion_authoritative()` alias
- `scripts/ingest.py` — docstrings and `apply_bank_demotions()` behaviour
- `scripts/verify.py` — policy probe now expects both play and bank demotions
- `tests/test_policy.py`, `tests/test_faults.py` — assertions updated
- `injection/bridge.py` — `add_evidence()` docstring

Historical reports (`STRATEGY-*.md`, `STATES*.md`, `PROCESS-REPORT.md`, roadmap docs) retain their
original wording as records of what was decided at the time; they are not rewritten.
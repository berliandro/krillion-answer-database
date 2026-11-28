
# Harvest attempt: the 5 still-absent prompt banks

Date: 2026-11-29. Follow-up from the 2026-11-28 PROCESS LOG.

## Targets (derived from the full archived prompt_review log: 7,209 rows)

```
Name any kind of paper
Name any one television channel
Name one kind of doctor
Name one kind of milk
Name one type of berry
```

## Result: BLOCKED — no authoritative bank is exposed for these exact wordings

| Attempt | Command / endpoint | Result |
| --- | --- | --- |
| Classic deal scan | `node scripts/harvest_absent.js` with `KRILLO_MAX_DEALS=3000` (21,000 prompt draws, lap round-tripped) | `deals=3000 found=0 newRows=0` |
| Endless deal scan | 1,000 `POST /api/krillion/deal {mode:endless}` → 834 unique prompts | 0 target hits |
| Krillocity lineup IDs | All 5 exist (`race2-696:105836:6`, `race2-183:105788:2`, `race2-66:105789:5`, `race2-101:105815:0`, `race2-87:105824:0`) but those races are expired: `/blitz/results` returns `rows=[]` | 0 answers |
| Ticket + lineup ID | `GET /api/krillion/answers?prompt=<lineup-id>&ticket=<deal-ticket>` | HTTP 400 `bad prompt` — tickets are deal-specific |
| Wording + valid ticket | `GET /api/krillion/answers?prompt=<exact wording>&ticket=<deal-ticket>` | HTTP 400 `bad prompt` |
| Current-race lineup scan | Results scan found live races `106238` (79 rows) and `106239` (3 rows); enumerated 1,000 rooms for race 106238 | 581 rooms OK, prompt count stayed 13,067 — no target wording |
| Targeted `/deal` params | `prompt`, `promptId`, `id` added to the deal body | Ignored; random prompts returned |
| Daily endpoints | `/blitz/daily`, `/krillion/daily` (GET/POST, several param shapes) | 405 / 400 `bad slot` |

## Current coverage of the 5 wordings (for the record)

```
Name any kind of paper          n=23  {100:3, 10:20}  bank + full-db-low
Name any one television channel n=0   {}             no bank resolved
Name one kind of doctor         n=30  {100:10, 10:20}
Name one kind of milk           n=22  {100:2, 10:20}
Name one type of berry          n=30  {100:10, 10:20}
```

Four are already served a ranked pool through near-duplicate/full-DB low tiers.
Only `Name any one television channel` has no pool: `television` is not mapped to
the stored `TV` wording, and adding that mapping would be an alias added to
matching, which this goal explicitly forbids.

## No policy change applied

No play-score demotions, no corrections rows, no aliases added to matching, no
bank rows merged or invented. `data/answers_injection.jsonl` was not modified.

## What would unblock this

A live Krillocity room whose lineups contain one of the 5 wordings while results
are still available, or an authoritative graded-bank export for those wordings.
`scripts/harvest_absent.js` is kept so the next cycle can re-run the scan with a
larger `KRILLO_MAX_DEALS` without rewriting the method.

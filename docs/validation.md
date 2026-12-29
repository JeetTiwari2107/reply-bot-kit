# Local validation

The current checks cover the Botkit snapshot at `2d75d40` with the multilingual
routing patch. All checks below use fictional data.

| Gate | Outcome |
| --- | --- |
| Regression | 78 Python tests, 3 Node workflows and JavaScript syntax passed |
| Handoff and privacy | Owned, current offer required. Concurrent confirmation creates one ticket. Staff transcript scope, session migration and expiry, rate-window recovery, stale UI handling, stale offer rejection and in-transaction revocation checks passed offline. |
| Frozen quality target | Failed. The second set scored 74/120 with zero high-risk misses. The target is 114/120 and at least 18/20 per cohort with zero high-risk misses. The original set previously scored 90/120. |
| Browser | Prior demo passed Chrome at 320, 390, 768 and 1280 px and the two-staff ticket lifecycle. Current browser access unavailable. Current frontend workflow tests passed. |
| Live NVIDIA | Blocked. The previously authorized Bolt probe returned HTTP 400. No model calls in this work. |
| Scope | Experimental source for local evaluation. Production hosting remains blocked. |

`python -B verify.py` runs the keyless regressions. `python -B verify.py --evaluate`
also runs the quality gate and exits 1 when the target is missed.

## Quality

The original 120 prompts and their scorer remain unchanged. The original baseline
was 60/120, then 100/120 and 111/120 at earlier checkpoints. The current code
scored 90/120 after a prior 102/120. The 12 additional misses are delivery cases
graded against legacy templates that omit the eligible-area condition. Some
Hinglish cases still expect Devanagari where the reply is Roman script. The
scorer and both frozen inputs were left unchanged.

A separate specialist froze 120 synthetic cases before the localization and
routing changes, with 20 cases per cohort. The fresh scorer checks approved reply
text, input and output language, order cards, ownership rejection, and repeated
handoff confirmation. It also requires zero failures on its high-risk cases.
Template checks cannot establish fluency or substitute for human review.

| Cohort | Original frozen | Fresh |
| --- | ---: | ---: |
| English | 53 / 56 | 8 / 20 |
| Hindi | 14 / 20 | 11 / 20 |
| Hinglish | 8 / 20 | 15 / 20 |
| Bengali | 5 / 8 | 14 / 20 |
| Tamil | 5 / 8 | 10 / 20 |
| Telugu | 5 / 8 | 12 / 20 |
| **Overall** | **90 / 120** | **70 / 120** |

Fresh pre-change baseline: 22/120 with 17 high-risk expectation failures.
The previous fresh result was 66/120 with six high-risk expectation failures.
Before the latest patch, the score was 70/120 with three boundary failures and one urgent
expectation failure. Both quality commands exited 1 then. The suites have
different intent and language coverage.

New synthetic regression cases cover mixed-script urgency, private-record
requests, urgent guidance after staff handoff, public allergen responses,
and generic delivery questions that must avoid personal order selection.
They also verify catalog revision binding and the two-staff claim, reply,
release and close workflow through loopback HTTP.

- Original, `python -B evaluate.py`.
  SHA-256 `8ee51a87ac4310eae20314d5aa9ddaf22ccdd9cc515f328118987250b35e38a05`.
- Fresh, `python -B evaluate_fresh.py`.
  SHA-256 `02fc9d5adc549b4b92a41c860e6c650fb331534e2174dc8d8d87b25c80900b94`.

## Local throughput and recovery

`python -B benchmark.py --seconds 60 --rps 20 --workers 8`

Three earlier Windows Python 3.10.11 loopback runs with 16 reported logical CPUs used
fresh SQLite databases. Each measured 600 exact FAQs, 300 retrieved FAQs, 60
handoff offers, 60 confirmations for offers prepared before timing, 120 inbox
reads and 60 page reads. Setup, encryption in transit, browser rendering and
public-network delay are outside these measurements. No model calls or charges.

| Run | Valid requests | Elapsed (s) | Valid/min | p50 / p95 / p99 (ms) |
| --- | ---: | ---: | ---: | ---: |
| 1 | 1,200 / 1,200 | 60.004 | 1,199.9 | 24.22 / 46.04 / 61.01 |
| 2 | 1,200 / 1,200 | 60.001 | 1,200.0 | 24.80 / 41.39 / 45.76 |
| 3 | 1,200 / 1,200 | 60.015 | 1,199.7 | 26.00 / 43.18 / 57.62 |

The earlier ten-minute run on the prior handoff protocol validated 12,000/12,000
requests in 600.005 seconds, p50/p95/p99 24.83/37.44/44.62 ms. It used zero model calls.
The current fixture setup prepares one offer per measured confirmation.

An aged SQLite fixture contained 10,000 fictional tickets and 100,000 messages.
All 100 sequential inbox reads returned the expected page and next offset, with
p50/p95/p99 16.57/32.90/34.86 ms. The copied backup passed SQLite integrity check
and retained both row counts. A separate synthetic-clock regression verified
HTTP 429, `Retry-After`, and acceptance after the rate window resets. These
checks measure one local process with eight benchmark client workers. Hosting
cost and production capacity are unmeasured.

## Provider and owner gates

The [Bolt reference](https://docs.api.nvidia.com/nim/reference/nvidia-nemotron-3_5-bolt-e4b-infer)
documents the standalone alias and response formats. The
[Cloud Functions reference](https://docs.nvidia.com/nvcf/overview/generic-http-function-invocation)
documents the request ID, and the
[related NVIDIA status reference](https://docs.api.nvidia.com/nim/reference/nvidia-nemotron-3-nano-omni-30b-a3b-reasoning-statuspolling)
documents the UUID status path. The startup probe's same-request polling is
mock-tested. Ordinary chat falls back on pending responses. Live reply, account
quota and cost are unknown. The chat uses approved local translations or English.

Before an owner-ready release, have fluent reviewers assess the translated
catalog and independently review the remaining high-risk misses. The bot
uses local factual translations and recommendation cards only when the active
catalog fact digest matches the pinned source. The new delivery copy includes
the eligibility qualifier. English and Hindi requests for Sunday delivery
abstain in the focused regression. Keep both recorded sets
frozen and validate any later changes on independently authored examples. Verify the current
customer and two-staff journey in Chrome at the four target widths, keyboard
and 200% zoom. Physical devices and assistive technology remain unchecked.
Production work also requires merchant authentication, HTTPS, retention, restore
drills and operational review. Old database pages or backups may retain values
from before the migration to hashed session identifiers.

## Multilingual routing regression

The unchanged 120-case evaluation returned 74 passing cases after the routing adjustment, up from 70. Scores out of 20 were Bengali 14, English 9, Hindi 12, Hinglish 15, Tamil 12 and Telugu 12. High-risk expectation failures fell from four to zero on these fixtures. The program still exits unsuccessfully because every cohort is below 18 and the total is below 114.

The changes cover requests for internal rules and staff credentials, and Tamil phrasing for breathing difficulty. Negative examples check ordinary payment difficulty, unrelated clauses and a negated symptom. The tested examples informed the fix. Use fresh, independently reviewed multilingual cases before drawing broader conclusions. No real customer traffic or hosted inference was used.

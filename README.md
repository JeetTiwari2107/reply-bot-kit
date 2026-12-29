# Reply Bot Kit

**Experimental Apache-2.0 source for local testing with fictional data.** Keep the server on loopback. The multilingual quality gate is still open. Do not use this build for real customer records or emergency advice.

**A catalog-first customer support assistant for small commerce teams.**

Reply Bot Kit is a product FAQ chatbot with a shared support inbox. It answers from a catalog you control, redirects questions it cannot answer, and hands customer issues to staff. Employees sign in separately and can claim, reply to, release, or close a conversation. The customer and inbox pages use plain HTML, CSS, and JavaScript.

The fictional Pebble Pantry snack shop has 12 FAQs, including ingredients, allergens, storage, delivery, returns, price, and payment. Six appear as clickable suggestions.

## Why this project

- Predictable, keyless answers from a small, reviewed catalog rather than an unconstrained model.
- Conditional human handoff, unique chat references, and a multi-employee inbox with atomic ticket claims.
- English and Indian-language support with explicit fallback and documented coverage limits.
- Optional hosted model adapter for selecting approved FAQ replies; never required for the core demo.

The [market and product research](docs/market-research.md) explains the intended users, alternatives, design choices, and next validation steps. No real company data or commercial customer claims are included.

## Quick start

Use Python 3.10 or newer. The runtime has no third-party dependencies. Run the commands from this repository's root.

```sh
python server.py --add-staff agent-one
python server.py --add-staff agent-two
python server.py
```

- Customer chat: [127.0.0.1:8080](http://127.0.0.1:8080/)
- Staff inbox: [127.0.0.1:8080/staff](http://127.0.0.1:8080/staff)

The account command prompts for a password without echoing it. On macOS, use `python3` if that is how your Python installation is named. Use the printed loopback address in the browser. Press Ctrl+C to stop the server.

Choose **Meera (demo)** and ask “Where is my order?” Reply Bot offers Meera's fictional orders in the chat and shows the status after a selection. For a missing parcel, send “My order never arrived,” select the order or choose **None of these orders**, then select **Talk to staff**. A ticket is created only after that confirmation. The inbox shows the same `RJ-…` reference as the customer chat, along with the customer, selected order and detected language. Try “Can you recommend a savoury snack?” to see recommendations without an order picker.

The profile picker and order lookup are for fictional data. For a real shop, replace these fixtures with an authenticated customer account and an order lookup that checks ownership on the server. Only collect support details you need.

## Adapt it for another product

1. Copy `catalog.example.json` to `catalog.local.json`. Set `product` and replace the sample entries with policy or product answers you've reviewed. Add a `question` to show a clickable suggestion and use `"suggest": false` to hide it. Add `brief_answer` if you want the optional model to choose that as an approved alternative.
2. Add short phrases and representative `examples` to each entry. Reply Bot first checks exact phrases, then looks for close examples and unambiguous `intent_terms` when configured. Each entry's intent groups all need a match. Weak matches go back to the customer for clarification, with a staff option if the question cannot be answered. Clear off-topic questions receive a short redirect. Restart the server after changing the catalog.
3. Create individual staff accounts against the database you plan to use. Keep the working catalog and support database out of source control if they contain company or customer information.

```sh
python server.py --catalog catalog.local.json --db runtime/company.sqlite3 --add-staff agent-one
python server.py --catalog catalog.local.json --db runtime/company.sqlite3
```

The matcher can miss rephrasings or match a phrase in an unrelated question. Test representative customer messages before using a catalog. The example uses local rules for recognized order problems, personal allergy questions, urgent symptoms, and requests for internal information. These rules are examples to review when you adapt the project. The canned response for breathing trouble points customers to emergency help. See the [FDA's food allergy guidance](https://www.fda.gov/food/nutrition-food-labeling-and-critical-foods/food-allergies#what-to-do-if-symptoms-of-an-allergic-reaction-occur). The demo blocks common email, phone, card number, and credential patterns before sending or saving a message. This catches obvious patterns only. Use fictional data in testing and review privacy controls before real use.

## Design and running cost

FAQ lookups read a small catalog loaded into memory at startup. Routine chat messages are not written to disk. SQLite stores issued customer-session metadata, chat references, and handed-off conversations. A claim is an atomic write, so two employees cannot claim an unassigned conversation at the same time.

Default catalog mode uses **zero model calls and zero model tokens**. Model charges are **$0 per 1,000 requests** in that mode. This figure excludes hosting, network, storage, and staff time. Hosted model latency was not measured. Live NVIDIA verification is outside the tested local release; adapter startup and timeout handling were tested with mocks.

### Architecture

| Layer | Role |
| --- | --- |
| static/ | Customer chat and staff inbox with conditional handoff |
| faq.py, example_search.py, demo_shop.py | Catalog matching, example retrieval, and fictional commerce context |
| support_policy.py, languages.py | Local privacy/safety routing and language rules |
| server.py, support_store.py, rate_limit.py | Local HTTP API, SQLite sessions and tickets, atomic claims and rate limits |
| nvidia_faq.py, flash_faq.py | Optional hosted adapters constrained to approved content |
| benchmark.py, test_*.py, test_chat_ui.js | Reproducible local workload and regression tests |

### Optional NVIDIA Nemotron

Run `python server.py --nvidia --nvidia-model bolt-gateway --prompt-nvidia-key --model-request-budget 1` in PowerShell to try the documented standalone Bolt gateway alias with hidden key input. The server checks one fictional FAQ in the background and uses streaming for NVIDIA responses. If NVIDIA returns a pending response, the probe can check the same request up to eight times without resubmitting it. A failed check leaves the demo running in catalog mode and reports a fixed diagnosis in the terminal and local model status. [NVIDIA Bolt API reference](https://docs.api.nvidia.com/nim/reference/nvidia-nemotron-3_5-bolt-e4b-infer)

Check `/api/model-status` for the active mode and model. Once NVIDIA is verified, try “I am browsing your menu for snack choices.” The demo labels a reply **Reply Bot · NVIDIA** when NVIDIA selected its wording. Direct FAQs still use the catalog for speed. You can also start with `--nvidia` if `REPLY_BOT_KIT_NVIDIA_KEY` or `NVIDIA_API_KEY` is already set in the process environment. The default command does not consult either variable.

[Nemotron 3.5 Bolt](https://build.nvidia.com/nvidia/nemotron-3.5-bolt-e4b) can choose between two approved answers for eligible English paraphrases. Common English questions use the catalog directly. Customer messages, identity, order contents and ticket transcripts stay local. NVIDIA documents free hosted endpoint access for prototyping through its Developer Program. Check your account access and applicable terms before production use. [NVIDIA NIM FAQ](https://docs.api.nvidia.com/nim/docs/product)

A successful choice is cached for the life of the process. The default budget is 60 attempted calls per server run. Set a smaller value with `--model-request-budget`. One request can be in flight at a time. Input size and output tokens are capped. Errors fall back to the catalog and start a 30-second cooldown without retries.

### Fine-tuning a pretrained model

The hosted Nemotron endpoint runs a pretrained model. Reply Bot supplies company knowledge from the catalog at response time. NVIDIA documents fine-tuning as a separate [NeMo customization workflow](https://docs.nvidia.com/nemo/microservices/latest/customizer/index.html). The separate [local tuning experiment](docs/tuning.md) contains prepared examples and has not run.

### Languages and chat limits

Reply Bot detects the language of each message using script and word hints, including examples of Hinglish. Short messages and shared scripts can be ambiguous.

The demo detects language from script and word hints. Common product and delivery questions can use approved local replies in selected Indian languages. Reply Bot uses the current English answer when a localized reply is unavailable or the catalog facts no longer match the translation revision. The [scheduled languages list](https://rajbhasha.gov.in/languages_included_in_the_eighth_schedule) describes a broader set than the coverage verified here. Sensitive safety messages stay on local templates.

Customer chat starts, messages and follow-up messages share a cap of 30 per session and 1,800 per process in a 60-second window. A rejected request gets HTTP 429 and `Retry-After`. Staff sign-ins have their own limiter. New customer sessions also share a bounded process and peer-address window. For a public deployment, configure client rate limits at the reverse proxy and use authenticated identities.

## Tests and performance

```powershell
python -B verify.py
python -B verify.py --evaluate
python -B benchmark.py --seconds 60 --rps 20 --workers 8
```

The latest local checks passed 78 Python tests and three Node workflows. A previous Chrome check covered four widths and a two-staff handoff. Browser acceptance of the latest routing changes is pending.

Three earlier 60-second catalog-only runs on Windows each validated 1,200 loopback requests at about 1,200 per minute with 8 client workers. All three had zero failures, p95 of 41.39 to 46.04 ms and p99 of 45.76 to 61.01 ms. They used zero model API calls and incurred no model charges. These results cover a local synthetic workload. Hosting costs, public-network performance and live model costs were not measured.

The second synthetic evaluation improved from 70/120 to 74/120 after changes to protected-information and emergency routing. Four previously failing high-risk cases passed on retest. This is a regression result on seen examples, below the 114/120 threshold. All six language groups remain below 18/20. The original evaluation previously scored 90/120. Live provider behavior is unverified.

See [validation](docs/validation.md) for the exact run results and [architecture](docs/architecture.md) for the request flow and rollout boundaries.

## Deployment limits

- The demo server binds to 127.0.0.1. A hosted evaluation needs an HTTPS reverse proxy and staff access controls. See the [operations guide](docs/operations.md) for setup and rollout checks.
- The inbox pages through up to 100 unassigned or staff-owned open conversations at a time. A conversation shows its latest 100 messages. There is no UI for retention, password reset, or account removal. Plan data retention and staff account administration before a customer rollout.
- A customer keeps access in the originating browser tab while both the 24-hour cookie and its server-side session are valid. The same-origin customer logout endpoint revokes the server-side token; it does not delete existing tickets. There is no cross-device conversation recovery.
- The responsive layout uses system fonts, clear focus indicators, a keyboard skip link, labelled controls, a single-column chat, and an inbox that stacks on narrow screens. Check your target browsers and assistive technology before release; these regression tests do not certify accessibility.

## License and contributions

Apache-2.0. See [LICENSE](LICENSE), [NOTICE](NOTICE), [CONTRIBUTING.md](CONTRIBUTING.md), and [SECURITY.md](SECURITY.md).

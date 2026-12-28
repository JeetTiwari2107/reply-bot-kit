# Reply Bot Kit checkpoint

| ID | Requirement | Status | Evidence / next step |
| --- | --- | --- | --- |
| R1 | Independent private snapshot | VERIFIED | Synthetic samples only. Prior working files imported without Git ancestry or runtime data. |
| R2 | Catalog, language and staff workflow | IN_PROGRESS | Catalog-grounded locale drafts, owned handoff and staff scope pass offline regression (76 Python, 3 Node). Current Chrome and fluent-language review remain. |
| R3 | Frozen quality gate | BLOCKED | Both hashes unchanged. Original 90/120, including legacy delivery/script mismatches; fresh 70/120 with four high-risk misses. New independent privacy and urgent-routing regressions pass, but the frozen high-risk misses remain unchanged. Release stays blocked; independent reviewer should assess the exact policy diff before further work. |
| R4 | Privacy and reliability | VERIFIED | Synthetic tests cover offer replay, transcript access, logical digest migration, rate recovery and stale UI state. Focused tests cover stale offers, revoked sessions, catalog revision binding and urgent/privacy routing before and after handoff. Merchant identity remains outside the demo. |
| R5 | Local capacity and recovery | VERIFIED | Three earlier one-minute runs and aged inbox/backup checks passed. See validation for the workload and evidence split. |
| R6 | Live model, final browser and release approval | BLOCKED | Live calls are out of scope; browser tooling unavailable this turn; no publication. |

Workbench preflight DB has zero dispatches. Earlier results were reconciled from
the active source anchors and command receipts. The workbench index was used
for orientation; current files and tests supply the evidence. See
[validation](docs/validation.md) and [architecture](docs/architecture.md).

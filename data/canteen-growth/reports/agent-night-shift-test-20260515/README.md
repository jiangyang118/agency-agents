# Agent Night Shift Test - 2026-05-15

## Source Method

This test applies the Feishu article "9 个在你睡觉时工作的 Claude Agents" to the Canteen Growth Agency project.

Core method extracted from the article:

- Run agents asynchronously as a batch, preferably before the user starts work.
- Each agent must produce a concrete artifact, not just a chat answer.
- Morning review should be a short decision queue, not a two-hour manual scan.
- Each agent should have a trigger, output location, acceptance rule, and business payoff.

## New Idea Gate

1. Target support: 商机, 成交, 交付, 回款, 复购.
2. Smallest 7-day deliverable: one repeatable CLI test batch plus this test report.
3. Owner: Codex for test execution; Jack or sales owner for customer-specific acceptance.
4. Acceptance: commands pass, artifacts exist, outputs include evidence or explicit uncertainty, and outputs map to next sales actions.
5. Impact if not done: unclear agent reliability weakens RMB 3M monthly sales execution, so this is active execution rather than backlog.

## Test Matrix

| Article Pattern | Local Agent / Flow | Command | Artifact / Signal | Result |
|---|---|---|---|---|
| Overnight Briefing Agent | Visit brief / morning prep | `node ./bin/canteen-growth.js brief --example stateOwnedGroup` | Visit purpose, must-ask, must-show, must-avoid | Pass |
| Overnight Research Agent | Research-pack indexing | `node ./bin/canteen-growth.js ingest-research-pack --output /tmp/canteen-growth-night-test/research-pack` | Source index and capability JSON files | Pass |
| Numbers Agent | Deal evidence and ROI checks | `node ./bin/canteen-growth.js ingest-deals --output /tmp/canteen-growth-night-test/deals`; `node ./bin/canteen-growth.js roi --baselineQueueMinutes 18 --resultQueueMinutes 12 --investment 300000` | Control total, no gross-margin claim, missing data reminders | Pass |
| Competitive Watch Agent | Tender market analysis | `node ./bin/canteen-growth.js market` | Competitor frequency and tender warning | Pass |
| Content Agent | Proposal outline | `node ./bin/canteen-growth.js proposal --example countySchools --external` | Desensitized external proposal outline | Pass |
| Calendar Prep Agent | Sales meeting prep | `node ./bin/canteen-growth.js playbook --example government` | Entry strategy, talk track, discovery questions | Pass |
| Knowledge Distillery | Agent operating manual and lint | `./scripts/lint-agents.sh agents/canteen-growth/*.md specialized/agents-orchestrator.md specialized/agentic-identity-trust.md` | 50 agent files validated | Pass |
| Code Agent | Test suite | `npm test` | Node test suite result | Pass |
| Deal Night Team | 5 deal agents | `node ./bin/canteen-growth.js deal --example manufacturingPark --text` | One-page battlecard, pricing package, POC path, objections | Pass |

## Results

- `npm test`: 10 tests passed, 0 failed.
- Agent markdown lint: 50 files checked, 0 errors, 0 warnings.
- Scenario CLI: 6 built-in scenarios listed and `county-schools` JSON generated.
- Deal agents: `countySchools` JSON and `manufacturingPark` Markdown battlecards generated.
- Night-test artifact files: 10 JSON files generated under `/tmp/canteen-growth-night-test`, total 55,897 bytes.

## Acceptance Findings

Passed:

- Outputs are concrete artifacts: JSON files, playbooks, proposal outlines, battlecards, ROI summaries, QBR actions, and visit briefs.
- Evidence boundaries are explicit: `evidenceLevel`, `sourceId`, `sourceStatus`, warning fields, and no gross-margin / no fabricated ROI constraints appear in tested flows.
- The 5 deal agents produce an actionable sales sequence: trigger, battlecard, pricing, POC conversion, and objection advancement.
- External proposal output is marked `external_desensitized`.

## Business Acceptance

This section is the business-level acceptance check. It is stricter than code or CLI success.

Business pass means the output can be used by a sales or delivery owner to advance the RMB 3M monthly sales target. The output must answer:

- Which revenue lever it supports: 商机, 成交, 客单价, 渠道, 交付, 回款, or 复购.
- What customer action it asks for next.
- What evidence it uses, or what evidence is still missing.
- What should not be promised.
- Whether the result can be reviewed in five minutes and turned into a next action.

| Flow | Business Verdict | Revenue Lever | Reason |
|---|---|---|---|
| County school deal battlecard | Pass for internal sales preparation | 商机, 成交, 客单价, 交付 | It produces a priority score, a 50-100 万 primary package, next-meeting goal, POC metrics, contract gates, and close plan. |
| Government customer playbook | Pass for first meeting preparation | 商机, 成交, 客单价 | It recommends a package, price range, real deal evidence IDs, talk track, discovery questions, and competitor risks. |
| External county school proposal outline | Partial pass | 成交, 交付 | It is structured and desensitized, but still needs customer-specific scope, site constraints, owners, and final commercial review before sending. |
| ROI output | Governance pass, business-value proof not passed | 成交, 回款 | It correctly refuses to invent margin or savings and lists missing data. With the sample inputs, payback is 303 months, so it is not a persuasive ROI case yet. |
| Customer success output | Partial pass | 复购, 回款 | It identifies renewal risks, QBR agenda, and next actions, but is assumption-level because no real usage, issue, renewal, or account data was supplied. |
| Tender market watch | Partial pass | 商机, 渠道 | It surfaces market/competitor signals and warnings, but sample-backed output is not enough for a live sales-qualified opportunity. |
| Tender L0-L7 agent roster | Not fully business accepted | 商机, 成交 | The role design is clear, but the full deep-dive workflow is not yet executable against live tender documents with source evidence. |

Business acceptance summary:

- Passed: sales-preparation artifacts for 商机 and 成交 are usable in an internal deal review.
- Partially passed: proposal, ROI, customer success, and tender watch are useful as drafts or guardrails.
- Not passed as real-world business proof: no customer has confirmed budget, provided baseline data, accepted POC scope, joined a 复盘会, or moved to contract based on these outputs.

The most important business gap is not model output quality. It is the missing closed loop from agent output to customer action:

```text
agent artifact -> sales owner uses it -> customer provides data or confirms next step -> CRM/opportunity stage changes -> revenue impact measured
```

Gaps:

- The tender-intelligence L0-L7 roster is well documented, but only the lightweight sample-backed CLI flow is executable today.
- There is no scheduler or cron wrapper in the repo that runs the whole night-shift batch automatically.
- The generated morning review is split across commands; there is no single "morning brief" aggregate command yet.
- `/tmp/canteen-growth-night-test` is a scratch output location and is not retained as a project artifact.
- There is no CRM or sales-feedback loop proving that an agent artifact changed a real customer stage, won a meeting, secured POC data, or accelerated 回款.

## Recommended Next Tasks

1. Add a `night-shift` CLI command that runs ingest, market, playbook, proposal, ROI, success, brief, and deal flows into one timestamped output folder.
2. Add a morning-review renderer that condenses the batch into top decisions, blockers, and sales next actions.
3. Convert the tender-intelligence daily mode into an executable command with fixture-based tests before wiring live sources.
4. Add an npm script such as `npm run test:agents` that runs the deterministic agent batch and validates artifact presence.

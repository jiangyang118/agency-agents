# Agent Knowledge Operating Rules

## Purpose

This file defines how external agent, subagent, and workspace articles become durable knowledge inside `agency-agents`.

This repository is a smart canteen and group-meal sales-growth operating system. It is not a general-purpose agent role gallery. New knowledge is useful only when it helps the RMB 3M monthly sales target through at least one lane: opportunity, deal close, average deal size, channel, delivery, cash collection, or renewal.

## RMB 3M Gate

Before adding a role, article insight, template, or workflow, answer:

| Gate | Required answer |
| --- | --- |
| Revenue lane | Which of opportunity, deal close, average deal size, channel, delivery, cash collection, or renewal does it support? |
| 7-day output | What is the smallest deliverable it can produce within 7 days? |
| Owner | Who uses or owns it? |
| Acceptance | How will we know it worked? |
| Consequence | Would not doing it affect the RMB 3M monthly target? |

If the consequence is unclear, keep the item in research or backlog.

## What Gets Captured

Capture external article knowledge when it can become one of:

- A sales field or scoring rule.
- A customer or project evidence template.
- A deal work card.
- A proposal, pricing, or POC package template.
- A subagent call sequence.
- A quality gate for sales output.
- A source/evidence traceability rule.
- A 7-day sales deliverable standard.

Examples from the current Youdao batch:

- Agency Agents article: keep the idea of role libraries, but bind every role to sales inputs, outputs, owner, acceptance, and next action.
- Codex/subagent articles: use subagents by deal-stage boundary, not by generic role popularity.
- OpenAI finance Codex article: useful only when it improves source-backed ROI, finance model review, board/CFO-style reporting, or pricing evidence.

## What Does Not Get Captured

Do not promote:

- Generic agent personality text.
- Tool installation screenshots or click-by-click UI tutorials.
- Broad multi-agent enthusiasm without fields, outputs, or acceptance gates.
- Sales copy that lacks source evidence, price, customer context, next action, or owner.
- Tender or market signals rewritten as confirmed customer cases.
- Third-party role packs bulk-imported without fitting the sales operating system.

## Feishu Workspace Mapping

If an article inspires a Feishu workspace, Feishu should act as a sales operating table, not a decorative role directory.

Minimum tables:

| Table | Purpose |
| --- | --- |
| Agent roles | Role, revenue lane, input fields, output artifact, owner, acceptance method. |
| Leads | Customer, scene, pain, source, stage, next action, owner. |
| Deal work cards | Opportunity hypothesis, decision maker, blocker, offer, evidence, next commitment. |
| POC plans | Scope, success metric, data needed, acceptance owner, deadline. |
| Objections | Objection, root cause, response evidence, next step. |
| Case assets | Internal evidence, external-safe summary, permission status, reusable proof. |

Every row that claims a customer fact needs `sourceId` or `sourceRow`. Unsourced judgment stays marked as assumption.

## Subagent Workflow Rules

Split subagents along the deal chain:

1. Opportunity identification.
2. Customer scene and pain extraction.
3. Deal work card generation.
4. Proposal and pricing package.
5. POC conversion plan.
6. Objection handling.
7. Delivery and acceptance evidence.
8. Cash collection and renewal.
9. Case study packaging.

Do not split only because a public role library has many attractive role names. Each subagent must own a bounded artifact and a checkable result.

## Evidence And Quality Gates

Outputs must distinguish:

- Confirmed customer facts.
- Evidence-backed interpretation.
- Sales hypothesis.
- Unverified external article claim.

Sensitive customer names, amounts, ROI, competitor conclusions, and case details need an internal version and an external-safe version.

## 7-Day Deliverable Standard

Any imported article knowledge should produce a small deliverable within 7 days, for example:

- Three real leads scored with source evidence.
- One customer deal work card reviewed by a salesperson.
- One POC plan with customer acceptance criteria.
- One proposal/pricing package tied to current product modules.
- One objection-handling sheet tested against an active opportunity.

If it cannot produce a 7-day deliverable, keep it as research.

## Update Backlog Format

Use this format when evaluating new external article ideas:

| Field | Meaning |
| --- | --- |
| Source | Youdao note ID, title, URL, or local path. |
| Idea | One sentence. |
| Revenue lane | Opportunity, deal close, average deal size, channel, delivery, cash collection, renewal. |
| Target artifact | Template, agent, field, checklist, script, or report. |
| Owner | Person or role. |
| Acceptance | Evidence that it worked. |
| Status | `research`, `backlog`, `active`, `rejected`. |

## Current Batch Decision

The 2026-05-16 Youdao batch is useful for `agency-agents` only where it reinforces agent governance and sales operating discipline. The Agency Agents, subagent, OpenAI finance, and enterprise AI articles support this file. PPT, design-system, model, monitoring, and local runtime articles remain outside the main sales operating system unless a concrete sales deliverable appears.

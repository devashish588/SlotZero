# SlotZero v2 — Slice 6: AI Assistant Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A patient types what they want; the assistant finds times and proposes a booking, move or cancellation; only the patient's click makes it happen.

**Architecture:** `services/assistant.py` hosts a manual tool loop on the Messages API. Read tools reuse existing services. Propose tools run the real booking functions in a transaction that is always rolled back. The confirmation card calls the ordinary endpoints. History is stored server-side in `assistant_conversations`.

**Tech Stack:** adds `anthropic>=2.25` (official SDK, required for F17).

**Spec:** `docs/product/16-PRD-SLOTZERO-V2.md` F17; ADR-016. Amended here: no `assistant_proposals` table and no history endpoint, because the card uses the ordinary endpoints and a chat lives as long as its page.

## Global Constraints

- Model `claude-opus-5-6`, effort `medium`, strict tools, `tool_choice` auto, `fallbacks: "default"` with beta `server-side-fallback-2026-07-01`, automatic prompt caching.
- At most 8 model calls per message; tools run only when `stop_reason == "tool_use"`.
- The system prompt and tools never vary; time and zone go in a mid-conversation system message.
- A failed turn is not saved. No database connection is held while the model thinks.
- 20 messages per patient per hour, 300 per day overall (`SLOTZERO_ASSISTANT_DAILY_LIMIT`).
- CI never calls the real API.

## Review Focus

1. The model can't write, whatever it calls. 2. It can't reach other patients or sandboxes. 3. Malformed tool input becomes an error result, not a crash. 4. Refusal, cut-off, outage or a missing key gives a plain message. 5. A conversation id belonging to someone else is 404.

### Task 1: Backend — `GET /assistant/status`, `POST /assistant/messages {conversation_id, message}` → `{conversation_id, reply, proposals}`
### Task 2: Frontend — chat panel on patient pages with confirmation cards
### Task 3: Live check of about 10 requests, only with the user's approval and key

Each: failing tests → implement → PASS → commit.

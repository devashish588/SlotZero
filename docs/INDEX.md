# SlotZero documentation

The project's working memory ("Brain") lives here. When code changes, update the affected page in
the same task, and don't mark anything verified without running it.

| Read | For |
|---|---|
| [Challenge brief](product/00-CHALLENGE-BRIEF.md) | The rules the project must meet (source of truth) |
| [v2 PRD](product/16-PRD-SLOTZERO-V2.md) | What v2 does and why |
| [Requirements traceability](product/13-REQUIREMENTS-TRACEABILITY.md) | Each rule, its code and its tests |
| [Architecture decisions](adr/README.md) | The six big choices |
| [Decision log](decisions/12-DECISION-LOG.md) | Every decision, including small ones |
| [Case study](CASE-STUDY.md) | One page on preventing double booking |
| [Setup and deployment](operations/09-SETUP-AND-DEPLOYMENT.md) | Running and hosting it |
| [Load test and latency](verification/V2-LOAD-TEST.md) | Measured numbers |
| [v1 parity checklist](verification/V1-PARITY.md) | Why v1 could be removed from this branch |
| [Implementation plans](superpowers/plans/) | How each slice was built |
| [v1 documents](v1/README.md) | The hackathon version, kept as written |

## Status — 2026-12-29

- **Built and tested:** slices 1–7 of the PRD. An independent review of slices 4–6 found no critical
  problems; its four important and nine minor findings are fixed.
- **Not done:** v2 builds on Vercel as a preview but has no database connected, so it doesn't work online yet; the assistant hasn't talked to the real Claude API; the load
  test hasn't been run against a deployment; no testing on real phones or with a screen reader.
- **Next:** slice 8, the production switch, only when the owner says so.

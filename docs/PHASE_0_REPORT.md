# MelodAI 2.0 · Phase 0 decision report

**Date** 2026-12-14\
**Status** Discovery delivered. Phase 1 awaits owner approval.

## Decision for the owner

Approve a local-first MVP for 4–8 bar MIDI composition. Start with a seeded CPU rule engine so prompt controls, candidate generation, playback and preference ranking can be evaluated even before a neural weight is cleared. Benchmark Text2MIDI first as a separate research adapter, with NotaGen-small and MIDI-RWKV as secondary candidates. Make a shipping model decision after target-hardware benchmarks and artifact-level rights review. Keep the generator frozen during initial personalization studies.

The legacy CLI is recoverable on a Python 3.12 CPU environment. It generated and exported six parseable MIDI files at the original commit with synthetic input. The legacy feedback loop records immediate scores and remembers the top melody for the session. Generation never reads its action table. The GUI handler runs the model with zero training steps. These findings make the original useful as a historical baseline with limited controls.

| Owner decision | Recommendation | Grounds |
| --- | --- | --- |
| MVP product scope | Typed English prompts, tempo/key/scale/instruments, four candidate previews, piano roll, MIDI export/history and A/B feedback | Directly tests the core preference hypothesis with bounded interaction and hardware demands. [Architecture and acceptance](ARCHITECTURE.md). |
| Initial generation | Seeded rules with a pluggable optional neural runtime | CPU and offline support today, known development cost, separately testable controls. Benchmark the neural options by blind listening, prompt adherence and latency. [Model comparison](MODEL_COMPARISON.md). |
| Personalization | Explicit profile plus regularized pairwise ranking of the same candidate pool | Each preference update is small, traceable and local. Compare on held-out pairs and randomized blinded human votes. [Preference evaluation](ARCHITECTURE.md#evaluation-design). |
| Model distribution | Require explicit checkpoint terms and evidence of data lineage | MIT repo terms cover project code. Current MIDI-GPT weights are gated for non-commercial research, and other candidates have unresolved provenance or artifact questions. [Licensing review](LICENSING_REVIEW.md). |

## Review material

- [Legacy audit and recovery](LEGACY_AUDIT.md), [existing architecture](ARCHITECTURE_CURRENT.md) and [debt inventory](TECHNICAL_DEBT.md).
- [Technology survey](TECHNOLOGY_SURVEY.md), [hardware/model comparison](MODEL_COMPARISON.md) and [licensing review](LICENSING_REVIEW.md).
- [Proposed architecture, MVP and evaluation](ARCHITECTURE.md), [prioritized backlog and unresolved risks](ROADMAP.md) and [proposed ADRs](adr/README.md).

Modern model performance and preference improvement remain unmeasured. Benchmark gates and comparisons are proposed acceptance criteria. Phase 0 adds documentation and local verification records to the working copy. Original source remains at the audited commit.

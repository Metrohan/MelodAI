# ADR 0005 · CPU generation default and neural admission

**Status** Accepted for the Phase 1 development preview, 2026-12-14.

**Decision.** Use the local `rules-v1` engine for the working CLI. Keep the canonical contract independent of tokenizer and ML libraries. Treat pretrained generators as research candidates until a pinned artifact produces valid, useful compositions within request and machine budgets.

**Evidence.** The authored engine generated 288 MIDI candidates offline at p95 3.85 ms per four-candidate batch on local CPU, in-process. Tests confirm MIDI events, request metadata, dynamic key/tempo and deterministic seed output. Tokenization research showed that a model's internal tempo grid would lose precision if used as the source of truth. LM3 decoded 12 MIDI outputs on the same CPU but none met the full set of requested controls. [Phase 1 results](../PHASE_1_GENERATION.md).

**Alternatives and cost.** Text2MIDI provides free-text conditioning, with outstanding local parity, vocabulary and data-lineage work. Small LM3 provides a data-only checkpoint and structured controls, but grouping instruments by family, coarse tempo and unconstrained passage length require more research. Keep those paths outside the core package. Rule variation, mood coverage and listening quality remain limited to the authored fixture-backed baseline.

**Future acceptance.** Require reviewed artifact provenance, exact musical controls for accepted candidates, end-to-end CPU/4 GB GPU measurements and blinded output comparisons. Adopt a model only when those measurements justify an adapter and a reproducible installation path.

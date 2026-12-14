# ADR 0003 · Local preference ranking

**Status** Proposed, 2026-12-14.

**Problem and decision.** Exact pitch tuples do not generalize preference across candidates. Persist explicit preferences and pairwise feedback in SQLite, score interpretable feature differences with regularized logistic learning, and keep generator weights frozen. Use immutable candidate snapshots and profile revisions for repeatability.

**Alternatives.** Content-based sorting alone lacks learning. Bandits require a logged exploration policy and more feedback. Neural reward models and LoRA incur training and artifact governance. Compare these after measuring simple ranker lift and candidate diversity.

**Cost and licensing.** Ranking scales with candidate count × feature count and fitting with comparison count × feature count per iteration. CPU-only. Integration is moderate due to transaction, reset and data integrity handling. User feedback stays local. SQLite is public domain and has no runtime service requirement.

**Verification.** Require held-out synthetic rank changes, cold-start behavior, restart/reset persistence and blinded D-vs-B listener win rates with uncertainty. Compare the same candidate pool.

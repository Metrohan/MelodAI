# Prioritized implementation backlog

Phase 0 delivery. The owner approves Phase 1 before code changes. Priority order is within and across stages. The evaluation targets are hypotheses for approval.

| ID | Phase | Priority and dependency | Work and acceptance |
| --- | --- | --- | --- |
| 0.1 | 0 | Done | Audit and pin the baseline, recover original CPU CLI startup using a synthetic fixture, document GUI behavior and known failures. |
| 0.2 | 0 | Done | Document hardware comparison, model and dataset rights, risks, proposed design and ADRs. |
| 1.1 | 1 | P0, owner approval | Establish Python package, uv lock, lint, tests and local CLI with clean-install CPU smoke. Preserve the original commit as A1. |
| 1.2 | 1 | P0, 1.1 | Implement serializable score/request, deterministic scoped seed, constraints, metadata and MIDI round-trip. Verify overlap, timing, meter, instruments and invalid files. |
| 1.3 | 1 | P0, 1.2 | Implement bounded prompt parser and rule baseline. Repeated same-device exports match hashes and target prompts meet hard constraints offline. |
| 1.4 | 1 | P0, 1.3 | Pin a research Text2MIDI revision and run comparable CPU/4 GB trials when loader and artifact rights permit. Screen NotaGen-small and MIDI-RWKV as alternatives, and MIDI-GPT as a restricted control comparator. Measure trade-offs by the documented protocol. |
| 1.5 | 1 | P1, 1.4 | Integrate a neural adapter only if it meets rights, latency, adherence and quality gates. Prepare an ADR recording the measured decision. |
| 2.1 | 2 | P0, 1.2 | Add transactional SQLite versioned history, feedback and profiles. Check restart persistence, duplicate submissions and reset behavior. |
| 2.2 | 2 | P0, 2.1 | Extract features and rank a fixed candidate pool. Verify synthetic holdout, cold start, explicit overrides, ties and multiple sessions. |
| 2.3 | 2 | P0, 2.2 | Conduct blinded comparison pilot, report effect sizes and confidence intervals. Keep generator revisions fixed for ranking comparisons. |
| 3.1 | 3 | P0, 1.3 and 2.1 | Serve local API, same-origin offline studio, bounded generation queue and cancellation. Test origins, malformed inputs and restart. |
| 3.2 | 3 | P0, 3.1 and 2.2 | Implement piano roll, preview, A/B feedback, history and verified MIDI export from the saved score. Perform keyboard and accessibility smoke checks. |
| 4.1 | 4 | P1, 2.3 | Freeze evaluation prompts and privacy-preserving protocol, compare groups A–D and report statistical uncertainty. Prototype E only if D exposes a measured gap. |
| 4.2 | 4 | P2, 1.4 | Investigate ONNX or quantization if baseline CPU latency/memory prevents adoption. Require quality/constraint parity within published tolerances. |
| 5.1 | 5 | P0, 3.2 and 4.1 | Verify clean install, license bill of materials, artifact notices, documentation, offline demo and release artifacts. Prepare AI Lounge announcement for owner review and obtain explicit release authorization. |

## Risks and open decisions

| Risk or decision | Consequence | Resolution |
| --- | --- | --- |
| Restricted or unclear neural weight/data rights | Delays a bundled neural model | Keep the default package functional offline. Establish artifact-level approval before integration. Ask whether a separate research download is acceptable if no eligible weight qualifies. |
| Weak variation or soft-prompt following | Ranking cannot favor options the generator never produces | Measure candidate diversity and constraint satisfaction on common prompts. Track rejection rates. Use profile ranking only over valid diverse candidates. |
| Sparse feedback and taste drift | Apparent gains from overfit, fatigue or exposure order | Prior shrinkage, randomized A/B, stable feature snapshots, blocked splits and reset. Decide later whether to retain context across sessions. |
| Legacy and modern I/O mismatch | Misleading attribution of improvements | Maintain a common compatible subset, record unsupported controls, and report A1 separately from any repaired legacy variant. |
| CPU/VRAM target misses | Delays interaction on laptop or 4 GB GPU | Enforce context/window budgets, measure end-to-end latency and use sequential candidates. Additional institutional hardware requires separate permission. |
| Data privacy and accidental Git inclusion | Preferences or imported music could be exposed | Store profiles and artifacts outside Git. Verify reset, export boundaries and backup policy before release. |
| Widening product scope | Delays testable personalization | Owner to confirm the 4–8 bar MVP with MIDI export and a concise English prompt vocabulary, including which instruments/modes are required. |
| Research recruitment and consent | Limits claims about users | Decide intended pilots and consent for any data collection. With no listener study, present offline evaluation and outcomes as such. |

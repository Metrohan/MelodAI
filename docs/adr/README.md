# Proposed architecture decisions

| ADR | Decision |
| --- | --- |
| [0001](0001-baseline-and-generation.md) | Keep the legacy commit and provide a CPU baseline with optional model adapters. |
| [0002](0002-score-and-tokenizer.md) | Own canonical score events and isolate tokenizer versions. |
| [0003](0003-local-preference-ranking.md) | Store local preference feedback and learn a lightweight ranker with a frozen generator. |
| [0004](0004-local-studio-and-artifacts.md) | Use a loopback studio and separately governed model and audio assets. |
| [0005](0005-phase1-default-engine.md) | Ship the CPU baseline in the development preview and gate neural adapters on evidence. |

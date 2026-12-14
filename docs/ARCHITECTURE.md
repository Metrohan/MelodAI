# Proposed MelodAI 2.0 architecture

**Status** Proposed for owner review. See the [decision records](adr/README.md).

```mermaid
flowchart TD
    Studio[Local studio or CLI] --> Intent[Prompt parser and explicit controls]
    Profile[SQLite preference profile] --> Intent
    Intent --> Request[Resolved musical constraints]
    Request --> Generator[Generator adapter]
    Generator --> Validator[Canonical score and validation]
    Validator --> Pool[Immutable candidate pool]
    Pool --> Ranker[Feature-based ranker]
    Profile --> Ranker
    Ranker --> Studio
    Studio --> Preview[Audio preview, piano roll and MIDI export]
    Studio --> Feedback[Ratings and pairwise feedback]
    Feedback --> Learner[Local preference update]
    Learner --> Profile
```

## Boundaries

| Module | Responsibility and invariant |
| --- | --- |
| Intent parser | Resolve bounded English musical vocabulary. Expose parsed constraints for edits. Precedence is explicit control, interpreted prompt, explicitly enabled profile, then application default. Report ambiguous terms and unsupported constraints with actionable validation errors. Keep inference offline. |
| Score and MIDI | Versioned score with ticks-per-quarter, tracks, instrument/channel, tempo and meter, note start/end/pitch/velocity and bar ranges. Retain release-quality canonical events independently of the model's token grid. MIDI is derived from those events. |
| Generation | Generator exposes capabilities and produces canonical candidates from a typed request, seed and bounded sampler. Use one RNG per request/candidate and record backend/device/versions. Run optional neural adapter inference sequentially, cap attempts, and expose failures and fallback explicitly. Load model weights lazily. |
| Theory and validation | Separate hard rules (accepted tempo and meter, MIDI range, allowed programs, no negative durations, total length) from soft musical features. For strict scale mode validate pitched tracks against scale under stated exceptions. Tempo/program changes are declared transformations with audible regression fixtures. Avoid silently transposing or repairing notes. |
| Persistence | Local SQLite stores profile, generation requests, composition candidates, features, feedback, learned model revision and migrations. Commit candidate and provenance together. Use foreign keys and transactional feedback updates, stable request/candidate IDs, idempotent feedback submissions and a model version derived from stored events. Keep one user profile by default. |
| Studio and renderer | Serve the UI from one loopback origin. Endpoints cover generation/cancel, candidate preview/export/history, preference edit/reset and feedback. The browser schedules playback against the canonical score using an offline synth. Provide basic keyboard support and labels on piano roll and feedback. Use DAW editing through MIDI; velocity editing, WAV and external SoundFonts follow later. |
| Local safety | Resource limits on MIDI import and generation, no arbitrary path output, bounded input schemas, no default remote clients, check Host/origin and protect state writes from cross-origin web pages. Prefer fixed-origin list and per-run token if needed. Never deserialize untrusted executable checkpoints. App data, logs, experiments and profiles stay outside source control. |

## Preference learning

Store explicit settings independently of observations. Version feature vectors and standardize them using training data only. Use tempo distance to preference range, pitch classes, track/instrument indicators, note density, syncopation and chord-tone/transition proxies. Normalize for generated length and disregard irrelevant features when user intent already fixes a property.

Rank by explicit prior at cold start. A/B comparisons produce a feature difference and binary outcome. Train a small regularized logistic scorer, shrink sparse estimates toward the prior, and keep ties/skips visible for evaluation. Later add optional prior-weighted retrieval for recurring contexts. Reset removes learned feedback and derived weights transactionally while leaving composition history available as a separately managed local resource. Exports should exclude feedback by default. The generator model stays frozen.

## MVP acceptance

- Text prompt plus explicit tempo, key/scale and instruments. Produce four 4–8 bar candidates, playable in the piano roll and exportable as MIDI. Expose the seed, resolved settings and engine. User changes to explicit constraints take effect as a new request.
- Without network or model weights, generate via CPU fallback. With an approved optional adapter installed, use the same validation, history, playback and feedback contract. Pin generator and environment when comparing output hashes across restarts.
- Store composition history and pairwise feedback locally. A/B selection, skip, and preference edit and reset work after restart. A deterministic scripted preference must make the scorer change rank on held-out candidate pairs. A listener-facing improvement claim requires the experiment below.
- Exclude voice/lyrics, commercial-length songs, foundation model training, hosted SaaS, social or mobile apps, collaborative editing, a full DAW and advanced audio exports from the MVP.

## Evaluation design

| Group | Configuration | Comparison |
| --- | --- | --- |
| A | Legacy LSTM, pinned and reproducibly recovered, external player stubbed in headless runs | Compare as a historical reference on compatible fixtures. Record its input and unsupported controls. |
| B | Modern generator with baseline selection and no profile | Reference for composition quality and latency. |
| C | B plus explicit preferences as defaults | Measure request success and cold-start benefit with consistent offline instructions. |
| D | Same valid candidate pool as B/C, with learned ranking | Isolate ranker lift. Use held-out prompts and randomized order on blinded paired comparisons. |
| E | D plus adaptive context or retrieval | Exploratory phase after D. Version and audit stored contexts. |

Use a pre-registered primary endpoint of D vs. B preference win rate on unseen pairs for the same listener and candidate pool. Randomize side, counterbalance and equalize loudness/synth, track ties and skips, and cluster a bootstrap interval by listener and prompt (or pre-specify a comparable hierarchical analysis). Report sample size, uncertainty, candidate availability and attrition. Treat learning iterations and cold start as secondary, report prediction accuracy and calibration, and report average ratings separately. Start with a small pilot for variance and power planning. Distinguish statistically supported lift in preference from objective musical proxies. See [hardware and metric protocol](MODEL_COMPARISON.md#hardware-validation-gate).

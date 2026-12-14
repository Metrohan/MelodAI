# ADR 0004 · Local studio and artifacts

**Status** Proposed, 2026-12-14.

**Problem and decision.** Provide accessible editing/preview and a clean local distribution path. Serve a same-origin loopback FastAPI/React studio with synthesized browser previews, a bounded generation queue and versioned local history. Package the core independently from optional checkpoints, interpreters, rendering assets and research dependencies.

**Alternatives.** Extending Tkinter carries concurrency and playback issues already visible in the legacy GUI. Hosted infrastructure introduces operational and privacy costs. Bundling SoundFonts or FluidSynth immediately requires additional notice and asset obligations.

**Cost and licensing.** Rendering simple synth voices is client-side. A single local process and bounded worker limit memory and simplify deployment. Integration is medium for timing and UI. Runtime library terms are permissive for the baseline. Audit assets independently against the licensing manifest.

**Verification.** Clean install and offline generation, preview parity with exported MIDI, request cancellation, local-only default binding, cross-origin denial, history and accessibility smoke checks.

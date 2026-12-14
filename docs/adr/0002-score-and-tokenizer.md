# ADR 0002 · Score and tokenizer

**Status** Proposed, 2026-12-14.

**Problem and decision.** A flattened pitch sequence loses editable information. Use an integer tick-based score, explicit track and timing metadata, and Mido MIDI I/O. Keep upstream tokenizers behind adapter boundaries. Use MidiTok REMI+ as the first own-model tokenization candidate.

**Alternatives.** Keeping music21 streams as the shared contract couples the API to implicit transformations and a larger dependency. Treating token IDs as history ties edits and exports to a particular checkpoint. TSD/Structured/BPE stay in the comparative test matrix.

**Cost and licensing.** Encoding/export is linear in the event count after ordering and costs CPU time only. Integration is moderate due to overlapping notes, tempo and MIDI timebase. Mido and MidiTok are MIT. A serialized learned BPE vocabulary inherits its own training and provenance review.

**Verification.** Use note equivalence fixtures at declared quantization, metadata round-trip, event ordering and score hash invariants. Evaluate p95 tokens/bar, reconstruction error and latency before selecting a model-owned codec.

# Legacy architecture

Audited commit [7a66dc1](https://github.com/Metrohan/MelodAI/tree/7a66dc1af675461f3e01acc2eb7e7767ae5668da).

```mermaid
flowchart TD
    Input[Random .mid from local folder] --> Parse[music21 flattened Note objects]
    Parse --> Prep[32-pitch windows and local pitch vocabulary]
    Prep --> Fit[CLI fits LSTM for 150 epochs]
    Prep --> Init[GUI initializes fresh LSTM]
    Fit --> Sample[Sample 64 pitches]
    Init --> Sample
    Sample --> Arrange[Random rhythm and chords plus fixed percussion]
    Arrange --> MIDI[MIDI file and operating-system opener]
    MIDI --> Rate[Rating from 1 to 5]
    Rate --> Q[In-memory action score and best melody]
    Q --> Export[Rearrange and export the highest-rated melody]
```

| Stage | Source | Actual behavior |
| --- | --- | --- |
| Input and featurization | `src/data_utils.py:6–37` | Parses one file, flattens parts, keeps individual Note events and drops Chord objects. Timing and part identity are lost at the window stage. Uses a sorted pitch vocabulary specific to the chosen file. A corpus is effectively a source of randomly selected single-file examples. |
| Training | `src/model.py:12–20`, `src/main.py:68–84` | Two 128-unit LSTMs, dropout 0.3, a 64-unit Dense layer and a per-pitch softmax. Adam and categorical cross-entropy. Parameter count is `206,400 + 65V`, where V is the file's pitch vocabulary size. Starts from fresh weights each CLI run with no train/test split, model writer, or loader. |
| Sampling | `src/model.py:22–41` | Autoregressive categorical draws after temperature scaling. CLI starts from already normalized input, which gets divided by vocabulary size again. Subsequent appended tokens are raw indices. GUI reverses normalization for the initial seed but uses untrained weights. |
| Arrangement | `src/smart_chords.py:5–82`, `src/main.py:11–44` | Infers key, picks a fixed functional progression at random, assigns durations from 0.25/0.5/1 beats and layers a fixed percussion pattern. Melody, chords and percussion are exported as separate parts. Harmony assumes 0.5 beats per note and can diverge from actual melody duration. Chord pitch lists omit the root and most quality rules follow major-scale degrees even if the inferred mode is minor. |
| Feedback | `src/agent.py:4–24`, `src/main.py:83–103`, `src/ui.py:78–110` | State is the exact pitch tuple. Update is exponential smoothing of an immediate rating. `gamma` is unused. Both callers update `same` directly and neither calls `choose_action`. The current session tracks the highest-rated melody, then rerandomizes its arrangement during export. Grades never influence the next generated candidate. |
| Presentation | `src/ui.py:16–114` | Tkinter selects a folder, creates a composer on a worker thread, exports and opens MIDI, collects a rating, and saves a best melody. The UI can invoke widgets from that thread, starts a second Tk root for a rating, and has shared mutable candidate state and fixed output paths. |

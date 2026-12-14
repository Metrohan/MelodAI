from io import BytesIO

from mido import Message, MetaMessage, MidiFile, MidiTrack, bpm2tempo

from melodai.score import BEATS_PER_BAR, PROGRAMS, TICKS_PER_BEAT, Score, midi_key_signature


def encode_midi(score: Score) -> bytes:
    midi = MidiFile(type=1, ticks_per_beat=TICKS_PER_BEAT)
    conductor = MidiTrack(
        [
            MetaMessage("set_tempo", tempo=bpm2tempo(score.bpm)),
            MetaMessage("time_signature", numerator=BEATS_PER_BAR, denominator=4),
            MetaMessage("key_signature", key=midi_key_signature(score.tonic, score.scale)),
            MetaMessage("text", text=f"MelodAI scale: {score.tonic} {score.scale}"),
            MetaMessage("end_of_track", time=score.duration),
        ]
    )
    midi.tracks.append(conductor)

    for channel, part in enumerate(score.tracks):
        target = midi.add_track(name=part.instrument)
        target.append(Message("program_change", channel=channel, program=PROGRAMS[part.instrument]))
        # MIDI note-off must precede a new note-on at the same tick and pitch.
        events = [
            event
            for note in part.notes
            for event in ((note.start, note.pitch, note.velocity), (note.end, note.pitch, 0))
        ]
        tick = 0
        for time, pitch, velocity in sorted(events):
            kind = "note_on" if velocity else "note_off"
            target.append(
                Message(kind, channel=channel, note=pitch, velocity=velocity, time=time - tick)
            )
            tick = time
        target.append(MetaMessage("end_of_track", time=score.duration - tick))

    buffer = BytesIO()
    midi.save(file=buffer)
    return buffer.getvalue()

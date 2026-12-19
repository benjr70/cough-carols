# Cough Carols

Turns recordings of people coughing into Christmas songs. Each cough is
pitch-shifted to a note of the melody.

Needs `python3` with `numpy`, plus `ffmpeg`, `rubberband` and (for recording)
PipeWire's `pw-record`.

## Record

```
./record.sh maria
```

Cough 5-10 times, about a second apart, then press Ctrl+C. This saves
`coughs/maria.wav`. One file per person; any format ffmpeg reads works, so
phone recordings can be dropped into `coughs/` too.

## Render

```
python3 cough_carols.py                 # every song
python3 cough_carols.py jingle_bells    # just one
```

Output goes to `out/`:

- `out/<name>/` - each person solo
- `out/everyone_turns/` - people take turns bar by bar
- `out/everyone_chorus/` - everyone coughs every note together

Options: `--tempo 1.2` changes speed, `--tune 0.5` blends in a resonance at
each note (more recognisable, less coughy), `--bells 0.2` adds a quiet guide
melody. Run with `--help` for the song list.

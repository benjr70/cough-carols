#!/usr/bin/env python3
"""Cough Carols: turn recordings of people coughing into Christmas songs.

Usage:
    python3 cough_carols.py                    # every song, coughs from ./coughs
    python3 cough_carols.py jingle_bells       # one song
    python3 cough_carols.py --tune 0.35        # blend in a tone so the tune is clearer
    python3 cough_carols.py my_tune            # a MIDI file of your own, from ./midi

Put one audio file per person in ./coughs (any format ffmpeg reads). Each file
can hold several coughs; they are split apart automatically.
"""
import argparse
import bisect
import hashlib
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

SR = 44100
HERE = Path(__file__).resolve().parent

# (midi note, beats). All melodies are public domain.
E, G, C, D, F = 64, 67, 60, 62, 65
SONGS = {
    "jingle_bells": dict(bpm=200, bar=4, notes=[
        (E, 1), (E, 1), (E, 2), (E, 1), (E, 1), (E, 2),
        (E, 1), (G, 1), (C, 1.5), (D, .5), (E, 4),
        (F, 1), (F, 1), (F, 1.5), (F, .5), (F, 1), (E, 1), (E, 1), (E, .5), (E, .5),
        (E, 1), (D, 1), (D, 1), (E, 1), (D, 2), (G, 2),
        (E, 1), (E, 1), (E, 2), (E, 1), (E, 1), (E, 2),
        (E, 1), (G, 1), (C, 1.5), (D, .5), (E, 4),
        (F, 1), (F, 1), (F, 1.5), (F, .5), (F, 1), (E, 1), (E, 1), (E, .5), (E, .5),
        (G, 1), (G, 1), (F, 1), (D, 1), (C, 4),
    ]),
    "deck_the_halls": dict(bpm=170, bar=4, notes=(
        [(67, 1.5), (65, .5), (64, 1), (62, 1), (60, 1), (62, 1), (64, 1), (60, 1),
         (62, .5), (64, .5), (65, .5), (62, .5), (64, 1.5), (62, .5), (60, 1), (59, 1), (60, 2), (None, 2)] * 2
        + [(62, 1.5), (64, .5), (65, 1), (62, 1), (64, 1.5), (65, .5), (67, 1), (62, 1),
           (64, .5), (66, .5), (67, 1), (69, .5), (71, .5), (72, 1), (71, 1), (69, 1), (67, 2), (None, 2),
           (67, 1.5), (65, .5), (64, 1), (62, 1), (60, 1), (62, 1), (64, 1), (60, 1),
           (69, .5), (69, .5), (69, .5), (69, .5), (67, 1.5), (65, .5), (64, 1), (62, 1), (60, 2)])),
    "joy_to_the_world": dict(bpm=120, bar=4, notes=[
        (72, 1), (71, .75), (69, .25), (67, 1.5), (65, .5), (64, 1), (62, 1), (60, 1.5),
        (67, .5), (69, 1.5), (69, .5), (71, 1.5), (71, .5), (72, 1.5),
        (72, .5), (72, .5), (71, .5), (69, .5), (67, .5), (67, .75), (65, .25), (64, .5),
        (72, .5), (72, .5), (71, .5), (69, .5), (67, .5), (67, .75), (65, .25), (64, .5),
        (64, .5), (64, .5), (64, .5), (64, .5), (64, .25), (65, .25), (67, 1.5),
        (65, .25), (64, .25), (62, .5), (62, .5), (62, .5), (62, .25), (64, .25), (65, 1.5),
        (64, .25), (62, .25), (60, .5), (72, 1), (69, .5), (67, .75), (65, .25), (64, .5), (65, .5),
        (64, 1), (62, 1), (60, 2),
    ]),
    "we_wish_you": dict(bpm=180, bar=3, pickup=1, notes=(
        [(67, 1),
         (72, 1), (72, .5), (74, .5), (72, .5), (71, .5), (69, 1), (69, 1), (69, 1),
         (74, 1), (74, .5), (76, .5), (74, .5), (72, .5), (71, 1), (67, 1), (67, 1),
         (76, 1), (76, .5), (77, .5), (76, .5), (74, .5), (72, 1), (69, 1), (67, .5), (67, .5),
         (69, 1), (74, 1), (71, 1), (72, 2)] * 2)),
    "carol_of_the_bells": dict(bpm=190, bar=3, notes=(
        [(70, 1), (69, .5), (70, .5), (67, 1)] * 8
        + [(74, 1), (72, .5), (74, .5), (70, 1)] * 4
        + [(79, 1), (79, .5), (79, .5), (77, .5), (75, .5), (74, 1), (74, .5), (74, .5), (72, .5), (70, .5),
           (72, 1), (72, .5), (72, .5), (74, .5), (72, .5), (67, 1), (67, .5), (67, .5), (67, 1)]
        + [(70, 1), (69, .5), (70, .5), (67, 1)] * 2 + [(67, 3)])),
    "jolly_old_st_nicholas": dict(bpm=190, bar=4, notes=(
        [(71, 1)] * 4 + [(69, 1), (69, 1), (69, 2)] + [(67, 1)] * 4 + [(71, 4)]
        + [(64, 1)] * 4 + [(62, 1), (62, 1), (67, 2), (69, 1), (67, 1), (69, 1), (71, 1), (69, 4)]
        + [(71, 1)] * 4 + [(69, 1), (69, 1), (69, 2)] + [(67, 1)] * 4 + [(71, 4)]
        + [(64, 1)] * 4 + [(62, 1), (62, 1), (67, 2), (69, 1), (67, 1), (69, 1), (71, 1), (67, 4)])),
    "good_king_wenceslas": dict(bpm=180, bar=4, notes=(
        [(67, 1), (67, 1), (67, 1), (69, 1), (67, 1), (67, 1), (62, 2),
         (64, 1), (62, 1), (64, 1), (66, 1), (67, 2), (67, 2)] * 2
        + [(74, 1), (72, 1), (71, 1), (69, 1), (71, 1), (69, 1), (67, 2),
           (64, 1), (62, 1), (64, 1), (66, 1), (67, 2), (67, 2),
           (62, 1), (62, 1), (64, 1), (66, 1), (67, 1), (67, 1), (69, 2),
           (74, 1), (72, 1), (71, 1), (69, 1), (67, 2), (72, 2), (67, 4)])),
    "angels_we_have_heard": dict(bpm=170, bar=4, notes=(
        [(69, 1), (69, 1), (69, 1), (72, 1), (72, 1.5), (70, .5), (69, 2),
         (69, 1), (67, 1), (69, 1), (72, 1), (69, 1.5), (67, .5), (65, 2)] * 2
        + [(72, 2), (74, .5), (72, .5), (70, .5), (69, .5), (70, 2), (72, .5), (70, .5), (69, .5), (67, .5),
           (69, 2), (70, .5), (69, .5), (67, .5), (65, .5), (67, 3), (60, 1),
           (65, 1), (67, 1), (69, 1), (70, 1), (69, 2), (67, 2)] * 2
        + [(65, 4)])),
    "god_rest_ye_merry": dict(bpm=190, bar=4, pickup=1, notes=(
        [(64, 1), (64, 1), (71, 1), (71, 1), (69, 1), (67, 1), (66, 1), (64, 1), (62, 1),
         (64, 1), (66, 1), (67, 1), (69, 1), (71, 3)] * 2
        + [(71, 1), (72, 1), (69, 1), (71, 1), (72, 1), (74, 1), (76, 1), (71, 1), (69, 1),
           (67, 1), (64, 1), (66, 1), (67, 1), (69, 2), (67, 1), (69, 1),
           (71, 2), (72, 1), (71, 1), (71, 1), (69, 1), (67, 1), (66, 1), (64, 2), (67, .5), (66, .5), (64, 1),
           (69, 2), (67, 1), (69, 1), (71, 1), (72, 1), (74, 1), (76, 1),
           (71, 1), (69, 1), (67, 1), (66, 1), (64, 3)])),
    "we_three_kings": dict(bpm=200, bar=3, notes=(
        [(71, 2), (69, 1), (67, 2), (64, 1), (66, 1), (67, 1), (66, 1), (64, 3)] * 2
        + [(67, 2), (67, 1), (69, 2), (69, 1), (71, 2), (71, 1), (74, 1), (72, 1), (71, 1),
           (69, 1), (71, 1), (69, 1), (67, 2), (66, 1), (64, 3)])),
    "o_christmas_tree": dict(bpm=120, bar=3, pickup=1, notes=(
        [(60, 1), (65, .75), (65, .25), (65, 1), (67, 1), (69, .75), (69, .25), (69, 1.5), (69, .5),
         (67, .5), (69, .5), (70, 1), (64, 1), (67, 1), (65, 1)] * 2
        + [(None, .5), (72, .5), (72, .5), (69, .5), (74, 1.5), (72, .5), (72, .5), (70, .5), (70, 1.5), (70, .5),
           (70, .5), (67, .5), (72, 1.5), (70, .5), (70, .5), (69, .5), (69, 1),
           (60, 1), (65, .75), (65, .25), (65, 1), (67, 1), (69, .75), (69, .25), (69, 1.5), (69, .5),
           (67, .5), (69, .5), (70, 1), (64, 1), (67, 1), (65, 2)])),
    "silent_night": dict(bpm=110, bar=3, notes=(
        [(67, 1.5), (69, .5), (67, 1), (64, 3)] * 2
        + [(74, 2), (74, 1), (71, 3), (72, 2), (72, 1), (67, 3)]
        + [(69, 2), (69, 1), (72, 1.5), (71, .5), (69, 1), (67, 1.5), (69, .5), (67, 1), (64, 3)] * 2
        + [(74, 2), (74, 1), (77, 1.5), (74, .5), (71, 1), (72, 3), (76, 3),
           (72, 1), (67, 1), (64, 1), (67, 1.5), (65, .5), (62, 1), (60, 3)])),
    "auld_lang_syne": dict(bpm=130, bar=4, pickup=1, notes=[
        (60, 1), (65, 1.5), (65, .5), (65, 1), (69, 1), (67, 1.5), (65, .5), (67, 1), (69, 1),
        (65, 1.5), (65, .5), (69, 1), (72, 1), (74, 3),
        (74, 1), (72, 1.5), (69, .5), (69, 1), (65, 1), (67, 1.5), (65, .5), (67, 1), (69, 1),
        (65, 1.5), (62, .5), (62, 1), (60, 1), (65, 3),
    ]),
}


def read_midi(path, part=None):
    """Read a melody from a standard MIDI file as a song (bpm, bar, notes).

    A "part" is one channel of one track. Chords are reduced to their top note.
    """
    data = Path(path).read_bytes()
    if data[:4] != b"MThd":
        sys.exit(f"{path} is not a MIDI file")
    ntracks, division = int.from_bytes(data[10:12], "big"), int.from_bytes(data[12:14], "big")
    if division & 0x8000:
        sys.exit(f"{path} uses SMPTE timing, which is not supported")
    pos, tempos, bar, parts, names = 14, [], 4, {}, {}
    velocities, controls = {}, {}  # note velocities per part; volume/expression changes per channel

    def varlen(i):
        v = 0
        while True:
            v = (v << 7) | (data[i] & 0x7F)
            i += 1
            if not data[i - 1] & 0x80:
                return v, i

    for track in range(ntracks):
        if data[pos:pos + 4] != b"MTrk":
            break
        end = pos + 8 + int.from_bytes(data[pos + 4:pos + 8], "big")
        i, tick, status = pos + 8, 0, 0
        while i < end:
            delta, i = varlen(i)
            tick += delta
            if data[i] & 0x80:
                status = data[i]
                i += 1
            if status == 0xFF:  # meta event
                kind = data[i]
                n, i = varlen(i + 1)
                if kind == 0x51:
                    tempos.append((tick, int.from_bytes(data[i:i + 3], "big")))
                elif kind == 0x03:
                    names.setdefault(track, data[i:i + n].decode("latin-1").strip())
                elif kind == 0x58:
                    bar = data[i] * 4 / 2 ** data[i + 1]
                i += n
            elif status in (0xF0, 0xF7):  # sysex
                n, i = varlen(i)
                i += n
            else:
                kind, channel = status & 0xF0, status & 0x0F
                if kind == 0x90 and data[i + 1] > 0 and channel != 9:  # note on, not drums
                    parts.setdefault((track, channel), []).append((tick, data[i]))
                    velocities.setdefault((track, channel), []).append(data[i + 1])
                elif kind == 0xB0 and data[i] in (7, 11):  # channel volume, expression
                    controls.setdefault((channel, data[i]), []).append((tick, data[i + 1]))
                i += 1 if kind in (0xC0, 0xD0) else 2
        pos = end
    if not parts:
        sys.exit(f"No notes found in {path}")

    keys = sorted(parts)

    def control(channel, number, tick, default):
        """Value of a channel controller at a moment in the song."""
        events = sorted(controls.get((channel, number), []))
        n = bisect.bisect_right(events, (tick, 128))
        return events[n - 1][1] if n else default

    # How loud the file mixes each part: note velocity times the channel's volume
    # and expression settings, on the squared curve MIDI synths use.
    levels = {}
    for k in keys:
        loud = [(v / 127) ** 2 * (control(k[1], 7, t, 100) * control(k[1], 11, t, 127) / 127 ** 2) ** 2
                for (t, _), v in zip(parts[k], velocities[k])]
        levels[k] = float(np.mean(loud))
    loudest = max(levels.values())
    levels = {k: max(v / loudest, 0.05) for k, v in levels.items()}

    print(f"  {Path(path).name}: parts found")
    for n, k in enumerate(keys, 1):
        pitches = [q for _, q in parts[k]]
        label = f' "{names[k[0]]}"' if names.get(k[0]) else ""
        print(f"    {n}:{label} track {k[0] + 1} channel {k[1] + 1}, {len(pitches)} notes, "
              f"pitch range {min(pitches)}-{max(pitches)}, mix level {levels[k]:.0%}")
    if part is None:
        part = "all"  # every part, layered under the melody
    chosen = list(range(1, len(keys) + 1)) if part == "all" else part if isinstance(part, list) else [part]
    if part == "all":  # lead with the part that would have been picked by default
        lead = read_midi_default(keys, parts, names, announce=len(keys) > 1)
        chosen.remove(lead)
        chosen.insert(0, lead)
        # Drop doubled parts (the same rhythm recorded twice, e.g. left and right).
        seen, unique = [], []
        for c in chosen:
            rhythm = sorted({t for t, _ in parts[keys[c - 1]]})
            if rhythm in seen:
                print(f"    skipping part {c}: it doubles another part")
                continue
            seen.append(rhythm)
            unique.append(c)
        chosen = unique
    for c in chosen:
        if not 1 <= c <= len(keys):
            sys.exit(f"--midi-part must be between 1 and {len(keys)}")
    if len(chosen) > 1:
        print(f"    layering parts {', '.join(map(str, chosen))} (first is the lead)")

    tops = []
    for c in chosen:
        top = {}
        for tick, pitch in parts[keys[c - 1]]:
            top[tick] = max(pitch, top.get(tick, 0))
        tops.append(top)
    first = min(min(t) for t in tops)
    last_tick = max(max(t) for t in tops)
    # Follow tempo changes: turn ticks into seconds, then treat one second as one beat.
    tempos = sorted(tempos) or [(0, 500000)]
    if tempos[0][0] > 0:
        tempos.insert(0, (0, 500000))

    def seconds(tick):
        total = 0.0
        for (t0, us), (t1, _) in zip(tempos, tempos[1:] + [(float("inf"), 0)]):
            if tick <= t0:
                break
            total += (min(tick, t1) - t0) / division * us / 1e6
        return total

    # Every layer starts at the same moment, padded with a rest where it enters late.
    end = seconds(last_tick + 2 * division)
    layers = []
    for top in tops:
        ticks = sorted(top)
        times = [seconds(t) for t in ticks] + [end]
        notes = [(top[t], b - a) for t, a, b in zip(ticks, times, times[1:])]
        lead_in = times[0] - seconds(first)
        layers.append(([(None, lead_in)] if lead_in > 0 else []) + notes)
    ticks = [last_tick]
    # Bar length in seconds, from the tempo in force for the longest stretch.
    spans = {}
    for (t0, us), (t1, _) in zip(tempos, tempos[1:] + [(max(ticks[-1], tempos[-1][0]) + 1, 0)]):
        spans[us] = spans.get(us, 0) + t1 - t0
    main = max(spans, key=spans.get)
    return dict(bpm=60, bar=bar * main / 1e6, notes=layers[0], backing=layers[1:],
                levels=[levels[keys[c - 1]] for c in chosen])


def read_midi_default(keys, parts, names, announce=False):
    """Pick the melody: a track labelled as the tune if there is one, else the busiest."""
    named = [n for n, k in enumerate(keys)
             if any(w in names.get(k[0], "").lower() for w in ("melod", "vocal", "lead", "voice"))]
    pool, why = (named, "named as the melody") if named else (range(len(keys)), "most notes")
    part = 1 + max(pool, key=lambda n: len(parts[keys[n]]))
    if announce:
        print(f"    lead is part {part} ({why}); choose parts yourself with --midi-part")
    return part


def load(path, highpass=False):
    # The high-pass removes mic thumps and rumble, which otherwise swamp the pitch estimate.
    filt = ["-af", "highpass=f=90,highpass=f=90"] if highpass else []
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(path), *filt, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
        check=True, capture_output=True).stdout
    return np.frombuffer(raw, dtype=np.float32).astype(np.float64)


def save(path, x):
    pcm = (np.clip(x, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def split_coughs(x):
    """Cut a recording into individual coughs by loudness."""
    hop = SR // 100
    n = len(x) // hop
    if n < 5:
        return []
    rms = np.sqrt((x[:n * hop].reshape(n, hop) ** 2).mean(axis=1))
    thresh = max(0.1 * rms.max(), 4 * np.percentile(rms, 20))
    loud = rms > thresh
    segs, start, quiet = [], None, 0
    for i, on in enumerate(list(loud) + [False] * 12):
        if on:
            start = i if start is None else start
            quiet = 0
        elif start is not None:
            quiet += 1
            if quiet > 10:  # 100 ms of silence ends the cough
                segs.append((start, i - quiet + 1))
                start = None
    out = []
    for a, b in segs:
        if (b - a) < 6:  # shorter than 60 ms: a click, not a cough
            continue
        s = max(0, a * hop - SR // 50)
        e = min(len(x), b * hop + SR // 12, s + int(1.2 * SR))
        seg = x[s:e].copy()
        fade = SR // 200
        seg[:fade] *= np.linspace(0, 1, fade)
        seg[-fade * 4:] *= np.linspace(1, 0, fade * 4)
        out.append(seg / (np.abs(seg).max() + 1e-9) * 0.9)
    return out


def estimate_pitch(x):
    """Rough pitch of a cough (midi), from autocorrelation of its loudest part."""
    win = 4096
    if len(x) > win:
        env = np.convolve(x ** 2, np.ones(win), "valid")
        i = int(env.argmax())
        x = x[i:i + win]
    x = (x - x.mean()) * np.hanning(len(x))
    spec = np.abs(np.fft.rfft(x, 4 * len(x))) ** 2
    ac = np.fft.irfft(spec)
    lo, hi = SR // 500, SR // 90  # search 90-500 Hz
    seg = ac[lo - 1:hi + 1]
    peaks = np.nonzero((seg[1:-1] > seg[:-2]) & (seg[1:-1] >= seg[2:]))[0]
    if len(peaks) == 0:
        return 57.0  # no pitch found: assume a mid-range cough
    lag = lo + int(peaks[seg[1:-1][peaks].argmax()])
    return 69 + 12 * np.log2(SR / lag / 440)


_shifted = {}  # shifted coughs already loaded this run


def pitch_shift(x, semis, cache):
    if abs(semis) < 0.05:
        return x
    key = (id(x), round(semis, 2))
    if key not in _shifted:
        name = hashlib.md5(x.tobytes() + f"{semis:.2f}".encode()).hexdigest()
        out = cache / f"{name}.wav"
        if not out.exists():
            src = cache / f"{name}_in.wav"
            save(src, x)
            subprocess.run(["rubberband", "-q", "-p", f"{semis:.2f}", str(src), str(out)],
                           check=True, capture_output=True)
            src.unlink()
        with wave.open(str(out), "rb") as w:
            _shifted[key] = np.frombuffer(w.readframes(w.getnframes()), dtype="<i2") / 32767
    return _shifted[key]


def resonate(x, midi, amount):
    """Blend in a comb filter ringing at the note, so the cough sings the pitch."""
    if amount <= 0:
        return x
    f0 = 440 * 2 ** ((midi - 69) / 12)
    padded = np.concatenate([x, np.zeros(SR // 2)])
    freqs = np.fft.rfftfreq(len(padded), 1 / SR)
    g = 0.985
    comb = np.fft.irfft(np.fft.rfft(padded) / (1 - g * np.exp(-2j * np.pi * freqs / f0)), len(padded))
    comb *= np.abs(x).max() / (np.abs(comb).max() + 1e-9)
    dry = np.concatenate([x, np.zeros(SR // 2)])
    return (1 - amount) * dry + amount * comb


def bell(midi, dur):
    t = np.arange(int(min(dur + 0.4, 1.5) * SR)) / SR
    f = 440 * 2 ** ((midi + 12 - 69) / 12)
    return (np.sin(2 * np.pi * f * t) + 0.4 * np.sin(2 * np.pi * 2.76 * f * t)) * np.exp(-t * 6) * 0.5


def render(song, people, tune, bells, cache, bpm_scale=1.0, chorus=False, backing_level=0.5, file_mix=True):
    spec = SONGS[song]
    beat = 60 / (spec["bpm"] * bpm_scale)
    pitches = [p for p, _ in spec["notes"] if p is not None]
    all_coughs = [c for coughs in people.values() for c in coughs]

    # Move the whole song to the key where the coughs need the least shifting.
    def cost(t):
        return sum(min(abs(p + t - c["pitch"]) for c in all_coughs) for p in pitches)
    transpose = min(range(-24, 25), key=cost)

    layers = [spec["notes"], *spec.get("backing", [])]
    total = max(sum(d for _, d in notes) for notes in layers) * beat + 3
    mix = np.zeros(int(total * SR))
    names = sorted(people)
    rng = np.random.default_rng(1225)
    for layer, notes in enumerate(layers):
        # Backing parts keep the balance the MIDI file gives them, relative to the lead.
        levels = spec.get("levels") if file_mix else None
        gain = 1.0 if layer == 0 else backing_level * (levels[layer] / levels[0] if levels else 1.0)
        shift = transpose
        if layer > 0:
            # Backing parts keep the key but move by octaves into the coughs' range.
            mid = np.median([p for p, _ in notes if p is not None]) + transpose
            shift += 12 * round((np.median([c["pitch"] for c in all_coughs]) - mid) / 12)
        pos = -spec.get("pickup", 0)
        last = max(i for i, (p, _) in enumerate(notes) if p is not None)
        for i, (p, d) in enumerate(notes):
            start = int((pos + spec.get("pickup", 0)) * beat * SR)
            bar = int(pos // spec["bar"]) if pos >= 0 else 0
            pos += d
            if p is None:
                continue
            target = p + shift
            # Chorus: everyone coughs every note. Otherwise people take turns bar by
            # bar (backing parts offset by one person) and all join the final note.
            singers = names if chorus or (i == last and layer == 0) else [names[(bar + layer) % len(names)]]
            for name in singers:
                note = target
                if len(names) > 1:
                    # Each person sings in the octave closest to their own coughs.
                    centre = np.median([c["pitch"] for c in people[name]])
                    note += 12 * round((centre - target) / 12)
                if chorus:
                    # Land a few milliseconds apart, like a real choir.
                    start = max(0, start + int(rng.integers(-SR // 60, SR // 60)))
                ranked = sorted(people[name], key=lambda c: abs(note - c["pitch"]))
                c = ranked[int(rng.integers(0, min(2, len(ranked))))]
                y = pitch_shift(c["audio"], note - c["pitch"], cache)
                y = resonate(y, note, tune)
                keep = min(len(y), int((d * beat * 1.15 + 0.12) * SR))
                y = y[:keep].copy()
                fade = min(keep, SR // 12)
                y[-fade:] *= np.linspace(1, 0, fade)
                mix[start:start + keep] += y[:len(mix) - start] * gain / np.sqrt(len(singers))
            if bells > 0 and layer == 0:
                b = bell(target, d * beat) * bells
                mix[start:start + len(b)] += b[:len(mix) - start]
    mix = mix[:int(np.nonzero(np.abs(mix) > 1e-4)[0][-1]) + SR // 4]
    return mix / np.abs(mix).max() * 0.89, transpose


def parse_parts(text):
    """--midi-part value: a number, several separated by commas (lead first), or 'all'."""
    if text.strip().lower() == "all":
        return "all"
    try:
        nums = [int(t) for t in text.split(",")]
    except ValueError:
        raise argparse.ArgumentTypeError("use a part number, a list like 5,1,8 or 'all'")
    return nums if len(nums) > 1 else nums[0]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("songs", nargs="*", help=f"songs to render (default all): {', '.join(SONGS)}")
    ap.add_argument("--coughs", default=HERE / "coughs", type=Path, help="folder with one audio file per person")
    ap.add_argument("--out", default=HERE / "out", type=Path)
    ap.add_argument("--tune", type=float, default=0.0,
                    help="0 = raw pitch-shifted coughs, 1 = heavily tuned (more recognisable, less coughy)")
    ap.add_argument("--bells", type=float, default=0.0, help="volume of a guide bell melody under the coughs (0-1)")
    ap.add_argument("--tempo", type=float, default=1.0, help="tempo multiplier")
    ap.add_argument("--midi-dir", default=HERE / "midi", type=Path,
                    help="folder of your own MIDI files; each is rendered as an extra song")
    ap.add_argument("--midi", type=Path, help="render just this one MIDI file")
    ap.add_argument("--midi-part", type=parse_parts,
                    help="which parts of a MIDI file to use (listed when run): one number, or several "
                         "like 5,1,8 to layer them with the first as the lead. Default: all parts")
    ap.add_argument("--backing-level", type=float, default=0.5,
                    help="volume of layered backing parts relative to the lead (0-1)")
    ap.add_argument("--flat-mix", action="store_true",
                    help="ignore the volume levels stored in a MIDI file and play all backing parts equally loud")
    ap.add_argument("--name", help="suffix added to output file names, to keep test renders apart")
    args = ap.parse_args()

    # Songs come from the built-in table plus any MIDI files in the midi folder.
    midi_files = {f.stem: f for f in sorted(args.midi_dir.glob("*")) if f.suffix.lower() in (".mid", ".midi")}
    if args.midi:
        if not args.midi.is_file():
            sys.exit(f"MIDI file not found: {args.midi}")
        midi_files[args.midi.stem] = args.midi
    for s in args.songs:
        if s not in SONGS and s not in midi_files:
            sys.exit(f"Unknown song '{s}'. Choose from: {', '.join([*SONGS, *midi_files])}")
    selected = list(args.songs)
    if args.midi:
        selected.append(args.midi.stem)
    elif not selected:
        selected = list(dict.fromkeys([*SONGS, *midi_files]))
    for name in selected:
        if name in midi_files:
            SONGS[name] = read_midi(midi_files[name], args.midi_part)
    files = sorted(f for f in args.coughs.glob("*") if f.is_file() and not f.name.startswith("."))
    if not files:
        sys.exit(f"No recordings found in {args.coughs}")

    people = {}
    for f in files:
        coughs = [dict(audio=a, pitch=estimate_pitch(a)) for a in split_coughs(load(f, highpass=True))]
        if not coughs:
            print(f"  {f.name}: no coughs detected (too quiet?) - skipped")
            continue
        people[f.stem] = coughs
        print(f"  {f.stem}: {len(coughs)} coughs, pitches "
              + " ".join(f"{c['pitch']:.0f}" for c in coughs))
    if not people:
        sys.exit("No usable coughs.")

    args.out.mkdir(exist_ok=True)
    cache = args.out / ".cache"
    cache.mkdir(exist_ok=True)
    # One folder per person, plus two group versions when there is more than one person.
    groups = {name: (False, {name: coughs}) for name, coughs in people.items()}
    if len(people) > 1:
        groups["everyone_turns"] = (False, people)
        groups["everyone_chorus"] = (True, people)
    for group, (chorus, members) in groups.items():
        folder = args.out / group
        folder.mkdir(exist_ok=True)
        print(f"  {group}:")
        for song in selected:
            mix, tr = render(song, members, args.tune, args.bells, cache, args.tempo, chorus, args.backing_level,
                             not args.flat_mix)
            wav = folder / f"{song}{'_' + args.name if args.name else ''}.wav"
            save(wav, mix)
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(wav), "-q:a", "2",
                            str(wav.with_suffix(".mp3"))], check=True)
            print(f"    wrote {wav.with_suffix('.mp3')}  ({len(mix) / SR:.0f}s, transposed {tr:+d} semitones)")

if __name__ == "__main__":
    main()

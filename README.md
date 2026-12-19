# Cough Carols

Everyone's sick for Christmas, so make the coughing festive. Record a few
people coughing and this turns the coughs into Christmas songs: each cough is
pitch-shifted to a note of the melody.

## What you need

- Python 3 with `numpy`
- `ffmpeg` (reads and writes audio)
- `rubberband` (the command-line pitch shifter)
- `pw-record` to record with the included script (comes with PipeWire, which
  most current Linux desktops already use). Not needed if you record some
  other way.

Install:

| System | Command |
| --- | --- |
| Arch / CachyOS | `sudo pacman -S python-numpy ffmpeg rubberband` |
| Debian / Ubuntu | `sudo apt install python3-numpy ffmpeg rubberband-cli` |
| Fedora | `sudo dnf install python3-numpy ffmpeg rubberband` |
| macOS (Homebrew) | `brew install numpy ffmpeg rubberband` |

Then get the code:

```
git clone https://github.com/benjr70/cough-carols.git
cd cough-carols
```

## 1. Record the coughs

One recording per person, named after them:

```
./record.sh maria
```

Cough, then press Ctrl+C to stop. This saves `coughs/maria.wav`. Running it
again with the same name replaces that person's recording.

For the best results:

- Cough 6-10 times, leaving about a second of silence between coughs. They are
  split apart automatically, and the silence is how it tells them apart.
- Vary them: high, low, short, long. More variety means less repetition.
- Use a quiet room, and stay close to the microphone but not right on it
  (breath hitting the mic makes a thump).

No PipeWire, or recording on a phone? Record any way you like and put the file
in the `coughs/` folder (create it if needed). Any format ffmpeg can read
works: wav, mp3, m4a, ogg and so on. The file name, minus its extension, is
used as the person's name. Every file in `coughs/` counts as a separate
person, so keep only one file each.

## 2. Make the songs

```
python3 cough_carols.py
```

This renders every song for everyone in `coughs/`, as both `.mp3` and `.wav`,
into `out/`:

| Folder | What it is |
| --- | --- |
| `out/<name>/` | That person coughing the songs solo |
| `out/everyone_turns/` | People take turns, swapping each bar, and all cough the last note |
| `out/everyone_chorus/` | Everyone coughs every note together, each in their own octave |

The two `everyone` folders only appear when there are two or more people.

Play one with any audio player, for example:

```
ffplay -nodisp -autoexit out/everyone_chorus/jingle_bells.mp3
```

To render only some songs, name them:

```
python3 cough_carols.py jingle_bells silent_night
```

Coughs are mostly noise, so on their own they carry a tune weakly. Adding
`--tune 0.35` blends a ringing tone at each note's pitch into the cough, which
makes songs much easier to recognise:

```
python3 cough_carols.py --tune 0.35
```

`0` (the default) is the raw pitch-shifted cough, and `1` is all tone and
barely a cough. Around `0.35` is a good balance; from about `0.5` up it starts
to sound like a bell playing along.

## Songs

`jingle_bells`, `deck_the_halls`, `joy_to_the_world`, `we_wish_you`,
`carol_of_the_bells`, `jolly_old_st_nicholas`, `good_king_wenceslas`,
`angels_we_have_heard`, `god_rest_ye_merry`, `we_three_kings`,
`o_christmas_tree`, `silent_night`, `auld_lang_syne`

Fast, bouncy songs work best. Songs with long held notes (Silent Night, Auld
Lang Syne) sound sparser, because a cough cannot be held.

## Using your own melodies (MIDI)

To cough along to a tune that is not built in, put a MIDI file (`.mid` or
`.midi`) in the `midi/` folder. Every file there is treated as an extra song,
named after the file:

```
cp ~/Downloads/my_tune.mid midi/
python3 cough_carols.py            # built-in songs plus everything in midi/
python3 cough_carols.py my_tune    # just that one
```

The tempo and time signature are read from the file.

MIDI files usually hold several parts (melody, bass, chords). By default all
of them are rendered and layered together. One part is the lead and plays at
full volume: a track labelled as the melody if there is one, otherwise the one
with the most notes. The rest are backing: they play quieter
(`--backing-level`) and are moved by octaves into the coughs' range.

The balance between backing parts follows the file: each part's loudness is
worked out from its note velocities and its channel volume settings, and shown
as the "mix level" in the part list. `--flat-mix` ignores this and plays all
backing parts equally loud. Parts that simply double another part (the same
rhythm recorded twice, such as left and right copies) are skipped.

Each run lists the parts it found in each file, with their names, note counts
and pitch ranges. To use only some of them, give their numbers with the lead
first:

```
python3 cough_carols.py my_tune --midi-part 5            # one part only
python3 cough_carols.py my_tune --midi-part 5,1,8        # part 5 leads
python3 cough_carols.py my_tune --midi-part 5,1 --backing-level 0.3 --name quiet_bass
```

`--name` adds a suffix to the output file names so different attempts do not
overwrite each other.

Tips for getting a recognisable result:

- Add `--tune 0.35`.
- Check which part was chosen as the lead. When the tracks have no helpful
  names, the part with the most notes is used, and that is often a rhythm part
  and not the tune. Put the right one first with `--midi-part`.
- If it sounds cluttered, use fewer parts (melody plus bass is a good start)
  or turn the backing down with `--backing-level 0.25`. Many files store every
  part at the same volume, so the file's own mix does not always help.

A full song with every part can take a few minutes to render, more with
`--tune`. A single part takes seconds.

Chords are reduced to their top note and drum parts are ignored.

The contents of `midi/` are not committed to git. You are responsible for
having the right to use any file you put there.

## Options

| Option | Default | What it does |
| --- | --- | --- |
| `--tempo 1.2` | `1.0` | Speed multiplier. Above 1 is faster. |
| `--tune 0.35` | `0` | Blends a ringing tone at each note into the cough, from 0 to 1. Makes the melody easier to hear; higher values sound bell-like. |
| `--bells 0.2` | `0` | Volume, 0 to 1, of a quiet bell melody played under the coughs as a guide. |
| `--midi-dir DIR` | `midi/` | Folder of your own MIDI files to render as extra songs. |
| `--midi FILE` | none | Render just one MIDI file from anywhere on disk. |
| `--midi-part N` | all parts | Which parts of a MIDI file to use: one number, or a list like `5,1,8` with the lead first. |
| `--backing-level 0.3` | `0.5` | Volume of layered backing parts relative to the lead. |
| `--flat-mix` | off | Ignore the volume levels stored in a MIDI file. |
| `--name TEXT` | none | Suffix added to output file names. |
| `--coughs DIR` | `coughs/` | Folder to read recordings from. |
| `--out DIR` | `out/` | Folder to write songs to. |

`python3 cough_carols.py --help` shows the same list.

## If something goes wrong

- **"No recordings found"**: the `coughs/` folder is empty or missing. Record
  someone first.
- **"no coughs detected"** or fewer coughs found than you made: the recording
  is too quiet, the room too noisy, or the coughs too close together. Record
  again, louder and with clearer gaps. The number found is printed for each
  person at the start of a run.
- **The tune is hard to recognise**: coughs are mostly noise, so the melody is
  carried as much by rhythm as by pitch. Record more varied coughs, or try
  `--tune 0.35` or `--bells 0.2`.
- **`record.sh` fails with "pw-record: not found"**: your system does not use
  PipeWire. Record another way and copy the file into `coughs/`.

## Adding a song

Songs live in the `SONGS` table near the top of `cough_carols.py`. Each is a
tempo (`bpm`), beats per bar (`bar`), an optional `pickup` (beats before the
first full bar), and a list of `(note, beats)` pairs, where the note is a MIDI
number (60 is middle C) or `None` for a rest. The key does not matter: each
song is moved automatically to whatever key suits the coughs best.

All included melodies are in the public domain.

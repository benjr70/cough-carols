#!/bin/sh
# Record one person's coughs:  ./record.sh ben
# Cough 5-10 times with a second of silence between each, then press Ctrl+C.
if [ -z "$1" ]; then
    echo "Usage: $0 <name>" >&2
    exit 1
fi
dir="$(dirname "$0")/coughs"
mkdir -p "$dir"
file="$dir/$1.wav"
echo "Recording $1 -> $file"
echo "Cough 5-10 times, about a second apart. Press Ctrl+C when done."
pw-record --rate 44100 --channels 1 "$file"
echo
echo "Saved $file"

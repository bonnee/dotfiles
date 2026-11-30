#!/bin/sh
# santino-ocr.sh - copy text to the clipboard by OCR.
#
#   santino-ocr.sh [FILE]     Copy the text of FILE to the clipboard.
#                             Without FILE, select a screen region first.
#   santino-ocr.sh -l LANG    Use tesseract language LANG (default: eng).
#   santino-ocr.sh --print    Write the text to stdout instead of the
#                             clipboard (used by santino-gui.py).
#   santino-ocr.sh --tsv FILE Print raw tesseract TSV (word boxes) to stdout,
#                             used by santino-gui.py to place the selectable
#                             text over the screenshot.
#   santino-ocr.sh --makebox FILE  Print per-character boxes (tesseract
#                             makebox) to stdout, used by santino-gui.py to
#                             align every overlaid character with its
#                             screenshot glyph.
#
# Depends on: slurp, grim, tesseract, wl-clipboard.
# English tessdata is expected in the system (tesseract-data-eng), with
# ~/.tessdata/<lang>.traineddata as a no-root fallback.

usage() {
  printf '%s\n' \
    'Usage: santino-ocr.sh [FILE] [-l LANG]' \
    '  Copy the text of FILE (or of a selected screen region) to the clipboard.' \
    ''
}

# notify <urgency> <summary> <body>
notify() {
  notify-send -a santino -t 5000 -u "$1" "$2" "$3" 2>/dev/null || :
}

# Build the tesseract arguments: prefer the system-installed languages,
# fall back to user tessdata in ~/.tessdata (no root needed).
# Exit 1 if the requested language is unavailable anywhere.
tess_args() {
  if tesseract --list-langs 2>/dev/null | grep -qx "$lang"; then
    printf '%s\n' "-l $lang"
  elif [ -f "$HOME/.tessdata/$lang.traineddata" ]; then
    printf '%s\n' "--tessdata-dir $HOME/.tessdata -l $lang"
  else
    return 1
  fi
}

# copy_ocr <input>   input is "stdin" or a file path
copy_ocr() {
  args=$(tess_args) || {
    [ "$print" = 1 ] && exit 1
    notify critical 'OCR' "No tessdata for language '$lang'.
Install:  sudo pacman -S tesseract-data-$lang
or:       tesseract --tessdata-dir ~/.tessdata ... with $lang.traineddata in ~/.tessdata"
    exit 1
  }
  # shellcheck disable=SC2086
  text=$(tesseract "$1" stdout $args 2>/dev/null | sed '/^[[:space:]]*$/d')

  if [ "$print" = 1 ]; then
    printf '%s\n' "$text"
    exit 0
  fi

  if [ -z "$text" ]; then
    notify normal 'OCR' 'No text found in the selection.'
    exit 1
  fi
  if printf '%s\n' "$text" | wl-copy; then
    notify normal 'OCR' "Copied to clipboard:  $(printf '%s\n' "$text" | head -c 200)"
  else
    notify critical 'OCR' 'Could not write to the clipboard.'
    exit 1
  fi
}

lang=eng
file=
print=0
tsv=0
makebox=0

while [ $# -gt 0 ]; do
  case "$1" in
    -l|--lang)     lang=$2; shift ;;
    --lang=*)      lang=${1#*=} ;;
    --print)       print=1 ;;
    --tsv)         tsv=1 ;;
    --makebox)     makebox=1 ;;
    -o|--ocr)      : ;;               # accepted for symmetry with santino.sh
    -h|--help)     usage; exit 0 ;;
    -*)            printf 'Unknown option: %s\n' "$1" >&2; usage; exit 2 ;;
    *)             file=$1 ;;
  esac
  shift
done

if [ -n "$file" ] && [ ! -f "$file" ]; then
  printf 'File not found: %s\n' "$file" >&2
  exit 2
fi

if [ "$tsv" = 1 ]; then
  if [ -z "$file" ] || [ ! -f "$file" ]; then
    printf 'tsv mode needs an existing FILE.\n' >&2
    exit 2
  fi
  args=$(tess_args) || exit 1
  # shellcheck disable=SC2086
  exec tesseract "$file" stdout $args tsv 2>/dev/null
fi

if [ "$makebox" = 1 ]; then
  if [ -z "$file" ] || [ ! -f "$file" ]; then
    printf 'makebox mode needs an existing FILE.\n' >&2
    exit 2
  fi
  args=$(tess_args) || exit 1
  # shellcheck disable=SC2086
  exec tesseract "$file" stdout $args makebox 2>/dev/null
fi

if [ -n "$file" ]; then
  copy_ocr "$file"
else
  coords=$(slurp -f '%x %y %w %h') || exit 0
  [ -n "$coords" ] || exit 0     # selection cancelled
  grim -g "$(echo "$coords" | awk '{print $1","$2" "$3"x"$4}')" - | copy_ocr stdin
fi
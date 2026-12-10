#!/usr/bin/env bash
# Help get a .tns onto a TI-Nspire CX II from macOS.
#
# macOS has no command-line transfer path for the Nspire, so this checks the
# calculator is actually visible on USB, then opens the browser transfer tool
# and reveals the file in Finder for you to drag across.

set -euo pipefail

if [ $# -lt 1 ]; then
    echo "usage: $(basename "$0") FILE.tns" >&2
    exit 2
fi

FILE="$1"
if [ ! -f "$FILE" ]; then
    echo "error: no such file: $FILE" >&2
    exit 1
fi
case "$FILE" in
    *.tns) ;;
    *) echo "warning: $FILE does not end in .tns" >&2 ;;
esac

FULL="$(cd "$(dirname "$FILE")" && pwd)/$(basename "$FILE")"
echo "File: $FULL ($(wc -c <"$FULL" | tr -d ' ') bytes)"

if [ "$(uname -s)" != "Darwin" ]; then
    echo "note: this helper is for macOS; transfer the file however suits you."
    exit 0
fi

echo
echo "Looking for the calculator on USB..."
if system_profiler SPUSBDataType 2>/dev/null | grep -iq nspire; then
    echo "  found a TI-Nspire on USB."
else
    cat <<'EOF'
  No TI-Nspire found on USB. Check that:
    - the calculator is switched on (press the home key),
    - you are using a DATA cable, not a charge-only one,
    - a MacBook Air needs a USB-C adapter or hub: the CX II ships with a
      USB-A to mini-B cable,
    - the calculator is not sitting in a dialog or a locked press-to-test
      state.
EOF
fi

echo
echo "Opening the TI-Nspire CX II Connect transfer tool (needs Chrome or Edge)."
echo "Then drag the file revealed in Finder into the calculator's file list."
open -a "Google Chrome" "https://nspireconnect.ti.com/" 2>/dev/null \
    || open "https://nspireconnect.ti.com/" 2>/dev/null \
    || echo "  could not open a browser; go to https://nspireconnect.ti.com/"
open -R "$FULL" 2>/dev/null || true

#!/bin/sh
# run.sh - build and run the BGM XA-duck harness.
#   $1 = (optional) PoC checkout, used only to print the shipped constants
set -e
here=$(cd "$(dirname "$0")" && pwd)
poc=${1:-${POC:-../PoC}}
cc -O2 -std=c99 -Wall -Wextra -o "$here/bgm_duck" "$here/bgm_duck.c"
if [ -f "$poc/src/sh1_bgm.c" ]; then
    echo "--- the port's shipped constants (src/sh1_bgm.c) ---"
    grep -n "define BGM_VOL_FULL\|define BGM_VOL_XA\|define BGM_VOL_EPS\|g_bgmVolAccum += dt \* 30.0\|void sh1_bgm_xa_duck" \
        "$poc/src/sh1_bgm.c" || echo "(none - the duck law is ABSENT)"
    echo
fi
"$here/bgm_duck"

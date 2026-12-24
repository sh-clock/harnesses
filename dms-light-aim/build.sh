#!/bin/sh
# usage: build.sh /path/to/PoC-or-wallpaper out_binary
# Extracts VERBATIM from the tree under test: from the line containing
# "the aim math's magnitude term" through the closing brace of
# sh1_dms_light_aim (the first "\n}\n" after "void sh1_dms_light_aim").
set -e
SRC="$1/src/sh1_dms.c"
[ -f "$SRC" ] || SRC="$1/app/src/main/cpp/sh1_dms.c"
python3 - "$SRC" << 'PY'
import sys
lines=open(sys.argv[1]).read().splitlines(keepends=True)
start=next(i for i,l in enumerate(lines) if "the aim math's magnitude term" in l)
aim=next(i for i,l in enumerate(lines) if l.startswith("void sh1_dms_light_aim"))
end=next(i for i in range(aim,len(lines)) if lines[i].rstrip()=="}")
open('extracted.inc','w').write("".join(lines[start:end+1]))
print(f"extracted lines {start+1}-{end+1} from {sys.argv[1]}")
PY
python3 - << 'PY'
tpl=open('dms_light_aim_harness.c').read()
inc=open('extracted.inc').read()
open('dms_light_aim_harness_gen.c','w').write(tpl.replace('/*__EXTRACTED__*/',inc))
PY
gcc -std=gnu99 -O1 -Wall -Wextra -o "$2" dms_light_aim_harness_gen.c -lm

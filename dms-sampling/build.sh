#!/bin/sh
# usage: build.sh /path/to/PoC-or-wallpaper out_binary
# Extracts VERBATIM from the tree under test (src/sh1_dms.c, or the
# wallpaper twin at app/src/main/cpp/sh1_dms.c): by function-name spans
# with brace matching on column-0 closing braces — no line numbers, so
# edits elsewhere in the file do not break the extraction.
set -e
SRC="$1/src/sh1_dms.c"
[ -f "$SRC" ] || SRC="$1/app/src/main/cpp/sh1_dms.c"
python3 - "$SRC" << 'PY'
import sys
lines=open(sys.argv[1]).read().splitlines(keepends=True)
def span(start_pred, end_pred=None):
    s=next(i for i,l in enumerate(lines) if start_pred(l))
    e=next(i for i in range(s,len(lines)) if (end_pred(lines[i]) if end_pred else lines[i].rstrip()=="}"))
    return "".join(lines[s:e+1])
parts=[]
# 1. Q12 macros + on-disc view types: DMS_Q12_SHIFT .. "} Sh1Dms;"
parts.append(span(lambda l: l.startswith("#define DMS_Q12_SHIFT"),
                  lambda l: l.startswith("} Sh1Dms;")))
# 2. dms_fits + dms_entry_view_init
parts.append(span(lambda l: l.startswith("static int dms_fits")))
parts.append(span(lambda l: l.startswith("static void dms_entry_view_init")))
# 3. parse + free
parts.append(span(lambda l: l.startswith("static int sh1_dms_parse_buf")))
parts.append(span(lambda l: l.startswith("static void sh1_dms_free")))
# 4. the sampling pipeline, through dms_character_transform_get
s=next(i for i,l in enumerate(lines) if "the verbatim sampling pipeline" in l)
f=next(i for i,l in enumerate(lines) if l.startswith("static int dms_character_transform_get("))
e=next(i for i in range(f,len(lines)) if lines[i].rstrip()=="}")
parts.append("".join(lines[s:e+1]))
open('extracted.inc','w').write("\n".join(parts))
print("extracted from %s" % sys.argv[1])
PY
python3 - << 'PY'
tpl=open('sampling_harness.c').read()
inc=open('extracted.inc').read()
open('sampling_harness_gen.c','w').write(tpl.replace('/*__EXTRACTED__*/',inc))
PY
gcc -std=c99 -O1 -Wall -Wextra -Wno-unused-function -o "$2" sampling_harness_gen.c -lm

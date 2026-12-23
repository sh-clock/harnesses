#!/bin/bash
# port_all.sh PORTBIN OUTDIR [NAME...] : the port's trace of every cutscene, in its own room. SECS = seconds for each; unset = as long as the engine's log in $ENG needs (NAME.0.txt), plus 15 %
B=$1; O=$2; shift 2; mkdir -p $O; cd ${RUN:-/var/tmp/run}
R="AMUSE1:APU0002 PARK:APU0002 AMUSE2:APUFFFF AMUSE2B:APUFFFF LOOKAR:APUFFFF CHRC:ER0000 SQSU:ER0001 HSPTL6:ER00FC KITCHEN1:ER00FE GARAGE1:ER0200 ENDAA:ER02FC ENDBA:ER02FC HALLWAY:ER02FD POOL1:ER0300 ENDAB:ER03FD ENDBB:ER03FD ENDC:ER03FD LAST12:ER03FD LAST3:ER03FD LAST4:ER03FD LAST5:ER03FD HIDDEN1:ER03FE AQRM:ER0401 AQSH1:ER0401 NURSE2:ER04FD NURSE1:ERFBFC DRIVR:ERFEFC SIP:ERFF01 UFO4:ERFF01 HP1F03:HP0202 HSPTL2:HP0202 HSPTL3:HU0103 HSPTL4:HU0103 HSPTL5:HU0103 DWSTWY:HU0303 UFO3:RSRFCFF UFO5:RSU01FF RSU:RSUFF05 LOCKER:SCFE00 UFO2:SPU03FF UFO1:SUFFFF CAFE:THR0006 CAFE2:THR0006 OPEN:THRFF03"
for x in $R; do n=${x%%:*}; r=${x##*:}; [ $# -gt 0 ] && [[ " $* " != *" $n "* ]] && continue
  s=$SECS; if [ -z "$s" ]; then t=$(grep -c '^T' ${ENG:-/var/tmp/emu/eng2}/$n.0.txt 2>/dev/null); s=$(( ${t:-0} > 100 ? t * 115 / 3000 + 3 : 150 )); fi
  E_STATE=$O/$n.txt timeout 600 $B --glb glbs_all/$r.glb --cutscene $n --audio-dump /dev/null --audio-seconds $s > $O/$n.out 2>&1; echo "$n rc $? $(grep -c '^T' $O/$n.txt 2>/dev/null) ticks, last $(grep '^T' $O/$n.txt | awk '$3!=$4' | tail -1 | cut -c1-60)"; done

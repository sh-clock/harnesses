/* dms_light_aim_harness.c — extracts NOTHING by hand: the build script
 * (build.sh) seds the VERBATIM PoC lines 6246-6278 (the dms_vec2_mag
 * comment+body, dms_ratan2_light, sh1_dms_light_aim) from the PoC tree
 * under test into extracted.inc, included below. main() reads
 * dx dy dz triples (decimal Q12 ints, one per line) on stdin and prints
 * "dx dy dz mag pitch yaw" per line — mag via the PoC's own static
 * dms_vec2_mag (visible in this TU), pitch/yaw via sh1_dms_light_aim.   */
#define _USE_MATH_DEFINES
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <math.h>
/*__EXTRACTED__*/
int main(void){
    long dx,dy,dz;
    while(scanf("%ld %ld %ld",&dx,&dy,&dz)==3){
        int32_t pos[3]={0,0,0};
        int32_t it[3]={(int32_t)dx,(int32_t)dy,(int32_t)dz};
        int32_t rot[3];
        sh1_dms_light_aim(pos,it,rot);
        printf("%ld %ld %ld %d %d %d\n",dx,dy,dz,
               dms_vec2_mag((int32_t)dx,(int32_t)dz),rot[0],rot[1]);
    }
    return 0;
}

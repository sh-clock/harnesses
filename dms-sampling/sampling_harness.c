/* sampling_harness.c — the build script extracts the VERBATIM PoC code
 * (build.sh: the Q12 macros + Sh1Dms view types, dms_fits +
 * dms_entry_view_init, sh1_dms_parse_buf, sh1_dms_free, and the whole
 * sampling pipeline dms_keyframe_idx_get .. dms_character_transform_get)
 * into extracted.inc; nothing here is a re-typing. main() loads each
 * DMS file named on the command line, parses it with the PoC's own
 * sh1_dms_parse_buf, and prints the camera + every actor sample at the
 * engine timer step 136 Q12 per tick (526*1063>>12, game_main.c) from
 * t=0 to totalFrames, plus the exact end tick. Compare with check.py. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
/*__EXTRACTED__*/
int main(int argc,char**argv){
 for(int a=1;a<argc;a++){
  FILE*f=fopen(argv[a],"rb"); if(!f){perror(argv[a]);return 2;}
  fseek(f,0,SEEK_END); long sz=ftell(f); fseek(f,0,SEEK_SET);
  uint8_t*buf=malloc(sz); if(fread(buf,1,sz,f)!=(size_t)sz)return 2; fclose(f);
  Sh1Dms d; if(!sh1_dms_parse_buf(&d,buf,sz,argv[a])){printf("PARSEFAIL %s\n",argv[a]);continue;}
  printf("FILE %s total %d segs %d charas %d\n",d.path,d.totalFrames,d.segCount,d.charaCount);
  for(int32_t t=0;t<d.totalFrames*4096;t+=136){
    int32_t cp[3],cl[3]; int32_t proj=dms_camera_targets_get(cp,cl,t,&d);
    printf("T %d CAM %d %d %d %d %d %d %d\n",t,cp[0],cp[1],cp[2],cl[0],cl[1],cl[2],proj);
    for(int i=0;i<d.charaCount;i++){
      int32_t p[3],r[3]; dms_character_transform_get_by_idx(p,r,i,t,&d);
      printf("T %d CHARA %s %d %d %d %d %d %d\n",t,d.charas[i].name,p[0],p[1],p[2],r[0],r[1],r[2]);
    }
  }
  { int32_t t=d.totalFrames*4096; int32_t cp[3],cl[3]; int32_t proj=dms_camera_targets_get(cp,cl,t,&d);
    printf("T %d CAM %d %d %d %d %d %d %d\n",t,cp[0],cp[1],cp[2],cl[0],cl[1],cl[2],proj);
    for(int i=0;i<d.charaCount;i++){int32_t p[3],r[3]; dms_character_transform_get_by_idx(p,r,i,t,&d); printf("T %d CHARA %s %d %d %d %d %d %d\n",t,d.charas[i].name,p[0],p[1],p[2],r[0],r[1],r[2]);} }
  sh1_dms_free(&d);
 }
 return 0;
}

# glb-corpus-fetch — pull ONE file out of the 1.3 GB CI GLB corpus zip without downloading it

Distinct harness. The PoC CI GLB-factory publishes the whole room+chara corpus as a release asset
(`glbc-<fp12>` -> `sh1-glbs-full-<fp12>.zip`, ~1.3 GB, 534 entries). A 2 GB sandbox cannot hold it,
and building `HERO.glb` locally OOMs (rc=137, 167 MB output).

`zip_range_extract.py` parses the zip **central directory** over HTTP Range and pulls a single entry:

    python3 zip_range_extract.py "<browser_download_url of the .zip>" HERO.glb /tmp/HERO.glb

Measured: `glbs_chara/HERO.glb`, 110.6 MB compressed -> 167.3 MB, in ~8 s. The full 1.3 GB archive is
never fetched.

Two things that will bite you:

* The release download URL **redirects to S3**. A redirect handler MUST strip the `Authorization`
  header, or the redirect target answers **401**.
* `Content-Length` is only reliable on the HEAD of the final URL; the central directory size/offset
  comes from the `PK\x05\x06` End-Of-Central-Directory record in the last 70 KB.

## Why this exists

Without `glbs_chara/HERO.glb` the PoC port has no player instance with `hasAnm`, so
`sh1_anm_player_map_load()` returns 0 and every player-animation path is silently skipped. That
produces the misleading diagnostic
`[cutscene] map ANM HBM7_SLS.ANM not found — the map-status write is SKIPPED`, which looks exactly
like a genuine "incorrect HERO animations" bug and is NOT one. Installing HERO.glb makes it vanish.

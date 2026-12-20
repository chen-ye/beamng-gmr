#!/usr/bin/env python3
"""Split build zip into <=50MB parts for device transfer (VFS merges)."""
import zipfile, os, shutil
src = zipfile.ZipFile('build/gmr_frontside.zip')
A = ('levels/gmr_frontside/theTerrain.ter','levels/gmr_frontside/theTerrain.terrain.json',
     'levels/gmr_frontside/info.json','levels/gmr_frontside/main/',
     'levels/gmr_frontside/main.materials.json','levels/gmr_frontside/ATTRIBUTION.txt',
     'levels/gmr_frontside/preview.png','levels/gmr_frontside/minimap/')
zs = {k: zipfile.ZipFile(f'build/gmr_frontside_{k}.zip','w',zipfile.ZIP_DEFLATED) for k in 'abcd'}
i = 0
for n in src.namelist():
    if n.startswith(A): k = 'a'
    elif '/forest/' in n: k = 'b'
    else: k = 'c' if i % 2 == 0 else 'd'; i += 1
    zs[k].writestr(n, src.read(n))
for z in zs.values(): z.close()
for k in 'abcd': print(k, os.path.getsize(f'build/gmr_frontside_{k}.zip'))
shutil.copy('build/gmr_frontside.zip', os.path.expanduser('~/workspace/your_files/gmr_frontside.zip'))

import json, os, zipfile, struct
import xml.etree.ElementTree as ET
ROOT='/home/hatch/workspace/beamng-gmr/build/level'
errs=[]; warns=[]
zf=zipfile.ZipFile('/home/hatch/workspace/beamng-gmr/build/gmr_frontside.zip')
names=zf.namelist()
print('zip entries',len(names),'bad file',zf.testzip())
assert all(n.startswith('levels/gmr_frontside/') for n in names), 'zip root wrong'
for n in names:
    full=os.path.join(ROOT,n)
    if n.endswith('.json') and 'items.level' not in n and 'forest4' not in n:
        try: json.load(open(full))
        except Exception as e: errs.append((n,repr(e)))
    if 'items.level.json' in n or 'forest4' in n:
        for i,line in enumerate(open(full)):
            try: json.loads(line)
            except Exception as e: errs.append((f'{n}:{i}',repr(e)))
    if n.endswith('.dae'):
        try:
            ET.parse(full)
            txt=open(full).read()
            if 'nan' in txt.lower() or 'inf' in txt.lower().replace('instance','').replace('info',''):
                # crude: check float tokens
                import re
                if re.search(r'\b(nan|inf|-inf)\b',txt): errs.append((n,'nan/inf in dae'))
        except Exception as e: errs.append((n,repr(e)))
# terrain
ter=open(f'{ROOT}/levels/gmr_frontside/theTerrain.ter','rb').read()
ver,size=struct.unpack('<BI',ter[:5])
expect=5+size*size*2+size*size+4
print('ter version',ver,'size',size,'bytes',len(ter),'expected>=',expect)
# materials -> textures exist
mats=json.load(open(f'{ROOT}/levels/gmr_frontside/main.materials.json'))
for name,m in mats.items():
    st=m['Stages'][0]
    for k in ('baseColorMap','opacityMap','emissiveMap'):
        if k in st:
            p=st[k].lstrip('/')
            if not os.path.exists(os.path.join(ROOT,p)): errs.append((name,f'missing {p}'))
tm=json.load(open(f'{ROOT}/levels/gmr_frontside/art/terrains/main.materials.json'))
for name,m in tm.items():
    for k,v in m.items():
        if isinstance(v,str) and v.startswith('/levels/'):
            if not os.path.exists(os.path.join(ROOT,v.lstrip('/'))): errs.append((name,f'missing {v}'))
# forest types vs managed
managed=json.load(open(f'{ROOT}/levels/gmr_frontside/art/forest/managedItemData.json'))
for kind in managed:
    shape=managed[kind]['shapeFile'].lstrip('/')
    if not os.path.exists(os.path.join(ROOT,shape)): errs.append((kind,'missing shape'))
    n=sum(1 for _ in open(f'{ROOT}/levels/gmr_frontside/forest/{kind}.forest4.json'))
    print(kind,n)
# info spawns exist in gameplay items
info=json.load(open(f'{ROOT}/levels/gmr_frontside/info.json'))
gp=[json.loads(l)['name'] for l in open(f'{ROOT}/levels/gmr_frontside/main/MissionGroup/Gameplay/items.level.json')]
for sp in info['spawnPoints']:
    if sp['objectname'] not in gp: errs.append(('spawn',sp['objectname']))
print('errors',errs if errs else 'NONE')

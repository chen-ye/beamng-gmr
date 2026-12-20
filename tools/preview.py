import json, math, urllib.request, urllib.parse, io
import numpy as np
from PIL import Image
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

src=open('/tmp/dem_probe.py').read()
exec(src[src.index('def utm'):src.index('for name')])

d=json.load(open('/home/hatch/workspace/beamng-gmr/data/osm_gmr.json'))
ways={}
for e in d['elements']:
    pts=[utm(p['lat'],p['lon']) for p in e['geometry']]
    ways.setdefault(e['tags']['name'],[]).append((e['id'],pts))
# extent with margin, square-ish
allpts=[p for v in ways.values() for _,pts in v for p in pts]
x0,x1=min(p[0] for p in allpts)-1500,max(p[0] for p in allpts)+1500
y0,y1=min(p[1] for p in allpts)-1500,max(p[1] for p in allpts)+1500
W,H=int(x1-x0),int(y1-y0)
print('extent m',W,H)
# DEM at ~8m/px
sx,sy=2048,int(2048*H/W)
p=dict(bbox=f"{x0},{y0},{x1},{y1}",bboxSR=26911,imageSR=26911,size=f'{sx},{sy}',format='tiff',pixelType='F32',compression='None',noData=-9999,f='image')
url='https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer/exportImage?'+urllib.parse.urlencode(p)
req=urllib.request.Request(url,headers={'User-Agent':'muse-beamng-gmr/0.1'})
with urllib.request.urlopen(req,timeout=90) as r: data=r.read()
dem=np.array(Image.open(io.BytesIO(data)),dtype='float64')
print('dem',dem.shape,dem.min(),dem.max())
np.save('/home/hatch/workspace/beamng-gmr/data/dem_extent_8m.npy',dem)
json.dump({'x0':x0,'y0':y0,'x1':x1,'y1':y1,'sx':sx,'sy':sy},open('/home/hatch/workspace/beamng-gmr/data/extent.json','w'))

def sample(x,y):
    fx=(x-x0)/(x1-x0)*(sx-1); fy=(y1-y)/(y1-y0)*(sy-1)
    ix,iy=int(round(fx)),int(round(fy))
    ix=max(0,min(sx-1,ix)); iy=max(0,min(sy-1,iy))
    return dem[iy,ix]

fig,axes=plt.subplots(2,1,figsize=(12,10),gridspec_kw={'height_ratios':[2.2,1]})
ax=axes[0]
# hillshade-ish
gy,gx=np.gradient(dem)
shade=np.clip(0.5- (gx*2+gy*2)/60,0,1)
ax.imshow(dem,extent=[x0,x1,y0,y1],origin='upper',cmap='terrain',alpha=0.85)
ax.imshow(shade,extent=[x0,x1,y0,y1],origin='upper',cmap='gray',alpha=0.35)
colors={'Glendora Mountain Road':'#ff5533','Glendora Ridge Road':'#2266ff'}
for name,lst in ways.items():
    for wid,pts in lst:
        ax.plot([p[0] for p in pts],[p[1] for p in pts],color=colors[name],lw=2,label=name)
handles,labels=ax.get_legend_handles_labels()
ax.legend(dict(zip(labels,handles)).values(),dict(zip(labels,handles)).keys(),loc='lower left')
ax.set_title('GMR + Glendora Ridge Road — OSM centerlines on USGS 3DEP DEM (~8 m/px preview)')
ax.set_aspect('equal'); ax.set_xticks([]); ax.set_yticks([])
for label,(lat,lon) in {'Foothills':(34.1559,-117.8366),'Junction':(34.20404,-117.80876),'East Fork':(34.22906,-117.77198),'Mt Baldy end':(34.23607,-117.65996)}.items():
    x,y=utm(lat,lon); ax.plot(x,y,'ko',ms=4); ax.annotate(label,(x,y),fontsize=9,xytext=(6,6),textcoords='offset points')

# elevation profile: main road longest way reversed (south->north) + ridge
ax2=axes[1]
def profile(pts):
    dist=[0.0]
    for i in range(1,len(pts)): dist.append(dist[-1]+math.hypot(pts[i][0]-pts[i-1][0],pts[i][1]-pts[i-1][1]))
    elev=[sample(x,y) for x,y in pts]
    return np.array(dist)/1000,np.array(elev)
main=max(ways['Glendora Mountain Road'],key=lambda t:len(t[1]))[1][::-1]
ridge=ways['Glendora Ridge Road'][0][1]
for pts,name in [(main,'GMR main (S→N, longest OSM way)'),(ridge,'Glendora Ridge Road (W→E)')]:
    km,el=profile(pts); ax2.plot(km,el,label=f"{name}: {km[-1]:.1f} km, {el.min():.0f}–{el.max():.0f} m")
ax2.set_xlabel('distance (km)'); ax2.set_ylabel('elevation (m, ~8 m DEM sample)'); ax2.grid(alpha=.3); ax2.legend()
plt.tight_layout()
plt.savefig('/home/hatch/workspace/beamng-gmr/gmr_preview.png',dpi=150)
print('saved preview')

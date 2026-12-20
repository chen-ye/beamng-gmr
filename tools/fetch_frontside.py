import urllib.request, urllib.parse, os, time
BASE='/home/hatch/workspace/beamng-gmr/data/frontside'
os.makedirs(BASE,exist_ok=True)
# terrain extent
X0,Y0,S=420200,3777600,8192
def fetch(url,path):
    if os.path.exists(path) and os.path.getsize(path)>10000:
        print('cached',path,os.path.getsize(path)); return
    req=urllib.request.Request(url,headers={'User-Agent':'muse-beamng-gmr/0.1'})
    t=time.time()
    with urllib.request.urlopen(req,timeout=180) as r: data=r.read()
    open(path,'wb').write(data)
    print(path,len(data),f"{time.time()-t:.1f}s",flush=True)
def dem(bbox,size,path):
    p=dict(bbox=bbox,bboxSR=26911,imageSR=26911,size=size,format='tiff',pixelType='F32',compression='None',noData=-9999,interpolation='RSP_BilinearInterpolation',f='image')
    fetch('https://elevation.nationalmap.gov/arcgis/rest/services/3DEPElevation/ImageServer/exportImage?'+urllib.parse.urlencode(p),path)
# terrain DEM 2m in 4 tiles of 2048
for ty in range(2):
    for tx in range(2):
        x=X0+tx*4096; y=Y0+(1-ty)*4096  # ty0 = north
        dem(f"{x},{y},{x+4096},{y+4096}",'2048,2048',f'{BASE}/dem2m_{ty}_{tx}.tif')
# road DEM 1m, bbox, 2000m tiles (last partial)
RX0,RY0,RX1,RY1=421400,3779500,425800,3785700
ty=0; y=RY1
while y>RY0:
    y0=max(RY0,y-2000); tx=0; x=RX0
    while x<RX1:
        x1=min(RX1,x+2000)
        dem(f"{x},{y0},{x1},{y}",f'{x1-x},{y-y0}',f'{BASE}/dem1m_{ty}_{tx}.tif')
        x=x1; tx+=1
    y=y0; ty+=1
# ortho terrain extent 4096
p=dict(bbox=f"{X0},{Y0},{X0+S},{Y0+S}",bboxSR=26911,imageSR=26911,size='4096,4096',format='jpg',f='image')
fetch('https://basemap.nationalmap.gov/arcgis/rest/services/USGSImageryOnly/MapServer/export?'+urllib.parse.urlencode(p),f'{BASE}/ortho_extent.jpg')
print('done')

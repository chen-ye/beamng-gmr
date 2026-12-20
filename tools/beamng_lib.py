"""Minimal BeamNG level writers: DAE shapes, materials, terrain .ter.
Formats follow BeamNG documentation and the field conventions of a
0.40-confirmed exporter (read as reference only; code here is original).
"""
import json, math, os, struct
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

def write_json(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w') as f:
        json.dump(obj, f, indent=1)
        f.write('\n')

def write_lines(path, objs):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w') as f:
        for o in objs:
            f.write(json.dumps(o, separators=(',', ':')) + '\n')

def yaw_matrix(forward_xy):
    """rotationMatrix (transposed layout) for yaw so +Y faces forward_xy."""
    dx, dy = forward_xy
    a = math.atan2(-dx, dy)
    c, s = math.cos(a), math.sin(a)
    return [c, s, 0, -s, c, 0, 0, 0, 1]

def yaw_matrix_angle(a):
    c, s = math.cos(a), math.sin(a)
    return [c, s, 0, -s, c, 0, 0, 0, 1]

class Mesh:
    """Vertices/normals/uvs + triangle groups by material name."""
    def __init__(self):
        self.v = []; self.n = []; self.uv = []
        self.groups = {}  # material -> list of (a,b,c)
    def add_vert(self, p, n, uv):
        self.v.append(p); self.n.append(n); self.uv.append(uv)
        return len(self.v) - 1
    def tri(self, mat, a, b, c):
        self.groups.setdefault(mat, []).append((a, b, c))
    def quad(self, mat, a, b, c, d):
        self.tri(mat, a, b, c); self.tri(mat, a, c, d)
    def stats(self):
        return len(self.v), sum(len(g) for g in self.groups.values())

def _fmt(arr):
    return ' '.join(f'{x:.3f}' for row in arr for x in row)

def write_dae(path, name, mesh, colmesh=None, lod_pixels=0, billboard_pixels=0, null_pixels=0):
    """COLLADA 1.4.1, Z-up, base00>start01>mesh. Optional Colmesh-1 collision
    geometry (Mesh with one group) and Torque detail-level node naming."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    mats = list(mesh.groups.keys())
    node = f'{name}_a{lod_pixels}' if lod_pixels else name
    if node[-1].isdigit():
        node += '_m'
    with open(path, 'w') as w:
        w.write('<?xml version="1.0" encoding="utf-8"?>\n')
        w.write('<COLLADA xmlns="http://www.collada.org/2005/11/COLLADASchema" version="1.4.1">\n')
        w.write('<asset><contributor><authoring_tool>gmr pipeline</authoring_tool></contributor>'
                '<unit name="meter" meter="1"/><up_axis>Z_UP</up_axis></asset>\n')
        w.write('<library_effects>\n')
        for m in mats:
            w.write(f'<effect id="{m}-effect"><profile_COMMON><technique sid="common"><phong>'
                    f'<diffuse><color>0.6 0.6 0.6 1</color></diffuse></phong></technique></profile_COMMON></effect>\n')
        w.write('</library_effects>\n<library_materials>\n')
        for m in mats:
            w.write(f'<material id="{m}-material" name="{m}"><instance_effect url="#{m}-effect"/></material>\n')
        w.write('</library_materials>\n<library_geometries>\n')
        _write_geom(w, name, mesh)
        if colmesh is not None:
            _write_geom(w, 'colmesh', colmesh, geom_name='Colmesh-1')
        w.write('</library_geometries>\n')
        w.write('<library_visual_scenes><visual_scene id="Scene">\n<node id="base00" name="base00" type="NODE">\n')
        if billboard_pixels:
            w.write(f'<node id="bb_autobillboard{billboard_pixels}" name="bb_autobillboard{billboard_pixels}" type="NODE"/>\n')
        if null_pixels:
            w.write(f'<node id="nulldetail{null_pixels}" name="nulldetail{null_pixels}" type="NODE"/>\n')
        w.write('<node id="start01" name="start01" type="NODE">\n')
        w.write(f'<node id="{node}" name="{node}" type="NODE"><instance_geometry url="#{name}-geom">'
                '<bind_material><technique_common>')
        for m in mats:
            w.write(f'<instance_material symbol="{m}-material" target="#{m}-material"/>')
        w.write('</technique_common></bind_material></instance_geometry></node>\n')
        if colmesh is not None:
            m0 = mats[0]
            w.write(f'<node id="Colmesh-1" name="Colmesh-1" type="NODE"><instance_geometry url="#colmesh-geom">'
                    f'<bind_material><technique_common><instance_material symbol="{m0}-material" target="#{m0}-material"/>'
                    '</technique_common></bind_material></instance_geometry></node>\n')
        w.write('</node></node>\n</visual_scene></library_visual_scenes>\n')
        w.write('<scene><instance_visual_scene url="#Scene"/></scene></COLLADA>\n')

def _write_geom(w, gid, mesh, geom_name=None):
    w.write(f'<geometry id="{gid}-geom" name="{geom_name or gid}"><mesh>\n')
    w.write(f'<source id="{gid}-pos"><float_array id="{gid}-pos-arr" count="{len(mesh.v)*3}">{_fmt(mesh.v)}</float_array>'
            f'<technique_common><accessor source="#{gid}-pos-arr" count="{len(mesh.v)}" stride="3">'
            '<param name="X" type="float"/><param name="Y" type="float"/><param name="Z" type="float"/></accessor></technique_common></source>\n')
    w.write(f'<source id="{gid}-nrm"><float_array id="{gid}-nrm-arr" count="{len(mesh.n)*3}">{_fmt(mesh.n)}</float_array>'
            f'<technique_common><accessor source="#{gid}-nrm-arr" count="{len(mesh.n)}" stride="3">'
            '<param name="X" type="float"/><param name="Y" type="float"/><param name="Z" type="float"/></accessor></technique_common></source>\n')
    w.write(f'<source id="{gid}-uv"><float_array id="{gid}-uv-arr" count="{len(mesh.uv)*2}">{_fmt(mesh.uv)}</float_array>'
            f'<technique_common><accessor source="#{gid}-uv-arr" count="{len(mesh.uv)}" stride="2">'
            '<param name="S" type="float"/><param name="T" type="float"/></accessor></technique_common></source>\n')
    w.write(f'<vertices id="{gid}-vtx"><input semantic="POSITION" source="#{gid}-pos"/></vertices>\n')
    for mat, tris in mesh.groups.items():
        w.write(f'<triangles material="{mat}-material" count="{len(tris)}">'
                f'<input semantic="VERTEX" source="#{gid}-vtx" offset="0"/>'
                f'<input semantic="NORMAL" source="#{gid}-nrm" offset="0"/>'
                f'<input semantic="TEXCOORD" source="#{gid}-uv" offset="0" set="0"/><p>')
        w.write(' '.join(str(i) for t in tris for i in t))
        w.write('</p></triangles>\n')
    w.write('</mesh></geometry>\n')

def material(name, tex_path, roughness=0.95, ground_type=None, alpha_test=False,
             double_sided=False, opacity_path=None, emissive=False, metallic=0.0,
             normal_path=None, roughness_path=None):
    stage = {'baseColorMap': tex_path, 'baseColorFactor': [1, 1, 1, 1],
             'metallicFactor': metallic, 'roughnessFactor': roughness}
    if opacity_path:
        stage['opacityMap'] = opacity_path
    if normal_path:
        stage['normalMap'] = normal_path
    if roughness_path:
        stage['roughnessMap'] = roughness_path
    if emissive:
        stage['emissiveMap'] = tex_path
        stage['emissiveFactor'] = [1, 1, 1, 1]
    m = {'name': name, 'class': 'Material', 'mapTo': name, 'version': 1.5,
         'Stages': [stage, {}, {}, {}]}
    if ground_type:
        m['groundType'] = ground_type
    if alpha_test:
        m['alphaTest'] = True; m['alphaRef'] = 110
    if double_sided:
        m['doubleSided'] = True
    return m

def write_ter(path, heights_u16, layers_u8, material_names):
    """BeamNG .ter v9: u8 ver | u32 size | u16[size^2] | u8[size^2] |
    u32 matcount | names (u8 len + ascii). Row 0 = south (min Y)."""
    size = heights_u16.shape[0]
    assert heights_u16.shape == (size, size) and layers_u8.shape == (size, size)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'wb') as f:
        f.write(struct.pack('<BI', 9, size))
        f.write(heights_u16.astype('<u2').tobytes())
        f.write(layers_u8.astype('u1').tobytes())
        f.write(struct.pack('<I', len(material_names)))
        for n in material_names:
            b = n.encode('ascii')
            f.write(struct.pack('<B', len(b))); f.write(b)

# ---------- procedural textures ----------
def noise_texture(size, base, variation, seed, blotch=6, grain=18):
    rng = np.random.default_rng(seed)
    small = rng.normal(0, 1, (size // blotch, size // blotch, 1))
    img = Image.fromarray(((small - small.min()) / (small.ptp() + 1e-9) * 255).astype('uint8')[:, :, 0])
    img = img.resize((size, size), Image.BICUBIC).filter(ImageFilter.GaussianBlur(blotch / 2))
    a = np.asarray(img, dtype='float32') / 255.0
    g = rng.normal(0, grain / 255.0, (size, size))
    out = np.zeros((size, size, 3), dtype='float32')
    for c in range(3):
        out[:, :, c] = base[c] / 255.0 + (a - 0.5) * variation[c] / 255.0 + g
    # tileable-ish: mirror blend edges
    return Image.fromarray((np.clip(out, 0, 1) * 255).astype('uint8'))

def save_tex(img, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    img.save(path)

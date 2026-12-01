"""制作仙府茶案的莲瓣青瓷盖碗，按真实器壁和茶汤分件导出。"""
import argparse
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from io_scene_gltf2.blender.imp.pbrMetallicRoughness import get_settings_group
from mathutils import Vector

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from build_library import camera,light,scene_settings
from geometry import Surface,box,collection
from gaiwan_underglaze import lotus_band

parser=argparse.ArgumentParser(description='制作青瓷盖碗与茶汤')
parser.add_argument('--render',action='store_true',help='本地静音查看合盖与开盖状态')
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version=0
scene=bpy.context.scene
scene.name='仙府品茗_莲瓣青瓷盖碗'
scene_settings(scene)
scene.render.resolution_x,scene.render.resolution_y=1120,760
scene.cycles.samples=40
parts=collection('SM_CeladonGaiwan')

def material(name,color,roughness):
    mat=bpy.data.materials.new(name)
    mat.use_nodes=True
    mat.diffuse_color=(*color,1)
    bsdf=mat.node_tree.nodes.get('Principled BSDF')
    bsdf.inputs['Base Color'].default_value=(*color,1)
    bsdf.inputs['Roughness'].default_value=roughness
    return mat

glaze=material('青瓷_梅子青釉',(.20,.40,.31),.236)
rim=material('青瓷_薄釉口沿',(.36,.53,.405),.22)
clay=material('青瓷_露胎火石红',(.32,.185,.10),.81)
tea=material('茶汤_琥珀色',(.29,.112,.018),.115)
leafmat=material('茶汤_舒展茶叶',(.034,.051,.012),.33)
leafvein=material('茶汤_叶脉',(.086,.105,.026),.40)
for mat in (glaze,rim):
    bsdf=mat.node_tree.nodes.get('Principled BSDF')
    bsdf.inputs['Coat Weight'].default_value=.30
    bsdf.inputs['Coat Roughness'].default_value=.19

# 环绕展开只占用一张可平铺釉色图。用最近两颗晶核的等距边产生隐约的冰裂。
size=384
y,x=np.mgrid[:size,:size]/size
rng=np.random.default_rng(207)
def network(period):
    jitter=rng.uniform(.14,.86,(period,period,2))
    yy=np.floor(y*period).astype(int)
    xx=np.floor(x*period).astype(int)
    distances=[]
    for j in (-1,0,1):
        for i in (-1,0,1):
            offset=jitter[(yy+j)%period,(xx+i)%period]
            distances.append((xx+i+offset[:,:,0]-x*period)**2+(yy+j+offset[:,:,1]-y*period)**2)
    near=np.sqrt(np.partition(distances,1,axis=0)[:2])
    return np.exp(-((near[1]-near[0])/.035)**2)
crackle=network(23)+.30*network(36)
pool=.56*np.sin(math.tau*(2*x+y))+.30*np.sin(math.tau*(x-3*y))+.14*np.cos(math.tau*(5*x+4*y))
colors=np.ones((size,size,4),dtype=np.float32)
colors[:,:,:3]=np.array([.41,.62,.53])*(1+.035*pool-.045*crackle+.004*rng.normal(size=x.shape))[:,:,None]
tex=bpy.data.images.new('梅子青_釉下开片',size,size,alpha=False)
tex.pixels.foreach_set(colors.ravel())
tex.pack()
node=glaze.node_tree.nodes.new('ShaderNodeTexImage')
node.image=tex
glaze.node_tree.links.new(node.outputs['Color'],glaze.node_tree.nodes.get('Principled BSDF').inputs['Base Color'])

def vessel(name,rows,materials,petals=None,segments=160,band=None):
    """剖面用毫米标注。上下盘心共点，纵缝只在 UV 上断开。"""
    surf=Surface()
    rings=[]
    for radius,z,slot in rows:
        if radius==0:
            rings.append([surf.vertex((0,0,z*.001),{},(.5,.5))])
            continue
        ring=[]
        for i in range(segments):
            angle=math.tau*i/segments
            relief=petals(radius,z,angle,slot) if petals else 0
            r=(radius+relief)*.001
            ring.append(surf.vertex((r*math.cos(angle),r*math.sin(angle),z*.001),{},(0,0)))
        rings.append(ring)
    strips=[]
    for j,(a,b) in enumerate(zip(rings,rings[1:])):
        for i in range(segments):
            n=(i+1)%segments
            face=(a[0],b[n],b[i]) if len(a)==1 else (a[i],a[n],b[0]) if len(b)==1 else (a[i],a[n],b[n],b[i])
            surf.faces.append(face)
            strips.append((j,i))
    obj=surf.build(name,parts,materials[0])
    for mat in materials[1:]:
        obj.data.materials.append(mat)
    lengths=np.r_[0,np.cumsum([math.dist(a[:2],b[:2]) for a,b in zip(rows,rows[1:])])]
    for face,(j,i) in zip(obj.data.polygons,strips):
        face.material_index=rows[j][2]
        u0,u1=i/segments,(i+1)/segments
        v0,v1=lengths[j]/lengths[-1],lengths[j+1]/lengths[-1]
        uvs=[(u0+.5/segments,v0),(u1,v1),(u0,v1)] if len(rings[j])==1 else [(u0,v0),(u1,v0),(u0+.5/segments,v1)] if len(rings[j+1])==1 else [(u0,v0),(u1,v0),(u1,v1),(u0,v1)]
        if band and face.normal.z>.25 and min(rows[j][0],rows[j+1][0])>=band[0] and max(rows[j][0],rows[j+1][0])<=band[1]:
            face.material_index=3
            v0=(rows[j][0]-band[0])/(band[1]-band[0])
            v1=(rows[j+1][0]-band[0])/(band[1]-band[0])
            uvs=[(u0*8,v0),(u1*8,v0),(u1*8,v1),(u0*8,v1)]
        for loop,uv in zip(face.loop_indices,uvs):
            obj.data.uv_layers.active.data[loop].uv=uv
    return obj

ceramics=[glaze,rim,clay]
painted=[*ceramics,lotus_band(glaze)]
# 碗体自底足向外翻过唇口，再沿内膛回到底心。刻瓣仅影响外壁。
outer=[
    (0,7.2,0), (13,7.0,0), (18,6.4,0), (19.3,5.3,2), (20,4.8,2),
    (22,4.8,2), (22.8,5.4,0), (22.75,7.1,0), (22.3,8.0,0), (22.8,8.6,0),
    (23.7,9.2,0),
]
for t in np.linspace(0,1,41):
    z=10+49*t
    r=24+26*(.48*t+.52*math.sin(t*math.pi/2))
    outer.append((r,z,0))
def lotus(radius,z,a,slot):
    if not 10<z<58 or radius<24 or slot!=0:
        return 0
    t=(z-10)/48
    width=(math.sin(math.pi*t)**.65)*.90
    unit=abs((a*16/math.tau+.5)%1-.5)*2
    outer_r=24+26*(.48*(z-10)/49+.52*math.sin((z-10)/49*math.pi/2))
    if abs(radius-outer_r)>.05:
        return 0
    rib=math.exp(-((unit-width)/.12)**2)
    return (1.05*rib+.16*math.exp(-(unit/.17)**2))*math.sin(math.pi*t)**.64
inner=[
    (51,61,0), (52.8,64,0), (54.4,65.9,1), (55.05,66.65,1), (55.1,67.35,1),
    (54.8,67.9,1), (54.2,68.05,1), (53.5,67.7,0), (52.8,67,0), (51.7,65,0),
    (49.98,62,0), (48,58,0), (45.5,51,0), (43.8,46,0), (41.5,40,0),
    (37.7,32,0), (32,23,0), (26,17.4,0), (20,14.7,0), (13,13.6,0),
    (0,13.5,0),
]
bowl=vessel('青瓷_莲瓣茶碗',outer+inner,ceramics,lotus,segments=256)
saucer_profile=[
    (0,2.6,0), (20,2.6,0), (27,2.0,0), (28,1.55,2), (28.5,.3,2),
    (29.0,0,2), (31.2,0,2), (32,.4,0), (32.3,1.9,0), (33.6,2.6,0),
    (48,3.25,0), (57,5.5,0), (63,8.5,0), (66,10.4,1), (66.6,11.15,1),
    (66.1,11.8,1), (65.2,11.9,1), (62.5,10.9,0), (56,8.6,0), (48,6.4,0),
    (35,5.2,0), (29,5.15,0), (27,5.8,0), (26.1,6.65,0), (25.1,6.55,0),
    (24.1,5.3,0), (23.5,4.8,0), (16,4.8,0), (0,4.8,0),
]
plate=vessel('青瓷_承托盏托',saucer_profile,painted,band=(35,56))
lid_profile=[
    (0,70.5,0), (12,70.3,0), (22,69,0), (33,66.8,0), (44,63.7,0),
    (48,61.85,0), (49.05,61.4,0), (49.65,61.5,1), (49.95,62.1,1), (49.75,62.65,1),
    (48.4,63.5,0), (44,65.6,0), (38,67.85,0), (32,69.9,0), (24,71.8,0),
    (16,73.15,0), (12,73.5,0), (10,73.9,0), (9,74.5,0), (8.4,75.65,0),
    (8.6,77.8,0), (10,80.7,0), (12.2,83.6,0), (13.8,85.0,1), (14.3,85.8,1),
    (14.1,86.4,1), (13.5,86.7,1), (12.8,86.35,0), (11,84.7,0), (9.3,82.7,0),
    (7,80.9,0), (4,80.1,0), (0,79.95,0),
]
lid=vessel('青瓷_可揭钮盖',lid_profile,painted,band=(16,44))
# 把盖的原点放到盖钮下，方便在游戏中直接拿起、倾斜或放回。
lid_offset=.0735
for v in lid.data.vertices:
    v.co.z-=lid_offset
lid.location.z=lid_offset-.0001606
liquid_profile=[
    (0,14.1,0), (12,14.2,0), (19.8,15,0), (25.8,17.7,0), (31.75,23.3,0),
    (37.45,32.2,0), (41.25,40.2,0), (43.55,46.1,0), (44.7,49.2,0), (44.98,49.87,0),
    (44.82,49.73,0), (44.5,49.41,0), (44.05,49.20,0), (43.4,49.08,0), (42,49.02,0),
    (38,49,0), (31,49,0), (22,49,0), (11,49,0), (0,49,0),
]
liquid=vessel('茶汤_金萱乌龙',liquid_profile,[tea],segments=128)
tints=liquid.data.color_attributes.new(name='汤色深浅',type='FLOAT_COLOR',domain='POINT')
for v,col in zip(liquid.data.vertices,tints.data):
    ratio=min(1,math.hypot(v.co.x,v.co.y)/.045)
    edge=ratio**5
    col.color=(.48+.28*edge,.224+.22*edge,.055+.105*edge,1)
node=tea.node_tree.nodes.new('ShaderNodeVertexColor')
node.layer_name=tints.name
tea.node_tree.links.new(node.outputs['Color'],tea.node_tree.nodes.get('Principled BSDF').inputs['Base Color'])

bsdf=tea.node_tree.nodes.get('Principled BSDF')
bsdf.inputs['Transmission Weight'].default_value=.91
bsdf.inputs['IOR'].default_value=1.333
bsdf.inputs['Roughness'].default_value=.065
absorption=tea.node_tree.nodes.new('ShaderNodeVolumeAbsorption')
absorption.inputs['Color'].default_value=(.69,.36,.085,1)
absorption.inputs['Density'].default_value=17.5
tea.node_tree.links.new(absorption.outputs['Volume'],tea.node_tree.nodes.get('Material Output').inputs['Volume'])
volume_settings=tea.node_tree.nodes.new('ShaderNodeGroup')
volume_settings.node_tree=get_settings_group()
volume_settings.inputs['Thickness'].default_value=(49-14.1)*.001
for k,(cx,cy,length,width,angle,depth) in enumerate([(-11,13,14.7,2.1,-.52,0),(11,18,9.6,1.6,1.35,.2),(-14,-6,16.5,2.7,2.47,5.4)]):
    surf=Surface()
    for j in range(14):
        t=j/13
        for side in [-1,-.14,.14,1]:
            u=(t-.5)*length
            v=math.sin(t*math.pi)*1.65+side*width*(.023+.977*math.sin(t*math.pi)**.80)*(1+.06*math.sin(j*2.4))
            z=49.3+.55*math.sin(t*math.pi)-.40*abs(side)+.48*(t-.5)+side*.20*math.sin(t*math.tau)-depth
            surf.vertex(((cx+u*math.cos(angle)-v*math.sin(angle))*.001,(cy+u*math.sin(angle)+v*math.cos(angle))*.001,z*.001),{},(t,(side+1)/2))
    surf.faces=[(j*4+i,(j+1)*4+i,(j+1)*4+i+1,j*4+i+1) for j in range(13) for i in range(3)]
    obj=surf.build('茶汤_沉叶' if depth>1 else '茶汤_浮叶'+str(k+1),parts,leafmat)
    obj.data.materials.append(leafvein)
    for p in obj.data.polygons:
        p.material_index=int(p.index%3==1)

scene['策划关联']='仙府家园 · 紫檀沉香品茗茶案'
scene['装配']='盏托、碗与盖独立成件。液面与浮叶可随装填状态隐藏。'
assets=ROOT/'assets'
scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.45,.57,.60,1)
scene.world.node_tree.nodes['Background'].inputs[1].default_value=.42
table=material('拍摄用_老榆木案面',(.042,.026,.012),.59)
nodes=table.node_tree.nodes
coords=nodes.new('ShaderNodeTexCoord')
scale=nodes.new('ShaderNodeVectorMath')
scale.operation='MULTIPLY'
scale.inputs[1].default_value=(21,380,90)
table.node_tree.links.new(coords.outputs['Object'],scale.inputs[0])
grain=nodes.new('ShaderNodeTexNoise')
grain.inputs['Scale'].default_value=3.6
grain.inputs['Detail'].default_value=3.5
grain.inputs['Distortion'].default_value=.38
table.node_tree.links.new(scale.outputs['Vector'],grain.inputs['Vector'])
wood=nodes.new('ShaderNodeValToRGB')
wood.color_ramp.elements[0].color=(.025,.016,.012,1)
wood.color_ramp.elements[1].color=(.077,.046,.028,1)
table.node_tree.links.new(grain.outputs['Fac'],wood.inputs[0])
table.node_tree.links.new(wood.outputs[0],nodes.get('Principled BSDF').inputs['Base Color'])
box('拍摄用_案面',(0,0,-.008),(3,3,.016),table,scene.collection,.003)
for name,pos,power,rgb,size in [('窗光',(-.19,-.12,.26),1.55,(1,.90,.74),.17),('瓷边反光',(.13,.13,.21),1.65,(.78,.91,1),.12),('正面柔光',(.07,-.22,.11),.30,(1,.97,.9),.14)]:
    light(name,pos,power,rgb,size)
    lamp=bpy.data.objects[name]
    lamp.data.shape='RECTANGLE'
    lamp.data.size_y=size*.41
    lamp.rotation_euler=(Vector((0,0,.037))-lamp.location).to_track_quat('-Z','Y').to_euler()
front=camera('盖碗合盖',(.19,-.29,.184),(0,0,.042),62)
opened=camera('揭盖品茗',(.19,-.29,.255),(.044,.010,.034),56)
for cam in [front,opened]:
    cam.data.clip_start=.003
scene.camera=front
bpy.ops.object.select_all(action='DESELECT')
for obj in parts.objects:
    obj.select_set(True)
bpy.context.view_layer.objects.active=bowl
bpy.ops.wm.save_as_mainfile(filepath=str(assets/'灵脉纪_青瓷盖碗.blend'),compress=True)
bpy.ops.export_scene.gltf(filepath=str(assets/'runtime/environment/SM_CeladonGaiwan.glb'),export_format='GLB',use_selection=True,export_animations=False,export_skins=False,export_vertex_color='MATERIAL')
if args.render:
    (ROOT/'preview').mkdir(exist_ok=True)
    for obj in list(parts.objects):
        bpy.data.objects.remove(obj,do_unlink=True)
    bpy.ops.import_scene.gltf(filepath=str(assets/'runtime/environment/SM_CeladonGaiwan.glb'))
    lid=bpy.data.objects['青瓷_可揭钮盖']
    for cam in [front,opened]:
        scene.camera=cam
        if cam==opened:
            lid.location.x=.101
            lid.location.y=.046
            lid.location.z=lid_offset-.0614
        scene.render.filepath=str(ROOT/'preview'/('仙府_'+cam.name+'.jpg'))
        bpy.ops.render.render(write_still=True)
print('仙府青瓷盖碗、盏托、钮盖与茶汤已制作。')

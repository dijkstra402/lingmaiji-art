"""制作守渊关关前驻守场景，保存相对链接源文件及独立关前模块。"""
import argparse
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from build_library import camera,instance,light,scene_settings
from geometry import Surface,box,collection,stroke,tube,vertical_profile
from shouyuan_masonry import archway,causeway
from shouyuan_stone import dressed_surface

parser=argparse.ArgumentParser(description='制作守渊关驻守点')
parser.add_argument('--render',action='store_true',help='静音渲染全景与神将值守近景')
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.save_version=0
scene=bpy.context.scene
scene.name='守渊关_关前驻守'
scene_settings(scene)
scene.render.resolution_x,scene.render.resolution_y=1344,816
scene.cycles.samples=24
scene.render.image_settings.quality=91
assets=ROOT/'assets'
dest=assets/'灵脉纪_守渊关关前.blend'
names=['SM_Roof','SM_Pavilion','SM_Cliff','SM_RockLarge','SM_RockMedium','SM_Grass','SM_Shrub','SM_Tree','SM_Lantern','SM_WeaponRack','SM_Barrel','SM_Crate','SM_Gate','SM_Wall']
with bpy.data.libraries.load(str(assets/'灵脉纪_首批资产.blend'),link=True) as (available,linked):
    linked.collections=names
    linked.materials=['stone','stone_light','青云_老榆木','gold','bronze','earth']
modules={c.name:c for c in linked.collections}
mats={mat.name:mat for mat in linked.materials}
with bpy.data.libraries.load(str(assets/'灵脉纪_镇脉神将.blend'),link=True) as (available,linked):
    linked.collections=['GOD_ZM']
modules['GOD_ZM']=linked.collections[0]
original=collection('SM_ShouyuanPass')
props=collection('关前_青云模块与驻守神将')
land=collection('关外_山势与天光')

mats['stone']=dressed_surface(mats['stone'],'守渊关_青云凿石',821)
mats['earth']=dressed_surface(mats['earth'],'守渊关_山脚夯土',493,earth=True)
for name,factor in [('关石中层',(.93,.95,.95)),('关石暗层',(.81,.86,.85)),('关石暖层',(1.04,.96,.83)),('stone_light',(1.22,1.19,1.11))]:
    mat=mats['stone'].copy()
    mat.name=name
    shader=mat.node_tree.nodes.get('Principled BSDF')
    texture=shader.inputs['Base Color'].links[0].from_node
    mult=mat.node_tree.nodes.new('ShaderNodeMixRGB')
    mult.blend_type='MULTIPLY'
    mult.inputs[0].default_value=1
    mult.inputs[2].default_value=(*factor,1)
    mat.node_tree.links.new(texture.outputs['Color'],mult.inputs[1])
    mat.node_tree.links.new(mult.outputs[0],shader.inputs['Base Color'])
    mats[name]=mat

def pigment(name,rgb,rough,metal=0):
    mat=bpy.data.materials.new(name)
    mat.diffuse_color=(*rgb,1)
    mat.use_nodes=True
    bsdf=mat.node_tree.nodes.get('Principled BSDF')
    bsdf.inputs['Base Color'].default_value=(*rgb,1)
    bsdf.inputs['Roughness'].default_value=rough
    bsdf.inputs['Metallic'].default_value=metal
    return mat

silk=pigment('守渊关_赭红旗绫',(.23,.042,.026),.87)
silk.node_tree.nodes.get('Principled BSDF').inputs['Sheen Weight'].default_value=.24
thread=pigment('守渊关_旧金丝绦',(.53,.33,.108),.58,.23)
iron=pigment('守渊关_黑铁包角',(.051,.066,.068),.52,.63)
archway(original,mats)
causeway(original,mats)
records=[]

def place(key,xyz,scale=(1,1,1),yaw=0,label=None):
    obj=instance(modules[key],xyz,rotation=math.radians(yaw),target=props)
    obj.scale=scale
    if label:
        obj.name=label
    records.append({'模块':key,'名称':obj.name,'位置':list(xyz),'缩放':list(scale),'绕竖轴角度':yaw})
    return obj

# 门楼檐椽和剖瓦沿用青云木构，正脊沿城墙横向布置。
place('SM_Roof',(0,2.24,6.20),(1.15,2.23,1.07),90,'守关楼分片青瓦')
for x in [-3.22,-1.15,1.15,3.22]:
    for y in [1.42,3.08]:
        vertical_profile('城楼木柱',[(5.10,.15,.15,x,y),(5.24,.18,.18,x,y),(5.35,.125,.125,x,y),(6.20,.12,.12,x,y)],mats['青云_老榆木'],original,segments=16)
        box('双跳承托下栱',(x,y,6.04),(.59,.26,.15),mats['青云_老榆木'],original,.022)
        box('双跳承托上栱',(x,y,6.15),(.33,.54,.14),mats['青云_老榆木'],original,.022)
for x in [-2.21,2.21]:
    box('楼内蔽风木障',(x,3.03,5.66),(1.80,.12,.95),mats['青云_老榆木'],original,.024)
    for offset in [-.74,-.38,0,.38,.74]:
        box('木障分格',(x+offset,2.954,5.68),(.032,.042,.93),iron,original,.005)
for y in [1.42,3.08]:
    box('城楼横枋',(0,y,6.18),(7.36,.23,.23),mats['青云_老榆木'],original,.018)
    box('城楼护栏压手',(0,y,5.58),(6.74,.092,.08),mats['青云_老榆木'],original,.011)
    for i in range(-9,10):
        box('护栏竖条',(i*.36,y,5.355),(.056,.062,.44),mats['青云_老榆木'],original,.007)
for side in [-1,1]:
    place('SM_Pavilion',(side*7.66,3.86,2.94),(.92,.92,.86),90,'翼墙望亭')
    place('SM_Cliff',(side*12.35,4.85,-.18),(1.58,1.30,1.65),side*20)
    place('SM_Cliff',(side*14.0,10.88,-.2),(2.00,1.7,2.14),side*71)
    place('SM_RockLarge',(side*4.85,-4.10,-.18),(.9,.8,.89),side*33)
    place('SM_RockMedium',(side*4.05,-4.6,-.13),(.85,.76,.65),side*57)
    place('SM_Lantern',(side*3.74,-3.04,-.06),(1,1,1),side*8)
    place('SM_Shrub',(side*4.36,-4.95,-.1),(1.13,1.13,1.03),side*71)
    place('SM_Tree',(side*10.2,1.55,.03),(1.11,1.11,.96),side*34)
    for i in range(8):
        y=-8+i*1.65
        place('SM_Grass',(side*(3.64+.34*math.cos(i*2.4)),y,-.10),(.78,.78,.83),i*49+side*13)
inner=place('SM_Gate',(-2.28,10.5,0),(1.30,1.30,1.14),-7,'内关哨门')
bpy.context.view_layer.update()
seal=Surface()
for offset in [-.42,0,.42]:
    emblem=[(-.12,0),(0,.105),(.12,0),(0,-.105),(-.12,0)]
    stroke(seal,[inner.matrix_world@Vector((offset+u,-.13,2.52+z)) for u,z in emblem],.011,lambda j:{},7)
seal.build('内关哨门三方铜印',original,mats['bronze'])
place('SM_Shrub',(-4.18,10.25,-.05),(1.30,1.30,1.23),26)
place('SM_RockMedium',(-6.14,13.45,-.07),(1.45,1.4,1.33),87)
place('SM_Tree',(-6.85,16.30,-.03),(1.22,1.22,1.06),145)
place('SM_Tree',(-5.15,9.45,-.08),(1.21,1.21,1.23),41)
place('SM_Tree',(4.39,12.3,-.09),(1.4,1.4,1.19),113)
for i in range(3):
    place('SM_Wall',(-5.28-i*2.35,10.85,-.1),(1,1,1),-3)
place('SM_WeaponRack',(-4.15,.34,-.09),(.85,.85,.85),52)
place('SM_Crate',(3.87,.73,-.10),(1.11,1.11,1.11),-12)
place('SM_Barrel',(4.65,.76,-.08),(.92,.92,.92),31)
place('GOD_ZM',(-1.15,-1.80,0),(1,1,1),-8,'镇脉神将关前驻守')

# 刺绣与锁边以同一裁片参数定位，近看仍会随布褶转折。
for side in [-1,1]:
    pole=3.94*side
    vertical_profile('仪仗柱础',[(.0,.26,.26,pole,-.39),(.12,.29,.29,pole,-.39),(.22,.18,.18,pole,-.39),(.37,.15,.15,pole,-.39)],mats['stone_light'],original,segments=12)
    tube('漆木旗杆',[(pole,-.39,.30),(pole,-.39,4.28)],[.073,.056],mats['青云_老榆木'],original,segments=16)
    vertical_profile('束杆铜节',[(3.73,.079,.079,pole,-.39),(3.79,.084,.084,pole,-.39),(3.86,.078,.078,pole,-.39),(4.16,.063,.063,pole,-.39),(4.25,.08,.08,pole,-.39),(4.44,.015,.015,pole,-.39)],mats['bronze'],original,segments=16)
    tube('挑旗横杆',[(pole+.14*side,-.40,3.91),(pole-1.07*side,-.40,3.91)],[.035,.027],mats['bronze'],original)
    def cloth(u,v):
        x=pole-side*(.10+.87*u+.06*v*v)
        y=-.40+(.024+.092*v)*math.sin(10.6*u+2.8*v+.3*side)+.15*v*v+.024*math.cos(5*v-7*u)
        z=3.86-v*(1.67+.22*(abs(2*u-1)**1.45))-.044*math.sin(math.pi*u)
        return Vector((x,y,z))
    flag=Surface()
    for j in range(25):
        for i in range(17):
            flag.vertex(cloth(i/16,j/24),{},(i/16,j/24))
    flag.faces=[(a,a+1,a+18,a+17) if side<0 else (a,a+17,a+18,a+1) for j in range(24) for i in range(16) for a in [j*17+i]]
    obj=flag.build('守脉盟_垂幡',original,silk)
    mod=obj.modifiers.new('双面旗绫','SOLIDIFY')
    mod.thickness=.006
    cords=Surface()
    def seam(path,r):
        pts=[]
        for (u,v),(uu,vv) in zip(path,path[1:]):
            steps=max(2,math.ceil(math.hypot(uu-u,vv-v)*40))
            pts.extend(cloth(u+(uu-u)*i/steps,v+(vv-v)*i/steps)-Vector((0,.008,0)) for i in range(steps))
        stroke(cords,[*pts,cloth(*path[-1])-Vector((0,.008,0))],r,lambda j:{},6)
    for u in [.042,.958]:
        seam([(u,.025),(u,.976)],.007)
    seam([(.045,.938),(.5,.978),(.955,.938)],.009)
    seam([(.5,.22),(.82,.41),(.5,.60),(.18,.41),(.5,.22)],.012)
    seam([(.25,.45),(.39,.37),(.46,.413),(.55,.315),(.73,.45)],.017)
    seam([(.34,.477),(.66,.477)],.013)
    for u in [.12,.50,.88]:
        seam([(u-.014,.045),(u,.001),(u+.014,.045)],.011)
    cords.build('幡绸金线_双峰封脉印',original,thread)

terrain=Surface()
for j in range(42):
    y=-14+j*1.18
    for i in range(57):
        x=(i-28)*1.2
        out=min(1,max(0,(abs(x)-3.45)/6))
        h=-.065+out*(.31+.27*math.sin(x*.66+y*.59)+.18*math.cos(y*.9-x*.31))
        terrain.vertex((x,y,h),{},(x*.45,y*.45))
terrain.faces=[(a,a+1,a+58,a+57) for j in range(41) for i in range(56) for a in [j*57+i]]
terrain.build('关外山脚土层',original,mats['earth'])
for layer in range(3):
    ridge=Surface()
    for j in range(8):
        for i in range(111):
            x=(i-55)*.94
            span=abs(math.sin(.126*x+.67*layer)*math.cos(.075*x-.79*layer))
            profile=math.sin(j/7*math.pi)**(.88+.19*math.sin(x*.24))
            summit=(3.9+layer*2.2+6.6*span**1.55+1.18*math.sin(x*.57)+.55*math.cos(x*1.08+layer*.56))*profile
            summit+=profile*(.68*math.sin(x*.38+j*.96)+.24*math.sin(x*1.56-j*1.38))
            ridge.vertex((x,14.2+layer*7.7+j*1.15+.52*math.sin(.57*x+layer),-.28+summit),{},(i/30,j/4))
    ridge.faces=[(a,a+1,a+112,a+111) for j in range(7) for i in range(110) for a in [j*111+i]]
    ridge.build('关外远山_'+str(layer+1),land,pigment('山岚_'+str(layer+1),[(.096,.145,.15),(.17,.235,.25),(.29,.358,.371)][layer],.96))

world=scene.world.node_tree
world.nodes['Background'].inputs[1].default_value=.13
scene.view_settings.look='AgX - Medium High Contrast'
scene.view_settings.exposure=-.22
sky=world.nodes.new('ShaderNodeTexSky')
sky.sky_type='NISHITA'
sky.sun_disc=False
sky.sun_elevation=math.radians(31)
sky.sun_rotation=math.radians(207)
sky.air_density=1.1
sky.dust_density=2.2
world.links.new(sky.outputs[0],world.nodes['Background'].inputs[0])
sun=bpy.data.lights.new('秋日侧光','SUN')
sun.energy=2.18
sun.color=(1,.83,.62)
sun.angle=math.radians(12)
obj=bpy.data.objects.new('秋日侧光',sun)
scene.collection.objects.link(obj)
obj.rotation_euler=Vector((.83,.89,-1.08)).to_track_quat('-Z','Y').to_euler()
light('关前反光',(2.2,-5.4,4.3),72,(.88,.90,1),3.8)
wide=camera('关前全景',(5.65,-16.3,3.38),(-.32,1.9,2.80),37)
close=camera('神将值守近景',(.42,-5.91,1.86),(-1.11,-1.70,1.43),57)
scene.camera=wide
scene['策划依据']='守脉盟驻守守渊关，主城支线包含城门夜哨，镇脉神将为战阶十二阵营神。'
scene['范围']='关前驻守点、通行门洞和外侧石道'
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type=='VIEW_3D':
            area.spaces.active.region_3d.view_perspective='CAMERA'
for lib in bpy.data.libraries:
    lib.filepath='//'+Path(lib.filepath).name
bpy.ops.wm.save_as_mainfile(filepath=str(dest),compress=True,relative_remap=False)
bpy.ops.object.select_all(action='DESELECT')
for obj in [*original.objects,*land.objects]:
    obj.select_set(True)
out=assets/'runtime/environment/SM_ShouyuanPass.glb'
bpy.ops.export_scene.gltf(filepath=str(out),export_format='GLB',use_selection=True,use_active_scene=True,export_apply=True,export_animations=False,export_skins=False)
manifest={'名称':'守渊关关前驻守点','源文件':dest.name,'原创场景模块':'environment/SM_ShouyuanPass.glb','神将目录':'gods',
          '共享环境目录':'environment','坐标':'相对场景原点，以米计。将 Blender 的 (x,y,z) 转为 glTF 的 (x,z,-y)，原绕 Z 的角度对应 glTF 绕 Y。','外部实例':records}
(ROOT/'catalogs/shouyuan_gate.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
if args.render:
    preview=ROOT/'preview'
    preview.mkdir(exist_ok=True)
    for cam in [wide,close]:
        scene.camera=cam
        scene.render.filepath=str(preview/('守渊关_'+cam.name+'.jpg'))
        bpy.ops.render.render(write_still=True)
print('守渊关驻守点已保存，原创模块与共享实例摆放表已导出。')

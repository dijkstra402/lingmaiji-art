"""从可编辑原件和游戏回读网格独立测量盖碗厚度、装配和揭盖可见性。"""
import json
import math
import struct
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'assets/灵脉纪_青瓷盖碗.blend'
GAME=ROOT/'assets/runtime/environment/SM_CeladonGaiwan.glb'
BOWL,PLATE,LID,TEA='青瓷_莲瓣茶碗','青瓷_承托盏托','青瓷_可揭钮盖','茶汤_金萱乌龙'
UP=Vector((0,0,1))


def surface(obj):
    points=[(obj.matrix_world@v.co)*1000 for v in obj.data.vertices]
    obj.data.calc_loop_triangles()
    return points,BVHTree.FromPolygons(points,[tuple(t.vertices) for t in obj.data.loop_triangles],all_triangles=True)


def strike(tree,origin,direction):
    point=tree.ray_cast(Vector(origin),Vector(direction),300)[0]
    assert point is not None,'测量射线没有遇到指定器面'
    return point


def limits(values):
    return [round(min(values),4),round(max(values),4)]


def verify(parts,game,eye):
    sections={}
    for name in (BOWL,PLATE,LID):
        mesh=parts[name].data
        bm=bmesh.new()
        bm.from_mesh(mesh)
        if game:
            # 游戏按材质与 UV 岛拆点，量实体时只缝合重合坐标的副本。
            bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=1e-8)
        assert all(e.is_manifold and e.is_contiguous for e in bm.edges),name+'存在开口或面向不一致'
        volume=bm.calc_volume(signed=True)*1e6
        assert volume>1,name+'失去正向的瓷胎体积'
        bm.free()
        mesh.calc_loop_triangles()
        uv=mesh.uv_layers.active.data
        for tri in mesh.loop_triangles:
            a,b,c=[uv[i].uv for i in tri.loops]
            assert all(math.isfinite(v) for p in (a,b,c) for v in p) and abs((b-a).cross(c-a))>1e-10,name+'有非有限或退化的 UV'
        if not game:
            assert sum(len(p.vertices)==4 for p in mesh.polygons)>len(mesh.polygons)*.8,name+'没有可编辑的剖面环线'
        sections[name]={'瓷胎体积立方厘米':round(volume,3),'闭合与UV':'通过'}

    _,bowl=surface(parts[BOWL])
    _,plate=surface(parts[PLATE])
    lid_points,lid=surface(parts[LID])
    liquid_points,liquid=surface(parts[TEA])
    assert not bowl.overlap(liquid),'茶汤穿出碗壁'
    angles=[math.tau*(i+.37)/16 for i in range(16)]
    directions=[Vector((math.cos(a),math.sin(a),0)) for a in angles]
    for name,tree,radii in ((PLATE,plate,(14,42,58)),(LID,lid,(22,32,40))):
        thickness=[(strike(tree,r*d+120*UP,-UP)-strike(tree,r*d-10*UP,UP)).z for d in directions for r in radii]
        assert min(thickness)>1 and max(thickness)<8,name+'上下胎面厚度越界'
        sections[name]['实测垂直厚度范围毫米']=limits(thickness)
    walls=[(strike(bowl,80*d+z*UP,-d)-strike(bowl,z*UP,d)).length for d in directions for z in (20,35,52,60)]
    assert min(walls)>1 and max(walls)<8,'茶碗内外壁厚度越界'
    sections[BOWL]['实测径向厚度范围毫米']=limits(walls)

    plate_floor=[strike(plate,30*d-10*UP,UP).z for d in directions]
    bowl_feet=[(strike(bowl,r*d-10*UP,UP)-strike(plate,r*d+20*UP,-UP)).z for d in directions for r in (20.35,21,21.65)]
    assert max(map(abs,plate_floor+bowl_feet))<.03,'盏托脚底或碗足接触环未落稳'
    # 从盖沿各点向下量碗内坡面；每一扇区都需有支点，不能只用最低一处推断整圈。
    edge_radius=max(math.hypot(p.x,p.y) for p in lid_points)
    supports=[[] for _ in directions]
    for p in lid_points:
        if math.hypot(p.x,p.y)<edge_radius*.95:
            continue
        sector=int((math.atan2(p.y,p.x)%math.tau)*16/math.tau)%16
        supports[sector].append(p.z-strike(bowl,p+10*UP,-UP).z)
    contacts=[min(s) for s in supports]
    assert max(map(abs,contacts))<.03,'盖沿没有落到碗内支撑环，扇区间隙范围毫米 '+str(limits(contacts))

    edge_radius=max(math.hypot(p.x,p.y) for p in liquid_points)
    edge_z=max(p.z for p in liquid_points)
    middle=strike(liquid,(0,0,100),-UP)
    edge=[p for p in liquid_points if abs(p.z-edge_z)<.001 and math.hypot(p.x,p.y)>edge_radius-.15]
    assert len(edge)>=16,'茶面上缘缺少环状弯月'
    gaps=[(strike(bowl,p,p.xy.to_3d().normalized())-p).length for p in edge]
    assert .15<edge_z-middle.z<2 and .02<min(gaps)<=max(gaps)<.6,'茶汤弯月抬升或距碗内壁间距异常'
    for d in directions:
        heights=[strike(liquid,d*r+100*UP,-UP).z for r in (30,42,43.5,44.7)]
        assert all(b>=a-.015 for a,b in zip(heights,heights[1:])) and heights[-1]-heights[0]>.25,'近壁液面未连续上升'

    scene=bpy.context.scene
    def sight(origin,target):
        delta=Vector(target)-Vector(origin)
        hit,_,normal,_,obj,_=scene.ray_cast(bpy.context.evaluated_depsgraph_get(),Vector(origin),delta.normalized(),distance=delta.length+.12)
        assert hit,'揭盖视线没有命中实物'
        return obj.name,normal

    center=(.001,-.001,middle.z/1000)
    assert sight(eye,center)[0]==LID,'合盖时仍露出杯心'
    obj=parts[LID]
    resting=obj.location.copy()
    obj.location+=Vector((.15,0,.04))
    bpy.context.view_layer.update()
    assert sight(eye,center)[0]==TEA,'揭盖后从品茗视角看不到茶汤'
    for d in directions:
        target=d*.0485
        name,normal=sight(target+UP*.15,target)
        assert name==BOWL and normal.dot(d)<-.25,'掀盖后未能看见内膛斜面'
    obj.location=resting
    bpy.context.view_layer.update()
    assert sight(eye,center)[0]==LID,'盖复位后未重新遮住杯心'

    return {'三件瓷胎':sections,'盏托着地面高度毫米':limits(plate_floor),'碗足到盏托间隙毫米':limits(bowl_feet),
            '十六扇区盖沿支撑间隙毫米':limits(contacts),'茶汤弯月抬升毫米':round(edge_z-middle.z,4),
            '液面周缘距内壁毫米':limits(gaps),'揭盖与复位':'品茗视角先后命中盖、茶汤、盖，揭盖后的十六条顶视射线命中内膛'}


bpy.ops.wm.open_mainfile(filepath=str(SOURCE))
parts=bpy.data.collections['SM_CeladonGaiwan'].objects
names={o.name for o in parts}
assert all(o.type=='MESH' and not o.name.startswith('拍摄用') for o in parts),'资产集合混入摄影物件'
eye=bpy.data.objects['揭盖品茗'].matrix_world.translation.copy()
report={'可编辑源件':verify(parts,False,eye)}
tea_output=parts[TEA].active_material.node_tree.get_output_node('ALL')
absorb=tea_output.inputs['Volume'].links[0].from_node
assert absorb.type=='VOLUME_ABSORPTION','源茶汤缺少连接到材质输出的体积吸收'
absorb_color=Vector(absorb.inputs['Color'].default_value[:3])
absorb_length=1/absorb.inputs['Density'].default_value
raw=GAME.read_bytes()
size=struct.unpack_from('<I',raw,12)[0]
data=json.loads(raw[20:20+size])
assert not data.get('cameras') and 'KHR_lights_punctual' not in data.get('extensionsUsed',[]),'游戏文件含摄影机或灯光'
assert {n['name'] for n in data['nodes']}==names and all('mesh' in n for n in data['nodes']),'游戏文件的物件与资产集合不符'
assert all('bufferView' in img for img in data['images']) and not any(m['name'].startswith('拍摄用') for m in data['materials']),'摄影材质或外部影像进入游戏文件'
tea_node=next(n for n in data['nodes'] if n['name']==TEA)
tea_primitives=data['meshes'][tea_node['mesh']]['primitives']
assert all('COLOR_0' in p['attributes'] for p in tea_primitives),'茶汤的实际游戏基色缺少顶点颜色'
assert all(min(data['materials'][p['material']]['pbrMetallicRoughness'].get('baseColorFactor',[1]*4)[:3])>0 for p in tea_primitives),'游戏基色乘数遮蔽茶汤颜色'
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(GAME))
parts=bpy.context.scene.objects
assert {o.name for o in parts}==names and all(o.type=='MESH' for o in parts),'游戏回读物件错误'
report['游戏回读']=verify(parts,True,eye)
obj=parts[TEA]
colors=obj.data.color_attributes.active_color
surface_z=max((obj.matrix_world@v.co).z for v in obj.data.vertices)
samples=[[],[]]
for index,col in enumerate(colors.data):
    vert=obj.data.loops[index].vertex_index if colors.domain=='CORNER' else index
    point=obj.matrix_world@obj.data.vertices[vert].co
    if point.z<surface_z-.002:
        continue
    r=math.hypot(point.x,point.y)
    if r<.012 or r>.044:
        samples[int(r>.044)].append(Vector(col.color[:3]))
assert all(samples),'未取得游戏茶汤液面内外两处的有效颜色'
deep,shallow=[sum(values,Vector((0,0,0)))/len(values) for values in samples]
assert deep.x>deep.y>deep.z and shallow.x>shallow.y>shallow.z and shallow.x>deep.x+.12 and shallow.y>deep.y+.045,'实际游戏茶汤深浅未形成琥珀色过渡'
report['茶汤深处与近壁线性顶点RGB']=[[round(v,4) for v in rgb] for rgb in (deep,shallow)]
tea_material=data['materials'][tea_primitives[0]['material']]['extensions']
transmission=tea_material['KHR_materials_transmission']['transmissionFactor']
ior=tea_material['KHR_materials_ior']['ior']
assert abs(transmission-.91)<1e-5 and abs(ior-1.333)<1e-5,'茶汤透射或折射率偏离原定值'
_,liquid=surface(parts[TEA])
distances=[(strike(liquid,(r,0,100),-UP)-strike(liquid,(r,0,0),UP)).z/1000 for r in (0,44)]
volume=tea_material['KHR_materials_volume']
length=volume['attenuationDistance']
color=Vector(volume['attenuationColor'])
assert abs(volume['thicknessFactor']-distances[0])<1e-6 and abs(length-absorb_length)<1e-6,'导出的体积厚度与杯心茶深或吸收距离与原材质不符'
assert (color-absorb_color).length<1e-5 and 0<color.z<color.y<color.x<1,'游戏体积衰减偏离可编辑茶汤颜色'
# 按游戏材质的衰减距离分别求穿过实测深、浅处的剩余光量。
light=[[value**(d/length) for value in color] for d in distances]
assert all(deep<shallow for deep,shallow in zip(*light)),'茶汤介质随光程增加没有产生更深的吸收'
report['游戏茶汤材质']={'透射':round(transmission,3),'折射率':round(ior,3),'体积厚度毫米':round(volume['thicknessFactor']*1000,3),
                  '衰减距离毫米':round(length*1000,3),'衰减颜色RGB':[round(v,4) for v in color],
                  '杯心及近壁实测光程毫米':[round(d*1000,3) for d in distances],'对应剩余光量RGB':[[round(v,4) for v in rgb] for rgb in light]}
leaves={}
for obj in parts:
    if not obj.name.startswith(('茶汤_浮叶','茶汤_沉叶')):
        continue
    points=[(obj.matrix_world@v.co)*1000 for v in obj.data.vertices]
    heights=[p.z-strike(liquid,(p.x,p.y,100),-UP).z for p in points]
    if obj.name.startswith('茶汤_浮叶'):
        assert min(heights)<0<max(heights),'漂浮的茶叶脱离了液面'
    if obj.name.startswith('茶汤_沉叶'):
        assert max(heights)<-1,'沉叶未没入茶汤'
    leaves[obj.name]=limits(heights)
assert any(k.startswith('茶汤_浮叶') for k in leaves) and any(k.startswith('茶汤_沉叶') for k in leaves),'茶汤缺少浮叶或沉叶'
report['叶片相对液面高度毫米']=leaves
report['游戏材质数']=len(data['materials'])
report['游戏网格数']=len(names)
report['游戏三角面']=sum(data['accessors'][p['indices']]['count']//3 for m in data['meshes'] for p in m['primitives'])
report['摄影物件导出数']=0
report['结果']='通过'
(ROOT/'docs/青瓷盖碗检查.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False),flush=True)

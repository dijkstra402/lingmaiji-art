"""测量蓐收腰带的真实内壁、衣甲余量、叠层穿孔和动态贴合。"""
import argparse
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from guardian_playback import play_action
from runtime_emei import apply_surface_modifiers

parser=argparse.ArgumentParser(description='检查蓐收腰带实物贴合')
parser.add_argument('--rest-only',action='store_true',help='仅测中立贴合和实物结构')
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/灵脉纪_蓐收.blend'))
bpy.context.window.scene=bpy.data.scenes['蓐收_编辑']
scene=bpy.context.scene
c=bpy.data.collections['GOD_RS']
rig=bpy.data.objects['GOD_RS_Rig']
belt=c.objects['蓐收甲_鞶带']
carrier=c.objects['蓐收腰_二十片吊甲革袢']
support=[o for o in c.objects if o.name=='蓐收衣_交领上衣' or o.name.startswith(('蓐收甲_腹部札片_','蓐收甲_鱼鳞裙甲_'))]
rig.animation_data_clear()
for bone in rig.pose.bones:
    bone.matrix_basis.identity()
bpy.context.view_layer.update()
fixtures=[]
for point,owner,target in carrier['实物固定端']:
    point=Vector(point)
    index=min(range(len(carrier.data.vertices)),key=lambda i:(carrier.data.vertices[i].co-point).length_squared)
    assert (carrier.data.vertices[index].co-point).length<.000001,'固定端参考不对应真实革袢顶点'
    weights={carrier.vertex_groups[g.group].name:g.weight for g in carrier.data.vertices[index].groups if g.weight>0}
    assert set(weights)=={owner} and abs(weights[owner]-1)<.00001,'革袢固定端没有锁定对应关节'
    fixtures.append((index,target))


def tree(obj):
    return BVHTree.FromObject(obj,bpy.context.evaluated_depsgraph_get())


def attachments():
    targets={name:tree(c.objects[name]) for name in {name for _,name in fixtures}}
    evaluated=carrier.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh=evaluated.to_mesh()
    maximum=max(targets[name].find_nearest(carrier.matrix_world@mesh.vertices[i].co)[3] for i,name in fixtures)
    evaluated.to_mesh_clear()
    assert maximum<.0007,'吊甲革袢实际固定端脱离实物：'+str(maximum)
    return {'最大固定端离物毫米':maximum*1000}


def gaps(obj,context='中立'):
    bvh=tree(obj)
    clothing=[tree(o) for o in support]
    contacts={}
    for garment,surface in zip(support,clothing):
        pairs=bvh.overlap(surface)
        if pairs:
            contacts[garment.name]=len(pairs)
    assert not contacts,context+'腰带与实际衣甲相交：'+str(contacts)
    delta=rig.pose.bones['root'].matrix@rig.data.bones['root'].matrix_local.inverted()
    values=[]
    coordinates=[]
    side=[]
    for z in [1.026+.004*k for k in range(13) if k!=6]:
        for i in range(128):
            angle=i/128*math.tau
            center=delta@Vector((0,0,z))
            direction=(delta.to_3x3()@Vector((math.cos(angle),math.sin(angle),0))).normalized()
            point=bvh.ray_cast(center+direction*.35,-direction,.35)[0]
            assert point is not None,'腰带在受检截面断开'
            intersections=[point]
            for _ in range(3):
                next_point=bvh.ray_cast(intersections[-1]-direction*.00001,-direction,.012)[0]
                if next_point is None:
                    break
                intersections.append(next_point)
            assert len(intersections) in [2,4],'腰带没有完整内外壁或双层叠合'
            # 摆臂袖筒可能经过同一高度；承托余量从内壁向内取样，外侧干扰由完整交面另判。
            layers=[p for t in clothing if (p:=t.ray_cast(intersections[-1]+direction*.0002,-direction,.060)[0]) is not None]
            assert layers,'腰带内侧没有实际衣甲支撑'
            surface=max(layers,key=lambda p:(p-center).dot(direction))
            gap=(intersections[-1]-surface).dot(direction)
            values.append(gap)
            coordinates.append((z,i/128*360))
            if i in [0,64]:
                side.append(gap)
    assert min(values)>-.0003,context+'腰带内壁穿入实际衣甲：'+str((min(values),coordinates[values.index(min(values))]))
    assert max(values)<.008,context+'腰带内侧悬空超过八毫米：'+str((max(values),coordinates[values.index(max(values))]))
    return {'最小内侧余量毫米':min(values)*1000,'最大内侧余量毫米':max(values)*1000,'最大腰侧余量毫米':max(side)*1000}


rest=gaps(belt)
rest.update(attachments())
print('中立真实内壁贴合',rest,flush=True)
data=belt.data
bm=bmesh.new()
bm.from_mesh(data)
assert all(e.is_manifold for e in bm.edges),'腰带实体有破口'
assert len(bm.verts)-len(bm.edges)+len(bm.faces)==-10,'三组贯穿叠层的调节孔不完整'
assert bm.calc_volume(signed=True)>0,'腰带内外朝向错误'
bm.free()
for point,direction in belt['叠层孔轴']:
    assert tree(belt).ray_cast(Vector(point)+Vector(direction)*.012,-Vector(direction),.025)[0] is None,'实际叠层穿孔被封住'
damaged=belt.copy()
damaged.data=belt.data.copy()
c.objects.link(damaged)
for vertex in damaged.data.vertices:
    vertex.co+=Vector((vertex.co.x,vertex.co.y,0)).normalized()*.025
damaged.data.update()
bpy.context.view_layer.update()
rejected=False
try:
    gaps(damaged)
except AssertionError as error:
    assert '悬空超过八毫米' in str(error),'损坏检查命中了非预期错误：'+str(error)
    rejected=True
assert rejected,'实际外拉二十五毫米的悬空腰带没有被拒绝'
data=damaged.data
bpy.data.objects.remove(damaged,do_unlink=True)
bpy.data.meshes.remove(data)
gaps(belt)
if args.rest_only:
    print('中立贴合、实体穿孔与真实悬空损坏恢复通过。',flush=True)
    sys.exit(0)
results=[]
labels=['站立','行走','奔跑','施法','受击','倒地','关节检查','握拳','眨眼','微笑','凝神','金身','反锋','天秤']
for linear in [False,True]:
    if linear:
        for obj in [belt,carrier,*support]:
            bpy.ops.object.select_all(action='DESELECT')
            obj.select_set(True)
            bpy.context.view_layer.objects.active=obj
            for mod in list(obj.modifiers):
                if mod.type=='ARMATURE':
                    obj.modifiers.remove(mod)
            apply_surface_modifiers(obj)
            for group in list(obj.vertex_groups):
                if group.name not in rig.data.bones:
                    obj.vertex_groups.remove(group)
            bpy.ops.object.vertex_group_limit_total(limit=4)
            bpy.ops.object.vertex_group_normalize_all(lock_active=False)
            obj.modifiers.new('实际四影响腰带贴合','ARMATURE').object=rig
    for label in labels:
        play_action(rig,list(c.objects),label,'source')
        for frame in [1,7,13,19,25]:
            scene.frame_set(frame)
            bpy.context.view_layer.update()
            results.append({'蒙皮':'线性' if linear else '保体积','动作':label,'帧':frame,**gaps(belt,('线性' if linear else '保体积')+label+str(frame)),**attachments()})
        print(('线性' if linear else '保体积')+label+'腰带内侧贴合通过。',flush=True)
    rig.animation_data_clear()
    for bone in rig.pose.bones:
        bone.matrix_basis.identity()
    bpy.context.view_layer.update()
(ROOT/'docs/蓐收腰带贴合检查.json').write_text(json.dumps({'中立':rest,'真实悬空拒绝与恢复':'通过','受检姿态数':len(results),'动作':results,'结果':'通过'},ensure_ascii=False,indent=2)+'\n')
print('蓐收腰带两种蒙皮的实际衣甲贴合检查通过。',flush=True)

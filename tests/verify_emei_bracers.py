"""检查内袖、护腕与皮肤的分层，以及宽袖至护腕间的覆盖。"""
import json
import math
from pathlib import Path

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT=Path(__file__).resolve().parents[1]
bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/灵脉纪_峨嵋剑修.blend'))
bpy.context.window.scene=bpy.data.scenes['峨嵋剑修_编辑']
scene=bpy.context.scene
c=bpy.data.collections['CHR_M01_EM01']
rig=next(o for o in c.objects if o.type=='ARMATURE')
under=next(o for o in c.objects if o.name.startswith('训练内衫与长裤_'))
body=next(o for o in c.objects if o.name.startswith('连续人体_'))
next(m for m in body.modifiers if m.type=='MASK').show_viewport=False
bracers=[o for o in c.objects if o.name.startswith(('守脉袍_束腕.','守脉袍_腕箍.'))]
graph=bpy.context.evaluated_depsgraph_get()
results={}
for mode,volume in [('源文件',True),('游戏线性蒙皮',False)]:
    if not volume:
        bpy.context.view_layer.objects.active=body
        bpy.ops.object.modifier_apply(modifier='近景皮肤曲面')
        for vertex in body.data.vertices:
            weights=sorted([(g.group,g.weight) for g in vertex.groups if body.vertex_groups[g.group].name in rig.data.bones],key=lambda p:p[1],reverse=True)
            total=sum(w for _,w in weights[:4])
            for rank,(index,weight) in enumerate(weights):
                body.vertex_groups[index].add([vertex.index],weight/total if rank<4 else 0,'REPLACE')
    for obj in [under,body,*bracers]:
        next(m for m in obj.modifiers if m.type=='ARMATURE').use_deform_preserve_volume=volume
    results[mode]={}
    for label in ['站立','行走','奔跑','挥剑','受击','握拳','关节检查','倒地']:
        rig.animation_data_create()
        rig.animation_data.action=bpy.data.actions[rig.name+'_'+label]
        rig.animation_data.action_slot=rig.animation_data.action.slots[0]
        distances=[]
        for frame in [1,7,13,19,25]:
            scene.frame_set(frame)
            trees={}
            for obj in [under,body,*bracers]:
                evaluated=obj.evaluated_get(graph)
                mesh=evaluated.to_mesh()
                mesh.calc_loop_triangles()
                trees[obj.name]=BVHTree.FromPolygons([v.co for v in mesh.vertices],[tuple(t.vertices) for t in mesh.loop_triangles],all_triangles=True)
                evaluated.to_mesh_clear()
            for obj in bracers:
                for inner in [under,body]:
                    count=len(trees[obj.name].overlap(trees[inner.name]))
                    assert count==0,mode+label+'第'+str(frame)+'帧 '+obj.name+' 与 '+inner.name+' 相交：'+str(count)
            for side in ['L','R']:
                transform=rig.pose.bones['lowerarm02.'+side].matrix@rig.data.bones['lowerarm02.'+side].matrix_local.inverted()
                elbow=transform@rig.data.bones['lowerarm01.'+side].head_local
                wrist=transform@rig.data.bones['wrist.'+side].head_local
                axis=(wrist-elbow).normalized()
                u=axis.cross(Vector((0,1,0))).normalized()
                v=axis.cross(u).normalized()
                for j in range(24):
                    direction=u*math.cos(j/24*math.tau)+v*math.sin(j/24*math.tau)
                    hit,normal,index,distance=trees[under.name].ray_cast(elbow.lerp(wrist,.80),direction,.070)
                    assert hit is not None and normal.dot(direction)>0,mode+label+'宽袖与护腕之间的内袖存在破口：'+side
                    distances.append(distance)
        results[mode][label]={'相交面数':0,'内袖桥接半径米':[round(min(distances),6),round(max(distances),6)]}
(ROOT/'docs/峨嵋护腕检查.json').write_text(json.dumps({'姿态分层':results,'抽样姿态数':80,'检查结果':'通过'},ensure_ascii=False,indent=2)+'\n')
print('八十姿态的内袖、护腕与皮肤零相交，宽袖至护腕的内袖覆盖检查通过。')

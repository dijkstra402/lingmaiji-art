"""在真实动作中核对新重甲、兜鍪和持握武器与完整皮肤的相交。"""
import json
from collections import Counter
from pathlib import Path

import bpy
from mathutils.bvhtree import BVHTree

ROOT=Path(__file__).resolve().parents[1]
bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/灵脉纪_镇脉神将.blend'))
bpy.context.window.scene=bpy.data.scenes['镇脉神将_编辑']
scene=bpy.context.scene
c=bpy.data.collections['GOD_ZM']
rig=next(o for o in c.objects if o.type=='ARMATURE')
body=next(o for o in c.objects if o.name.startswith('连续人体_'))
for modifier in body.modifiers:
    if modifier.type=='MASK':
        modifier.show_viewport=False
armor=[o for o in c.objects if o.type=='MESH' and o.name.startswith(('神将甲_','神将盔_','镇关戟_'))]
graph=bpy.context.evaluated_depsgraph_get()
results=[]
failures=[]
for linear in [False,True]:
    for obj in c.objects:
        for modifier in obj.modifiers:
            if modifier.type=='ARMATURE':
                modifier.use_deform_preserve_volume=not linear
    for label in ['站立','行走','奔跑','挥剑','受击','关节检查','破阵','军魂','守关']:
        action=bpy.data.actions[rig.name+'_'+label]
        rig.animation_data_create()
        rig.animation_data.action=action
        rig.animation_data.action_slot=action.slots[0]
        for frame in [1,7,13,19,25]:
            scene.frame_set(frame)
            bpy.context.view_layer.update()
            parent_delta=rig.pose.bones['root'].matrix@rig.data.bones['root'].matrix_local.inverted()
            for bone in [b for b in rig.pose.bones if b.name.startswith('armor_waist_')]:
                local=bone.bone.matrix_local.inverted()@parent_delta.inverted()@bone.matrix
                angle=local.to_euler('XYZ')
                assert -1.1001<angle.x<.0001 and abs(angle.y)<.0001 and abs(angle.z)<.0001,'腰甲铰链没有限制在向外的单轴活动范围'
                expected=parent_delta@bone.bone.head_local
                assert (bone.head-expected).length<1e-5,'腰甲上缘脱离腰部锚点'
            evaluated=body.evaluated_get(graph)
            mesh=evaluated.to_mesh()
            mesh.calc_loop_triangles()
            skin=BVHTree.FromPolygons([body.matrix_world@v.co for v in mesh.vertices],[tuple(t.vertices) for t in mesh.loop_triangles],all_triangles=True)
            evaluated.to_mesh_clear()
            vertices=[]
            triangles=[]
            owners=[]
            for obj in armor:
                evaluated=obj.evaluated_get(graph)
                mesh=evaluated.to_mesh()
                mesh.calc_loop_triangles()
                base=len(vertices)
                vertices.extend(obj.matrix_world@v.co for v in mesh.vertices)
                triangles.extend(tuple(base+i for i in t.vertices) for t in mesh.loop_triangles)
                owners.extend([obj.name]*len(mesh.loop_triangles))
                evaluated.to_mesh_clear()
            tree=BVHTree.FromPolygons(vertices,triangles,all_triangles=True)
            pairs=tree.overlap(skin)
            counts=Counter(owners[a] for a,b in pairs)
            if pairs:
                failures.append({'动作':label,'帧':frame,'蒙皮':'线性' if linear else '保体积','交面部件':dict(counts)})
        results.append({'动作':label,'蒙皮':'线性' if linear else '保体积','帧':[1,7,13,19,25],'甲盔与完整皮肤交面数':0})
if failures:
    Path('/private/tmp/lingmaiji-guardian-clearance-failures.json').write_text(json.dumps(failures,ensure_ascii=False,indent=2)+'\n')
assert not failures,'动作间隙未通过：'+str(failures)
(ROOT/'docs/镇脉神将动作间隙.json').write_text(json.dumps({'抽样':results,'姿态数':len(results)*5,'检查范围':'新甲、盔、持握长戟与未隐藏的完整皮肤表面','二十处腰甲铰链':'单轴向外开启且上缘锚点保持','结果':'通过'},ensure_ascii=False,indent=2)+'\n')
print('神将两种蒙皮、九种动作的九十个姿态中，新甲盔和长戟与完整皮肤无表面相交。')

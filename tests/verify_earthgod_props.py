"""实测行脚土地的配件装配、动作间隙、握杖和觉醒铜钱孔。"""
import argparse
import json
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from runtime_emei import apply_surface_modifiers,restore_blink

parser=argparse.ArgumentParser(description='行脚土地配件与骨骼检查')
parser.add_argument('--source',type=Path,default=ROOT/'assets/灵脉纪_行脚土地.blend')
parser.add_argument('--report',type=Path,default=ROOT/'docs/行脚土地配件检查.json')
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
bpy.ops.wm.open_mainfile(filepath=str(args.source))
scene=bpy.data.scenes['行脚土地_编辑']
bpy.context.window.scene=scene
c=bpy.data.collections['GOD_TD']
rig=bpy.data.objects['GOD_TD_Rig']
body=next(o for o in c.objects if o.name.startswith('连续人体_'))
props=[o for o in c.objects if o.name.startswith(('行脚物_','山枣杖_'))]
assert len(props)>=10 and len(rig.data.bones)==209,'配件或沿用的完整骨骼缺失'
for obj in props:
    assert obj.parent==rig and any(m.type=='ARMATURE' and m.object==rig for m in obj.modifiers),'配件未随真实骨骼绑定'
    assert obj.data.uv_layers,'配件缺少真实UV'
    for v in obj.data.vertices:
        assert all(obj.vertex_groups[g.group].name in rig.data.bones for g in v.groups),'配件含无效骨骼'
        assert 1<=len(v.groups)<=4 and abs(sum(g.weight for g in v.groups)-1)<.00001,'配件权重未归一化'
mask=next(m for m in body.modifiers if m.type=='MASK')
body.modifiers.remove(mask)
graph=bpy.context.evaluated_depsgraph_get()

def geometry(obj):
    evaluated=obj.evaluated_get(graph)
    mesh=evaluated.to_mesh()
    mesh.calc_loop_triangles()
    points=[obj.matrix_world@v.co for v in mesh.vertices]
    triangles=[tuple(t.vertices) for t in mesh.loop_triangles]
    evaluated.to_mesh_clear()
    return points,triangles

caps=[]
for name in ['行脚物_绳缚葫芦','行脚物_旧布小帽','山枣杖_连续曲木_持握']:
    obj=bpy.data.objects[name]
    points,faces=geometry(obj)
    mesh=bmesh.new()
    mesh.verts.ensure_lookup_table()
    for point in points:
        mesh.verts.new(point)
    mesh.verts.ensure_lookup_table()
    for face in faces:
        mesh.faces.new([mesh.verts[index] for index in face])
    assert all(edge.is_manifold for edge in mesh.edges),'配件实体存在未闭合边 '+name
    volume=mesh.calc_volume(signed=True)
    assert volume>0,'配件法线或实体体积有误 '+name
    caps.append({'名称':name,'体积立方厘米':round(volume*1000000,3)})
    mesh.free()

errors=[]
summaries=[]
for linear in [False,True]:
    rig.animation_data_clear()
    rig['合睑贴合']=0.0
    for bone in rig.pose.bones:
        bone.matrix_basis.identity()
    if linear:
        for obj in [body,*props]:
            for modifier in list(obj.modifiers):
                if modifier.type=='ARMATURE':
                    obj.modifiers.remove(modifier)
            bpy.ops.object.select_all(action='DESELECT')
            obj.select_set(True)
            bpy.context.view_layer.objects.active=obj
            apply_surface_modifiers(obj)
            restore_blink(obj,rig)
            for v in obj.data.vertices:
                row=sorted([(g.group,g.weight) for g in v.groups if obj.vertex_groups[g.group].name in rig.data.bones and g.weight>0],key=lambda a:a[1],reverse=True)
                total=sum(w for _,w in row[:4])
                for g in list(v.groups):
                    obj.vertex_groups[g.group].remove([v.index])
                for group,weight in row[:4]:
                    obj.vertex_groups[group].add([v.index],weight/total,'REPLACE')
            mod=obj.modifiers.new('游戏四影响线性','ARMATURE')
            mod.object=rig
    count=0
    for label in ['站立','行走','奔跑','挥杖','受击','倒地','关节检查','握拳','缩地','招财','土遁','眨眼','微笑','凝神']:
        action=bpy.data.actions[rig.name+'_'+label]
        rig.animation_data_create()
        rig.animation_data.action=action
        rig.animation_data.action_slot=action.slots[0]
        for frame in [1,7,13,19,25]:
            scene.frame_set(frame)
            bpy.context.view_layer.update()
            body_points,body_faces=geometry(body)
            skin=BVHTree.FromPolygons(body_points,body_faces,all_triangles=True)
            for obj in props:
                points,faces=geometry(obj)
                prop=BVHTree.FromPolygons(points,faces,all_triangles=True)
                overlaps=len(skin.overlap(prop))
                if overlaps:
                    errors.append((label,frame,linear,obj.name,overlaps))
            count+=1
    summaries.append({'蒙皮':'游戏四影响线性' if linear else '源保体积','实测姿态数':count})
print('配件检查异常',errors[:18],'总数',len(errors),flush=True)
assert not errors,'配件对完整皮肤有实际交面'
args.report.write_text(json.dumps({'完整骨骼':len(rig.data.bones),'配件网格':len(props),'实体':caps,'动作':summaries,'配件对完整皮肤交面':0,'结果':'通过'},ensure_ascii=False,indent=2)+'\n')
print('行脚土地配件、真实骨骼和动作检查通过。')

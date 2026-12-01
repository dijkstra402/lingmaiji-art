"""验证肩带四权重、实物铆接、动作间隙与远景减面。"""
import argparse
import json
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from runtime_emei import apply_surface_modifiers,restore_blink

parser=argparse.ArgumentParser(description='检查神将承重革带')
parser.add_argument('--source',type=Path,default=ROOT/'assets/灵脉纪_镇脉神将.blend')
parser.add_argument('--report',type=Path)
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
bpy.ops.wm.open_mainfile(filepath=str(args.source))
bpy.context.window.scene=bpy.data.scenes['镇脉神将_编辑']
scene=bpy.context.scene
c=bpy.data.collections['GOD_ZM']
rig=next(o for o in c.objects if o.type=='ARMATURE')
body=next(o for o in c.objects if o.name.startswith('连续人体_'))
coat=c.objects['守脉袍_交领上衣']
plates=[c.objects[n] for n in ['神将甲_弧面胸甲','神将甲_后背护板']]
straps=[c.objects['神将甲_跨肩承重革带.'+s] for s in ['L','R']]
pieces=[o for o in c.objects if o.name.startswith(('神将甲_跨肩承重革带.','神将甲_革带鞍缝.','神将甲_承重日字铜扣.','神将甲_前后甲革带铆钉.','神将甲_四孔调节带舌.'))]
assert len(pieces)==10,'双肩承重革带、鞍缝、扣舌与两端铆钉不全'
materials={o.data.materials[0].name for o in pieces}
assert materials=={'镇脉_鞣革','镇脉_旧铜甲','镇脉_月白绢','镇脉_鎏金边'},'革带未复用现有材质分段'
shader=bpy.data.materials['镇脉_鞣革'].node_tree.nodes.get('Principled BSDF')
normal=shader.inputs['Normal'].links[0].from_node.inputs['Color'].links[0].from_node.image
albedo=shader.inputs['Base Color'].links[0].from_node.image
assert normal.packed_file and albedo.packed_file and tuple(normal.size)==tuple(albedo.size)==(256,256),'共享皮纹未压入两张紧凑贴图'
assert normal.colorspace_settings.name=='Non-Color' and albedo.colorspace_settings.name=='sRGB','鞣革图片色彩空间错误'
for obj in pieces:
    for v in obj.data.vertices:
        assert 1<=len(v.groups)<=4 and abs(sum(g.weight for g in v.groups)-1)<1e-5,'革带附件权重超限或未归一'
    mesh=bmesh.new()
    mesh.from_mesh(obj.data)
    assert all(e.is_manifold for e in mesh.edges),'革带、金属件或鞍缝有缺口'
    if obj.name.startswith('神将甲_四孔调节带舌.'):
        assert len(mesh.verts)-len(mesh.edges)+len(mesh.faces)==-6,'调节带舌未保留四个真实通孔'
    if obj in straps:
        assert mesh.calc_volume(signed=True)>0,'闭合带体法线朝内'
    mesh.free()
graph=bpy.context.evaluated_depsgraph_get()

def tree(obj):
    mesh=obj.evaluated_get(graph).data
    mesh.calc_loop_triangles()
    coords=[v.co.copy() for v in mesh.vertices]
    tris=[tuple(t.vertices) for t in mesh.loop_triangles]
    return BVHTree.FromPolygons(coords,tris,all_triangles=True),coords

modes=[]
failures=[]
next(m for m in body.modifiers if m.type=='MASK').show_viewport=False
for linear in [False,True]:
    if linear:
        # 与实际导出顺序一致，细分后再截断人体权重。
        for obj in [body,coat,*plates]:
            for mod in list(obj.modifiers):
                if mod.type=='ARMATURE':
                    obj.modifiers.remove(mod)
            bpy.context.view_layer.objects.active=obj
            for mod in list(obj.modifiers):
                if mod.type=='MASK':
                    obj.modifiers.remove(mod)
            apply_surface_modifiers(obj)
            restore_blink(obj,rig)
            for group in list(obj.vertex_groups):
                if group.name not in rig.data.bones:
                    obj.vertex_groups.remove(group)
            for v in obj.data.vertices:
                row=sorted([(g.group,g.weight) for g in v.groups if g.weight>0],key=lambda p:-p[1])
                total=sum(w for _,w in row[:4])
                for idx,_ in row[4:]:
                    obj.vertex_groups[idx].remove([v.index])
                for idx,w in row[:4]:
                    obj.vertex_groups[idx].add([v.index],w/total,'REPLACE')
            obj.modifiers.new('实际四权重线性','ARMATURE').object=rig
    for obj in [*pieces,body,coat,*plates]:
        next(m for m in obj.modifiers if m.type=='ARMATURE').use_deform_preserve_volume=not linear
    maximum,anchor_gap=0,0
    for label in ['站立','行走','奔跑','挥剑','受击','关节检查','破阵','军魂','守关']:
        action=bpy.data.actions[rig.name+'_'+label]
        rig.animation_data_create().action=action
        rig.animation_data.action_slot=action.slots[0]
        for frame in [1,7,13,19,25]:
            scene.frame_set(frame)
            skin=tree(body)[0]
            support=[tree(o)[0] for o in [coat,*plates]]
            for obj in pieces:
                bvh,verts=tree(obj)
                skin_pairs=len(bvh.overlap(skin))
                if skin_pairs:
                    failures.append((label,frame,linear,obj.name,'人体交面',skin_pairs))
                if obj.name.startswith('神将甲_前后甲革带铆钉.') and not all(bvh.overlap(plate) for plate in support[1:]):
                    failures.append((label,frame,linear,obj.name,'铆脚未嵌入前后甲'))
                if obj not in straps:
                    continue
                count=obj['截面顶点数']
                n=obj['沿肩截面数']
                seats=[verts[j*count+obj['衬底中线序号']] for j in range(n)]
                contacts=[min(surface.find_nearest(p)[3] for surface in support) for p in seats]
                maximum=max(maximum,max(contacts))
                anchor_gap=max(anchor_gap,support[1].find_nearest(seats[0])[3],support[2].find_nearest(seats[-1])[3])
                pairs=[len(bvh.overlap(surface)) for surface in support]
                if any(pairs):
                    failures.append((label,frame,linear,obj.name,'衣面或胸背甲交面',pairs))
    modes.append({'蒙皮':'游戏四权重线性' if linear else '源文件保体积','姿态数':45,
                  '最大承托间距米':round(maximum,6),'甲面铆接处最大间距米':round(anchor_gap,6)})
    if maximum>.020 or anchor_gap>.007:
        failures.append(('肩带悬空或接头松脱',linear,maximum,anchor_gap))
print('动态贴合测量',json.dumps(modes,ensure_ascii=False),flush=True)
assert not failures,'承重革带动作未通过：'+str(failures[:18])

triangles=[]
for lod,ratio in enumerate([1,.45,.18]):
    total=0
    for src in pieces:
        if lod and src.name.startswith('神将甲_革带鞍缝.'):
            continue
        obj=src.copy()
        obj.data=src.data.copy()
        c.objects.link(obj)
        obj.modifiers.clear()
        if ratio<1:
            mod=obj.modifiers.new('远景减面','DECIMATE')
            mod.ratio=ratio
            mod.use_collapse_triangulate=True
        bpy.context.view_layer.update()
        mesh=obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
        mesh.calc_loop_triangles()
        assert all(t.area>0 for t in mesh.loop_triangles),'革带距离网格出现零面积三角面'
        total+=len(mesh.loop_triangles)
        bpy.data.objects.remove(obj,do_unlink=True)
    triangles.append(total)
assert triangles[0]>triangles[1]>triangles[2],'远景肩带未减面'
report={'部件数':len(pieces),'实际距离层级三角面':triangles,'动作抽样':modes,'结果':'通过'}
if args.report:
    args.report.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False),flush=True)

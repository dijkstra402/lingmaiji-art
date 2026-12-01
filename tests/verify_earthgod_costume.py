"""以完整人体、未裁切衣面与真实动作验证行脚土地的旅衣和包袱。"""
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

parser=argparse.ArgumentParser(description='实测土地旅衣和行路包袱')
parser.add_argument('--source',type=Path,default=ROOT/'assets/灵脉纪_行脚土地.blend')
parser.add_argument('--report',type=Path)
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
bpy.ops.wm.open_mainfile(filepath=str(args.source))
scene=bpy.data.scenes['行脚土地_编辑']
bpy.context.window.scene=scene
c=bpy.data.collections['GOD_TD']
rig=next(o for o in c.objects if o.type=='ARMATURE')
coat=c.objects['守脉袍_交领上衣']
body=next(o for o in c.objects if o.name.startswith('连续人体_'))
bag=c.objects['行脚衣_拼布扎口包袱']
parts=[o for o in c.objects if o.name.startswith('行脚衣_')]
straps=[o for o in parts if '布角' in o.name]
panels=[o for o in parts if '裁片厚度米' in o]
patches=[o for o in panels if any(s in o.name for s in ('补布','贴布','斜襟'))]
assert len(straps)==4 and len(patches)>=4,'包袱缺少承托带或旅衣未补缀'
mats={m for o in parts for m in o.data.materials}
assert {m.name for m in mats}=={'行脚布_栗壳麻褐','行脚布_退色蓝灰','行脚布_旧靛青','行脚布_原麻线'},'缺少分工明确的麻、棉旧布'
normal_images=set()
for mat in mats:
    shader=mat.node_tree.nodes.get('Principled BSDF')
    tex=shader.inputs['Base Color'].links[0].from_node.image
    normal_images.add(shader.inputs['Normal'].links[0].from_node.inputs['Color'].links[0].from_node.image)
    assert tex.packed_file and tuple(tex.size)==(128,128),'染布图尺寸或嵌入错误'
assert all(tex.name.startswith('织物_') and tex.packed_file for tex in normal_images),'未沿用既有经纬法线'
bm=bmesh.new()
bm.from_mesh(coat.data)
edges={e for e in bm.edges if e.is_boundary}
mouths=0
openings=[]
while edges:
    todo=[edges.pop()]
    rim=set()
    while todo:
        for v in todo.pop().verts:
            rim.add(v.index)
            for edge in v.link_edges:
                if edge in edges:
                    edges.remove(edge)
                    todo.append(edge)
    mouths+=1
    openings.append(rim)
bm.free()
assert mouths==4,'改作旅衣后原四处衣口被封闭或出现破洞'
for side,sign in [('L',1),('R',-1)]:
    wrist=rig.data.bones['wrist.'+side].head_local
    end=next(r for r in openings if all(coat.data.vertices[i].co.x*sign>.33 for i in r))
    center=sum((coat.data.vertices[i].co for i in end),Vector())/len(end)
    assert (center-wrist).length<.012,'收褶袖口未延至手腕'
    assert all(len([g for g in coat.data.vertices[i].groups if g.weight>0])<=4 and abs(sum(g.weight for g in coat.data.vertices[i].groups)-1)<1e-5 for i in end),'接腕袖口权重超出四影响或未归一'
assert not any(o.name.startswith(('守脉袍_腕箍.','守脉袍_袖缘.')) for o in c.objects),'旧硬筒残留在袖口'
for obj in parts:
    assert all(0<len(v.groups)<=4 and abs(sum(g.weight for g in v.groups)-1)<1e-5 for v in obj.data.vertices),obj.name+'存在无绑定、超四影响或权重未归一'
    bm=bmesh.new()
    bm.from_mesh(obj.data)
    assert all(e.is_manifold for e in bm.edges) and bm.calc_volume(signed=True)>0,obj.name+'的布料、线绳或包袱破面'
    bm.free()
for obj in panels:
    n,m=obj['顺布行列']
    thickness=[(obj.data.vertices[k+n*m].co-obj.data.vertices[k].co).length for k in range(n*m)]
    assert min(thickness)>.0008 and max(thickness)<.003,'补布或软带厚度异常'
for mod in body.modifiers:
    if mod.type=='MASK':
        mod.show_viewport=False
graph=bpy.context.evaluated_depsgraph_get()
trousers=next(o for o in c.objects if o.name.startswith('训练内衫与长裤_')).copy()
trousers.data=trousers.data.copy()
c.objects.link(trousers)
for mod in list(trousers.modifiers):
    if mod.type!='ARMATURE':
        trousers.modifiers.remove(mod)
bm=bmesh.new()
bm.from_mesh(trousers.data)
bmesh.ops.delete(bm,geom=[v for v in bm.verts if not .31<v.co.z<.95],context='VERTS')
bm.to_mesh(trousers.data)
bm.free()

def collision(obj):
    mesh=obj.evaluated_get(graph).data
    mesh.calc_loop_triangles()
    points=[v.co.copy() for v in mesh.vertices]
    return BVHTree.FromPolygons(points,[tuple(t.vertices) for t in mesh.loop_triangles],all_triangles=True),points


modes=[]
failures=[]
labels=['站立','行走','奔跑','挥杖','受击','关节检查','缩地','招财','土遁']
for linear in [False,True]:
    if linear:
        # 按运行时导出的次序将皮肤细分、衣物厚度固化，然后限制每点至四骨。
        for obj in (body,coat,trousers):
            for mod in list(obj.modifiers):
                if mod.type in ('ARMATURE','MASK'):
                    obj.modifiers.remove(mod)
            bpy.context.view_layer.objects.active=obj
            apply_surface_modifiers(obj)
            restore_blink(obj,rig)
            for g in list(obj.vertex_groups):
                if g.name not in rig.data.bones:
                    obj.vertex_groups.remove(g)
            for v in obj.data.vertices:
                row=sorted([(g.group,g.weight) for g in v.groups if g.weight>0],key=lambda p:-p[1])
                total=sum(w for i,w in row[:4])
                for i,w in row[4:]:
                    obj.vertex_groups[i].remove([v.index])
                for i,w in row[:4]:
                    obj.vertex_groups[i].add([v.index],w/total,'REPLACE')
            obj.modifiers.new('四影响游戏蒙皮','ARMATURE').object=rig
    for obj in [*parts,coat,body,trousers]:
        next(m for m in obj.modifiers if m.type=='ARMATURE').use_deform_preserve_volume=not linear
    worst_patch=0
    worst_pack_gap=0
    deepest_pack_seat=0
    worst_strap=0
    for label in labels:
        rig.animation_data_create().action=bpy.data.actions[rig.name+'_'+label]
        rig.animation_data.action_slot=rig.animation_data.action.slots[0]
        for frame in (1,7,13,19,25):
            scene.frame_set(frame)
            skin,_=collision(body)
            garment,_=collision(coat)
            evaluated={o:collision(o) for o in parts}
            pocket=next(o for o in patches if '胸袋' in o.name)
            if any(evaluated[pocket][0].overlap(evaluated[o][0]) for o in straps if '过肩' in o.name):
                failures.append((label,frame,int(linear),pocket.name,'袋口穿入过肩布角'))
            for name,tree in [('接腕褶袖旅衣',garment),('放量裤腿',collision(trousers)[0])]:
                hits=len(tree.overlap(skin))
                if hits:
                    failures.append((label,frame,int(linear),name,'与完整皮肤交面',hits))
            pack=evaluated[bag][0]
            for obj in parts:
                tree,points=evaluated[obj]
                skin_hits=len(tree.overlap(skin))
                coat_hits=len(tree.overlap(garment))
                if skin_hits or coat_hits:
                    failures.append((label,frame,int(linear),obj.name,'人体和衣面交面',skin_hits,coat_hits))
                if obj in patches:
                    n,m=obj['顺布行列']
                    worst_patch=max(worst_patch,max(garment.find_nearest(points[k])[3] for k in range(0,n*m,5)))
                if obj in straps:
                    n,m=obj['顺布行列']
                    worst_strap=max(worst_strap,max(garment.find_nearest(points[j*m+m//2])[3] for j in range(2,round(n*.77),2)))
                    foot=points[(n-1)*m+m//2]
                    near,normal,_,dist=pack.find_nearest(foot)
                    inside=(foot-near).dot(normal)<0
                    worst_pack_gap=max(worst_pack_gap,0 if inside else dist)
                    deepest_pack_seat=max(deepest_pack_seat,dist if inside else 0)
                    if not tree.overlap(pack) or (not inside and dist>.002):
                        failures.append((label,frame,int(linear),obj.name,'脱离包袱',round(dist,5)))
    modes.append({'蒙皮':'游戏四影响线性' if linear else '源保体积','姿态数':45,'补片最大贴合间距毫米':round(worst_patch*1000,3),
                  '四带中段最大贴衣间距毫米':round(worst_strap*1000,3),'布角末端最大外露毫米':round(worst_pack_gap*1000,3),
                  '布角藏入包袱最大深度毫米':round(deepest_pack_seat*1000,3)})
    if worst_patch>.011:
        failures.append(('补片悬离衣面',worst_patch))
    if worst_strap>.020:
        failures.append(('布角悬离肩腰',worst_strap))
print('动作测量',modes,flush=True)
if failures:
    print('异常总数',len(failures),'各部件首例',list({(v[3],v[4]):v for v in reversed(failures) if len(v)>3}.values()),flush=True)
assert not failures,'旅衣或包袱动作未通过 '+str(failures[:5])
report={'原衣口数':mouths,'新增布料部件数':len(parts),'共用经纬法线数':len(normal_images),'包袱承重布角':len(straps),'动作抽样':modes,'结果':'通过'}
if args.report:
    args.report.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False),flush=True)

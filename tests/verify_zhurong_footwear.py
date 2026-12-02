"""回读火祭履的真实靴口、薄壁、针脚及脚踝动作。"""
import argparse
import json
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from guardian_playback import lod_meshes,play_action
from runtime_emei import apply_surface_modifiers,disconnect_fbx_bones

parser=argparse.ArgumentParser(description='火祭履源与游戏实物检查')
parser.add_argument('--format',choices=['source','glb','fbx'],default='source')
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/灵脉纪_祝融.blend'))
c=bpy.data.collections['GOD_ZR']
probes={side:np.asarray(c.objects['火祭履_炭布靴身.'+side]['壁厚探针']) for side in ['L','R']}
if args.format!='source':
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(ROOT/'assets/runtime/gods/GOD_ZR.glb'),disable_bone_shape=True) if args.format=='glb' else bpy.ops.import_scene.fbx(filepath=str(ROOT/'exports/GOD_ZR/GOD_ZR.fbx'))
    scene=bpy.data.scenes.new('火祭履游戏检查')
    bpy.context.window.scene=scene
    for obj in [o for o in bpy.data.objects if o.type in ['ARMATURE','MESH']]:
        scene.collection.objects.link(obj)
rig=next(o for o in bpy.data.objects if o.type=='ARMATURE')
if args.format=='fbx':
    disconnect_fbx_bones(rig)
rig.animation_data_clear()
rig['合睑贴合']=0.
for bone in rig.pose.bones:
    bone.matrix_basis.identity()
bpy.context.view_layer.update()
graph=bpy.context.evaluated_depsgraph_get()


def surface(selections):
    points,faces=[],[]
    for obj,triangles in selections:
        evaluated=obj.evaluated_get(graph)
        mesh=evaluated.to_mesh()
        ids=sorted({i for tri in triangles for i in tri})
        remap={i:len(points)+j for j,i in enumerate(ids)}
        points.extend(obj.matrix_world@mesh.vertices[i].co for i in ids)
        faces.extend(tuple(remap[i] for i in tri) for tri in triangles)
        evaluated.to_mesh_clear()
    assert np.isfinite(np.asarray(points)).all(),'火祭履实际求值坐标无效'
    return points,faces


def solid_check(bm):
    assert all(e.is_manifold for e in bm.edges),'火祭履实体存在破口或被封住靴口'
    assert bm.calc_volume(signed=True)>0,'火祭履实体朝向反转'


def components(objects):
    origins=[]
    points,faces=[],[]
    for obj in objects:
        evaluated=obj.evaluated_get(graph)
        mesh=evaluated.to_mesh()
        mesh.calc_loop_triangles()
        selected=[tuple(t.vertices) for t in mesh.loop_triangles if args.format=='source' or mesh.materials[t.material_index].name in ['祝融_炭布','祝融_朱绢','祝融_革','祝融_麻缝']]
        ids=sorted({i for tri in selected for i in tri})
        remap={v:len(points)+i for i,v in enumerate(ids)}
        points.extend(obj.matrix_world@mesh.vertices[i].co for i in ids)
        faces.extend(tuple(remap[i] for i in tri) for tri in selected)
        origins.extend((obj,tri) for tri in selected)
        evaluated.to_mesh_clear()
    data=bpy.data.meshes.new('火祭履连通实测')
    data.from_pydata(points,[],faces)
    bm=bmesh.new()
    bm.from_mesh(data)
    source=bm.faces.layers.int.new('来源面')
    for i,face in enumerate(bm.faces):
        face[source]=i
    bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=.0000001)
    unseen={v for v in bm.verts if v.link_faces}
    result={'L':[],'R':[]}
    pants=[]
    while unseen:
        seed=unseen.pop()
        group={seed}
        stack=[seed]
        while stack:
            vertex=stack.pop()
            for edge in vertex.link_edges:
                other=edge.other_vert(vertex)
                if other in unseen:
                    unseen.remove(other)
                    group.add(other)
                    stack.append(other)
        low=np.min([v.co[:] for v in group],axis=0)
        high=np.max([v.co[:] for v in group],axis=0)
        if args.format!='source' and .25<low[2]<.35 and .95<high[2]<1.06:
            selected={}
            for face in {f for v in group for f in v.link_faces}:
                obj,triangle=origins[face[source]]
                selected.setdefault(obj,[]).append(triangle)
            if any(obj.vertex_groups[g.group].name.startswith('upperleg') and g.weight>0 for obj,triangles in selected.items() for i in {i for t in triangles for i in t} for g in obj.data.vertices[i].groups):
                pants.append(list(selected.items()))
        if low[2]<-.00001 or high[2]>.304 or high[2]-low[2]>.304:
            continue
        edges={e for v in group for e in v.link_edges}
        polygons={f for v in group for f in v.link_faces}
        assert all(e.is_manifold for e in edges),'回读火祭履部件有破口'
        vertices=list(group)
        remap={v:i for i,v in enumerate(vertices)}
        triangles=[tuple(remap[v] for v in f.verts) for f in polygons]
        tree=BVHTree.FromPolygons([v.co for v in vertices],triangles,all_triangles=True)
        crossings=sum(a<b and set(triangles[a]).isdisjoint(triangles[b]) for a,b in tree.overlap(tree))
        assert crossings==0,'火祭履部件内部反折：'+str((low,high,crossings))
        selected={}
        for face in polygons:
            obj,triangle=origins[face[source]]
            selected.setdefault(obj,[]).append(triangle)
        result['L' if (low[0]+high[0])>0 else 'R'].append({'选择':list(selected.items()),'Euler':len(group)-len(edges)+len(polygons),'低':low,'高':high})
    bm.free()
    bpy.data.meshes.remove(data)
    if args.format!='source':
        assert len(pants)==1,'未从实际游戏网格恢复完整长裤'
    return result,pants[0] if pants else []


if args.format=='source':
    objects=[o for o in c.objects if o.name.startswith('火祭履_')]
    assert len(objects)==16 and not any(o.name.startswith('守脉袍_云履') for o in c.objects),'旧云履没有完整替换'
    for obj in objects:
        assert obj.parent==rig and len(obj.data.uv_layers)==1,'火祭履丢失骨架或UV'
        for vertex in obj.data.vertices:
            weights=[g for g in vertex.groups if g.weight>0]
            assert 1<=len(weights)<=2 and abs(sum(g.weight for g in weights)-1)<.0001,'鞋履权重未归一化'
            assert all(obj.vertex_groups[g.group].name in ['foot.'+obj.name[-1],'lowerleg02.'+obj.name[-1]] for g in weights),'鞋履混入其他关节'
        bm=bmesh.new()
        bm.from_mesh(obj.data)
        solid_check(bm)
        bm.free()
    original=c.objects['火祭履_炭布靴身.L']
    damaged=original.copy()
    damaged.data=original.data.copy()
    c.objects.link(damaged)
    bm=bmesh.new()
    bm.from_mesh(damaged.data)
    bm.verts.ensure_lookup_table()
    bm.faces.new([bm.verts[64*128+i] for i in range(128)])
    rejected=False
    try:
        solid_check(bm)
    except AssertionError:
        rejected=True
    bm.free()
    data=damaged.data
    bpy.data.objects.remove(damaged,do_unlink=True)
    bpy.data.meshes.remove(data)
    assert rejected,'真实封住靴口没有被检查拒绝'
    bm=bmesh.new()
    bm.from_mesh(original.data)
    solid_check(bm)
    bm.free()
    body=next(o for o in c.objects if o.name.startswith('连续人体_'))
    trousers=next(o for o in c.objects if o.name.startswith('训练内衫与长裤_'))
    assert abs(min(v.co.z for v in trousers.data.vertices)-.286)<.00001,'长裤未在折口内真实裁去冗余脚部蒙面'
    for vertex in trousers.data.vertices:
        if vertex.co.z>=.306:
            continue
        bones={trousers.vertex_groups[g.group].name:g.weight for g in vertex.groups if trousers.vertex_groups[g.group].name in rig.data.bones and g.weight>0}
        assert bones=={'lowerleg02.'+('L' if vertex.co.x>0 else 'R'):1},'靴口覆盖区的裤脚没有与靴筒共用小腿承托'
    for modifier in list(body.modifiers):
        if modifier.type=='MASK':
            body.modifiers.remove(modifier)
    levels=[objects]
if args.format!='source':
    levels=[[o] for o in lod_meshes([o for o in bpy.data.objects if o.type=='MESH'],args.format,'GOD_ZR')]
report={'格式':args.format,'结构检查':[],'动作检查':[]}
for level,objects in enumerate(levels):
    rig.animation_data_clear()
    for bone in rig.pose.bones:
        bone.matrix_basis.identity()
    bpy.context.view_layer.update()
    groups,pants_selections=components(objects)
    uppers={}
    widths=[]
    stitch_contacts=0
    coverage=0
    for side,parts in groups.items():
        assert len(parts)==(5 if level==2 else 586),'火祭履真实部件或针脚数量不符：'+str((side,len(parts)))
        assert sum(p['Euler'] for p in parts)==(6 if level==2 else 1164),'火祭履靴口或连通实体拓扑不符'
        upper=next(p for p in parts if p['Euler']==0 and p['高'][2]-p['低'][2]>.25)
        uppers[side]=upper['选择']
        sole=next(p for p in parts if p['低'][2]<.001 and p['高'][2]<.025)
        sole_tree=BVHTree.FromPolygons(*surface(sole['选择']),all_triangles=True)
        cap=next(p for p in parts if p['低'][2]<.025 and .05<p['高'][2]<.09)
        for point in [*surface(upper['选择'])[0],*surface(cap['选择'])[0]]:
            if point.z>=.050:
                continue
            assert sole_tree.ray_cast(Vector((point.x,point.y,.060)),Vector((0,0,-1)),.08)[0] is not None,'鞋头底沿超出鞋底包络'
            coverage+=1
        stitches=[p for p in parts if p['低'][2]>.010 and p['高'][2]<.022]
        assert len(stitches)==(0 if level==2 else 128),'未恢复独立纳底针脚'
        for stitch in stitches:
            assert sole_tree.overlap(BVHTree.FromPolygons(*surface(stitch['选择']),all_triangles=True)),'纳底针脚悬空，未接触实际鞋底'
            stitch_contacts+=1
        tree=BVHTree.FromPolygons(*surface(upper['选择']),all_triangles=True)
        for point,direction in probes[side]:
            direction=Vector(direction)
            first=tree.ray_cast(Vector(point)+direction*.006,-direction,.012)[0]
            assert first is not None,'火祭履外壁缺失'
            second=tree.ray_cast(first-direction*.000005,-direction,.004)[0]
            assert second is not None,'火祭履内衬缺失'
            widths.append((first-second).length*1000)
        for part in parts:
            if part['高'][2]>.025:
                continue
            for obj,faces in part['选择']:
                assert all(len([g for g in obj.data.vertices[i].groups if g.weight>0])==1 and all(obj.vertex_groups[g.group].name=='foot.'+side for g in obj.data.vertices[i].groups if g.weight>0) for i in {i for face in faces for i in face}),'千层底受小腿或趾骨拉伸'
    assert 1.1<min(widths) and max(widths)<1.8,'实际靴面壁厚偏离1.4毫米'
    report['结构检查'].append({'距离层级':level,'每侧实体部件':len(groups['L']),'靴面壁厚毫米':[round(min(widths),4),round(max(widths),4)],'鞋头底沿覆盖点':coverage,'纳底针脚实际接触数':stitch_contacts,'部件内部自交':0})
    print('火祭履结构检查',report['结构检查'][-1],flush=True)
    modes=[False,True] if args.format=='source' else [True]
    for linear in modes:
        rig.animation_data_clear()
        for bone in rig.pose.bones:
            bone.matrix_basis.identity()
        bpy.context.view_layer.update()
        if args.format=='source' and linear:
            for obj in [body,trousers,*objects]:
                for modifier in list(obj.modifiers):
                    if modifier.type=='ARMATURE':
                        obj.modifiers.remove(modifier)
                bpy.context.view_layer.objects.active=obj
                apply_surface_modifiers(obj)
                obj.modifiers.new('游戏线性蒙皮','ARMATURE').object=rig
        count=0
        ankle_motion=0
        for label in ['站立','行走','奔跑','受击','倒地','关节检查','火环','焚天']:
            play_action(rig,objects,label,args.format)
            bpy.context.scene.frame_set(1)
            bpy.context.view_layer.update()
            baseline={side:np.asarray(surface(selections)[0]) for side,selections in uppers.items()}
            for frame in [1,7,13,19,25]:
                bpy.context.scene.frame_set(frame)
                bpy.context.view_layer.update()
                if args.format=='source':
                    skin=BVHTree.FromObject(body,graph)
                    pants=BVHTree.FromObject(trousers,graph)
                if args.format!='source':
                    pants=BVHTree.FromPolygons(*surface(pants_selections),all_triangles=True)
                for side,selections in uppers.items():
                    points,faces=surface(selections)
                    tree=BVHTree.FromPolygons(points,faces,all_triangles=True)
                    if label=='关节检查':
                        ankle_motion=max(ankle_motion,float(np.linalg.norm(np.asarray(points)-baseline[side],axis=1).max()))
                    assert not any(a<b and set(faces[a]).isdisjoint(faces[b]) for a,b in tree.overlap(tree)),f'{label}第{frame}帧{side}侧靴身反折'
                    if args.format=='source':
                        assert not tree.overlap(skin),f'{label}第{frame}帧{side}侧靴身穿肤'
                    assert not tree.overlap(pants),f'{label}第{frame}帧{side}侧长裤穿出靴身'
                count+=1
            bpy.context.scene.frame_set(1)
            bpy.context.view_layer.update()
            assert all(np.max(abs(np.asarray(surface(selections)[0])-baseline[side]))<.00001 for side,selections in uppers.items()),'脚踝动作切回后未复位'
        assert ankle_motion>.05,'关节检查没有驱动实际鞋履'
        record={'距离层级':level,'蒙皮':'游戏线性' if linear else '源保体积','实际姿态数':count,'靴身自交':0,'长裤交面':0,'最大关节位移米':round(ankle_motion,6),'复位':'通过'}
        if args.format=='source':
            record['完整皮肤交面']=0
        report['动作检查'].append(record)
if args.format=='source':
    report['真实封靴口拒绝与恢复']='通过'
(ROOT/'docs'/('祝融鞋履'+{'source':'源','glb':'GLB','fbx':'FBX'}[args.format]+'检查.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print('火祭履真实薄壁、靴口、针脚与源及游戏脚踝动作检查通过。')

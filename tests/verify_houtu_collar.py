"""实测后土连续领口与斜襟的实体、三级保留、皮肤间隙及动作复位。"""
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
from runtime_emei import disconnect_fbx_bones

parser=argparse.ArgumentParser(description='后土领口源与实际游戏检查')
parser.add_argument('--format',choices=['source','glb','fbx'],default='source')
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/灵脉纪_后土.blend'))
c=bpy.data.collections['GOD_HT']
rig=c.objects['GOD_HT_Rig']
rig.animation_data_clear()
for bone in rig.pose.bones:
    bone.matrix_basis.identity()
bpy.context.view_layer.update()
names=['后土衣_连续领口包边','后土衣_双层交领']
graph=bpy.context.evaluated_depsgraph_get()


def geometry(obj,faces=None):
    mesh=obj.evaluated_get(graph).data
    mesh.calc_loop_triangles()
    return [obj.matrix_world@v.co for v in mesh.vertices],[tuple(t.vertices) for t in mesh.loop_triangles] if faces is None else faces


def verify_solid(points,faces):
    data=bpy.data.meshes.new('领口实体检查')
    data.from_pydata(points,[],faces)
    mesh=bmesh.new()
    mesh.from_mesh(data)
    bmesh.ops.remove_doubles(mesh,verts=list(mesh.verts),dist=.000001)
    assert all(e.is_manifold for e in mesh.edges),'领口或斜襟有实际破口'
    assert mesh.calc_volume(signed=True)>0,'领口或斜襟体积反向'
    mesh.verts.index_update()
    points=[v.co.copy() for v in mesh.verts]
    faces=[tuple(v.index for v in face.verts) for face in mesh.faces]
    mesh.free()
    bpy.data.meshes.remove(data)
    surface=BVHTree.FromPolygons(points,faces,all_triangles=True)
    assert not any(a<b and set(faces[a]).isdisjoint(faces[b]) for a,b in surface.overlap(surface)),'领口或斜襟双层自身反折'


references={name:geometry(c.objects[name]) for name in names}
facing=c.objects[names[0]]
coverage=[(facing.data.vertices[i*9+4].co.copy(),facing.data.vertices[i*9+4].normal.copy()) for i in range(128)]
if args.format=='source':
    body=c.objects['连续人体_成女精修']
    visible=BVHTree.FromObject(body,graph)
    for modifier in body.modifiers:
        if modifier.type=='MASK':
            modifier.show_viewport=False
    bpy.context.view_layer.update()
    complete=BVHTree.FromObject(body,graph)
    for x in [-.025,0,.025]:
        for z in [1.42,1.44,1.46,1.48]:
            origin=Vector((x,-.3,z))
            hit=complete.ray_cast(origin,Vector((0,1,0)),.6)[0]
            actual=visible.ray_cast(origin,Vector((0,1,0)),.6)[0]
            assert hit is not None and actual is not None and (hit-actual).length<.00001,'实际领内皮肤缺失'
    levels=[([(c.objects[name],None) for name in names],(body,None),(c.objects['后土衣_交领上衣'],None),[])]
if args.format!='source':
    bpy.ops.wm.read_factory_settings(use_empty=True)
    path=ROOT/'assets/runtime/gods/GOD_HT.glb' if args.format=='glb' else ROOT/'exports/GOD_HT/GOD_HT.fbx'
    bpy.ops.import_scene.gltf(filepath=str(path)) if args.format=='glb' else bpy.ops.import_scene.fbx(filepath=str(path))
    scene=bpy.data.scenes.new('后土领口实际回读')
    for obj in [o for o in bpy.data.objects if o.type in ['MESH','ARMATURE']]:
        scene.collection.objects.link(obj)
    bpy.context.window.scene=scene
    rig=next(o for o in scene.objects if o.type=='ARMATURE')
    if args.format=='fbx':
        disconnect_fbx_bones(rig)
    graph=bpy.context.evaluated_depsgraph_get()
    levels=[]
    for obj in lod_meshes([o for o in scene.objects if o.type=='MESH'],args.format,'GOD_HT'):
        obj.data.calc_loop_triangles()
        parts=[]
        for name,(points,faces) in references.items():
            tree=BVHTree.FromPolygons(points,faces,all_triangles=True)
            ids={v.index for v in obj.data.vertices if tree.find_nearest(obj.matrix_world@v.co)[3]<.00002}
            selected=[tuple(t.vertices) for t in obj.data.loop_triangles if all(i in ids for i in t.vertices)]
            assert len(selected)==len(faces),'实际距离网格未保留领口薄层：'+name
            parts.append((obj,selected))
        skin=next(i for i,m in enumerate(obj.data.materials) if m.name=='后土_皮肤')
        skin_faces=[tuple(t.vertices) for t in obj.data.loop_triangles if t.material_index==skin]
        robe=next(i for i,m in enumerate(obj.data.materials) if m.name=='后土_赭金织锦')
        robe_faces=[tuple(t.vertices) for t in obj.data.loop_triangles if t.material_index==robe]
        levels.append((parts,(obj,skin_faces),(obj,robe_faces),[obj]))

report={'格式':args.format,'领内皮肤':'通过' if args.format=='source' else '源检查另验','实体及三级薄层':'通过','实际领缘覆盖探针':128,'动作检查':[]}
for level,(parts,skin,coat,meshes) in enumerate(levels):
    rig.animation_data_clear()
    for bone in rig.pose.bones:
        bone.matrix_basis.identity()
    bpy.context.view_layer.update()
    outer=BVHTree.FromPolygons(*geometry(*parts[0]),all_triangles=True)
    robe=BVHTree.FromPolygons(*geometry(*coat),all_triangles=True)
    for point,normal in coverage:
        origin=point+normal*.025
        front=outer.ray_cast(origin,-normal,.06)[0]
        back=robe.ray_cast(origin,-normal,.06)[0]
        assert front is not None and back is not None and (origin-front).length+.0005<(origin-back).length,'实际领缘落入衣身内部或失去承托'
    for obj,selection in parts:
        points,faces=geometry(obj,selection)
        ids=sorted({i for face in faces for i in face})
        remap={old:new for new,old in enumerate(ids)}
        verify_solid([points[i] for i in ids],[tuple(remap[i] for i in face) for face in faces])
    poses=0
    for label in ['站立','厚德','地动','归土','关节检查','施法','倒地']:
        play_action(rig,meshes,label,args.format)
        starts=[]
        for frame in [1,7,13,19,25]:
            bpy.context.scene.frame_set(frame)
            bpy.context.view_layer.update()
            flesh=BVHTree.FromPolygons(*geometry(*skin),all_triangles=True)
            robe=BVHTree.FromPolygons(*geometry(*coat),all_triangles=True)
            for index,(obj,selection) in enumerate(parts):
                points,faces=geometry(obj,selection)
                tree=BVHTree.FromPolygons(points,faces,all_triangles=True)
                assert not tree.overlap(flesh),'领口斜襟与皮肤相交：'+str((level,label,frame,index))
                assert not tree.overlap(robe),'领口斜襟与实际上衣相交：'+str((level,label,frame,index))
                assert np.isfinite(points).all(),'领口动作坐标无效'
                if frame==1:
                    starts.append(np.asarray(points))
                if frame==25 and label!='倒地':
                    assert abs(np.asarray(points)-starts[index]).max()<.0001,'领口动作未复位'
            poses+=1
    report['动作检查'].append({'层级':level,'姿态数':poses,'皮肤交面':0})
    print('后土领口实际验收通过：'+args.format+' 层级'+str(level),flush=True)
report['检查结果']='通过'
label={'source':'源','glb':'GLB','fbx':'FBX'}[args.format]
(ROOT/'docs'/('后土领口'+label+'检查.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')

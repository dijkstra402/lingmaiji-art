"""实测祝融独立骨相、合睑差量、暖肤色及实际游戏下颌轮廓。"""
import argparse
import json
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from build_bodies import rotate_world
from guardian_playback import lod_meshes,play_action
from runtime_emei import apply_surface_modifiers,disconnect_fbx_bones,restore_blink
from zhurong_face import refine_identity

parser=argparse.ArgumentParser(description='祝融骨相与表情实物检查')
parser.add_argument('--format',choices=['source','glb','fbx'],default='source')
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])


def points(vertices):
    result=np.empty((len(vertices),3),dtype=np.float32)
    vertices.foreach_get('co',result.ravel())
    return result


def check_key_deltas(mesh,reference):
    basis=points(mesh.shape_keys.key_blocks[0].data)
    assert all(np.max(abs(points(mesh.shape_keys.key_blocks[name].data)-basis-delta))<.000001 for name,delta in reference.items()),'骨相改变了合睑或其他矫正差量'


bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/灵脉纪_镇脉神将.blend'))
original=next(o for o in bpy.data.collections['GOD_ZM'].objects if o.name.startswith('连续人体_'))
base=points(original.data.vertices)
uv=np.asarray([loop.uv[:] for loop in original.data.uv_layers.active.data])
polygons=[tuple(p.vertices) for p in original.data.polygons]
colors=np.asarray([item.color[:] for item in original.data.color_attributes['面部艺术色'].data])
key_deltas={key.name:points(key.data)-base for key in original.data.shape_keys.key_blocks}
if args.format=='source':
    refine_identity(original)
    sculpted=points(original.data.vertices)
    protected=(base[:,2]<=1.575)|((abs(abs(base[:,0])-.033)<.028)&(abs(base[:,2]-1.7025)<.031))|((abs(base[:,0])<.044)&(abs(base[:,2]-1.620)<.027))
    assert np.array_equal(sculpted[protected],base[protected]),'骨相改动了颈下基型或眼口核心'
    displacement=np.linalg.norm(sculpted-base,axis=1)
    assert .002<displacement.max()<.008 and np.count_nonzero(displacement>.001)>20,'骨相没有实际塑形或位移过大'
    check_key_deltas(original.data,key_deltas)
    index=int(np.argmin(np.linalg.norm(base-np.array((.033,-.15,1.704)),axis=1)))
    vertex=original.data.shape_keys.key_blocks['合睑贴合'].data[index]
    saved=vertex.co.copy()
    vertex.co.z+=.0008
    rejected=False
    try:
        check_key_deltas(original.data,key_deltas)
    except AssertionError:
        rejected=True
    vertex.co=saved
    assert rejected,'真实损坏合睑笼形没有被检查拒绝'
    check_key_deltas(original.data,key_deltas)

bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/灵脉纪_祝融.blend'))
bpy.context.window.scene=bpy.data.scenes['祝融_编辑']
c=bpy.data.collections['GOD_ZR']
body=next(o for o in c.objects if o.name.startswith('连续人体_'))
rig=bpy.data.objects['GOD_ZR_Rig']
rest=points(body.data.vertices)
assert rest.shape==base.shape and polygons==[tuple(p.vertices) for p in body.data.polygons],'独立骨相破坏了人体拓扑'
assert np.array_equal(uv,np.asarray([loop.uv[:] for loop in body.data.uv_layers.active.data])),'独立骨相改动了皮肤UV'
assert np.array_equal(rest[base[:,2]<=1.575],base[base[:,2]<=1.575]),'骨相改动了服装和身体基型'
mouth=(abs(base[:,0])<.044)&(abs(base[:,2]-1.620)<.027)
assert np.array_equal(rest[mouth],base[mouth]),'骨相改动了已标定的口唇核心'
jaw=(abs(base[:,0])>.045)&(abs(base[:,0])<.085)&(base[:,1]<-.075)&(base[:,2]>1.585)&(base[:,2]<1.625)
width=float(np.median(abs(rest[jaw,0])-abs(base[jaw,0]))*1000)
assert width>.7,'实际下颌缺少独立宽度变化'
pigment=np.asarray([item.color[:] for item in body.data.color_attributes['面部艺术色'].data])
assert np.max(abs(pigment[:,:3]-colors[:,:3]*np.array((.88,.78,.66))))<.000001,'暖麦肤色没有进入实际顶点色'
assert len(rig.data.bones)==211,'骨相替换了完整骨架'
for modifier in list(body.modifiers):
    if modifier.type=='MASK':
        body.modifiers.remove(modifier)
graph=bpy.context.evaluated_depsgraph_get()
skin_material=body.data.materials[0].name


def geometry(obj):
    evaluated=obj.evaluated_get(graph)
    mesh=evaluated.to_mesh()
    mesh.calc_loop_triangles()
    matrix=np.asarray(obj.matrix_world)
    coords=np.einsum('ij,kj->ik',points(mesh.vertices),matrix[:3,:3])+matrix[:3,3]
    faces=np.asarray([tuple(t.vertices) for t in mesh.loop_triangles if mesh.materials[t.material_index].name==skin_material])
    evaluated.to_mesh_clear()
    assert np.isfinite(coords).all(),'实际头脸求值坐标无效'
    return coords,faces


def silhouette(obj):
    coords,faces=geometry(obj)
    tree=BVHTree.FromPolygons(coords,faces,all_triangles=True)
    widths=[]
    for z in [1.590,1.605,1.620]:
        hits=[x for x in np.linspace(-.11,.11,441) if tree.ray_cast(Vector((x,-.35,z)),Vector((0,1,0)),.40)[0] is not None]
        assert len(hits)>100,'头脸轮廓射线缺少真实皮肤'
        widths.append(max(hits)-min(hits))
    return np.asarray(widths)


def neutral():
    rig.animation_data_clear()
    rig['合睑贴合']=0.
    for bone in rig.pose.bones:
        bone.matrix_basis.identity()
    for obj in levels:
        obj.data.shape_keys.key_blocks['合睑贴合'].value=0
    bpy.context.view_layer.update()


levels=[body]
neutral()
source_width=silhouette(body)
if args.format!='source':
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(ROOT/'assets/runtime/gods/GOD_ZR.glb'),disable_bone_shape=True) if args.format=='glb' else bpy.ops.import_scene.fbx(filepath=str(ROOT/'exports/GOD_ZR/GOD_ZR.fbx'))
    rig=next(o for o in bpy.data.objects if o.type=='ARMATURE')
    if args.format=='fbx':
        disconnect_fbx_bones(rig)
    scene=bpy.data.scenes.new('祝融骨相游戏回读')
    bpy.context.window.scene=scene
    for obj in [o for o in bpy.data.objects if o.type in ['ARMATURE','MESH']]:
        scene.collection.objects.link(obj)
    levels=lod_meshes([o for o in bpy.data.objects if o.type=='MESH'],args.format,'GOD_ZR')
    graph=bpy.context.evaluated_depsgraph_get()
    skin_material='祝融_皮肤'

report={'格式':args.format,'下颌单侧增宽中位数毫米':round(width,4),'实际动作检查':[]}
if args.format=='source':
    report['真实损坏合睑拒绝与恢复']='通过'
    report['眼口核心、颈下基型与原皮肤UV']='保持'
for linear in ([False,True] if args.format=='source' else [True]):
    neutral()
    if args.format=='source' and linear:
        for modifier in list(body.modifiers):
            if modifier.type=='ARMATURE':
                body.modifiers.remove(modifier)
        bpy.context.view_layer.objects.active=body
        apply_surface_modifiers(body)
        restore_blink(body,rig)
        for vertex in body.data.vertices:
            weights=sorted([(g.group,g.weight) for g in vertex.groups if body.vertex_groups[g.group].name in rig.data.bones and g.weight>0],key=lambda item:-item[1])[:4]
            total=sum(w for g,w in weights)
            for g in list(vertex.groups):
                body.vertex_groups[g.group].remove([vertex.index])
            for group,weight in weights:
                body.vertex_groups[group].add([vertex.index],weight/total,'REPLACE')
        body.modifiers.new('实际游戏四影响','ARMATURE').object=rig
    for level,obj in enumerate(levels):
        neutral()
        actual_width=silhouette(obj)
        assert np.max(abs(actual_width-source_width))<.0016,'实际距离模型改变了下颌轮廓'
        start,faces=geometry(obj)
        region=(start[:,2]>1.574)&(start[:,2]<1.672)&(start[:,1]<.025)&(abs(start[:,0])<.10)
        ids=np.flatnonzero(region)
        _,source,weld=np.unique(np.round(start[ids],7),axis=0,return_index=True,return_inverse=True)
        remap=np.full(len(start),-1,dtype=np.int32)
        remap[ids]=weld

        def check_face(label):
            coords,faces=geometry(obj)
            selected=remap[faces[region[faces].all(axis=1)]]
            assert len(selected)>500,'实际头脸缺少完整下颌与颧颊区域'
            tree=BVHTree.FromPolygons(coords[ids[source]],selected,all_triangles=True)
            assert not any(a<b and set(selected[a]).isdisjoint(selected[b]) for a,b in tree.overlap(tree)),label+'颧颊或下颌自交'

        count=0
        for label in ['眨眼','微笑','凝神','关节检查','焚天']:
            play_action(rig,levels,label,args.format)
            bpy.context.scene.frame_set(1)
            bpy.context.view_layer.update()
            baseline=geometry(obj)[0]
            for frame in [1,7,13,19,25]:
                bpy.context.scene.frame_set(frame)
                bpy.context.view_layer.update()
                check_face(f'{label}第{frame}帧')
                count+=1
            bpy.context.scene.frame_set(1)
            bpy.context.view_layer.update()
            assert np.max(abs(geometry(obj)[0]-baseline))<.00001,'头脸表情切回后未复位'
        neutral()
        baseline=geometry(obj)[0]
        for angle in [0,10,20]:
            neutral()
            rotate_world(rig,'jaw',(1,0,0),float(np.deg2rad(angle)))
            bpy.context.view_layer.update()
            check_face(f'手动张口{angle}度')
            if angle:
                assert np.linalg.norm(geometry(obj)[0]-baseline,axis=1).max()>.002,'实际张口没有驱动下颌'
            count+=1
        neutral()
        assert np.max(abs(geometry(obj)[0]-baseline))<.00001,'手动张口后未复位'
        report['实际动作检查'].append({'距离层级':level,'蒙皮':'游戏线性' if linear else '源保体积','实际姿态数':count,'颧颊下颌自交':0,'手动张口角度':[0,10,20],'下颌三高度宽度毫米':np.round(actual_width*1000,3).tolist(),'复位':'通过'})
(ROOT/'docs'/('祝融骨相'+{'source':'源','glb':'GLB','fbx':'FBX'}[args.format]+'检查.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print('祝融独立骨相、暖肤色、实际下颌轮廓与源及游戏表情检查通过。',flush=True)

"""实测后土发际图集覆盖、盘髻层次、皮肤间隙及实际游戏蒙皮。"""
import argparse
import json
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import barycentric_transform

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from guardian_playback import lod_meshes,play_action
from runtime_emei import apply_surface_modifiers,disconnect_fbx_bones,restore_blink

parser=argparse.ArgumentParser(description='后土发际与盘髻实物检查')
parser.add_argument('--format',choices=['source','glb','fbx'],default='source')
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
if args.format=='source':
    bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/灵脉纪_后土.blend'))
    bpy.context.window.scene=bpy.data.scenes['后土_编辑']
if args.format!='source':
    bpy.ops.wm.read_factory_settings(use_empty=True)
    path=ROOT/'assets/runtime/gods/GOD_HT.glb' if args.format=='glb' else ROOT/'exports/GOD_HT/GOD_HT.fbx'
    bpy.ops.import_scene.gltf(filepath=str(path)) if args.format=='glb' else bpy.ops.import_scene.fbx(filepath=str(path))
    scene=bpy.data.scenes.new('后土发际实际游戏回读')
    for obj in [o for o in bpy.data.objects if o.type in ['MESH','ARMATURE']]:
        scene.collection.objects.link(obj)
    bpy.context.window.scene=scene
rig=next(o for o in bpy.context.scene.objects if o.type=='ARMATURE')
if args.format=='fbx':
    disconnect_fbx_bones(rig)
rig.animation_data_clear()
rig['合睑贴合']=0.
for bone in rig.pose.bones:
    bone.matrix_basis.identity()
bpy.context.view_layer.update()
feather=bpy.data.materials['墨发_发际绒层']
shader=feather.node_tree.nodes.get('Principled BSDF')
image=shader.inputs['Base Color'].links[0].from_node.image
normal=shader.inputs['Normal'].links[0].from_node
normal_image=normal.inputs['Color'].links[0].from_node.image
assert tuple(image.size)==tuple(normal_image.size)==(1024,512),'后土头发图集尺寸不符'
assert abs(normal.inputs['Strength'].default_value-.28)<.0001,'头发方向细纹强度丢失'


def atlas():
    pixels=np.asarray(image.pixels[:],dtype=np.float32).reshape(512,1024,4)
    alpha=pixels[:,:,3]
    assert not (alpha[-1]>.5).any(),'发梢透明收尖缺失'
    assert .05<(alpha[480,:512]>.5).mean()<.75,'发梢没有错长细束'
    assert alpha[170:270,:512].min()>.99,'发际底层缺少连续覆盖'
    assert not (alpha[0,512:]>.5).any(),'侧缘根部缺少渐隐'
    assert np.isfinite(pixels).all() and np.ptp(pixels[200,:512,:3])>.04,'发丝颜色没有实际细纹'


atlas()
graph=bpy.context.evaluated_depsgraph_get()
report={'格式':args.format,'共用图集尺寸':[1024,512],'动作检查':[]}
if args.format=='source':
    c=bpy.data.collections['GOD_HT']
    body=c.objects['连续人体_成女精修']
    for modifier in list(body.modifiers):
        if modifier.type=='MASK':
            body.modifiers.remove(modifier)
    hair=[o for o in c.objects if o.name.startswith('分层束发_')]
    scalp=c.objects['分层束发_成女贴伏底发']
    locks=c.objects['分层束发_成女顺梳发束']
    fibers=next(o for o in hair if o.name.startswith('分层束发_发际细丝'))
    core=c.objects['分层束发_成女后盘髻内芯']
    coils=c.objects['分层束发_成女交叠盘髻']
    rings=np.asarray([v.co[:] for v in fibers.data.vertices]).reshape(320,8,4,3)
    roots=np.linalg.norm(rings[:,0,0]-rings[:,0,2],axis=1)
    tips=np.linalg.norm(rings[:,-1,0]-rings[:,-1,2],axis=1)
    assert roots.min()>.00005 and roots.max()<.00009 and tips.max()<.00001,'发际实体细丝过粗或梢端未收细'
    assert len(coils.data.vertices)==24*49*7 and coils['交叠发束数']==24,'实际盘髻发束数量不符'
    core_points=np.asarray([v.co[:] for v in core.data.vertices])
    size=np.ptp(core_points,axis=0)
    assert .100<size[0]<.108 and .065<size[2]<.071,'盘髻没有采用扁椭圆轮廓'
    mesh=bmesh.new()
    mesh.from_mesh(core.data)
    assert all(edge.is_manifold for edge in mesh.edges) and mesh.calc_volume(signed=True)>0,'盘髻内芯没有闭合或朝向反转'
    mesh.free()
    center=Vector(core['盘髻中心'])
    assert all(p.normal.dot(p.center-center)>0 for p in coils.data.polygons),'盘髻外层法线反向'
    images={n.image for mat in [bpy.data.materials['hair'],feather] for n in mat.node_tree.nodes if n.type=='TEX_IMAGE'}
    assert images=={image,normal_image} and all(i.packed_file for i in images),'头发出现重复图集或未内嵌'
    locks.data.calc_loop_triangles()
    tree=BVHTree.FromPolygons([v.co for v in locks.data.vertices],[tuple(t.vertices) for t in locks.data.loop_triangles],all_triangles=True)

    def coverage():
        alpha=np.asarray(image.pixels[:],dtype=np.float32).reshape(512,1024,4)[:,:,3]
        for vertex in scalp.data.vertices[-192:]:
            hit,_,index,distance=tree.find_nearest(vertex.co)
            tri=locks.data.loop_triangles[index]
            a,b,d=[locks.data.vertices[i].co for i in tri.vertices]
            uv=barycentric_transform(hit-a,Vector(),b-a,d-a,*[Vector((*locks.data.uv_layers.active.data[i].uv,0)) for i in tri.loops])
            assert distance<.0015 and alpha[int(uv.y%1*512),int(uv.x%1*1024)]>.5,'实际底发边界未被外层发束完整覆盖'

    coverage()
    saved=np.asarray(image.pixels[:],dtype=np.float32)
    damaged=saved.reshape(512,1024,4).copy()
    damaged[:,:,3]=1
    image.pixels.foreach_set(damaged.ravel())
    rejected=False
    try:
        atlas()
    except AssertionError:
        rejected=True
    image.pixels.foreach_set(saved)
    assert rejected,'实际发际图集损坏未被拒绝'
    atlas()
    coverage()
    report.update({'底发边界覆盖采样':192,'盘髻内芯尺寸毫米':(size*1000).tolist(),'交叠发束数':24,
                   '根径微米':[float(roots.min()*1e6),float(roots.max()*1e6)],'最大梢径微米':float(tips.max()*1e6),'实际图集损坏与恢复':'通过'})
    levels=[(body,hair)]
if args.format!='source':
    meshes=lod_meshes([o for o in bpy.context.scene.objects if o.type=='MESH'],args.format,'GOD_HT')
    levels=[(o,[o]) for o in meshes]


def surface(obj,selection):
    mesh=obj.evaluated_get(graph).data
    points=[obj.matrix_world@v.co for v in mesh.vertices]
    return BVHTree.FromPolygons(points,selection,all_triangles=True),np.asarray([points[i][:] for i in sorted({i for face in selection for i in face})])


for linear in ([False,True] if args.format=='source' else [True]):
    rig.animation_data_clear()
    for bone in rig.pose.bones:
        bone.matrix_basis.identity()
    if args.format=='source' and linear:
        for obj in [body,*hair]:
            for modifier in list(obj.modifiers):
                if modifier.type=='ARMATURE':
                    obj.modifiers.remove(modifier)
            bpy.context.view_layer.objects.active=obj
            apply_surface_modifiers(obj)
            restore_blink(obj,rig)
            for vertex in obj.data.vertices:
                weights=sorted([(g.group,g.weight) for g in vertex.groups if obj.vertex_groups[g.group].name in rig.data.bones and g.weight>0],key=lambda r:-r[1])[:4]
                total=sum(w for _,w in weights)
                for i in [g.group for g in vertex.groups]:
                    obj.vertex_groups[i].remove([vertex.index])
                for i,w in weights:
                    obj.vertex_groups[i].add([vertex.index],w/total,'REPLACE')
            obj.modifiers.new('实际四影响线性','ARMATURE').object=rig
    bpy.context.view_layer.update()
    for level,(skin,parts) in enumerate(levels):
        rig.animation_data_clear()
        for bone in rig.pose.bones:
            bone.matrix_basis.identity()
        bpy.context.view_layer.update()
        selection={}
        for obj in {skin,*parts}:
            mesh=obj.evaluated_get(graph).data
            mesh.calc_loop_triangles()
            skin_faces=[tuple(t.vertices) for t in mesh.loop_triangles if (args.format=='source' or obj.data.materials[t.material_index].name=='后土_皮肤') and all(mesh.vertices[i].co.z>1.42 for i in t.vertices)]
            hair_faces=[tuple(t.vertices) for t in mesh.loop_triangles if args.format=='source' or obj.data.materials[t.material_index].name in ['hair','墨发_发际绒层']]
            selection[obj]=(skin_faces,hair_faces)
        assert selection[skin][0] and all(selection[obj][1] for obj in parts),'实际头皮或头发检测集合为空'
        poses=0
        for label in ['站立','眨眼','微笑','凝神','关节检查','厚德','归土']:
            play_action(rig,parts,label,args.format)
            starts=[]
            for frame in [1,7,13,19,25]:
                bpy.context.scene.frame_set(frame)
                bpy.context.view_layer.update()
                flesh=surface(skin,selection[skin][0])[0]
                for i,obj in enumerate(parts):
                    groom,points=surface(obj,selection[obj][1])
                    assert np.isfinite(points).all() and not flesh.overlap(groom),'后土头发与皮肤交面：'+str((args.format,linear,level,label,frame,obj.name))
                    if frame==1:
                        starts.append(points)
                    if frame==25:
                        assert abs(points-starts[i]).max()<.0001,'后土发型动作未复位'
                poses+=1
        report['动作检查'].append({'层级':level,'四影响线性':linear,'姿态数':poses,'皮肤交面':0})
        print('后土发型实际蒙皮通过：'+args.format+' 层级'+str(level)+' 四影响'+str(linear),flush=True)
report['检查结果']='通过'
label={'source':'源','glb':'GLB','fbx':'FBX'}[args.format]
(ROOT/'docs'/('后土发型'+label+'检查.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')

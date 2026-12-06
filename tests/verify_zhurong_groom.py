"""实测神灵眉丝直径、渐细、裁切、面部蒙皮与导出回读。"""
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
from guardian_playback import lod_meshes,play_action
from god_assets import GODS
from runtime_emei import apply_surface_modifiers,disconnect_fbx_bones,restore_blink

parser=argparse.ArgumentParser(description='神灵眉毛真实曲面与动作检查')
parser.add_argument('--asset',choices=['zhurong','rushou'],default='zhurong')
parser.add_argument('--format',choices=['source','glb','fbx'],default='source')
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
god=GODS[args.asset]
title=god['title']
asset=god['id']
factor=2 if args.asset=='rushou' else 1
if args.format=='source':
    bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets'/('灵脉纪_'+title+'.blend')))
    bpy.context.window.scene=bpy.data.scenes[title+'_编辑']
if args.format=='glb':
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(ROOT/'assets/runtime/gods'/(asset+'.glb')),disable_bone_shape=True)
if args.format=='fbx':
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.fbx(filepath=str(ROOT/'exports'/asset/(asset+'.fbx')))
rig=next(o for o in bpy.data.objects if o.type=='ARMATURE')
if args.format!='source':
    scene=bpy.data.scenes.new(title+'眉毛实际游戏回读')
    for obj in [rig,*[o for o in bpy.data.objects if o.type=='MESH']]:
        scene.collection.objects.link(obj)
    bpy.context.window.scene=scene
if args.format=='fbx':
    disconnect_fbx_bones(rig)
rig.animation_data_clear()
rig['合睑贴合']=0.
for bone in rig.pose.bones:
    bone.matrix_basis.identity()
bpy.context.view_layer.update()
material=bpy.data.materials['eyebrow']
image=material.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].links[0].from_node.image
assert tuple(image.size)==(512*factor,256*factor),'轻量眉丝图集尺寸不符'
if args.format=='source':
    assert image.packed_file,'源文件未内嵌眉丝图集'


def atlas():
    pixels=np.array(image.pixels[:],dtype=np.float32).reshape(256*factor,512*factor,4)
    alpha=pixels[8*factor:248*factor,:,3]
    coverage=float((alpha>.5).mean())
    assert .15<coverage<.65,'眉丝裁切过密成块或过疏断裂'
    assert (alpha[-8*factor:]>.5).mean()<(alpha[70*factor:160*factor]>.5).mean()*.25,'眉梢缺少渐隐'
    assert np.all(pixels[:4*factor,:4*factor,3]>.99),'近景细丝与睫缘缺少实色采样区'
    assert not pixels[4*factor:8*factor,:,3].any() and not pixels[249*factor:,:,3].any(),'图集边缘串色'
    if args.asset=='rushou':
        assert float(pixels[8*factor:248*factor,:,:3][alpha>.5].std())>.02,'银灰眉丝缺少实际颜色层次'
    return coverage


coverage=atlas()
report={'格式':args.format,'图集尺寸':[512*factor,256*factor],'有效裁切覆盖率':round(coverage,4),'动作检查':[]}
if args.format=='source':
    saved=np.asarray(image.pixels[:],dtype=np.float32)
    damaged=saved.reshape(256*factor,512*factor,4).copy()
    damaged[:,:,3]=1
    image.pixels.foreach_set(damaged.ravel())
    rejected=False
    try:
        atlas()
    except AssertionError:
        rejected=True
    assert rejected,'真实裁切图损坏没有被拒绝'
    image.pixels.foreach_set(saved)
    atlas()
    report['真实裁切损坏拒绝后恢复']='通过'
    body=next(o for o in bpy.data.collections[asset].objects if o.name.startswith('连续人体_'))
    for mod in list(body.modifiers):
        if mod.type=='MASK':
            body.modifiers.remove(mod)
    brows=[bpy.data.objects[name] for name in ['剑修眉形_底色','剑修眉形_细丝']]
    fibers=brows[1]
    brow_uv=np.asarray([data.uv[:] for data in fibers.data.uv_layers.active.data])*np.asarray(image.size)
    assert np.allclose(brow_uv.min(axis=0),(.5,.5),atol=.0001) and np.allclose(brow_uv.max(axis=0),(2,2.5),atol=.0001),'实体眉丝UV偏离预定实色区，检查图集倍数是否被长度限制覆盖'
    brow_alpha=np.asarray(image.pixels[:]).reshape(image.size[1],image.size[0],4)[:,:,3]
    assert np.all(brow_alpha[np.floor(brow_uv[:,1]).astype(int),np.floor(brow_uv[:,0]).astype(int)]>.99),'实体眉丝被实际图集裁切'
    report['眉丝实色区像素范围']=[brow_uv.min(axis=0).tolist(),brow_uv.max(axis=0).tolist()]
    bm=bmesh.new()
    bm.from_mesh(fibers.data)
    assert all(e.is_manifold for e in bm.edges) and bm.calc_volume(signed=True)>0,'实际眉丝不是闭合外向实体'
    bm.free()
    rings=np.array([v.co[:] for v in fibers.data.vertices]).reshape(-1,6,4,3)
    root=np.linalg.norm(rings[:,0,0]-rings[:,0,2],axis=1)
    tip=np.linalg.norm(rings[:,-1,0]-rings[:,-1,2],axis=1)
    centers=rings.mean(axis=2)
    lengths=np.linalg.norm(np.diff(centers,axis=1),axis=2).sum(axis=1)
    assert np.all((root>.000044)&(root<.000072)) and np.all(tip<root*.20),'眉丝根径过粗或梢端未收细'
    assert np.all((lengths>.0007)&(lengths<.0045)),'眉丝长度不符合眉骨尺度'
    direction=centers[:,-1]-centers[:,0]
    # 正面生长角排除眉骨向耳侧弯曲带来的纵深分量。
    assert np.std(abs(direction[:,0])/np.linalg.norm(direction[:,[0,2]],axis=1))>.12,'眉丝方向仍然整齐重复'
    assert all(p.normal.y<0 for p in brows[0].data.polygons),'眉底背向脸外'
    report['实体细丝']={'数量':len(rings),'根径微米':[round(float(root.min()*1e6),2),round(float(root.max()*1e6),2)],'最长毫米':round(float(lengths.max()*1000),3)}
    levels=[(body,brows)]
if args.format!='source':
    levels=[(o,[o]) for o in lod_meshes([o for o in bpy.data.objects if o.type=='MESH'],args.format,asset)]
    near=levels[0][0]
    eye=rig.data.bones['eye.L'].head_local.z
    brow_uv=np.asarray([near.data.uv_layers.active.data[i].uv[:] for face in near.data.polygons if near.data.materials[face.material_index].name=='eyebrow' and all(eye+.016<near.data.vertices[v].co.z<eye+.042 for v in face.vertices) for i in face.loop_indices])*np.asarray(image.size)
    brow_uv=brow_uv[brow_uv[:,1]<8*factor]
    assert len(brow_uv)==(38016 if args.asset=='rushou' else 23232),'近景实体眉丝三角角点缺失或混入眉底裁切区'
    assert np.allclose(brow_uv.min(axis=0),(.5,.5),atol=.0001) and np.allclose(brow_uv.max(axis=0),(2,2.5),atol=.0001),'游戏导出仍保留错误的实体眉丝UV尺度'
    brow_alpha=np.asarray(image.pixels[:]).reshape(image.size[1],image.size[0],4)[:,:,3]
    assert np.all(brow_alpha[np.floor(brow_uv[:,1]).astype(int),np.floor(brow_uv[:,0]).astype(int)]>.99),'实际游戏实体眉丝被图集裁切'
    report['眉丝实色区像素范围']=[brow_uv.min(axis=0).tolist(),brow_uv.max(axis=0).tolist()]
graph=bpy.context.evaluated_depsgraph_get()


def triangles(obj,indices):
    evaluated=obj.evaluated_get(graph)
    mesh=evaluated.to_mesh()
    mesh.calc_loop_triangles()
    points=[obj.matrix_world@v.co for v in mesh.vertices]
    faces=[tuple(mesh.loop_triangles[i].vertices) for i in indices]
    tree=BVHTree.FromPolygons(points,faces,all_triangles=True)
    selected=np.array([points[i][:] for i in sorted({i for face in faces for i in face})])
    evaluated.to_mesh_clear()
    return tree,selected


for linear in ([False,True] if args.format=='source' else [True]):
    if args.format=='source' and linear:
        for obj in [body,*brows]:
            for mod in list(obj.modifiers):
                if mod.type=='ARMATURE':
                    obj.modifiers.remove(mod)
            bpy.context.view_layer.objects.active=obj
            apply_surface_modifiers(obj)
            restore_blink(obj,rig)
            for vertex in obj.data.vertices:
                row=sorted([(g.group,g.weight) for g in vertex.groups if obj.vertex_groups[g.group].name in rig.data.bones and g.weight>0],key=lambda item:-item[1])[:4]
                total=sum(weight for _,weight in row)
                for index in [g.group for g in vertex.groups]:
                    obj.vertex_groups[index].remove([vertex.index])
                for index,weight in row:
                    obj.vertex_groups[index].add([vertex.index],weight/total,'REPLACE')
            obj.modifiers.new('实际游戏四影响','ARMATURE').object=rig
    for level,(skin,parts) in enumerate(levels):
        rig.animation_data_clear()
        rig['合睑贴合']=0.
        for bone in rig.pose.bones:
            bone.matrix_basis.identity()
        bpy.context.view_layer.update()
        selection={}
        for obj in {skin,*parts}:
            for vertex in obj.data.vertices:
                weights=[g.weight for g in vertex.groups if obj.vertex_groups[g.group].name in rig.data.bones and g.weight>0]
                assert 1<=len(weights)<=4 and abs(sum(weights)-1)<.0002,'实际眉部网格权重未归一化'
            evaluated=obj.evaluated_get(graph)
            mesh=evaluated.to_mesh()
            mesh.calc_loop_triangles()
            eye=rig.data.bones['eye.L'].head_local.z
            selection[obj]={'skin':[],'brow':[]}
            for tri in mesh.loop_triangles:
                points=[mesh.vertices[i].co for i in tri.vertices]
                name=obj.data.materials[tri.material_index].name
                if obj==skin and (args.format=='source' or name==god['skin']+'_皮肤') and all(p.z>eye-.02 and p.y<.02 for p in points):
                    selection[obj]['skin'].append(tri.index)
                if obj in parts and (args.format=='source' or name=='eyebrow') and all(eye+.016<p.z<eye+.042 and p.y<.02 for p in points):
                    assert tri.area>0,'眉毛实际曲面含零面积面'
                    selection[obj]['brow'].append(tri.index)
            evaluated.to_mesh_clear()
        assert selection[skin]['skin'] and all(selection[o]['brow'] for o in parts),'实际回读未找到皮肤或眉毛'
        count=0
        for label in ['眨眼','微笑','凝神','关节检查',god['skills'][-1]]:
            play_action(rig,[o for o in bpy.data.objects if o.type=='MESH'],label,args.format)
            bpy.context.scene.frame_set(1)
            bpy.context.view_layer.update()
            baseline=[triangles(o,selection[o]['brow'])[1] for o in parts]
            for frame in [1,7,13,19,25]:
                bpy.context.scene.frame_set(frame)
                bpy.context.view_layer.update()
                flesh=triangles(skin,selection[skin]['skin'])[0]
                for obj in parts:
                    groom,points=triangles(obj,selection[obj]['brow'])
                    assert not flesh.overlap(groom),f'{args.format} {linear} {level} {label} {frame} 眉毛穿入皮肤'
                    assert np.all(np.isfinite(points)),'眉毛动作坐标失效'
                count+=1
            bpy.context.scene.frame_set(1)
            bpy.context.view_layer.update()
            for obj,start in zip(parts,baseline):
                assert np.max(abs(triangles(obj,selection[obj]['brow'])[1]-start))<1e-6,'动作切回后眉毛未复位'
        report['动作检查'].append({'四影响线性':linear,'距离层级':level,'真实姿态数':count,'与皮肤交面':0,'复位':'通过'})
path=ROOT/'docs'/(title+'眉毛'+{'source':'源','glb':'GLB','fbx':'FBX'}[args.format]+'检查.json')
path.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(title+'眉丝实际几何、裁切、表情贴合与复位检查通过。',flush=True)

"""实测发际细丝、分束鬓发、真实裁切覆盖与三级游戏蒙皮。"""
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
from god_assets import GODS
from runtime_emei import apply_surface_modifiers,disconnect_fbx_bones,restore_blink

parser=argparse.ArgumentParser(description='神灵发际与鬓发实物检查')
parser.add_argument('--asset',choices=['zhurong','rushou'],default='zhurong')
parser.add_argument('--format',choices=['source','glb','fbx'],default='source')
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
god=GODS[args.asset]
title=god['title']
asset=god['id']
hair_names=['蓐收_银灰束发','蓐收_发际绒层'] if args.asset=='rushou' else ['hair','墨发_发际绒层']
if args.format=='source':
    bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets'/('灵脉纪_'+title+'.blend')))
    bpy.context.window.scene=bpy.data.scenes[title+'_编辑']
if args.format!='source':
    bpy.ops.wm.read_factory_settings(use_empty=True)
    path=ROOT/'assets/runtime/gods'/(asset+'.glb') if args.format=='glb' else ROOT/'exports'/asset/(asset+'.fbx')
    bpy.ops.import_scene.gltf(filepath=str(path),disable_bone_shape=True) if args.format=='glb' else bpy.ops.import_scene.fbx(filepath=str(path))
rig=next(o for o in bpy.data.objects if o.type=='ARMATURE')
if args.format=='fbx':
    disconnect_fbx_bones(rig)
rig.animation_data_clear()
rig['合睑贴合']=0.
for bone in rig.pose.bones:
    bone.matrix_basis.identity()
if args.format!='source':
    scene=bpy.data.scenes.new('发际实际游戏回读')
    bpy.context.window.scene=scene
    for obj in [rig,*[o for o in bpy.data.objects if o.type=='MESH']]:
        scene.collection.objects.link(obj)
bpy.context.view_layer.update()
feather=bpy.data.materials[hair_names[1]]
shader=feather.node_tree.nodes.get('Principled BSDF')
image=shader.inputs['Base Color'].links[0].from_node.image
assert tuple(image.size)==(1024,512),'发际图集尺寸改变'
normal=shader.inputs['Normal'].links[0].from_node
normal_image=normal.inputs['Color'].links[0].from_node.image
assert tuple(normal_image.size)==(1024,512),'发际细纹图集尺寸改变'
assert abs(normal.inputs['Strength'].default_value-.32)<.0001,'实际发丝细纹强度丢失'


def atlas():
    alpha=np.asarray(image.pixels[:],dtype=np.float32).reshape(512,1024,4)[:,:,3]
    assert not (alpha[-1]>.5).any(),'发梢缺少完整渐隐'
    assert (alpha[480,:512]>.5).any(),'错长发梢全部丢失'
    assert not (alpha[0,512:]>.5).any(),'鬓发根部是齐头硬边'
    assert np.ptp(np.argmax(alpha[:96,512:]>.5,axis=0))>15,'鬓发根部没有错长'
    assert np.mean(alpha[120:250,520:560])<.45,'鬓发侧缘仍是实心硬边'
    assert np.min(alpha[120:250,730:810])>.99,'鬓发中心缺少连续承托'


atlas()
report={'格式':args.format,'图集尺寸':[1024,512],'法线图尺寸':[1024,512],'动作检查':[]}
if args.asset=='rushou':
    solid_image=bpy.data.materials[hair_names[0]].node_tree.nodes.get('Principled BSDF').inputs['Base Color'].links[0].from_node.image
    base=np.asarray(solid_image.pixels[:],dtype=np.float32).reshape(512,1024,4)
    outer=np.asarray(image.pixels[:],dtype=np.float32).reshape(512,1024,4)
    assert .15<float(outer[:,:,:3].mean()-base[:,:,:3].mean())<.40,'银灰底发与外丝缺少实际明暗层次'
    assert np.array_equal(base[:,:,3],outer[:,:,3]),'底发调色改变既有裁切轮廓'
    report['颜色层次']={'底发均值':float(base[:,:,:3].mean()),'外层均值':float(outer[:,:,:3].mean()),'图片数量':len({solid_image,image,normal_image})}

if args.format=='source':
    assert image.packed_file and normal_image.packed_file,'源文件没有内嵌既有头发图集'
    c=bpy.data.collections[asset]
    body=next(o for o in c.objects if o.name.startswith('连续人体_'))
    for modifier in list(body.modifiers):
        if modifier.type=='MASK':
            body.modifiers.remove(modifier)
    parts=[next(o for o in c.objects if o.name.startswith('分层束发_'+name+'_')) for name in ['底发','梳理发束','发际细丝','鬓发']]
    scalp,locks,fibers,sideburns=parts
    parts.extend(o for o in c.objects if o.name.startswith(('分层束发_盘髻内层_','分层束发_盘绕发束_')))
    if args.asset=='rushou':
        parts.extend(c.objects[n] for n in ['蓐收发_分束长发','蓐收发_汇束发根'])
        root=c.objects['蓐收发_汇束发根']
        assert all(len(v.groups)==1 and root.vertex_groups[v.groups[0].group].name=='head' and abs(v.groups[0].weight-1)<.0001 for v in root.data.vertices),'汇束发根没有固定在头骨'
        bm=bmesh.new()
        bm.from_mesh(root.data)
        assert all(e.is_manifold for e in bm.edges) and bm.calc_volume(signed=True)>0,'汇束发根实体不闭合或内外反向'
        bm.free()
        report['长尾与汇束发根']='完整纳入源发际检查，汇束根固定头骨'
        tree=BVHTree.FromObject(body,bpy.context.evaluated_depsgraph_get())
        nearest=min(tree.find_nearest(v.co)[-1] for v in root.data.vertices)
        assert nearest>.0013,'汇束发根没有留出实际头皮间距'
        report['汇束根静止最近皮肤距离毫米']=float(nearest*1000)
        report['汇束根承托抬高毫米']=float(root['头皮承托调整米']*1000)
    assert len(locks.data.vertices)==64*33*7 and locks['发束数量']==64,'实际梳理发束数量错误'
    assert len(sideburns.data.vertices)==8*33*5 and sideburns['鬓发束数']==8,'双侧鬓发没有分层分束'
    cards=np.asarray([v.co[:] for v in sideburns.data.vertices]).reshape(8,33,5,3)
    widths=np.linalg.norm(cards[:,:,0]-cards[:,:,-1],axis=2)
    assert (.002<widths.max()<.0035 if args.asset=='rushou' else .004<widths.max()<.0065) and widths[:,-1].max()<.00015,'实际鬓发过宽或末端未收尖'
    rings=np.asarray([v.co[:] for v in fibers.data.vertices]).reshape(-1,8,4,3)
    assert len(rings)==fibers['细丝数量']==320,'发际实体细丝数量错误'
    roots=np.linalg.norm(rings[:,0,0]-rings[:,0,2],axis=1)
    tips=np.linalg.norm(rings[:,-1,0]-rings[:,-1,2],axis=1)
    lengths=np.linalg.norm(np.diff(rings.mean(axis=2),axis=1),axis=2).sum(axis=1)
    assert np.all((roots>.000047)&(roots<.000089)) and np.all(tips<.000009),'发际根径过粗或梢端未收细'
    assert .003<lengths.min() and lengths.max()<.012,'发际细丝长度不符合头皮尺度'
    bm=bmesh.new()
    bm.from_mesh(fibers.data)
    assert all(e.is_manifold for e in bm.edges) and bm.calc_volume(signed=True)>0,'发际细丝不是闭合外向实体'
    bm.free()
    fibers.data.calc_loop_triangles()
    uv=fibers.data.uv_layers.active.data
    for triangle in fibers.data.loop_triangles:
        a,b,d=[uv[i].uv for i in triangle.loops]
        assert abs((b-a).cross(d-a))>1e-10,'实体细丝UV退化，不能可靠生成切线'
    for mat,roughness in zip([scalp.data.materials[0],feather],[.60,.56] if args.asset=='rushou' else [.50,.50]):
        surface=mat.node_tree.nodes.get('Principled BSDF')
        assert surface.inputs['Metallic'].default_value==0 and surface.inputs['Coat Weight'].default_value==0,'头发误用金属或清漆表面'
        assert abs(surface.inputs['Roughness'].default_value-roughness)<.0001 and abs(surface.inputs['Specular IOR Level'].default_value-(.18 if args.asset=='rushou' else .08))<.0001,'头发材质没有采用实测反光参数'
    images={n.image for mat in [scalp.data.materials[0],feather] for n in mat.node_tree.nodes if n.type=='TEX_IMAGE'}
    solid_image=scalp.data.materials[0].node_tree.nodes.get('Principled BSDF').inputs['Base Color'].links[0].from_node.image
    assert images==({solid_image,image,normal_image} if args.asset=='rushou' else {image,normal_image}),'头发新增或重复保存了图集'
    locks.data.calc_loop_triangles()
    tree=BVHTree.FromPolygons([v.co for v in locks.data.vertices],[tuple(t.vertices) for t in locks.data.loop_triangles],all_triangles=True)

    def coverage():
        values=[]
        alpha=np.asarray(image.pixels[:],dtype=np.float32).reshape(512,1024,4)[:,:,3]
        uv=locks.data.uv_layers.active.data
        for vertex in scalp.data.vertices[-192:]:
            hit,_,index,distance=tree.find_nearest(vertex.co)
            triangle=locks.data.loop_triangles[index]
            a,b,d=[locks.data.vertices[i].co for i in triangle.vertices]
            q=barycentric_transform(hit-a,Vector(),b-a,d-a,*[Vector((*uv[i].uv,0)) for i in triangle.loops])
            assert distance<.0015,'外层梳束与底发断开'
            values.append(alpha[int(q.y%1*512),int(q.x%1*1024)]>.5)
        assert all(values),'底发边缘暴露在外层渐隐带之外'
        return len(values)

    count=coverage()
    for bad in ['图集','UV']:
        saved=np.asarray(image.pixels[:],dtype=np.float32) if bad=='图集' else np.asarray([row.uv[:] for row in locks.data.uv_layers.active.data],dtype=np.float32)
        if bad=='图集':
            damaged=saved.reshape(512,1024,4).copy()
            damaged[:,:,3]=1
            image.pixels.foreach_set(damaged.ravel())
        if bad=='UV':
            locks.data.uv_layers.active.data.foreach_set('uv',np.tile([.999,.999],len(saved)))
        rejected=False
        try:
            atlas() if bad=='图集' else coverage()
        except AssertionError:
            rejected=True
        if bad=='图集':
            image.pixels.foreach_set(saved)
        if bad=='UV':
            locks.data.uv_layers.active.data.foreach_set('uv',saved.ravel())
        assert rejected,'损坏的实际'+bad+'没有被拒绝'
        atlas()
        coverage()
    report['实体细丝']={'数量':len(rings),'根径微米':[round(float(roots.min()*1e6),3),round(float(roots.max()*1e6),3)],'最大梢径微米':round(float(tips.max()*1e6),3),'长度毫米':[round(float(lengths.min()*1000),3),round(float(lengths.max()*1000),3)]}
    report['双侧鬓发束数']=8
    report['实际底发边缘覆盖点数']=count
    report['损坏图集与UV拒绝后恢复']='通过'
    levels=[(body,parts)]
if args.format!='source':
    levels=[(o,[o]) for o in lod_meshes([o for o in bpy.data.objects if o.type=='MESH'],args.format,asset)]
graph=bpy.context.evaluated_depsgraph_get()


def surface(obj,faces):
    evaluated=obj.evaluated_get(graph)
    mesh=evaluated.to_mesh()
    points=[obj.matrix_world@v.co for v in mesh.vertices]
    tree=BVHTree.FromPolygons(points,faces,all_triangles=True)
    selected=np.asarray([points[i][:] for i in sorted({i for f in faces for i in f})])
    assert np.all(np.isfinite(selected)),'实际发际变形坐标失效'
    evaluated.to_mesh_clear()
    return tree,selected


for linear in ([False,True] if args.format=='source' else [True]):
    if args.format=='source' and linear:
        rig.animation_data_clear()
        rig['合睑贴合']=0.
        for bone in rig.pose.bones:
            bone.matrix_basis.identity()
        for obj in [body,*parts]:
            for modifier in list(obj.modifiers):
                if modifier.type=='ARMATURE':
                    obj.modifiers.remove(modifier)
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
            obj.modifiers.new('实际四影响线性','ARMATURE').object=rig
    for level,(body,parts) in enumerate(levels):
        rig.animation_data_clear()
        rig['合睑贴合']=0.
        for bone in rig.pose.bones:
            bone.matrix_basis.identity()
        bpy.context.view_layer.update()
        selections={}
        for obj in {body,*parts}:
            evaluated=obj.evaluated_get(graph)
            mesh=evaluated.to_mesh()
            mesh.calc_loop_triangles()
            selections[obj]={'skin':[],'hair':[]}
            for tri in mesh.loop_triangles:
                name=mesh.materials[tri.material_index].name.split('.')[0]
                points=[obj.matrix_world@mesh.vertices[i].co for i in tri.vertices]
                if obj==body and (args.format=='source' or name==god['skin']+'_皮肤') and all(p.z>1.58 for p in points):
                    selections[obj]['skin'].append(tuple(tri.vertices))
                if obj in parts and (args.format=='source' or name in hair_names):
                    assert tri.area>0,'实际发际含零面积面'
                    selections[obj]['hair'].append(tuple(tri.vertices))
            assert all(abs(n.vector.length-1)<.0005 for n in mesh.corner_normals),'实际游戏发际法线失效'
            evaluated.to_mesh_clear()
            for vertex in obj.data.vertices:
                weights=[g.weight for g in vertex.groups if obj.vertex_groups[g.group].name in rig.data.bones and g.weight>0]
                assert 1<=len(weights)<=4 and abs(sum(weights)-1)<.0002,f'{obj.name} 顶点{vertex.index}没有归一化的四影响权重'
        assert selections[body]['skin'] and all(selections[o]['hair'] for o in parts),'实际回读没有找到完整头皮与头发'
        checked=0
        for label in (['眨眼','微笑','凝神','关节检查',*god['skills']] if args.asset=='rushou' else ['眨眼','关节检查',god['skills'][-1]]):
            play_action(rig,[o for o in bpy.data.objects if o.type=='MESH'],label,args.format)
            bpy.context.scene.frame_set(1)
            bpy.context.view_layer.update()
            baseline=[surface(o,selections[o]['hair'])[1] for o in parts]
            for frame in [1,7,13,19,25]:
                bpy.context.scene.frame_set(frame)
                bpy.context.view_layer.update()
                skin=surface(body,selections[body]['skin'])[0]
                for obj in parts:
                    tree,_=surface(obj,selections[obj]['hair'])
                    overlaps=skin.overlap(tree)
                    assert not overlaps,f'{args.format} {linear} {level} {label} {frame} 发际穿入皮肤：{obj.name}，{len(overlaps)}处'
                checked+=1
            bpy.context.scene.frame_set(1)
            bpy.context.view_layer.update()
            for obj,start in zip(parts,baseline):
                assert np.max(abs(surface(obj,selections[obj]['hair'])[1]-start))<1e-6,'实际动作切回后发际未复位'
        report['动作检查'].append({'四影响线性':linear,'距离层级':level,'真实姿态数':checked,'头皮交面':0,'复位':'通过'})
path=ROOT/'docs'/(title+'发际'+{'source':'源','glb':'GLB','fbx':'FBX'}[args.format]+'检查.json')
path.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(title+'发际实体、裁切覆盖、实际蒙皮与损坏输入恢复检查通过。',flush=True)

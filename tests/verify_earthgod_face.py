"""回读行脚土地的老年骨相、须鬓根梢、口腔及两种蒙皮下的表情。"""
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
from eye_surface import eye_sampler
from runtime_emei import apply_surface_modifiers,restore_blink

parser=argparse.ArgumentParser(description='验收行脚土地头脸、长须与表情')
parser.add_argument('--source',type=Path,default=ROOT/'assets/灵脉纪_行脚土地.blend')
parser.add_argument('--report',type=Path,default=ROOT/'docs/行脚土地头脸检查.json')
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])


def points(vertices):
    result=np.empty((len(vertices),3),dtype=np.float32)
    vertices.foreach_get('co',result.ravel())
    return result


def picture(image):
    pixels=np.empty((image.size[1],image.size[0],4),dtype=np.float32)
    image.pixels.foreach_get(pixels.ravel())
    return pixels


def skin_normal(body):
    shader=body.data.materials[0].node_tree.nodes.get('Principled BSDF')
    normal=shader.inputs['Normal'].links[0].from_node
    assert normal.type=='NORMAL_MAP','皮肤未连接真正的切线法线'
    return normal.inputs['Color'].links[0].from_node.image


bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/灵脉纪_镇脉神将.blend'))
origin=next(o for o in bpy.data.collections['GOD_ZM'].objects if o.name.startswith('连续人体_'))
base=points(origin.data.vertices)
original_uv=np.array([v.uv[:] for v in origin.data.uv_layers.active.data])
source_delta=points(origin.data.shape_keys.key_blocks['合睑贴合'].data)-base
original_normal=picture(skin_normal(origin))[::4,::4,:3].copy()
oral_reference={o.name:points(o.data.vertices) for o in bpy.data.collections['GOD_ZM'].objects if o.name.startswith('剑修口腔_')}
bpy.ops.wm.open_mainfile(filepath=str(args.source))
bpy.context.window.scene=bpy.data.scenes['行脚土地_编辑']
scene=bpy.context.scene
c=bpy.data.collections['GOD_TD']
body=next(o for o in c.objects if o.name.startswith('连续人体_'))
eyes=next(o for o in c.objects if o.name.startswith('双眼_'))
rig=next(o for o in c.objects if o.type=='ARMATURE')
assert len(rig.data.bones)==209,'行脚土地的完整关节数不符'
rest=points(body.data.vertices)
assert base.shape==rest.shape and np.array_equal(original_uv,np.array([v.uv[:] for v in body.data.uv_layers.active.data])),'人体笼形或原画皮肤 UV 改变'
distance=np.linalg.norm(rest-base,axis=1)
eye=(abs(abs(base[:,0])-.033)<.028)&(abs(base[:,2]-1.702)<.030)
assert np.max(distance[eye|(base[:,2]<1.574)])<1.e-6,'眼眶核心或颈下基型被年龄塑形推移'
assert all(np.array_equal(points(c.objects[name].data.vertices),coords) for name,coords in oral_reference.items()),'牙列、牙龈或舌体被年龄塑形推移'
upper=(abs(base[:,0])<.011)&(base[:,1]<-.160)&(base[:,2]>1.622)&(base[:,2]<1.629)
lower=(abs(base[:,0])<.011)&(base[:,1]<-.160)&(base[:,2]>1.610)&(base[:,2]<1.616)
cheek=(abs(abs(base[:,0])-.047)<.009)&(base[:,1]<-.112)&(abs(base[:,2]-1.646)<.009)
recession={label:float(np.median((rest-base)[region,1])) for label,region in [('上唇',upper),('下唇',lower),('颊部',cheek)]}
assert np.max(distance[upper|lower])<.0015,'年龄塑形重复压缩了已经标定的共用唇形'
assert recession['颊部']>.002 and np.median((rest-base)[cheek,2])<-.001,'真实颊囊回收或下垂不足'
assert .003<distance.max()<.010 and np.count_nonzero(distance>.001)>30,'颊囊和颞部骨相没有实际塑形'
assert np.max(abs(points(body.data.shape_keys.key_blocks['合睑贴合'].data)-rest-source_delta))<1.e-6,'改骨相后闭眼矫正笼形偏移改变'
normal=skin_normal(body)
assert normal.name=='行脚_岁纹切线法线' and normal.packed_file and list(normal.size)==[2048,2048] and normal.colorspace_settings.name=='Non-Color','年长肤纹法线未按原 UV 独立烘焙'
normals=picture(normal)[::4,::4,:3]
normal_diff=np.linalg.norm(normals-original_normal,axis=2)
assert np.count_nonzero(normal_diff>.012)>75 and np.all(np.isfinite(normals)),'年长肤纹未进入实际烘焙像素'
assert np.max(abs(np.linalg.norm(normals*2-1,axis=2)-1))<.025,'皮肤烘焙切线方向未归一化'
cards=bpy.data.objects['行脚须_毛簇卡片']
hairs=[o for o in c.objects if o.name.startswith(('行脚须_','行脚髭_','行脚鬓_','剑修眉形_','剑修眼睑_'))]
material=cards.data.materials[0]
atlas=material.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].links[0].from_node.image
assert atlas.packed_file and list(atlas.size)==[512,512] and material['透明方式']=='MASK','眉须图集没有实际内嵌或裁切'
pixels=picture(atlas)
swatches=pixels[135,[13,25,37,49,61],:3]
assert np.min(np.diff(swatches.mean(axis=1)))>.07 and swatches[-1].min()>.65,'须发缺少深浅银灰细丝'
opacity=pixels[330:502,:,3]
assert opacity[:8].mean()<.05 and opacity[-6:].mean()<.18 and opacity[64:110].mean()>.28,'发片根梢裁切过渡丢失'
locks=points(cards.data.vertices).reshape(19,17,6,3)
length=np.linalg.norm(locks[:,0].mean(axis=1)-locks[:,-1].mean(axis=1),axis=1)
width=np.linalg.norm(locks[:,:,0]-locks[:,:,-1],axis=2)
assert min(length)>.080 and max(length)>.145 and max(width[:,-1]/width[:,0])<.16,'颏须长度或逐束收细不足'
assert len(bpy.data.objects['行脚须_近景细丝'].data.vertices)>=8000 and len(bpy.data.objects['行脚鬓_耳前霜鬓'].data.vertices)>500,'长须和耳前鬓发缺少近景层次'
temples=points(bpy.data.objects['行脚鬓_耳前霜鬓'].data.vertices).reshape(18,15,5,3)
tip_levels=np.mean(temples[:,-1,:,2],axis=1)
assert np.ptp(tip_levels)>.015 and len(bpy.data.objects['行脚鬓_耳前散丝'].data.vertices)>3000,'双鬓缺少错长散丝'
assert len(bpy.data.objects['行脚鬓_发际过渡'].data.vertices)>2000 and len(bpy.data.objects['行脚鬓_发际绒丝'].data.vertices)>3000,'发际缺少成簇裁切和实体绒丝'
scalp=next(o for o in c.objects if o.name.startswith('分层束发_底发_')).data.materials[0]
hair_shader=scalp.node_tree.nodes.get('Principled BSDF')
edge=picture(hair_shader.inputs['Base Color'].links[0].from_node.image)[:,:,3]
assert scalp['透明方式']=='MASK' and hair_shader.inputs['Alpha'].is_linked and np.all(edge[0]>.99) and np.all(edge[-1]<.01),'底发根梢未在材质中裁切'
for obj in hairs:
    for v in obj.data.vertices:
        assert 1<=len(v.groups)<=4 and abs(sum(g.weight for g in v.groups)-1)<.0001,'须眉实际权重超出四影响或未归一化'
    obj.data.calc_loop_triangles()
    assert all(t.area>0 for t in obj.data.loop_triangles),'须鬓存在零面积三角面'
for m in list(body.modifiers):
    if m.type=='MASK':
        body.modifiers.remove(m)
graph=bpy.context.evaluated_depsgraph_get()


def surface(obj):
    e=obj.evaluated_get(graph)
    mesh=e.to_mesh()
    mesh.calc_loop_triangles()
    ps=points(mesh.vertices)
    triangles=[tuple(t.vertices) for t in mesh.loop_triangles]
    tree=BVHTree.FromPolygons(ps,triangles,all_triangles=True)
    e.to_mesh_clear()
    return tree,ps,triangles


def oral_visibility():
    mouth_parts=[o for o in c.objects if o.name.startswith('剑修口腔_')]
    obstacles=[(obj,surface(obj)[0]) for obj in [body,*mouth_parts]]
    visible=0
    for dx,dz in [(0,0),(-.15,0),(.15,0),(0,-.15),(0,.15)]:
        ray=Vector((dx,1,dz)).normalized()
        for x in np.linspace(-.027,.027,33):
            for z in np.linspace(1.597,1.644,31):
                start=Vector((x,-.16,z))-ray*.25
                hits=[(hit[3],obj.name) for obj,obstacle in obstacles if (hit:=obstacle.ray_cast(start,ray,.70))[0] is not None]
                visible+=bool(hits) and min(hits)[1]!=body.name
    return visible


def intersections(points,triangles,region):
    faces=[t for t in triangles if all(region[i] for i in t)]
    tree=BVHTree.FromPolygons(points,faces,all_triangles=True)
    return sum(a<b and set(faces[a]).isdisjoint(faces[b]) for a,b in tree.overlap(tree))


report=[]
lid_motion={}
for linear in (False,True):
    rig.animation_data_clear()
    for bone in rig.pose.bones:
        bone.matrix_basis.identity()
    if linear:
        for mod in list(body.modifiers):
            if mod.type=='ARMATURE':
                body.modifiers.remove(mod)
        bpy.context.view_layer.objects.active=body
        apply_surface_modifiers(body)
        restore_blink(body,rig)
        for group in list(body.vertex_groups):
            if group.name not in rig.data.bones:
                body.vertex_groups.remove(group)
        for v in body.data.vertices:
            row=sorted(((g.group,g.weight) for g in v.groups if g.weight>0),key=lambda pair:-pair[1])
            total=sum(w for _,w in row[:4])
            for idx,_ in row[4:]:
                body.vertex_groups[idx].remove([v.index])
            for idx,w in row[:4]:
                body.vertex_groups[idx].add([v.index],w/total,'REPLACE')
        body.modifiers.new('实际游戏四权重','ARMATURE').object=rig
    for obj in [body,*hairs]:
        for mod in obj.modifiers:
            if mod.type=='ARMATURE':
                mod.use_deform_preserve_volume=not linear
    bpy.context.view_layer.update()
    closed=oral_visibility()
    _,neutral,triangles=surface(body)
    lips=(abs(neutral[:,0])<.044)&(neutral[:,1]<-.126)&(neutral[:,2]>1.596)&(neutral[:,2]<1.644)
    orbit=(abs(abs(neutral[:,0])-.033)<.026)&(neutral[:,1]<-.117)&(neutral[:,2]>1.674)&(neutral[:,2]<1.731)
    assert intersections(neutral,triangles,lips)==0,'中立闭唇内外层相交'
    rotate_world(rig,'jaw',(1,0,0),.174532925)
    bpy.context.view_layer.update()
    opened=oral_visibility()
    assert intersections(surface(body)[1],triangles,lips)==0,'张口后唇部内外层相交'
    assert closed==0 and opened>10,'口腔在闭合或张开时显露异常'
    rig.pose.bones['jaw'].matrix_basis.identity()
    rig.animation_data_create()
    for label in ('眨眼','微笑','凝神'):
        action=bpy.data.actions[rig.name+'_'+label]
        rig.animation_data.action=action
        rig.animation_data.action_slot=action.slots[0]
        scene.frame_set(1)
        _,neutral,_=surface(body)
        start=points(cards.evaluated_get(graph).data.vertices)
        scene.frame_set(13)
        skin,peak,triangles=surface(body)
        assert np.linalg.norm(peak-neutral,axis=1).max()>.0005,'表情没有驱动实际皮肤'
        crossing=intersections(peak,triangles,lips)
        assert crossing==0,'表情挤穿唇部内层：'+str((linear,label,crossing))
        assert intersections(peak,triangles,orbit)==0,'表情使眼睑曲面自交：'+label
        smile=None
        if label=='微笑':
            corners=lips&(abs(abs(neutral[:,0])-.022)<.003)&(abs(neutral[:,2]-1.619)<.004)
            smile=float(np.median((peak-neutral)[corners,2]))
            assert smile>.0017,'微笑时嘴角实际抬升不足'
        for obj in hairs:
            overlap=surface(obj)[0].overlap(skin)
            assert not overlap,'须鬓穿入皮肤：'+str((linear,label,obj.name,len(overlap)))
        visible={}
        if label=='眨眼':
            for name in ('orbicularis03.L','orbicularis03.R','orbicularis04.L','orbicularis04.R'):
                bone=rig.pose.bones[name]
                lid_motion[name]={'局部转角度':float(np.rad2deg(bone.rotation_quaternion.angle)),'轴心位移米':bone.location.length}
            sample=eye_sampler(eyes,graph)
            for side in ('L','R'):
                center=rig.data.bones['eye.'+side].head_local
                count=0
                for x in np.linspace(center.x-.022,center.x+.022,41):
                    for z in np.linspace(center.z-.018,center.z+.016,25):
                        origin=Vector((x,-.35,z))
                        globe=sample(origin)
                        flesh=skin.ray_cast(origin,Vector((0,1,0)),.6)[0]
                        count+=globe is not None and (flesh is None or globe.y<flesh.y-.0001)
                visible[side]=count
            assert max(visible.values())<=2,'灰眉下的眼睑没有完成闭合'
        for frame in (5,9,17,21):
            scene.frame_set(frame)
            sampled=surface(body)[1]
            assert intersections(sampled,triangles,lips)==0 and intersections(sampled,triangles,orbit)==0,'表情过渡中唇睑自交：'+str((linear,label,frame))
        scene.frame_set(25)
        assert np.max(abs(points(cards.evaluated_get(graph).data.vertices)-start))<.00001,'表情收回后长须未复位'
        report.append({'蒙皮':'实际四权重' if linear else '源保体积','动作':label,'须鬓穿肤交面':0,'眼睑自交':0,'唇内外层自交':crossing,'嘴角上提米':smile,'中立口腔可见点':closed,'张口可见点':opened,'闭眼可见点':visible})
args.report.write_text(json.dumps({'颊颞位移超过一毫米顶点数':int(np.count_nonzero(distance>.001)),'最大骨相变化米':float(distance.max()),'唇颊前伸回收米':recession,'最长颏须米':float(max(length)),'长须独立毛簇':19,'切线法线变化采样':int(np.count_nonzero(normal_diff>.012)),'眨眼关节峰值':lid_motion,'动作回读':report,'结果':'通过'},ensure_ascii=False,indent=2)+'\n')
print('行脚土地的年长骨相、烘焙岁纹、霜眉银须、口腔与两种蒙皮表情检查通过。')

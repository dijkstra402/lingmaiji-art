"""验证后土礼服、冠佩、布料塑形与真实动作中的皮肤穿插。"""
import json
import sys
import tempfile
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from emei_drape import load_drape
from guardian_playback import play_action
from houtu_drape import DATA
from houtu_motion import DATA as MOTION_DATA,POSES
from runtime_emei import apply_surface_modifiers,restore_blink

points,metadata=load_drape(DATA)
assert len(points)==9408 and metadata['帧数']==36,'后土褶裙塑形记录不完整'
with tempfile.TemporaryDirectory(prefix='houtu-drape-') as folder:
    invalid=Path(folder)/'损坏坐标.npz'
    damaged=points.copy()
    damaged[100,2]+=.01
    np.savez_compressed(invalid,positions=damaged,metadata=np.array(json.dumps(metadata,ensure_ascii=False)))
    rejected=False
    try:
        load_drape(invalid)
    except ValueError:
        rejected=True
    assert rejected,'损坏的褶裙坐标没有被拒绝'
assert np.array_equal(points,load_drape(DATA)[0]),'损坏数据检查影响了正式塑形文件'
motion,motion_metadata=load_drape(MOTION_DATA)
assert len(POSES)==87 and motion.shape==(9408*len(POSES),3) and motion_metadata['姿态']==[list(p) for p in POSES],'逐帧动作修形缓存不完整'
bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/灵脉纪_后土.blend'))
scene=bpy.data.scenes['后土_编辑']
bpy.context.window.scene=scene
c=bpy.data.collections['GOD_HT']
awake=bpy.data.collections['GOD_HT_AWK']
rig=next(o for o in c.objects if o.type=='ARMATURE')
body=next(o for o in c.objects if o.name.startswith('连续人体_'))
assert len(rig.data.bones)==204,'后土人物、裙摆、垂帛、冠佩与六峰关节不完整'
assert len(body.data.vertices)==13380,'后土连续人体拓扑不完整'
skirt=c.objects['后土衣_地母长褶裙']
assert len(skirt.data.shape_keys.key_blocks)==88,'后土逐帧标准姿态修形缺失'
waist=np.array([v.co[:] for v in skirt.data.vertices[:576]])
for key in skirt.data.shape_keys.key_blocks[1:]:
    assert abs(np.array([v.co[:] for v in key.data[:576]])-waist).max()<.00001,'动作修形牵离固定裙腰：'+key.name
labels=[a.name.rsplit('_',1)[1] for a in bpy.data.actions if a.name.startswith(rig.name+'_')]
assert len(labels)==14 and {'厚德','地动','归土'}<=set(labels),'后土十四段动作或策划神技缺失'
assert not any(o.name.startswith('守脉袍_') for o in c.objects),'后土遗留未替换的门派外观'
for obj in [o for o in [*c.objects,*awake.objects] if o.type=='MESH']:
    assert len(obj.data.uv_layers)==1 and len(obj.data.polygons)>0,obj.name+'缺少UV或有效几何'
    for vertex in obj.data.vertices:
        row=[g.weight for g in vertex.groups if obj.vertex_groups[g.group].name in rig.data.bones and g.weight>0]
        assert 1<=len(row)<=4 and abs(sum(row)-1)<.0002,obj.name+'存在未绑定、超预算或未归一化顶点'
    assert all(m.type!='CLOTH' for m in obj.modifiers),'源文件残留运行时布料求解'
for modifier in body.modifiers:
    if modifier.type=='MASK':
        modifier.show_viewport=False
garments=[o for o in c.objects if o.name.startswith(('后土衣_四合云肩','后土衣_云肩山河绣','后土衣_地母长褶裙','后土衣_连山纹裙缘','后土衣_双垂帛','后土衣_玉组束腰','后土衣_连续领口包边','后土衣_双层交领','后土衣_领边金线'))]
graph=bpy.context.evaluated_depsgraph_get()
report={'骨骼数':204,'动作数':14,'塑形坐标校验及错误恢复':'通过','受检衣件':[o.name for o in garments],'蒙皮检查':[]}
for preserve in [True,False]:
    if not preserve:
        rig.animation_data_clear()
        rig['合睑贴合']=0.
        for bone in rig.pose.bones:
            bone.matrix_basis.identity()
        bpy.context.view_layer.update()
        for obj in [body,*garments]:
            bpy.ops.object.select_all(action='DESELECT')
            obj.select_set(True)
            bpy.context.view_layer.objects.active=obj
            for modifier in list(obj.modifiers):
                if modifier.type=='ARMATURE' or obj==body and modifier.type=='MASK':
                    obj.modifiers.remove(modifier)
            apply_surface_modifiers(obj)
            for group in list(obj.vertex_groups):
                if group.name not in rig.data.bones:
                    obj.vertex_groups.remove(group)
            bpy.ops.object.vertex_group_limit_total(limit=4)
            bpy.ops.object.vertex_group_normalize_all(lock_active=False)
            restore_blink(obj,rig)
            modifier=obj.modifiers.new('游戏四影响线性实测','ARMATURE')
            modifier.object=rig
            modifier.use_deform_preserve_volume=False
    for obj in [body,*garments]:
        next(m for m in obj.modifiers if m.type=='ARMATURE').use_deform_preserve_volume=preserve
    poses=0
    for label in labels:
        play_action(rig,[],label,'source')
        frames=range(1,26) if label in ['厚德','地动','归土','行走','奔跑','关节检查'] else [1,7,13,19,25]
        start={}
        for frame in frames:
            scene.frame_set(frame)
            bpy.context.view_layer.update()
            skin=BVHTree.FromObject(body,graph)
            for obj in garments:
                mesh=obj.evaluated_get(graph).data
                points=np.array([v.co[:] for v in mesh.vertices])
                assert np.isfinite(points).all(),obj.name+'动作坐标无效'
                if frame==1:
                    start[obj.name]=points
                if frame==25 and label!='倒地':
                    assert abs(points-start[obj.name]).max()<.00001,obj.name+'动作首尾没有复位：'+label
                tree=BVHTree.FromObject(obj,graph)
                overlap=tree.overlap(skin)
                assert not overlap,'后土衣装与皮肤交面：'+str((preserve,label,frame,obj.name,len(overlap)))
                if obj.name.startswith(('后土衣_地母长褶裙','后土衣_双垂帛','后土衣_连续领口包边','后土衣_双层交领')):
                    mesh.calc_loop_triangles()
                    faces=[tuple(t.vertices) for t in mesh.loop_triangles]
                    surface=BVHTree.FromPolygons([v.co for v in mesh.vertices],faces,all_triangles=True)
                    crossings=sum(a<b and set(faces[a]).isdisjoint(faces[b]) for a,b in surface.overlap(surface))
                    assert crossings==0,'后土布料自身交面：'+str((preserve,label,frame,obj.name,crossings))
            if label=='倒地':
                floor=min((obj.matrix_world@v.co).z for obj in c.objects if obj.type=='MESH' for v in obj.evaluated_get(graph).data.vertices)
                assert abs(floor)<.002,'后土倒地落点异常：'+str((preserve,frame,floor))
            if label in ['站立','行走','奔跑','关节检查']:
                floor=min((obj.matrix_world@v.co).z for obj in c.objects if obj.name.startswith('后土衣_云履纳底.') for v in obj.evaluated_get(graph).data.vertices)
                assert abs(floor)<.002,'后土鞋底落点异常：'+str((preserve,label,frame,floor))
            poses+=1
    report['蒙皮检查'].append({'保体积':preserve,'姿态数':poses,'皮肤交面':0})
    print(('保体积' if preserve else '四影响线性')+'衣装和三神技逐帧穿插检查通过。',flush=True)
play_action(rig,[],'站立','source')
scene.frame_set(1)
bpy.context.view_layer.update()
closed=[]
for obj in [o for o in [*c.objects,*awake.objects] if o.name.startswith(('后土冠_','后土佩_','后土地脉_六峰','后土地脉_承山','后土衣_连续领口包边','后土衣_双层交领','后土衣_领边金线'))]:
    evaluated=obj.evaluated_get(graph)
    mesh=evaluated.to_mesh()
    bm=bmesh.new()
    bm.from_mesh(mesh)
    assert all(e.is_manifold for e in bm.edges),obj.name+'存在未封口边'
    assert bm.calc_volume(signed=True)>0,obj.name+'体积或朝向错误'
    bm.verts.ensure_lookup_table()
    unseen=set(bm.verts)
    components={}
    component=0
    while unseen:
        stack=[unseen.pop()]
        while stack:
            vertex=stack.pop()
            components[vertex.index]=component
            for edge in vertex.link_edges:
                other=edge.other_vert(vertex)
                if other in unseen:
                    unseen.remove(other)
                    stack.append(other)
        component+=1
    bm.free()
    mesh.calc_loop_triangles()
    faces=[tuple(t.vertices) for t in mesh.loop_triangles]
    tree=BVHTree.FromPolygons([v.co for v in mesh.vertices],faces,all_triangles=True)
    crossings=sum(a<b and set(faces[a]).isdisjoint(faces[b]) and components[faces[a][0]]==components[faces[b][0]] for a,b in tree.overlap(tree))
    assert crossings==0,obj.name+'同一实体表面自身交面：'+str(crossings)
    evaluated.to_mesh_clear()
    closed.append(obj.name)
report['闭合冠佩与山嶂']=closed
report['逐帧动作修形及布料自身交面']='通过'
controls=[b for b in rig.pose.bones if b.name.startswith(('ribbon','crown_tassel','ear_hanger','waist_jade','aura_'))]
residual=0.
for label in labels:
    if label=='倒地':
        continue
    play_action(rig,[],label,'source')
    scene.frame_set(13)
    bpy.context.view_layer.update()
    peak=[b.matrix.copy() for b in controls]
    play_action(rig,[],'站立','source')
    scene.frame_set(1)
    bpy.context.view_layer.update()
    first=[b.matrix.copy() for b in controls]
    scene.frame_set(25)
    bpy.context.view_layer.update()
    residual=max(residual,max(abs(a[i][j]-b.matrix[i][j]) for a,b in zip(first,controls) for i in range(4) for j in range(4)))
    assert max(abs(a[i][j]-b[i][j]) for a,b in zip(peak,first) for i in range(4) for j in range(4))>.0003,'后土附骨没有实际运动：'+label
assert residual<.00001,'后土附骨切回站立存在残留'
report['附骨切换复位最大误差']=residual
report['神技关节峰值']={}
for label in ['厚德','地动','归土']:
    play_action(rig,[],label,'source')
    scene.frame_set(13)
    bpy.context.view_layer.update()
    report['神技关节峰值'][label]={name:list(rig.matrix_world@rig.pose.bones[name].head) for name in ['upperarm01.L','upperarm01.R','lowerleg01.L',*[b.name for b in controls]]}
report['检查结果']='通过'
(ROOT/'docs/后土检查.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False),flush=True)

"""核对真实成女骨点、连续拓扑、四影响蒙皮与表情闭合复位。"""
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
from eye_surface import eye_sampler
from guardian_playback import play_action
from build_bodies import rotate_world

parser=argparse.ArgumentParser(description='成女与后土头脸实际检查')
parser.add_argument('--asset',choices=['female','houtu'],default='female')
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
is_houtu=args.asset=='houtu'
asset='GOD_HT' if is_houtu else 'BODY_AdultFemaleRefined'
title='后土' if is_houtu else '成女精修'
bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets'/('灵脉纪_'+title+'.blend')))
scene=bpy.data.scenes[title+'_编辑']
bpy.context.window.scene=scene
c=bpy.data.collections[asset]
rig=next(o for o in c.objects if o.type=='ARMATURE')
body=next(o for o in c.objects if o.name.startswith('连续人体_'))
eyes=next(o for o in c.objects if o.name.startswith('双眼_'))
with bpy.data.libraries.load(str(ROOT/'assets/灵脉纪_四体型.blend')) as (source,target):
    target.collections=['BODY_AdultMale','BODY_AdultFemale']
female=next(o for o in target.collections[1].objects if o.name.startswith('连续人体_'))
reference=female.find_armature()
assert len(body.data.vertices)==13380 and len(rig.data.bones)==(204 if is_houtu else 187),'成女控制拓扑或完整骨架缺失'
assert [tuple(p.vertices) for p in body.data.polygons]==[tuple(p.vertices) for p in female.data.polygons],'成女体型对应关系被破坏'
assert np.array_equal(np.array([d.uv[:] for d in body.data.uv_layers.active.data]),np.array([d.uv[:] for d in female.data.uv_layers.active.data])),'原始皮肤UV未保留'


def check_bones():
    for bone in reference.data.bones:
        assert (rig.data.bones[bone.name].head_local-bone.head_local).length<.00001,'成女骨点与体型不符：'+bone.name
        assert (rig.data.bones[bone.name].tail_local-bone.tail_local).length<.00001,'成女骨长与体型不符：'+bone.name


check_bones()
bpy.context.view_layer.objects.active=rig
rig.select_set(True)
bpy.ops.object.mode_set(mode='EDIT')
original=rig.data.edit_bones['eye.L'].head.copy()
rig.data.edit_bones['eye.L'].head.x+=.01
bpy.ops.object.mode_set(mode='OBJECT')
rejected=False
try:
    check_bones()
except AssertionError:
    rejected=True
assert rejected,'眼球骨点破坏后检查没有拒绝'
bpy.ops.object.mode_set(mode='EDIT')
rig.data.edit_bones['eye.L'].head=original
bpy.ops.object.mode_set(mode='OBJECT')
check_bones()
rig.select_set(False)
for obj in [o for o in c.objects if o.type=='MESH']:
    assert len(obj.data.uv_layers)==1 and len(obj.data.polygons)>0,obj.name+'缺少有效网格或首套UV'
    assert obj.get('部位')!='武器','无武器底模意外继承长剑'
    for vertex in obj.data.vertices:
        row=[g for g in vertex.groups if obj.vertex_groups[g.group].name in rig.data.bones and g.weight>0]
        assert 1<=len(row)<=4,obj.name+'存在无权重或超过四影响的顶点'
        assert abs(sum(g.weight for g in row)-1)<.0001,obj.name+'蒙皮权重未归一化'
brow=c.objects['剑修眉形_细丝']
brow_image=brow.data.materials[0].node_tree.nodes.get('Principled BSDF').inputs['Base Color'].links[0].from_node.image
brow_uv=np.asarray([data.uv[:] for data in brow.data.uv_layers.active.data])*np.asarray(brow_image.size)
assert np.allclose(brow_uv.min(axis=0),(.5,.5),atol=.0001) and np.allclose(brow_uv.max(axis=0),(2,2.5),atol=.0001),'实体眉丝UV偏离预定实色区，检查图集倍数是否被长度限制覆盖'
brow_alpha=np.asarray(brow_image.pixels[:]).reshape(brow_image.size[1],brow_image.size[0],4)[:,:,3]
assert np.all(brow_alpha[np.floor(brow_uv[:,1]).astype(int),np.floor(brow_uv[:,0]).astype(int)]>.99),'实体眉丝被实际图集裁切'
for modifier in body.modifiers:
    if modifier.type=='MASK':
        modifier.show_viewport=False
graph=bpy.context.evaluated_depsgraph_get()


def coordinates():
    evaluated=body.evaluated_get(graph)
    mesh=evaluated.to_mesh()
    points=np.array([v.co[:] for v in mesh.vertices])
    evaluated.to_mesh_clear()
    return points


labels=[a.name.rsplit('_',1)[1] for a in bpy.data.actions if a.name.startswith(rig.name+'_')]
assert len(labels)==(14 if is_houtu else 11),'成女缺少八种基础动作与三种表情'
report={'骨骼数':len(rig.data.bones),'连续人体控制点':len(body.data.vertices),'真实成女骨点数':len(reference.data.bones),'动作':{},'错误恢复':'真实破坏眼骨位置后拒绝，恢复后通过'}
report['眉丝实色区像素范围']=[brow_uv.min(axis=0).tolist(),brow_uv.max(axis=0).tolist()]


def pose(label,frame):
    play_action(rig,[],label,'source')
    scene.frame_set(frame)
    bpy.context.view_layer.update()


for preserve in [True,False]:
    next(m for m in body.modifiers if m.type=='ARMATURE').use_deform_preserve_volume=preserve
    for label in labels:
        pose(label,1)
        original=coordinates()
        maximum=0.
        for frame in [1,7,13,19,25]:
            scene.frame_set(frame)
            bpy.context.view_layer.update()
            points=coordinates()
            assert np.all(np.isfinite(points)),label+'产生非有限坐标'
            maximum=max(maximum,float(np.linalg.norm(points-original,axis=1).max()))
        assert maximum>.0003,label+'没有实际网格变形'
        if label!='倒地':
            assert abs(points-original).max()<.0001,label+'结束后没有恢复'
        report['动作'][label]=round(maximum,6)
pose('站立',1)
baseline=coordinates()
visible={}
for frame in [1,9,13,17,25]:
    pose('眨眼',frame)
    tree=BVHTree.FromObject(body,graph)
    sample=eye_sampler(eyes,graph)
    count=0
    for side in ['L','R']:
        eye=rig.pose.bones['eye.'+side].head
        for x in np.linspace(eye.x-.018,eye.x+.018,45):
            for z in np.linspace(eye.z-.012,eye.z+.012,49):
                origin=Vector((x,-.35,z))
                globe=sample(origin)
                flesh=tree.ray_cast(origin,Vector((0,1,0)),.6)[0]
                if globe is not None and flesh is not None and globe.y<flesh.y-.0001:
                    count+=1
    visible[str(frame)]=count
assert visible['1']>200 and visible['13']<visible['1']*.025,'成女眼睑没有实际闭合：'+str(visible)
assert visible['25']==visible['1'],'成女眨眼后可见眼球没有恢复'
pose('站立',1)
assert abs(coordinates()-baseline).max()<.00001,'表情切换后没有恢复站立'
report['眼球可见采样']=visible


def exposed_teeth():
    skin=BVHTree.FromObject(body,graph)
    count=0
    for obj in [o for o in c.objects if o.name.startswith('剑修口腔_') and '牙列' in o.name]:
        evaluated=obj.evaluated_get(graph)
        mesh=evaluated.to_mesh()
        for vertex in mesh.vertices:
            p=vertex.co
            hit=skin.ray_cast(Vector((p.x,-.35,p.z)),Vector((0,1,0)),.6)[0]
            count+=int(hit is not None and p.y<hit.y-.0001)
        evaluated.to_mesh_clear()
    return count


closed=exposed_teeth()
rig.animation_data_clear()
rotate_world(rig,'jaw',(1,0,0),np.radians(20))
bpy.context.view_layer.update()
opened=exposed_teeth()
assert closed==0 and opened>100,'中立露齿或张口后牙列没有显露：'+str((closed,opened))
pose('站立',1)
assert exposed_teeth()==closed,'张口切换后闭唇没有恢复'
report['牙列可见采样']={'中立':closed,'张口':opened}
upper=next(o for o in c.objects if o.name.startswith('剑修口腔_上颌牙列'))
lower=next(o for o in c.objects if o.name.startswith('剑修口腔_下颌牙列'))
gap=min(v.co.z for v in upper.data.vertices)-max(v.co.z for v in lower.data.vertices)
assert .0003<gap<.0012,'上下牙列咬合间隙错误或发生重叠'
report['中立牙列间隙毫米']=round(gap*1000,4)
report['发际检查']=[]
for angle in [0,-25,25]:
    rig.animation_data_clear()
    rotate_world(rig,'head',(0,0,1),np.radians(angle))
    bpy.context.view_layer.update()
    skin=BVHTree.FromObject(body,graph)
    for obj in [o for o in c.objects if o.name.startswith('分层束发_') and '成女' in o.name]:
        hair=BVHTree.FromObject(obj,graph)
        overlaps=hair.overlap(skin)
        assert not overlaps,'转头时头发与皮肤交面：'+str((obj.name,angle,len(overlaps)))
    report['发际检查'].append({'转头度':angle,'皮肤交面':0})
pose('站立',1)
report['检查结果']='通过'
(ROOT/'docs'/('后土头脸检查.json' if is_houtu else '成女精修检查.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False),flush=True)

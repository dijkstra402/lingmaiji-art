"""实测祝融的完整绑定、火祭衣冠、掌心挂点和两种蒙皮动作。"""
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from build_bodies import rotate_world
from runtime_emei import apply_surface_modifiers,restore_blink

bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/灵脉纪_祝融.blend'))
scene=bpy.data.scenes['祝融_编辑']
bpy.context.window.scene=scene
c=bpy.data.collections['GOD_ZR']
rig=bpy.data.objects['GOD_ZR_Rig']
body=next(o for o in c.objects if o.name.startswith('连续人体_'))
parts=[o for o in c.objects if o.name.startswith(('火祭衣_','火祭饰_'))]
groom=[o for o in c.objects if o.name.startswith(('分层束发_底发_','分层束发_梳理发束_','分层束发_鬓发_','分层束发_发际细丝_'))]
meshes=[o for o in c.objects if o.type=='MESH']
awake=bpy.data.collections['GOD_ZR_AWK']
shoulder_rows,cols=c.objects['火祭衣_过肩帛']['顺布行列']
front_rows=c.objects['火祭衣_前斜帛']['顺布行列'][0]
back_rows=c.objects['火祭衣_背斜帛']['顺布行列'][0]
labels=['站立','行走','奔跑','施法','受击','倒地','关节检查','握拳','眨眼','微笑','凝神','炎爆','火环','焚天']
assert len(rig.data.bones)==211,'完整人物骨骼与两处掌心施法挂点不符'
assert {a.name for a in bpy.data.actions if a.name.startswith(rig.name+'_')}=={rig.name+'_'+s for s in labels},'十四种完整动作不符'
assert len(awake.objects)==1 and awake.objects[0].parent==rig,'觉醒应只追加焰翼，共用身体和骨架'
assert max(v.co.x for v in awake.objects[0].data.vertices)-min(v.co.x for v in awake.objects[0].data.vertices)>.70,'觉醒焰翼缺少展开的横向轮廓'
assert not any(o.name.startswith(('镇关戟_','神将甲_','神将盔_','神将须_')) for o in meshes),'火神残留神将武器或衣冠'
assert len([o for o in parts if o.name.startswith('火祭衣_裙片_')])==4,'分片祭衣不完整'
for obj in [o for o in parts if o.name.startswith('火祭衣_裙片_')]:
    for j in range(29):
        rows=[{obj.vertex_groups[g.group].name:g.weight for g in v.groups if g.weight>0} for v in obj.data.vertices[j*33:(j+1)*33]]
        assert all(row==rows[0] for row in rows),'同圈裙片没有连续一致的袍骨权重'
        if j<2:
            assert rows[0]=={'root':1},'带下裙口未完全固定在腰骨'
rig.animation_data_clear()
rig['合睑贴合']=0.
for bone in rig.pose.bones:
    bone.matrix_basis.identity()
for obj in [*meshes,*awake.objects]:
    assert obj.parent==rig and any(m.type=='ARMATURE' and m.object==rig for m in obj.modifiers),obj.name+'没有绑定共享骨架'
    assert len(obj.data.uv_layers)==1 and obj.data.materials,obj.name+'缺少实际 UV 或材质'
    for vertex in obj.data.vertices:
        weights=[g.weight for g in vertex.groups if obj.vertex_groups[g.group].name in rig.data.bones and g.weight>0]
        assert 1<=len(weights)<=4 and abs(sum(weights)-1)<.0001,obj.name+'实际骨骼权重不满足四影响归一化'
for modifier in list(body.modifiers):
    if modifier.type=='MASK':
        body.modifiers.remove(modifier)
waist=next(o for o in meshes if o.name.startswith('训练内衫与长裤_')).copy()
waist.data=waist.data.copy()
c.objects.link(waist)
bm=bmesh.new()
bm.from_mesh(waist.data)
bmesh.ops.delete(bm,geom=[v for v in bm.verts if not .90<v.co.z<1.14],context='VERTS')
bm.to_mesh(waist.data)
bm.free()
wearables=[*parts,*groom,waist]
bpy.context.view_layer.update()
graph=bpy.context.evaluated_depsgraph_get()


def surface(obj):
    evaluated=obj.evaluated_get(graph)
    mesh=evaluated.to_mesh()
    mesh.calc_loop_triangles()
    points=[obj.matrix_world@v.co for v in mesh.vertices]
    faces=[tuple(t.vertices) for t in mesh.loop_triangles]
    tree=BVHTree.FromPolygons(points,faces,all_triangles=True)
    evaluated.to_mesh_clear()
    return tree,np.array([p[:] for p in points]),faces


entities=[]
for obj in [*parts,*awake.objects]:
    evaluated=obj.evaluated_get(graph)
    mesh=evaluated.to_mesh()
    mesh.calc_loop_triangles()
    assert all(math.isfinite(v) for p in mesh.vertices for v in p.co),obj.name+'坐标无效'
    assert all(t.area>0 for t in mesh.loop_triangles),obj.name+'存在零面积面'
    assert all(abs(n.vector.length-1)<.0005 for n in mesh.corner_normals),obj.name+'法线无效'
    bm=bmesh.new()
    bm.from_mesh(mesh)
    assert all(e.is_manifold for e in bm.edges),obj.name+'实体表面破口'
    volume=bm.calc_volume(signed=True)
    assert volume>1e-13,obj.name+'实体朝向反转'
    bm.free()
    entities.append({'名称':obj.name,'体积立方厘米':round(volume*1000000,5),'最终三角面':len(mesh.loop_triangles)})
    evaluated.to_mesh_clear()
for side in ['L','R']:
    bone=rig.data.bones['fx_palm.'+side]
    assert bone.parent.name=='wrist.'+side and abs(bone.length-.04)<.00001,'施法挂点未随腕骨绑定'
    flesh=surface(body)[0]
    point,normal,_,gap=flesh.find_nearest(bone.head_local)
    assert .002<gap<.006 and (bone.head_local-point).dot(normal)>0,'掌心挂点没有贴在皮肤外侧'
prop=c.objects['火祭饰_七焰祭冠']
start=surface(prop)[1]
rotate_world(rig,'head',(0,0,1),.35)
bpy.context.view_layer.update()
assert np.max(np.linalg.norm(surface(prop)[1]-start,axis=1))>.02,'转头没有驱动实际火冠'
rig.pose.bones['head'].matrix_basis.identity()
bpy.context.view_layer.update()
assert np.max(abs(surface(prop)[1]-start))<1e-6,'火冠未随头部复位'
image=bpy.data.images['祝融_胸前火脉投影']
pixels=np.empty(1024*1024*4,dtype=np.float32)
image.pixels.foreach_get(pixels)
assert image.packed_file and np.count_nonzero(pixels[3::4]>.25)>5000,'胸前火脉没有真实内嵌像素'
assert '火纹静止坐标' in body.data.attributes,'火脉缺少静止坐标，会随动作游动'
normal=body.data.materials[0].node_tree.nodes.get('Principled BSDF').inputs['Normal'].links[0].from_node
assert normal.type=='NORMAL_MAP' and tuple(normal.inputs['Color'].links[0].from_node.image.size)==(2048,2048),'肤质切线法线缺失'
errors=[]
records=[]
lid_motion={}
for linear in [False,True]:
    rig.animation_data_clear()
    rig['合睑贴合']=0.
    for bone in rig.pose.bones:
        bone.matrix_basis.identity()
    if linear:
        for obj in [body,*wearables]:
            for mod in list(obj.modifiers):
                if mod.type=='ARMATURE':
                    obj.modifiers.remove(mod)
            bpy.context.view_layer.objects.active=obj
            apply_surface_modifiers(obj)
            restore_blink(obj,rig)
            for v in obj.data.vertices:
                row=sorted([(g.group,g.weight) for g in v.groups if obj.vertex_groups[g.group].name in rig.data.bones and g.weight>0],key=lambda a:-a[1])
                total=sum(w for g,w in row[:4])
                for index in [g.group for g in v.groups]:
                    obj.vertex_groups[index].remove([v.index])
                for group,weight in row[:4]:
                    obj.vertex_groups[group].add([v.index],weight/total,'REPLACE')
            assert all(1<=len(v.groups)<=4 and abs(sum(g.weight for g in v.groups)-1)<.0001 for v in obj.data.vertices),obj.name+'应用曲面后未得到真实四影响蒙皮'
            obj.modifiers.new('游戏四影响线性','ARMATURE').object=rig
    palm_movements={}
    count=0
    shoulder_gap=0
    for label in labels:
        action=bpy.data.actions[rig.name+'_'+label]
        rig.animation_data_create().action=action
        rig.animation_data.action_slot=action.slots[0]
        scene.frame_set(1)
        start=surface(body)[1]
        palms={side:rig.pose.bones['fx_palm.'+side].head.copy() for side in ['L','R']}
        for frame in (range(1,26) if label in ['炎爆','火环','焚天'] else [1,7,13,19,25]):
            scene.frame_set(frame)
            bpy.context.view_layer.update()
            skin,points,_=surface(body)
            fitted={obj:surface(obj) for obj in wearables}
            for obj in wearables:
                overlap=len(skin.overlap(fitted[obj][0]))
                if overlap:
                    errors.append((linear,label,frame,obj.name,overlap))
                if obj.name in ['火祭衣_前斜帛','火祭衣_过肩帛','火祭衣_背斜帛'] or obj.name.startswith('火祭衣_裙片_'):
                    neighbours=[set(face) for face in fitted[obj][2]]
                    intersections=sum(a<b and neighbours[a].isdisjoint(neighbours[b]) for a,b in fitted[obj][0].overlap(fitted[obj][0]))
                    if intersections:
                        errors.append((linear,label,frame,obj.name,'衣面自交',intersections))
            for obj in parts:
                if obj.name.startswith(('火祭衣_束腰','火祭衣_裙片_')):
                    overlap=len(fitted[waist][0].overlap(fitted[obj][0]))
                    if overlap:
                        errors.append((linear,label,frame,obj.name,'与裤腰交面',overlap))
            shoulder=fitted[c.objects['火祭衣_过肩帛']][1]
            front=fitted[c.objects['火祭衣_前斜帛']][1]
            back=fitted[c.objects['火祭衣_背斜帛']][1]
            for layer in [0,1]:
                first=layer*shoulder_rows*cols
                last=first+(shoulder_rows-1)*cols
                front_start=layer*front_rows*cols
                back_start=layer*back_rows*cols
                shoulder_gap=max(shoulder_gap,float(np.linalg.norm(shoulder[first:first+cols]-front[front_start:front_start+cols],axis=1).max()),
                                 float(np.linalg.norm(shoulder[last:last+cols]-back[back_start:back_start+cols],axis=1).max()))
            if frame==13 and label in ['炎爆','火环','焚天']:
                palm_movements[label]={side:round((rig.pose.bones['fx_palm.'+side].head-palms[side]).length,6) for side in ['L','R']}
                assert min(palm_movements[label].values())>.03,'神技没有驱动实际掌心施法挂点'
            if frame==13 and label=='眨眼':
                for name in ['orbicularis03.L','orbicularis03.R','orbicularis04.L','orbicularis04.R']:
                    bone=rig.pose.bones[name]
                    lid_motion[name]={'局部转角度':float(np.rad2deg(bone.rotation_quaternion.angle)),'轴心位移米':bone.location.length}
            count+=1
        if label!='倒地':
            assert np.max(abs(surface(body)[1]-start))<.00001,label+'首尾未复位'
    assert shoulder_gap<.00001,'前后斜帛与过肩裁片在动作中断开'
    records.append({'蒙皮':'游戏四影响线性' if linear else '源保体积','实测姿态数':count,'过肩接缝最大间距米':shoulder_gap,'斜帛与裙片双层衣面自交':sum(e[-1] for e in errors if e[0]==linear and e[-2]=='衣面自交'),'神技掌心位移米':palm_movements})
    print('已完成蒙皮动作检查',records[-1],flush=True)
print('衣冠、发际与裤腰分层异常',errors[:20],'异常总数',len(errors),flush=True)
assert not errors,'衣冠或裤腰分层未通过实际动作检查'
report={'骨骼数':len(rig.data.bones),'服饰实体':entities,'动作抽样':records,'完整皮肤交面':0,'裤腰对外衣交面':0,'眨眼关节峰值':lid_motion,'结果':'通过'}
(ROOT/'docs/祝融头脸检查.json').write_text(json.dumps({'眨眼关节峰值':lid_motion,'结果':'通过'},ensure_ascii=False,indent=2)+'\n')
(ROOT/'docs/祝融模型检查.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print('祝融完整绑定、衣冠、掌心挂点与源及游戏四影响动作检查通过。')

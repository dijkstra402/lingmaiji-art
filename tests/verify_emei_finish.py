"""检查方向发纹、裁切发际与真实云肩上的纹饰贴合。"""
import json
from pathlib import Path

import bpy
import numpy as np
from mathutils import Quaternion,Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import barycentric_transform

ROOT=Path(__file__).resolve().parents[1]
bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/灵脉纪_峨嵋剑修.blend'))
bpy.context.window.scene=bpy.data.scenes['峨嵋剑修_编辑']
scene=bpy.context.scene
c=bpy.data.collections['CHR_M01_EM01']
rig=next(o for o in c.objects if o.type=='ARMATURE')
scalp=bpy.data.objects['分层束发_底发_剑修']
locks=bpy.data.objects['分层束发_梳理发束_剑修']
assert locks['发束数量']==36 and len(scalp.data.vertices)==6336,'精细发束或发际曲面缺失'
bun_center=Vector((0,rig.data.bones['head'].tail_local.y+.010,1.846))
coils=bpy.data.objects['分层束发_盘绕发束_剑修']
assert all(p.normal.dot(p.center-bun_center)>0 for p in coils.data.polygons),'盘髻外层法线朝内，游戏中会出现黑块'
shader=bpy.data.materials['hair'].node_tree.nodes.get('Principled BSDF')
normal=shader.inputs['Normal'].links[0].from_node
assert normal.type=='NORMAL_MAP','方向发纹没有使用可导出的切线空间法线'
image=normal.inputs['Color'].links[0].from_node.image
assert image.colorspace_settings.name=='Non-Color','法线图被当作颜色转换'
assert tuple(image.size)==(1024,512),'发际与发束没有使用共享的双区图集'
vectors=np.array(image.pixels[:]).reshape(512,1024,4)[:,:,:3]*2-1
assert np.max(np.abs(np.linalg.norm(vectors,axis=2)-1))<.007,'发纹法线误差超出八位 PNG 的量化范围'
assert np.std(vectors[:,:,0])>.05 and np.std(vectors[:,:,1])<.02,'发纹缺少顺向结构'
assert scalp.data.materials[0]==bpy.data.materials['hair'] and not shader.inputs['Alpha'].is_linked,'承托底发不应被碎发裁切掏空'
feather=locks.data.materials[0]
assert feather['透明方式']=='MASK','外层发际缺少裁切材质'
cutoff=feather.node_tree.nodes.get('Principled BSDF').inputs['Alpha'].links[0].from_node
assert cutoff.operation=='GREATER_THAN' and cutoff.inputs[1].default_value==.5,'发际没有使用明确的裁切阈值'
alpha=np.array(cutoff.inputs[0].links[0].from_node.image.pixels[:]).reshape(512,1024,4)[:,:,3]
assert np.min(alpha[0,:512])==1 and np.max(alpha[-1])==0,'发际贴图没有从根部向边缘渐隐'
assert np.sum((alpha>0)&(alpha<1))>1000,'发际缺少细碎过渡'
assert alpha[0,512]==0 and alpha[0,-1]<.1 and alpha[0,768]==0 and alpha[96,768]==1,'发束两侧或错长发根没有渐隐'
for start in [0,512]:
    tips=alpha[480,start:start+512]>.5
    assert .05<float(np.mean(tips))<.60,'发梢裁切没有保留稀疏细丝'
    assert np.sum(tips[1:]&~tips[:-1])>15,'发梢仍是一整块实心轮廓'
for obj in [bpy.data.objects['剑修束发_侧扫前发'],next(o for o in c.objects if o.name.startswith('分层束发_鬓发_'))]:
    assert obj.data.materials[0]==feather,'前发或鬓发没有共享渐隐材质'
    assert all(.5<uv.uv.x<1 for uv in obj.data.uv_layers.active.data),'前发或鬓发误用了无侧缘渐隐的发际区'
assert all(0<uv.uv.x<.5 for uv in locks.data.uv_layers.active.data),'梳理发束跨过图集边界'
locks.data.calc_loop_triangles()
triangles=list(locks.data.loop_triangles)
tree=BVHTree.FromPolygons([v.co for v in locks.data.vertices],[tuple(t.vertices) for t in triangles],all_triangles=True)
coverage={'前发际':[],'后发际':[]}
for vertex in scalp.data.vertices[-192:]:
    point,normal,index,distance=tree.find_nearest(vertex.co)
    triangle=triangles[index]
    uv=barycentric_transform(point,*[locks.data.vertices[i].co for i in triangle.vertices],*[Vector((*locks.data.uv_layers.active.data[i].uv,0)) for i in triangle.loops])
    coverage['前发际' if vertex.co.y<rig.data.bones['head'].tail_local.y+.010 else '后发际'].append(alpha[int(uv.y*512),int(uv.x*1024)]>.5)
coverage={name:float(np.mean(values)) for name,values in coverage.items()}
assert min(coverage.values())>.80,'渐隐带没有盖住实心底发边缘，仍会露出硬轮廓：'+str(coverage)
wisps=bpy.data.objects['分层束发_发际细丝_剑修']
diameters=[(wisps.data.vertices[i].co-wisps.data.vertices[i+3].co).length for i in range(0,len(wisps.data.vertices),48)]
assert all(.00006<diameter<.00012 for diameter in diameters),'发际细丝仍然过粗或缺少实际几何'

cape=bpy.data.objects['守脉袍_后肩覆片']
thickness=next(m for m in cape.modifiers if m.type=='SOLIDIFY')
thickness.show_viewport=False
rig.animation_data_clear()
for bone in rig.pose.bones:
    bone.matrix_basis.identity()
graph=bpy.context.evaluated_depsgraph_get()
original=np.array([v.co[:] for v in cape.evaluated_get(graph).data.vertices])
for side in ['L','R']:
    rig.pose.bones['upperarm01.'+side].rotation_quaternion=Quaternion((0,1,0),1)
graph.update()
assert np.max(np.abs(np.array([v.co[:] for v in cape.evaluated_get(graph).data.vertices])-original))<.000001,'单独抬臂牵拉云肩，造成领肩锯齿'
for side in ['L','R']:
    rig.pose.bones['upperarm01.'+side].rotation_quaternion=(1,0,0,0)
graph.update()
clearances={}
for label in ['站立','行走','奔跑','挥剑','受击','握拳','关节检查','倒地']:
    action=bpy.data.actions[rig.name+'_'+label]
    rig.animation_data_create()
    rig.animation_data.action=action
    rig.animation_data.action_slot=action.slots[0]
    distances=[]
    for frame in [1,7,13,19,25]:
        scene.frame_set(frame)
        evaluated=cape.evaluated_get(graph)
        mesh=evaluated.to_mesh()
        mesh.calc_loop_triangles()
        tree=BVHTree.FromPolygons([v.co for v in mesh.vertices],[tuple(t.vertices) for t in mesh.loop_triangles],all_triangles=True)
        evaluated.to_mesh_clear()
        for name,segments in [('守脉袍_护山剑纹',8),('守脉袍_门徽金绣',6)]:
            obj=bpy.data.objects[name].evaluated_get(graph)
            mesh=obj.to_mesh()
            for start in range(0,len(mesh.vertices),segments):
                center=sum((v.co for v in mesh.vertices[start:start+segments]),Vector())/segments
                p,n,index,distance=tree.find_nearest(center)
                distances.append((center-p).dot(n))
            obj.to_mesh_clear()
    assert min(distances)>.0008,label+'时门徽嵌入云肩，必须贴合实际外层'
    assert max(distances)<.006,label+'时门徽离开云肩过远'
    clearances[label]=[round(min(distances),6),round(max(distances),6)]
report={'梳理发束':36,'底发顶点':6336,'方向法线':'1024×512 共享图集、非颜色、归一化','发际裁切':'实心底发承托，外层细丝渐隐、阈值 0.5','前发与鬓发':'共享图集右区，两侧与发梢渐隐',
        '底发边缘细丝覆盖率':{name:round(value,4) for name,value in coverage.items()},'发际细丝直径微米':[round(min(diameters)*1e6,1),round(max(diameters)*1e6,1)],
        '云肩抬臂分层':'独立抬臂不牵拉云肩，领肩保持连续','八种动作门徽中心间距米':clearances,'检查结果':'通过','美术状态':'待继续打磨'}
(ROOT/'docs/峨嵋细节检查.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print('方向发纹、裁切发际及四十姿态的门徽贴合检查通过。')

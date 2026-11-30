"""从四体型原始裁片重新制作上衣衣褶，不保存物理缓存。"""
import hashlib
import json
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from emei_drape import DATA,coat_signature,prepare_coat


def reference_coat():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    with bpy.data.libraries.load(str(ROOT/'assets/灵脉纪_四体型.blend'),link=False) as (source,target):
        target.collections=['BODY_AdultMale']
    c=target.collections[0]
    bpy.context.scene.collection.children.link(c)
    rig=next(o for o in c.objects if o.type=='ARMATURE')
    rig.animation_data_clear()
    for bone in rig.pose.bones:
        bone.matrix_basis.identity()
    coat=next(o for o in c.objects if o.name.startswith('训练服_交领上衣'))
    prepare_coat(coat,rig)
    return c,rig,coat


def main():
    c,_,coat=reference_coat()
    base,signature=coat_signature(coat)
    body=next(o for o in c.objects if o.name.startswith('连续人体_'))
    collider=body.copy()
    collider.data=body.data.copy()
    collider.parent=None
    scene=bpy.context.scene
    scene.collection.objects.link(collider)
    for modifier in list(collider.modifiers):
        collider.modifiers.remove(modifier)
    for vertex in collider.data.vertices:
        vertex.co+=vertex.normal*.008
    collider.data.update()
    collider.modifiers.new('衣褶塑形碰撞','COLLISION')
    collider.collision.thickness_outer=.001
    for modifier in list(coat.modifiers):
        coat.modifiers.remove(modifier)
    coat.parent=None
    pin=coat.vertex_groups.new(name='裁片固定')
    fixed=np.array([vertex.co.z<=1.060 or vertex.co.z>=1.300 or
                    (vertex.co.y<-.04 and abs(vertex.co.x-(.085-.177*(1.507-vertex.co.z)/.486))<.028)
                    for vertex in coat.data.vertices])
    pin.add(np.flatnonzero(fixed).tolist(),1,'REPLACE')
    modifier=coat.modifiers.new('离线衣褶','CLOTH')
    settings=modifier.settings
    settings.quality=8
    settings.mass=.15
    settings.tension_stiffness=60
    settings.compression_stiffness=60
    settings.shear_stiffness=30
    settings.bending_stiffness=.05
    settings.air_damping=2
    settings.vertex_group_mass=pin.name
    settings.shrink_min=.015
    settings.shrink_max=.015
    collision=modifier.collision_settings
    collision.distance_min=.0025
    collision.collision_quality=4
    collision.use_self_collision=True
    collision.self_distance_min=.002
    collision.vertex_group_object_collisions=pin.name
    collision.vertex_group_self_collisions=pin.name
    modifier.point_cache.frame_start=1
    modifier.point_cache.frame_end=60
    modifier.point_cache.use_disk_cache=False
    scene.render.fps=24
    scene.frame_start=1
    scene.frame_end=60
    graph=bpy.context.evaluated_depsgraph_get()
    for frame in range(1,61):
        scene.frame_set(frame)
        evaluated=coat.evaluated_get(graph)
        evaluated.to_mesh()
        evaluated.to_mesh_clear()
        if frame%12==0:
            print('已完成原生衣褶帧：'+str(frame),flush=True)
    evaluated=coat.evaluated_get(graph)
    mesh=evaluated.to_mesh()
    points=np.array([vertex.co[:] for vertex in mesh.vertices],dtype=np.float32)
    # 抬臂时腋侧双四元数蒙皮会向外鼓起，活动余量在领肩固定区前平滑收回。
    transition=np.clip((1.3-points[:,2])/.02,0,1)
    ease=.008*np.exp(-((points[:,2]-1.285)/.045)**2-(points[:,1]/.07)**2)*transition**2*(3-2*transition)
    points[:,0]+=np.sign(points[:,0])*ease
    points[fixed]=base[fixed]
    mesh.calc_loop_triangles()
    triangles=[tuple(triangle.vertices) for triangle in mesh.loop_triangles]
    indices=[set(triangle) for triangle in triangles]
    tree=BVHTree.FromPolygons([Vector(point) for point in points],triangles,all_triangles=True)
    assert np.all(np.isfinite(points)),'布料求解产生了无效坐标'
    assert not any(a<b and indices[a].isdisjoint(indices[b]) for a,b in tree.overlap(tree)),'衣褶存在非邻面自交'
    maximum=float(np.linalg.norm(points-base,axis=1).max())
    assert maximum<.05,'衣褶偏离裁片过远'
    metadata={'来源':'Blender 原生 Cloth 离线塑形','Blender':bpy.app.version_string,'基础SHA256':signature,
              '结果SHA256':hashlib.sha256(points.tobytes()).hexdigest(),'顶点数':len(points),'固定顶点数':int(fixed.sum()),
              '帧率':24,'帧数':60,'质量':8,'质量千克每顶点':.15,'拉伸与压缩刚度':60,'剪切刚度':30,
              '弯曲刚度':.05,'收缩率':.015,'人体外扩米':.008,'碰撞距离米':.0025,'腋侧活动余量上限米':.008,'最大位移米':maximum}
    DATA.parent.mkdir(exist_ok=True)
    np.savez_compressed(DATA,positions=points,metadata=np.array(json.dumps(metadata,ensure_ascii=False)))
    evaluated.to_mesh_clear()
    print('已保存上衣塑形：'+str(DATA)+'，不保存模拟缓存。',flush=True)


if __name__=='__main__':
    main()

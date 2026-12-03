"""将后土褶裙的原生布料塑形固化为小体积坐标资产。"""
import hashlib
import json
from pathlib import Path

import bpy
import numpy as np

from emei_drape import coat_signature,load_drape

DATA=Path(__file__).resolve().parents[1]/'assets/sculpts/后土褶裙塑形.npz'


def drape(skirt,body,rig,scene,sculpt):
    base,signature=coat_signature(skirt)
    if not sculpt:
        points,metadata=load_drape(DATA)
        if signature!=metadata['基础SHA256'] or points.shape!=base.shape:
            raise ValueError('后土裙片已改变，需要重新执行布料塑形')
        skirt.data.vertices.foreach_set('co',(base+(points-base)*.35).ravel())
        skirt.data.update()
        skirt['衣褶来源']=metadata['来源']
        skirt['塑形混合']=.35
        return
    collider=body.copy()
    collider.data=body.data.copy()
    collider.parent=None
    collider.modifiers.clear()
    scene.collection.objects.link(collider)
    for vertex in collider.data.vertices:
        vertex.co+=vertex.normal*.008
    collider.data.update()
    collider.modifiers.new('褶裙人体碰撞','COLLISION')
    collider.collision.thickness_outer=.001
    skirt.modifiers.clear()
    pin=skirt.vertex_groups.new(name='后土裙腰固定')
    pin.add(list(range(192*3)),1,'REPLACE')
    modifier=skirt.modifiers.new('后土褶裙离线塑形','CLOTH')
    settings=modifier.settings
    settings.quality=6
    settings.mass=.08
    settings.tension_stiffness=60
    settings.compression_stiffness=60
    settings.shear_stiffness=30
    settings.bending_stiffness=.35
    settings.air_damping=3
    settings.vertex_group_mass=pin.name
    collision=modifier.collision_settings
    collision.distance_min=.002
    collision.collision_quality=3
    collision.use_self_collision=True
    collision.self_distance_min=.0012
    modifier.point_cache.frame_start=1
    modifier.point_cache.frame_end=36
    modifier.point_cache.use_disk_cache=False
    graph=bpy.context.evaluated_depsgraph_get()
    for frame in range(1,37):
        scene.frame_set(frame)
        evaluated=skirt.evaluated_get(graph)
        evaluated.to_mesh()
        evaluated.to_mesh_clear()
        if frame%6==0:
            print('后土褶裙原生塑形帧：'+str(frame),flush=True)
    evaluated=skirt.evaluated_get(graph)
    mesh=evaluated.to_mesh()
    points=np.array([v.co[:] for v in mesh.vertices],dtype=np.float32)
    evaluated.to_mesh_clear()
    assert np.isfinite(points).all() and np.linalg.norm(points-base,axis=1).max()<.15,'后土裙片塑形产生无效坐标或过大拉伸'
    metadata={'来源':'Blender原生Cloth离线塑形，36帧，保留裙腰固定与实际人体碰撞',
              '基础SHA256':signature,'结果SHA256':hashlib.sha256(points.tobytes()).hexdigest(),
              '顶点数':len(points),'固定顶点数':192*3,'帧数':36,'质量':6}
    DATA.parent.mkdir(exist_ok=True)
    np.savez_compressed(DATA,positions=points,metadata=np.array(json.dumps(metadata,ensure_ascii=False)))
    skirt.modifiers.clear()
    skirt.data.vertices.foreach_set('co',(base+(points-base)*.35).ravel())
    skirt.data.update()
    armature=skirt.modifiers.new('骨骼变形','ARMATURE')
    armature.object=rig
    armature.use_deform_preserve_volume=True
    skirt.vertex_groups.remove(pin)
    data=collider.data
    bpy.data.objects.remove(collider,do_unlink=True)
    bpy.data.meshes.remove(data)
    scene.frame_set(1)
    skirt['衣褶来源']=metadata['来源']
    skirt['塑形混合']=.35


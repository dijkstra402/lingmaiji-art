"""将原生布料离线塑形固化到上衣，保留开放裁片与原有骨架。"""
import hashlib
import json
import math
from pathlib import Path

import bmesh
import bpy
import numpy as np

DATA=Path(__file__).resolve().parents[1]/'assets/sculpts/峨嵋上衣塑形.npz'


def prepare_coat(coat,rig):
    # 极角与椭圆参数角不同，先从同相位的前后极点恢复半径，再去除原始竖纹。
    hips=rig.data.bones['root'].head_local.z
    for start in range(0,len(coat.data.vertices),64):
        radius_y=(coat.data.vertices[start+16].co.y-coat.data.vertices[start+48].co.y)/2
        for k in range(64):
            vertex=coat.data.vertices[start+k]
            theta=math.atan2(radius_y*math.sin(k/64*math.tau),vertex.co.x)
            vertex.co.y-=.0035*math.sin(theta*18+vertex.co.z*5)*math.exp(-((vertex.co.z-hips-.18)/.2)**2)
    mesh=bmesh.new()
    mesh.from_mesh(coat.data)
    bmesh.ops.bisect_plane(mesh,geom=[*mesh.verts,*mesh.edges,*mesh.faces],plane_co=(0,0,.985),plane_no=(0,0,1),clear_inner=True,dist=.00001)
    bmesh.ops.delete(mesh,geom=[face for face in mesh.faces if len(face.verts)>4],context='FACES_ONLY')
    mesh.to_mesh(coat.data)
    mesh.free()
    modifier=coat.modifiers.new('上衣塑形细分','SUBSURF')
    modifier.subdivision_type='SIMPLE'
    modifier.levels=1
    modifier.render_levels=1
    bpy.context.view_layer.objects.active=coat
    while coat.modifiers.find(modifier.name)>0:
        bpy.ops.object.modifier_move_up(modifier=modifier.name)
    bpy.ops.object.modifier_apply(modifier=modifier.name)


def coat_signature(coat):
    points=np.array([vertex.co[:] for vertex in coat.data.vertices],dtype=np.float32)
    faces=np.array([tuple(face.vertices) for face in coat.data.polygons],dtype=np.int32)
    return points,hashlib.sha256(points.tobytes()+faces.tobytes()).hexdigest()


def load_drape(source=DATA):
    with np.load(source,allow_pickle=False) as archive:
        points=archive['positions']
        metadata=json.loads(str(archive['metadata']))
    if points.dtype!=np.float32 or points.ndim!=2 or points.shape[1]!=3 or not np.all(np.isfinite(points)):
        raise ValueError('上衣塑形坐标格式或数值无效')
    if hashlib.sha256(points.tobytes()).hexdigest()!=metadata['结果SHA256']:
        raise ValueError('上衣塑形坐标校验不一致')
    return points,metadata


def drape_coat(coat,source=DATA):
    points,metadata=load_drape(source)
    base,signature=coat_signature(coat)
    if signature!=metadata['基础SHA256'] or points.shape!=base.shape:
        raise ValueError('上衣裁片已改变，需重新制作布料塑形')
    coat.data.vertices.foreach_set('co',points.ravel())
    coat.data.update()
    coat['衣褶来源']='Blender 原生布料离线塑形，游戏端不运行布料求解'


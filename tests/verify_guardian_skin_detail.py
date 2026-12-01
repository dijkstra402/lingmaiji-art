"""从实际皮肤 UV 和切线法线检查额褶、眉间纹、鼻唇沟与保护区。"""
import argparse
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import barycentric_transform

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from guardian_skin_detail import relief

parser=argparse.ArgumentParser(description='检查神将局部肤纹烘焙')
parser.add_argument('--source',type=Path,default=ROOT/'assets/灵脉纪_镇脉神将.blend')
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
bpy.ops.wm.open_mainfile(filepath=str(args.source))
bpy.context.window.scene=bpy.data.scenes['镇脉神将_编辑']
c=bpy.data.collections['GOD_ZM']
rig=next(o for o in c.objects if o.type=='ARMATURE')
rig.animation_data_clear()
for bone in rig.pose.bones:
    bone.matrix_basis.identity()
body=next(o for o in c.objects if o.name.startswith('连续人体_'))
next(m for m in body.modifiers if m.type=='MASK').show_viewport=False
bpy.context.view_layer.update()
mesh=body.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
mesh.calc_loop_triangles()
mesh.calc_tangents()
points=[v.co.copy() for v in mesh.vertices]
triangles=list(mesh.loop_triangles)
tree=BVHTree.FromPolygons(points,[tuple(tri.vertices) for tri in triangles],all_triangles=True)
material=body.data.materials[0]
shader=material.node_tree.nodes.get('Principled BSDF')
image=shader.inputs['Normal'].links[0].from_node.inputs['Color'].links[0].from_node.image
assert image.packed_file and tuple(image.size)==(2048,2048),'肌理必须保存在同一张二千像素法线贴图'
assert '神将_烘焙用肤纹高度' not in bpy.data.images,'离线绘纹图层残留在源文件'
pixels=np.empty(2048*2048*4,dtype=np.float32)
image.pixels.foreach_get(pixels)
pixels=pixels.reshape(2048,2048,4)
assert np.all(pixels[:,:,2]>.80),'肤纹高度在烘焙边界产生无效法线'


def perturbation(x,z):
    hit,_,index,_=tree.ray_cast(Vector((x,-.36,z)),Vector((0,1,0)),.36)
    assert hit is not None,'面部采样超出皮肤'
    tri=triangles[index]
    uv=barycentric_transform(hit,*[points[i] for i in tri.vertices],
                             *[Vector((*mesh.uv_layers.active.data[i].uv,0)) for i in tri.loops])
    a,b=uv.x*2048-.5,uv.y*2048-.5
    u,v=a%1,b%1
    a,b=math.floor(a),math.floor(b)
    rgb=(pixels[b,a]*(1-u)*(1-v)+pixels[b,a+1]*u*(1-v)+
         pixels[b+1,a]*(1-u)*v+pixels[b+1,a+1]*u*v)
    loop=mesh.loops[tri.loops[0]]
    normal=mesh.corner_normals[tri.loops[0]].vector
    return loop.tangent*(2*rgb[0]-1)+normal.cross(loop.tangent)*(loop.bitangent_sign*(2*rgb[1]-1)),normal


for label,xs,zs in [('额部',(-.031,.031),(1.734,1.752)),
                    ('眉间',(-.012,.012),(1.718,1.733)),
                    ('鼻唇',(.019,.036),(1.620,1.649))]:
    x,z=np.meshgrid(np.linspace(*xs,41),np.linspace(*zs,33))
    e=.00012
    gx=(relief(x+e,z)-relief(x-e,z))*.001/(2*e)
    gz=(relief(x,z+e)-relief(x,z-e))*.001/(2*e)
    expected=[]
    observed=[]
    for row,col in zip(*np.where(np.hypot(gx,gz)>.05)):
        sample,n=perturbation(x[row,col],z[row,col])
        slope=Vector((-gx[row,col],0,-gz[row,col]))
        projected=slope-n*slope.dot(n)
        expected.append(projected[:])
        observed.append(sample[:])
    a,b=np.asarray(expected),np.asarray(observed)
    alignment=float(np.sum(a*b)/(np.linalg.norm(a)*np.linalg.norm(b)))
    response=float(np.sum(a*b)/np.sum(a*a))
    print(f'{label}肌理方向一致度 {alignment:.3f}，起伏比例 {response:.3f}',flush=True)
    assert alignment>.52 and .30<response<1.55,label+'肌理在实际贴图上缺失、反向或过深'

for label,x,z in [('内睑缘',.020,1.702),('唇红',.009,1.624),('颈部',.030,1.573)]:
    assert abs(float(relief(np.asarray(x),np.asarray(z))))<.00001,label+'受到局部纹理覆盖'
    sample,_=perturbation(x,z)
    assert sample.length<.12,label+'出现非预期折纹'
print('额部、眉间、鼻唇及眼唇保护区检查通过。')

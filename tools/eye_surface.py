"""查询透明角膜之后的实际眼球表面。"""
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import barycentric_transform


def eye_sampler(eyes,graph):
    evaluated=eyes.evaluated_get(graph)
    mesh=evaluated.to_mesh()
    mesh.calc_loop_triangles()
    points=[v.co.copy() for v in mesh.vertices]
    tris=[tuple(t.vertices) for t in mesh.loop_triangles]
    uvs=[tuple(Vector((*mesh.uv_layers.active.data[i].uv,0)) for i in t.loops) for t in mesh.loop_triangles]
    tree=BVHTree.FromPolygons(points,tris,all_triangles=True)
    evaluated.to_mesh_clear()
    image=next(n.image for n in eyes.data.materials[0].node_tree.nodes if n.type=='TEX_IMAGE')

    # Blender 的像素属性逐项读取会反复访问整张图；当前求值期间纹理固定。
    width,height=image.size
    rgba=np.empty(len(image.pixels),dtype=np.float32)
    image.pixels.foreach_get(rgba)
    opaque=(rgba[3::4]>.5).reshape(height,width)

    def sample(origin):
        for layer in range(8):
            hit,normal,index,distance=tree.ray_cast(origin,Vector((0,1,0)),.6)
            if hit is None:
                return None
            tri=tris[index]
            uv=barycentric_transform(hit,points[tri[0]],points[tri[1]],points[tri[2]],*uvs[index])
            if opaque[min(height-1,max(0,int(uv.y*height))),min(width-1,max(0,int(uv.x*width)))]:
                return hit
            origin=hit+Vector((0,.00001,0))
        raise ValueError('眼球透明层数与固定源数据不一致')
    return sample

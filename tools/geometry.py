"""可编辑曲面构造与显式蒙皮权重。"""
import math

import bpy
from mathutils import Vector


class Surface:
    def __init__(self):
        self.vertices = []
        self.faces = []
        self.weights = []
        self.uvs = []

    def vertex(self, co, weights, uv):
        self.vertices.append(tuple(co))
        self.weights.append(weights)
        self.uvs.append(uv)
        return len(self.vertices) - 1

    def loft(self, rings, weights, segments=24, start=0, end=math.tau, cap=True):
        closed = abs(end - start - math.tau) < .001
        count = segments if closed else segments + 1
        base = len(self.vertices)
        for j, (center, u, v) in enumerate(rings):
            for i in range(count):
                theta = start + (end - start) * i / segments
                self.vertex(Vector(center) + Vector(u) * math.cos(theta) + Vector(v) * math.sin(theta),
                            weights(j, theta), (i / segments, j / max(1, len(rings) - 1)))
        for j in range(len(rings) - 1):
            for i in range(segments):
                nxt = (i + 1) % count
                self.faces.append((base + j * count + i, base + j * count + nxt,
                                   base + (j + 1) * count + nxt, base + (j + 1) * count + i))
        if cap and closed:
            self.faces.append(tuple(base + i for i in reversed(range(count))))
            self.faces.append(tuple(base + (len(rings) - 1) * count + i for i in range(count)))

    def build(self, name, collection, material, rig=None, smooth=True):
        data = bpy.data.meshes.new(name)
        data.from_pydata(self.vertices, [], self.faces)
        data.update()
        obj = bpy.data.objects.new(name, data)
        collection.objects.link(obj)
        data.materials.append(material)
        uv = data.uv_layers.new(name="UVMap")
        for polygon in data.polygons:
            polygon.use_smooth = smooth
            for index in polygon.loop_indices:
                uv.data[index].uv = self.uvs[data.loops[index].vertex_index]
        if rig:
            groups = {key: obj.vertex_groups.new(name=key) for key in sorted({key for row in self.weights for key in row})}
            for index, row in enumerate(self.weights):
                for key, weight in row.items():
                    if weight > 0:
                        groups[key].add([index], weight, 'REPLACE')
            obj.parent = rig
            mod = obj.modifiers.new("骨骼变形", 'ARMATURE')
            mod.object = rig
            mod.use_deform_preserve_volume = True
        return obj


def blend_weights(a, b, t):
    return {a: 1 - t, b: t} if a != b else {a: 1}


def stroke(surface,points,radius,weights,segments=6):
    """把多段细线并入同一网格，控制刺绣与雕纹的对象数量。"""
    points=[Vector(p) for p in points]
    rings=[]
    for j,point in enumerate(points):
        tangent=(points[min(j+1,len(points)-1)]-points[max(j-1,0)]).normalized()
        ref=Vector((0,1,0)) if abs(tangent.y)<.85 else Vector((1,0,0))
        u=tangent.cross(ref).normalized()*radius
        rings.append((point,u,tangent.cross(u).normalized()*radius))
    surface.loft(rings,lambda j,a:weights(j),segments)


def vertical_profile(name, rows, material, collection, rig=None, weights=None, segments=32, start=0, end=math.tau):
    surface = Surface()
    surface.loft([((cx, cy, z), (rx, 0, 0), (0, ry, 0)) for z, rx, ry, cx, cy in rows],
                 weights or (lambda j, a: {}), segments, start, end)
    return surface.build(name, collection, material, rig)


def tube(name, centers, radii, material, collection, rig=None, weights=None, segments=16):
    points = [Vector(p) for p in centers]
    rings = []
    for index, (point, radius) in enumerate(zip(points, radii)):
        tangent = (points[min(index + 1, len(points) - 1)] - points[max(0, index - 1)]).normalized()
        ref = Vector((0, 1, 0)) if abs(tangent.y) < .85 else Vector((1, 0, 0))
        u = tangent.cross(ref).normalized() * radius
        v = tangent.cross(u).normalized() * radius
        rings.append((point, u, v))
    surface = Surface()
    surface.loft(rings, weights or (lambda j, a: {}), segments)
    return surface.build(name, collection, material, rig)


def ellipsoid(name, center, radii, material, collection, rig=None, bone=None, segments=24, rings=14):
    rows = []
    for j in range(rings + 1):
        phi = .002 + (math.pi - .004) * j / rings
        rows.append((center[2] - radii[2] * math.cos(phi), radii[0] * math.sin(phi),
                     radii[1] * math.sin(phi), center[0], center[1]))
    return vertical_profile(name, rows, material, collection, rig,
                            (lambda j, a: {bone: 1}) if bone else None, segments)


def box(name, center, size, material, collection, bevel=.015, rig=None, bone=None):
    x, y, z = center
    a, b, c = [d / 2 for d in size]
    surface = Surface()
    for co in [(x-a,y-b,z-c),(x+a,y-b,z-c),(x+a,y+b,z-c),(x-a,y+b,z-c),
               (x-a,y-b,z+c),(x+a,y-b,z+c),(x+a,y+b,z+c),(x-a,y+b,z+c)]:
        surface.vertex(co, {bone: 1} if bone else {}, (co[0], co[2]))
    surface.faces = [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]
    obj = surface.build(name, collection, material, rig, smooth=False)
    if bevel:
        mod = obj.modifiers.new("边缘圆角", 'BEVEL')
        mod.width, mod.segments = bevel, 2
    return obj


def ribbon(name, points, widths, material, collection, rig=None, weights=None):
    surface = Surface()
    for j, (point, width) in enumerate(zip(points, widths)):
        for k in range(3):
            surface.vertex((point[0] + (k - 1) * width / 2,
                            point[1] - (.002 if k == 1 else 0), point[2]),
                           weights(j) if weights else {}, (k / 2, j / (len(points) - 1)))
    surface.faces = [(j*3+k, j*3+k+1, (j+1)*3+k+1, (j+1)*3+k)
                     for j in range(len(points)-1) for k in range(2)]
    obj = surface.build(name, collection, material, rig)
    mod = obj.modifiers.new("布料厚度", 'SOLIDIFY')
    mod.thickness = .002
    return obj


def collection(name, parent=None):
    result = bpy.data.collections.new(name)
    (parent or bpy.context.scene.collection).children.link(result)
    result.asset_mark()
    return result

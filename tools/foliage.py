"""制作有叶柄连接、闭合叶片和共享图片材质的青云草木。"""
import math
import random

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import interpolate_bezier

from geometry import Surface


PLANT_ASSETS=['SM_Grass','SM_Shrub','SM_BambooA','SM_BambooB','SM_Tree']


def make_plant_materials(mats):
    for kind,label,roughness in [('plant_leaf','青云_草木叶脉',.78),('plant_bark','青云_枝干木皮',.84),('plant_bamboo','青云_竹青纤维',.72)]:
        size=1024 if kind=='plant_leaf' else 512
        y,x=np.mgrid[0:size,0:size]/size
        rng=np.random.default_rng(83+size+len(kind))
        height=np.zeros((size,size))
        colors=np.zeros((size,size,3))
        if kind=='plant_leaf':
            for species,color in enumerate([(.055,.17,.035),(.027,.115,.027),(.045,.15,.032),(.030,.12,.025)]):
                for shade in range(2):
                    v,u=np.mgrid[0:512,0:256].astype(float)
                    u/=256
                    v/=512
                    rib=np.exp(-((u-.5)/.018)**2)
                    veins=(.5+.5*np.cos(math.tau*u*7))**12 if species<2 else np.exp(-((v*9-np.abs(u-.5)*4.5-np.round(v*9-np.abs(u-.5)*4.5))/.045)**2)
                    grain=rng.normal(0,.014,(512,256))
                    edge=np.abs(u-.5)*2
                    value=1+.14*rib+.045*veins-.13*edge+.045*np.sin(v*math.tau*3)+grain
                    value*=.9 if shade==0 else 1.08
                    pixels=np.array(color)[None,None,:]*value[:,:,None]
                    root=np.clip((.08-v)/.08,0,1)**2
                    pixels=pixels*(1-root[:,:,None]) + np.array((.115,.125,.028))[None,None,:]*root[:,:,None]
                    colors[shade*512:(shade+1)*512,species*256:(species+1)*256]=pixels
                    height[shade*512:(shade+1)*512,species*256:(species+1)*256]=.30*rib+.09*veins+.015*grain
        if kind=='plant_bark':
            fiber=np.sin(math.tau*(x*38+.28*np.sin(y*math.tau*2)+.13*np.sin(y*math.tau*5)))
            cracks=np.maximum(0,fiber-.72)**2
            grain=rng.normal(0,.018,(size,size))
            height=.20*fiber-.4*cracks+grain
            colors[:]=np.array((.075,.044,.023))[None,None,:]*(1+.13*fiber[:,:,None]+grain[:,:,None])
        if kind=='plant_bamboo':
            node=np.exp(-(np.minimum(y,1-y)/.022)**2)
            fiber=np.sin(math.tau*(x*61+.05*np.sin(y*math.tau)))
            height=.11*fiber+.18*node
            colors[:]=np.array((.065,.17,.038))[None,None,:]*(1+.045*fiber[:,:,None])
            colors=colors*(1-.5*node[:,:,None])+np.array((.17,.235,.075))[None,None,:]*.5*node[:,:,None]
        dx=(np.roll(height,-1,axis=1)-np.roll(height,1,axis=1))*.5
        dy=(np.roll(height,-1,axis=0)-np.roll(height,1,axis=0))*.5
        vectors=np.stack([-dx*5,-dy*5,np.ones_like(x)],axis=2)
        vectors/=np.linalg.norm(vectors,axis=2)[:,:,None]
        material=bpy.data.materials.new(label)
        material.use_nodes=True
        shader=material.node_tree.nodes.get('Principled BSDF')
        shader.inputs['Roughness'].default_value=roughness
        shader.inputs['Specular IOR Level'].default_value=.25
        for normal in [False,True]:
            pixels=np.ones((size,size,4),dtype=np.float32)
            pixels[:,:,:3]=vectors*.5+.5 if normal else np.clip(colors,0,1)**(1/2.2)
            image=bpy.data.images.new(label+('_切线法线' if normal else '_底色'),size,size,alpha=False)
            image.colorspace_settings.name='Non-Color' if normal else 'sRGB'
            image.pixels.foreach_set(pixels.ravel())
            image.pack()
            texture=material.node_tree.nodes.new('ShaderNodeTexImage')
            texture.image=image
            if not normal:
                material.node_tree.links.new(texture.outputs['Color'],shader.inputs['Base Color'])
            if normal:
                normal_map=material.node_tree.nodes.new('ShaderNodeNormalMap')
                normal_map.inputs['Strength'].default_value=.5 if kind=='plant_leaf' else .4
                material.node_tree.links.new(texture.outputs['Color'],normal_map.inputs['Color'])
                material.node_tree.links.new(normal_map.outputs['Normal'],shader.inputs['Normal'])
        mats[kind]=material


class LeafMesh:
    def __init__(self,species):
        self.species=species
        self.surface=Surface()
        self.roots=[]
        self.tips=[]

    def add(self,start,end,width,bend,shade):
        start,end=Vector(start),Vector(end)
        curve=interpolate_bezier(start,start+(end-start)*.27+Vector((0,0,bend)),start+(end-start)*.72+Vector((0,0,bend*.9)),end,10)
        across=Vector((-(end-start).y,(end-start).x,0)).normalized()
        root=self.surface.vertex(start,{},((self.species+.5)/4,(shade+.008)/2))
        base=len(self.surface.vertices)
        rings=[]
        for j in range(1,9):
            t=j/9
            spread=width*.5*((.22+.78*math.sin(math.pi*t)**.6)*(1-t)**.5 if self.species==0 else math.sin(math.pi*t)**.75)
            normal=(curve[j+1]-curve[j-1]).normalized().cross(across).normalized()
            rings.append((curve[j],across*spread,normal*(.00008+.00014*math.sin(math.pi*t))))
        self.surface.loft(rings,lambda j,a:{},segments=8,cap=False)
        for j in range(8):
            for k in range(8):
                u=(1+math.cos(k/8*math.tau))/2
                self.surface.uvs[base+j*8+k]=((self.species+.016+.968*u)/4,(shade+.008+.984*(j+1)/9)/2)
        tip=self.surface.vertex(end,{},((self.species+.5)/4,(shade+.992)/2))
        self.surface.faces.extend((root,base+(k+1)%8,base+k) for k in range(8))
        self.surface.faces.extend((tip,base+56+k,base+56+(k+1)%8) for k in range(8))
        self.roots.append(root)
        self.tips.append(tip)

    def build(self,c,mats):
        obj=self.surface.build('草木_闭合叶片',c,mats['plant_leaf'])
        if self.species==0:
            roots=set(self.roots)
            for polygon in obj.data.polygons:
                if any(index in roots for index in polygon.vertices):
                    polygon.use_smooth=False
        obj['叶片根索引']=self.roots
        obj['叶片尖索引']=self.tips
        obj['叶型编号']=self.species
        c['叶片数']=len(self.roots)
        return obj

    def add_oriented(self,start,end,width,bend,shade,normal,weights):
        """将既有闭合叶型放到角色曲面，保留根尖和图集，并传入明确骨骼权重。"""
        start,end=Vector(start),Vector(end)
        forward=(end-start).normalized()
        up=Vector(normal)-forward*Vector(normal).dot(forward)
        up.normalize()
        across=up.cross(forward).normalized()
        first=len(self.surface.vertices)
        self.add((0,0,0),((end-start).length,0,0),width,bend,shade)
        for i in range(first,len(self.surface.vertices)):
            p=Vector(self.surface.vertices[i])
            self.surface.vertices[i]=tuple(start+forward*p.x+across*p.y+up*p.z)
            self.surface.weights[i]=weights


def woody_path(surface,points,radii,seams,period=.4,segments=12):
    points=[Vector(p) for p in points]
    base=len(surface.vertices)
    first_face=len(surface.faces)
    rings=[]
    lengths=[0]
    for j,(p,radius) in enumerate(zip(points,radii)):
        tangent=(points[min(j+1,len(points)-1)]-points[max(0,j-1)]).normalized()
        ref=Vector((0,1,0)) if abs(tangent.y)<.85 else Vector((1,0,0))
        u=tangent.cross(ref).normalized()*radius
        rings.append((p,u,tangent.cross(u).normalized()*radius))
        if j:
            lengths.append(lengths[-1]+(p-points[j-1]).length)
    surface.loft(rings,lambda j,a:{},segments)
    for j in range(len(points)):
        for k in range(segments):
            surface.uvs[base+j*segments+k]=(k/segments,lengths[j]/period)
    seams.extend(first_face+j*segments+segments-1 for j in range(len(points)-1))


def build_wood(surface,seams,c,material,name='草木_枝梗'):
    obj=surface.build(name,c,material)
    uv=obj.data.uv_layers.active.data
    for face in seams:
        for index in obj.data.polygons[face].loop_indices:
            if uv[index].uv.x==0:
                uv[index].uv.x=1
    for polygon in obj.data.polygons:
        if len(polygon.loop_indices)<=4:
            continue
        for j,index in enumerate(polygon.loop_indices):
            angle=math.tau*j/len(polygon.loop_indices)
            uv[index].uv=(.5+.5*math.cos(angle),.5+.5*math.sin(angle))
    return obj


def ground(c):
    meshes=[o for o in c.objects if o.type=='MESH']
    low=min(v.co.z for obj in meshes for v in obj.data.vertices)
    for obj in meshes:
        for v in obj.data.vertices:
            v.co.z-=low
        obj.data.update()


def grass(c,mats):
    rng=random.Random(90)
    leaves=LeafMesh(0)
    for j in range(72):
        angle=j*2.399963
        radius=.105*math.sqrt(rng.random())
        start=Vector((radius*math.cos(angle),radius*math.sin(angle),0))
        height=rng.uniform(.17,.33)
        reach=rng.uniform(.07,.18)
        end=start+Vector((reach*math.cos(angle),reach*math.sin(angle),height))
        leaves.add(start,end,rng.uniform(.004,.009),height*.45,j%2)
    leaves.build(c,mats)
    ground(c)


def bamboo(c,mats,seed,stems=5,height=3.2):
    rng=random.Random(seed)
    leaves=LeafMesh(1)
    wood=Surface()
    seams=[]
    for index in range(stems):
        x,y=rng.uniform(-.38,.38),rng.uniform(-.3,.3)
        h=height*rng.uniform(.83,1.08)
        lean=Vector((rng.uniform(-.15,.15),rng.uniform(-.15,.15),0))
        count=round(h/.29)
        samples=sorted({0,1,*[min(1,max(0,(j+offset)/count)) for j in range(count+1) for offset in [-.045,-.018,0,.018,.045,.5]]})
        points=[Vector((x,y,h*t))+lean*t**1.7 for t in samples]
        radii=[.026*(1-.94*t**1.3)*(1+.12*math.exp(-(min(t*count%1,1-t*count%1)/.025)**2)) for t in samples]
        woody_path(wood,points,radii,seams,h/count,24)
        for j in range(3,count):
            t=j/count
            origin=Vector((x,y,h*t))+lean*t**1.7
            angle=index*1.7+j*2.399963
            for fork in [-1,1]:
                a=angle+fork*.34
                end=origin+Vector((math.cos(a)*rng.uniform(.32,.48),math.sin(a)*rng.uniform(.32,.48),rng.uniform(.12,.25)))
                curve=interpolate_bezier(origin,origin+(end-origin)*.25+Vector((0,0,.05)),origin+(end-origin)*.7+Vector((0,0,.05)),end,9)
                woody_path(wood,curve,[.0045*(1-.85*k/8) for k in range(9)],seams,.35,8)
                for k in range(7):
                    anchor=curve[2+k]
                    leaf_angle=a+(-1 if k%2 else 1)*rng.uniform(.55,.95)
                    direction=Vector((math.cos(leaf_angle),math.sin(leaf_angle),-.15))
                    root=anchor+direction*.012
                    woody_path(wood,[anchor,root+direction*.003],[.0008,.0005],seams,.2,6)
                    tip=root+direction*rng.uniform(.16,.25)
                    leaves.add(root,tip,rng.uniform(.014,.025),.018,k%2)
    build_wood(wood,seams,c,mats['plant_bamboo'],'草木_竹秆与枝梗')
    leaves.build(c,mats)
    c['竹秆数']=stems
    ground(c)


def shrub(c,mats):
    rng=random.Random(60)
    leaves=LeafMesh(2)
    wood=Surface()
    seams=[]
    for stem in range(5):
        a=stem*2.399963
        start=Vector((.018*math.cos(a),.018*math.sin(a),0))
        end=Vector((.18*math.cos(a),.18*math.sin(a),rng.uniform(.35,.49)))
        axis=interpolate_bezier(start,start+Vector((0,0,.15)),end-Vector((0,0,.09)),end,9)
        woody_path(wood,axis,[.008*(1-.85*k/8) for k in range(9)],seams)
        for branch in range(5):
            origin=axis[3+branch]
            b=a+branch*1.7
            target=origin+Vector((.19*math.cos(b),.19*math.sin(b),.08))
            curve=interpolate_bezier(origin,origin+(target-origin)*.3+Vector((0,0,.035)),target-Vector((0,0,.02)),target,8)
            woody_path(wood,curve,[.0028*(1-.8*k/7) for k in range(8)],seams,.3,8)
            for k in range(6):
                anchor=curve[2+k]
                angle=b+(-1 if k%2 else 1)*.85
                direction=Vector((math.cos(angle),math.sin(angle),.15))
                root=anchor+direction*.015
                woody_path(wood,[anchor,root+direction*.003],[.001,.0006],seams,.2,6)
                leaves.add(root,root+direction*rng.uniform(.075,.13),rng.uniform(.035,.060),.018,k%2)
    build_wood(wood,seams,c,mats['plant_bark'])
    leaves.build(c,mats)
    ground(c)


def broad_tree(c,mats):
    rng=random.Random(20)
    trunk=interpolate_bezier(Vector((0,0,0)),Vector((.18,-.03,1.7)),Vector((-.16,.1,3.8)),Vector((.10,0,5)),12)
    points=list(trunk)
    edges=[(j,j+1) for j in range(11)]
    radii=[.16*(1-j/11)**.7+.012+.055*math.exp(-j/11*35) for j in range(12)]
    primaries=[]
    for j,index in enumerate([4,5,6,6,7,8,9]):
        angle=j*2.399963+rng.uniform(-.22,.22)
        direction=Vector((math.cos(angle),math.sin(angle),0))
        root=trunk[index]
        reach=1.45+.3*math.sin(j*1.7)
        rise=.65+.55*j/6
        curve=interpolate_bezier(root,root+direction*.4+Vector((0,0,.16)),root+direction*(reach*.78)+Vector((0,0,rise*.9)),root+direction*reach+Vector((0,0,rise)),6)
        previous=index
        for k in range(1,6):
            edges.append((previous,len(points)))
            previous=len(points)
            points.append(curve[k])
            radii.append(.052*(1-k/6)**.9+.006)
        primaries.append((angle,curve))
    data=bpy.data.meshes.new('乔木_连续主枝')
    data.from_pydata(points,edges,[])
    core=bpy.data.objects.new('草木_连续主枝',data)
    c.objects.link(core)
    bpy.ops.object.select_all(action='DESELECT')
    core.select_set(True)
    bpy.context.view_layer.objects.active=core
    skin=core.modifiers.new('原生连续枝干','SKIN')
    skin.use_smooth_shade=True
    for vertex,radius in zip(data.skin_vertices[0].data,radii):
        vertex.radius=(radius,radius)
    data.skin_vertices[0].data[0].use_root=True
    bpy.ops.object.modifier_apply(modifier=skin.name)
    mesh=bmesh.new()
    mesh.from_mesh(core.data)
    bmesh.ops.holes_fill(mesh,edges=[e for e in mesh.edges if e.is_boundary],sides=0)
    bmesh.ops.recalc_face_normals(mesh,faces=list(mesh.faces))
    mesh.to_mesh(core.data)
    mesh.free()
    smooth=core.modifiers.new('枝干曲面','SUBSURF')
    smooth.levels=2
    bpy.ops.object.modifier_apply(modifier=smooth.name)
    core.data.remesh_voxel_size=.02
    core.data.use_remesh_preserve_volume=False
    core.data.use_remesh_fix_poles=False
    bpy.ops.object.voxel_remesh()
    smooth=core.modifiers.new('连续枝干表面整理','SMOOTH')
    smooth.factor,smooth.iterations=.35,3
    bpy.ops.object.modifier_apply(modifier=smooth.name)
    mesh=bmesh.new()
    mesh.from_mesh(core.data)
    for vertex in mesh.verts:
        z=max(0,vertex.co.z)
        angle=math.atan2(vertex.co.y,vertex.co.x)
        flare=1+math.exp(-z/.25)*(.65+.12*math.cos(angle*5))
        vertex.co.x*=flare
        vertex.co.y*=flare
    bmesh.ops.bisect_plane(mesh,geom=list(mesh.verts)+list(mesh.edges)+list(mesh.faces),dist=1e-6,plane_co=(0,0,.115),plane_no=(0,0,1),clear_inner=True)
    bmesh.ops.holes_fill(mesh,edges=[e for e in mesh.edges if e.is_boundary],sides=0)
    bmesh.ops.recalc_face_normals(mesh,faces=list(mesh.faces))
    mesh.to_mesh(core.data)
    mesh.free()
    for polygon in core.data.polygons:
        polygon.use_smooth=True
    core.data.materials.append(mats['plant_bark'])
    core.data.uv_layers.new(name='UVMap')
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(55),island_margin=.01)
    bpy.ops.object.mode_set(mode='OBJECT')
    for uv in core.data.uv_layers.active.data:
        uv.uv*=6
    bpy.context.view_layer.update()
    core.data.calc_loop_triangles()
    tree=BVHTree.FromPolygons([v.co for v in core.data.vertices],[tuple(t.vertices) for t in core.data.loop_triangles],all_triangles=True)
    wood=Surface()
    seams=[]
    leaves=LeafMesh(3)
    for angle,primary in primaries:
        for branch in range(4):
            surface,normal,_,_=tree.find_nearest(primary[2+branch])
            origin=surface-normal*.006
            a=angle+(-1 if branch%2 else 1)*rng.uniform(.55,1.05)
            reach=rng.uniform(.48,.75)
            end=origin+Vector((math.cos(a)*reach,math.sin(a)*reach,rng.uniform(.2,.48)))
            curve=interpolate_bezier(origin,origin+(end-origin)*.25+Vector((0,0,.06)),end-Vector((0,0,.05)),end,9)
            woody_path(wood,curve,[.012*(1-.83*k/8) for k in range(9)],seams,.4,12)
            for shoot in range(5):
                anchor=curve[2+shoot]
                b=a+shoot*1.65+rng.uniform(-.25,.25)
                reach=rng.uniform(.28,.42)
                tip=anchor+Vector((math.cos(b)*reach,math.sin(b)*reach,rng.uniform(.10,.26)))
                twig=interpolate_bezier(anchor,anchor+(tip-anchor)*.3+Vector((0,0,.035)),tip-Vector((0,0,.025)),tip,14)
                woody_path(wood,twig,[.0025*(1-.86*k/13) for k in range(14)],seams,.3,8)
                for k in range(12):
                    leaf_angle=b+(-1 if k%2 else 1)*rng.uniform(.65,1.0)
                    direction=Vector((math.cos(leaf_angle),math.sin(leaf_angle),rng.uniform(-.10,.16)))
                    root=twig[1+k]+direction*.018
                    woody_path(wood,[twig[1+k],root+direction*.004],[.001,.00055],seams,.2,6)
                    leaves.add(root,root+direction*rng.uniform(.16,.23),rng.uniform(.075,.11),.025,k%2)
    build_wood(wood,seams,c,mats['plant_bark'])
    leaves.build(c,mats)
    c['连续主枝数']=len(primaries)
    ground(c)

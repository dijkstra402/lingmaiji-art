"""以闭合镂空焰片、细镶边和刻面丹髓制作祝融束冠。"""
import math

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import interpolate_bezier

from geometry import Surface,stroke

OUTLINE=((0,0),(.72,.12),(.92,.32),(.42,.60),(.38,1),(-.18,.78),(-.62,.49),(-.54,.20))
WINDOW=((0,.23),(.25,.28),(.34,.40),(.10,.54),(.14,.76),(-.08,.65),(-.22,.48),(-.22,.32))


def contour(coords):
    points=[Vector((x,z,0)) for x,z in coords]
    result=[]
    for i,a in enumerate(points):
        b=points[(i+1)%len(points)]
        outgoing=a+(b-points[i-1])/6
        incoming=b-(points[(i+2)%len(points)]-a)/6
        if i==4:
            outgoing=a
        if (i+1)%len(points)==4:
            incoming=b
        result.extend((p.x,p.y) for p in interpolate_bezier(a,outgoing,incoming,b,11)[:-1])
    return result


def closed_wire(surface,points,radius):
    base=len(surface.vertices)
    rings=[]
    for i,p in enumerate(points):
        tangent=(points[(i+1)%len(points)]-points[i-1]).normalized()
        u=tangent.cross(Vector((0,1,0))).normalized()*radius
        rings.append((p,u,tangent.cross(u).normalized()*radius))
    surface.loft(rings,lambda j,a:{'head':1},6,cap=False)
    last=base+(len(points)-1)*6
    surface.faces.extend((last+i,last+(i+1)%6,base+(i+1)%6,base+i) for i in range(6))


def make_crown(c,rig,mats,skin):
    band=Surface()
    center_y=rig.data.bones['head'].tail_local.y+.010
    for j in range(7):
        z=1.765+.025*j/6
        for i in range(128):
            a=math.tau*i/128
            p,n,_,_=skin.ray_cast(Vector((0,center_y,z)),Vector((math.cos(a),math.sin(a),0)),.25)
            band.vertex(p+n*(.006+.0003*math.sin(math.pi*j/6)),{'head':1},(i/128*5,j/6))
    band.faces=[(j*128+i,j*128+(i+1)%128,(j+1)*128+(i+1)%128,(j+1)*128+i) for j in range(6) for i in range(128)]
    obj=band.build('火祭饰_束发冠箍',c,mats['赤铜'],rig)
    solid=obj.modifiers.new('冠箍内壁','SOLIDIFY')
    solid.thickness=.0012
    solid.offset=-1
    bevel=obj.modifiers.new('冠箍圆钝边','BEVEL')
    bevel.width=.00024
    bevel.segments=3
    bpy.context.view_layer.update()
    seat=BVHTree.FromObject(obj,bpy.context.evaluated_depsgraph_get())
    leaves=Surface()
    trim=Surface()
    holes=[]
    roots=[]
    outer,inner=contour(OUTLINE),contour(WINDOW)
    count=len(outer)
    for k in range(7):
        x=(k-3)*.019
        z=1.785-.012*(x/.057)**2
        p,_,_,_=seat.ray_cast(Vector((x,-.4,z)),Vector((0,1,0)),.7)
        base=p+Vector((0,-.00035,0))
        roots.append(list(base))
        height=.080+.040*(1-abs(k-3)/3)
        width=.010+.003*(1-abs(k-3)/3)
        lean=(k-3)*.006

        def point(a,t):
            return base+Vector((width*a+lean*t*t,-.0012*math.sin(math.pi*t)+.0022*t*t,height*t))

        start=len(leaves.vertices)
        for lift in [-.00055,.00055]:
            for outline in [outer,inner]:
                for a,t in outline:
                    leaves.vertex(point(a,t)+Vector((0,lift,0)),{'head':1},(a*.35+.5,t))
        for i in range(count):
            n=(i+1)%count
            leaves.faces.extend([(start+i,start+n,start+count+n,start+count+i),
                                 (start+2*count+i,start+3*count+i,start+3*count+n,start+2*count+n),
                                 (start+i,start+2*count+i,start+2*count+n,start+n),
                                 (start+count+i,start+count+n,start+3*count+n,start+3*count+i)])
        for outline in [outer,inner]:
            # 金丝在焰尖前收口，不能把实心圆管强行绕过锐角。
            path=outline[47:]+outline[:34]
            stroke(trim,[point(a,t)+Vector((0,-.00062,0)) for a,t in path],.00027,lambda j:{'head':1},6)
        holes.append([list(point(a,t)) for a,t in [(-.02,.39),(.06,.43),(-.01,.50),(.01,.56),(.03,.62)]])
    obj=leaves.build('火祭饰_七焰祭冠',c,mats['赤铜'],rig)
    mesh=bmesh.new()
    mesh.from_mesh(obj.data)
    bmesh.ops.recalc_face_normals(mesh,faces=list(mesh.faces))
    mesh.to_mesh(obj.data)
    mesh.free()
    weights=obj.data.attributes.new('焰片安全倒角权重','FLOAT','EDGE')
    for edge in obj.data.edges:
        a,b=edge.vertices
        weights.data[edge.index].value=int(a//count==b//count and not any(34<=i%count<=46 for i in [a,b]))
    bevel=obj.modifiers.new('焰片薄边倒角','BEVEL')
    bevel.limit_method='WEIGHT'
    bevel.edge_weight=weights.name
    bevel.width=.00016
    bevel.segments=3
    bevel.angle_limit=.5
    normal=obj.modifiers.new('焰片面积法线','WEIGHTED_NORMAL')
    normal.mode='FACE_AREA'
    normal.keep_sharp=True
    obj['焰片数']=7
    obj['通孔探针']=holes
    obj['承托根部']=roots
    obj['薄壁厚度米']=.0011
    for row in [0,6]:
        closed_wire(trim,[Vector(band.vertices[row*128+i])+Vector((0,0,.0001 if row==6 else -.0001)) for i in range(128)],.00035)

    studs=Surface()
    for i in range(13):
        if i==6:
            continue
        a=math.pi+.18+(math.pi-.36)*i/12
        direction=Vector((math.cos(a),math.sin(a),0))
        p,n,_,_=seat.ray_cast(Vector((0,center_y,1.776))+direction*.3,-direction,.3)
        u=n.cross(Vector((0,0,1))).normalized()
        v=n.cross(u).normalized()
        rings=[]
        for j in range(9):
            phi=math.pi-.018-(math.pi-.036)*j/8
            rings.append((p+n*(.00010+.00055*math.cos(phi)),u*.0011*math.sin(phi),v*.0011*math.sin(phi)))
        studs.loft(rings,lambda j,a:{'head':1},12)
    studs.build('火祭饰_冠箍鎏钉',c,mats['鎏线'],rig)

    p,_,_,_=seat.ray_cast(Vector((0,-.4,1.776)),Vector((0,1,0)),.7)
    base=Vector((0,p.y-.0008,1.766))
    profile=contour(((0,0),(.68,.13),(.90,.34),(.48,.64),(.28,1),(-.24,.78),(-.75,.48),(-.57,.19)))
    center=Vector((0,0,.011))
    gem=Surface()
    for scale,depth in [(.83,.0004),(1,0),(1,-.0007),(.64,-.0034)]:
        for a,t in profile:
            q=Vector((a*.0058,0,t*.022))
            gem.vertex(base+center+(q-center)*scale+Vector((0,depth,0)),{'head':1},(a*.35+.5,t))
    for j in range(3):
        gem.faces.extend((j*count+i,j*count+(i+1)%count,(j+1)*count+(i+1)%count,(j+1)*count+i) for i in range(count))
    gem.faces.extend([tuple(reversed(range(count))),tuple(3*count+i for i in range(count))])
    obj=gem.build('火祭饰_额心丹焰',c,mats['丹髓'],rig,smooth=False)
    mesh=bmesh.new()
    mesh.from_mesh(obj.data)
    bmesh.ops.recalc_face_normals(mesh,faces=list(mesh.faces))
    mesh.to_mesh(obj.data)
    mesh.free()
    start=len(trim.vertices)
    for depth in [-.0005,.0005]:
        for scale in [1.14,1]:
            for a,t in profile:
                trim.vertex(base+center+(Vector((a*.0058,0,t*.022))-center)*scale+Vector((0,depth,0)),{'head':1},(a*.35+.5,t))
    for i in range(count):
        n=(i+1)%count
        trim.faces.extend([(start+i,start+n,start+count+n,start+count+i),
                           (start+2*count+i,start+3*count+i,start+3*count+n,start+2*count+n),
                           (start+i,start+2*count+i,start+2*count+n,start+n),
                           (start+count+i,start+count+n,start+3*count+n,start+3*count+i)])
    obj=trim.build('火祭饰_冠焰鎏脉',c,mats['鎏线'],rig)
    mesh=bmesh.new()
    mesh.from_mesh(obj.data)
    bmesh.ops.recalc_face_normals(mesh,faces=list(mesh.faces))
    mesh.to_mesh(obj.data)
    mesh.free()

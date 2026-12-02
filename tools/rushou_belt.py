"""贴合蓐收真实腰线，连同裙甲上缘、叠合革鞓和扣针一并裁制。"""
import math

import bmesh
import bpy
import numpy as np
from mathutils import Matrix,Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import convex_hull_2d,interpolate_bezier,intersect_line_line_2d

from earthgod_costume import lined_panel
from geometry import Surface
from guardian_armor import studs
from rushou_armor import finish


def tailor_waist(c,rig,mats):
    coat=BVHTree.FromObject(c.objects['蓐收衣_交领上衣'],bpy.context.evaluated_depsgraph_get())
    lower=c.objects['蓐收甲_腹部札片_0']
    for vertex in lower.data.vertices:
        t=max(0,min(1,(vertex.co.z-1.055)/.050))
        vertex.co-=Vector((vertex.co.x,vertex.co.y,0)).normalized()*.0175*(1-t)*(1-t)*(1+2*t)
    lower.data.update()
    first=[o for o in c.objects if o.name.startswith('蓐收甲_鱼鳞裙甲_') and o['札片行列'][0]==0]
    top=[v.co.xy.copy() for o in first for v in o.data.vertices if abs(v.co.z-1.018)<.00001]
    hull=[top[i] for i in convex_hull_2d(top)]

    def hull_radius(hull,angle):
        direction=Vector((math.cos(angle),math.sin(angle)))
        return max(p.length for i,a in enumerate(hull) if (p:=intersect_line_line_2d(Vector((0,0)),direction*.4,a,hull[(i+1)%len(hull)])) is not None)

    shifts=[]
    for i in range(257):
        angle=i/256*math.tau
        direction=Vector((math.cos(angle),math.sin(angle),0))
        hit=coat.ray_cast(Vector((0,0,1.018))+direction*.30,-direction,.30)[0]
        assert hit is not None,'裙甲上缘没有实际衣面支撑'
        shifts.append(hit.xy.length+.0035-hull_radius(hull,angle))

    def shift(point):
        a=math.atan2(point.y,point.x)%math.tau/math.tau*256
        index=min(255,int(a))
        return shifts[index]*(1-a+index)+shifts[index+1]*(a-index)

    for obj in [o for o in c.objects if o.name.startswith(('蓐收甲_鱼鳞裙甲_','蓐收甲_裙甲压线包边','蓐收甲_裙甲铆钉_'))]:
        groups={g.index for g in obj.vertex_groups if g.name.startswith('armor_waist_')}
        for vertex in obj.data.vertices:
            if not any(g.group in groups and g.weight>.5 for g in vertex.groups):
                continue
            t=max(0,min(1,(vertex.co.z-.940)/.078))
            vertex.co+=Vector((vertex.co.x,vertex.co.y,0)).normalized()*shift(vertex.co)*t*t*(3-2*t)
        obj.data.update()
    bpy.ops.object.select_all(action='DESELECT')
    rig.select_set(True)
    bpy.context.view_layer.objects.active=rig
    bpy.ops.object.mode_set(mode='EDIT')
    for bone in rig.data.edit_bones:
        if not bone.name.startswith('armor_waist_'):
            continue
        offset=Vector((bone.head.x,bone.head.y,0)).normalized()*shift(bone.head)
        bone.head+=offset
        bone.tail+=offset
    bpy.ops.object.mode_set(mode='OBJECT')
    rig.select_set(False)
    bpy.context.view_layer.update()
    support=[BVHTree.FromObject(o,bpy.context.evaluated_depsgraph_get()) for o in c.objects if o.name=='蓐收衣_交领上衣' or o.name.startswith(('蓐收甲_腹部札片_','蓐收甲_鱼鳞裙甲_'))]
    sections=[]
    low,high=1.022,1.078
    for z in np.linspace(low,high,17):
        points=[]
        for i in range(128):
            angle=i/128*math.tau
            direction=Vector((math.cos(angle),math.sin(angle),0))
            origin=Vector((0,0,z))
            hits=[p for tree in support if (p:=tree.ray_cast(origin+direction*.30,-direction,.30)[0]) is not None]
            assert hits,'革鞓截面缺少实际衣甲'
            points.append(direction.xy*(max((p-origin).dot(direction) for p in hits)+.0020))
        hull=[points[i] for i in convex_hull_2d(points)]
        sections.append([hull_radius(hull,i/256*math.tau) for i in range(257)])
    sections=np.asarray(sections)
    limit=sections.copy()
    # 受拉皮革跨过布褶和甲口高差，沿高度平顺但不侵入衣甲包络。
    for _ in range(4):
        sections[1:-1]=np.maximum(limit[1:-1],.5*(sections[:-2]+sections[2:]))

    def position(angle,z,lift):
        along=max(0,min(16,(z-low)/(high-low)*16))
        around=angle%math.tau/math.tau*256
        j,i=min(15,int(along)),min(255,int(around))
        t,u=along-j,around-i
        radius=(sections[j,i]*(1-u)+sections[j,i+1]*u)*(1-t)+(sections[j+1,i]*(1-u)+sections[j+1,i+1]*u)*t
        normal=Vector((math.cos(angle),math.sin(angle),0))
        return Vector((0,0,z))+normal*(radius+lift)

    start=-math.pi/2-.10
    extent=math.tau+.30
    half=(high-low)/2
    middle=(high+low)/2

    def sample(t,v,height):
        angle=start+extent*t
        lap=max(0,min(1,(angle-start-math.tau+.30)/.30))
        lap=lap*lap*(3-2*lap)
        return position(angle,middle+half*v,.00385*lap+height)

    columns=np.linspace(-.96,.96,17).tolist()
    profile=[(v,0) for v in columns]
    profile.extend([(1,.00055),(1,.00285)])
    profile.extend((v,.0034) for v in reversed(columns))
    profile.extend([(-1,.00285),(-1,.00055)])
    band=Surface()
    for j in range(129):
        for v,h in profile:
            band.vertex(sample(j/128,v,h),{'root':1},(j/128*48,(v+1)*1.5+h*8))
    count=len(profile)
    band.faces=[(j*count+i,j*count+(i+1)%count,(j+1)*count+(i+1)%count,(j+1)*count+i) for j in range(128) for i in range(count)]
    band.faces.extend([tuple(reversed(range(count))),tuple(128*count+i for i in range(count))])
    bpy.data.objects.remove(c.objects['蓐收甲_鞶带'],do_unlink=True)
    obj=finish(band.build('蓐收甲_鞶带',c,mats['leather']),Matrix.Identity(4))
    holes=Surface()
    probes=[]
    for a in [-.060,.010,.080]:
        angle=-math.pi/2+a
        normal=Vector((math.cos(angle),math.sin(angle),0))
        point=position(angle,middle,0)
        across=normal.cross(Vector((0,0,1))).normalized()
        holes.loft([(point+normal*h,Vector((0,0,.0018)),across*.0018) for h in [-.002,.014]],lambda j,a:{},32)
        probes.append([list(point+normal*.002),list(normal)])
    cutter=finish(holes.build('蓐收革鞓穿孔刀具',c,mats['metal']),Matrix.Identity(4))
    bpy.context.view_layer.objects.active=obj
    modifier=obj.modifiers.new('贯穿叠层的调节孔','BOOLEAN')
    modifier.operation='DIFFERENCE'
    modifier.solver='EXACT'
    modifier.object=cutter
    bpy.ops.object.modifier_apply(modifier=modifier.name)
    data=cutter.data
    bpy.data.objects.remove(cutter,do_unlink=True)
    bpy.data.meshes.remove(data)
    bm=bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.triangulate(bm,faces=list(bm.faces),quad_method='SHORT_EDGE',ngon_method='BEAUTY')
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    bm.to_mesh(obj.data)
    bm.free()
    obj.vertex_groups.new(name='root').add(list(range(len(obj.data.vertices))),1,'REPLACE')
    obj.parent=rig
    modifier=obj.modifiers.new('腰骨承托','ARMATURE')
    modifier.object=rig
    modifier.use_deform_preserve_volume=True
    obj['叠层孔轴']=probes
    obj['部位']='腰带'
    obj['主体厚度米']=.0034
    obj['叠合间隙米']=.00045
    obj['运行时保留薄层']=True
    band_tree=BVHTree.FromObject(obj,bpy.context.evaluated_depsgraph_get())

    stitches=Surface()
    for v in [-.72,.72]:
        for j in range(180):
            points=[sample((j+.12+.58*k/2)/180,v,.0035+.0002*math.sin(math.pi*k/2)) for k in range(3)]
            rings=[]
            for k,p in enumerate(points):
                tangent=(points[min(k+1,2)]-points[max(k-1,0)]).normalized()
                outward=Vector((p.x,p.y,0)).normalized()
                across=tangent.cross(outward).normalized()*.00019
                rings.append((p,across,tangent.cross(across).normalized()*.00019))
            stitches.loft(rings,lambda j,a:{'root':1},6)
    stitches.build('蓐收腰_双道鞍缝',c,mats['thread'],rig)

    def keeper(t,u):
        angle=-math.pi/2+.17+u*.018
        z=middle+half*.92*(2*t-1)
        p=position(angle,z,.0070+.0028*math.sin(t*math.pi))
        return p,Vector((math.cos(angle),math.sin(angle),0)),{'root':1}

    lined_panel('蓐收腰_贴缝革袢',c,rig,mats['leather'],keeper,25,7,.0011)
    radius=position(-math.pi/2,middle,0).xy.length

    def clasp(x,z,lift):
        return position(-math.pi/2+x/radius,middle+z,lift)

    def rectangle(width,height,corner):
        points=[]
        for x,z,angle in [(width/2-corner,height/2-corner,0),(-width/2+corner,height/2-corner,math.pi/2),(-width/2+corner,-height/2+corner,math.pi),(width/2-corner,-height/2+corner,math.pi*1.5)]:
            points.extend((x+corner*math.cos(angle+i/8*math.pi/2),z+corner*math.sin(angle+i/8*math.pi/2)) for i in range(8))
        return points

    frame=Surface()
    outlines=[rectangle(.042,.028,.004),rectangle(.032,.018,.0025)]
    for lift in [.0077,.0097]:
        for outline in outlines:
            for x,z in outline:
                frame.vertex(clasp(x,z,lift),{'root':1},(x/.05+.5,z/.04+.5))
    n=len(outlines[0])
    for i in range(n):
        j=(i+1)%n
        frame.faces.extend([(i,j,n+j,n+i),(2*n+i,3*n+i,3*n+j,2*n+j),(i,2*n+i,2*n+j,j),(n+i,n+j,3*n+j,3*n+i)])
    finish(frame.build('蓐收腰_圆角方衡扣框',c,mats['gold'],rig),Matrix.Identity(4))
    pin=Surface()
    path=interpolate_bezier(clasp(-.018,0,.0085),clasp(-.010,0,.012),position(-math.pi/2+.010,middle,.012),position(-math.pi/2+.010,middle,.006),33)
    path.extend(position(-math.pi/2+.010,middle,float(h)) for h in np.linspace(.006,-.0001,13)[1:])
    rings=[]
    for j,p in enumerate(path):
        tangent=(path[min(j+1,len(path)-1)]-path[max(j-1,0)]).normalized()
        up=Vector((0,0,.00065))
        rings.append((p,up,tangent.cross(up).normalized()*.00065))
    pin.loft(rings,lambda j,a:{'root':1},10)
    finish(pin.build('蓐收腰_贯孔衡扣针',c,mats['metal'],rig),Matrix.Identity(4))
    anchors=Surface()
    carriers=[]
    contacts=[]
    plate_by_bone={o['绑定关节']:o for o in first}
    for bone in rig.data.bones:
        if not bone.name.startswith('armor_waist_'):
            continue
        point=bone.head_local.copy()
        angle=math.atan2(point.y,point.x)
        normal=Vector((math.cos(angle),math.sin(angle),0))
        plate_tree=BVHTree.FromObject(plate_by_bone[bone.name],bpy.context.evaluated_depsgraph_get())
        bottom_z=point.z-.004
        top_z=low+.011
        width=.0033/point.xy.length

        def carrier(t,u):
            a=angle+u*width
            direction=Vector((math.cos(a),math.sin(a),0))
            bottom=plate_tree.ray_cast(Vector((0,0,bottom_z))+direction*.30,-direction,.30)[0]
            top=band_tree.ray_cast(Vector((0,0,top_z))+direction*.30,-direction,.30)[0]
            assert bottom is not None and top is not None,'吊甲革袢未接触实际裙甲或革鞓'
            p=bottom.lerp(top,t)+direction*(.00015+.0007*math.sin(t*math.pi))
            blend=max(0,min(1,(t-.25)/.50))
            blend=blend*blend*(3-2*blend)
            return p,direction,{bone.name:1-blend,'root':blend}

        tab=lined_panel('蓐收腰_吊甲革袢_'+bone.name,c,rig,mats['leather'],carrier,13,7,.0011)
        carriers.append(tab)
        contacts.extend([[list(carrier(0,0)[0]),bone.name,plate_by_bone[bone.name].name],[list(carrier(1,0)[0]),'root',obj.name]])
        up=Vector((0,0,1))
        across=normal.cross(up).normalized()
        for height,surface,owner in [(bottom_z+.002,plate_tree,bone.name),(top_z-.002,band_tree,'root')]:
            base=surface.ray_cast(Vector((0,0,height))+normal*.30,-normal,.30)[0]
            assert base is not None,'吊甲铆接未命中实物'
            outer=base+normal*.0014
            anchors.loft([(base-normal*.001,up*.0008,across*.0008),(outer,up*.0008,across*.0008)],lambda j,a:{owner:1},10)
            studs(anchors,outer,.0015,{owner:1})
    bpy.ops.object.select_all(action='DESELECT')
    for tab in carriers:
        tab.select_set(True)
    bpy.context.view_layer.objects.active=carriers[0]
    bpy.ops.object.join()
    tab=bpy.context.view_layer.objects.active
    tab.name='蓐收腰_二十片吊甲革袢'
    tab['实物固定端']=contacts
    finish(anchors.build('蓐收腰_二十处铰根铆接',c,mats['gold'],rig),Matrix.Identity(4))
    for obj in [o for o in c.objects if o.name.startswith('蓐收腰_')]:
        obj['部位']='腰带'
        obj['运行时保留薄层']=True
        if obj.name=='蓐收腰_双道鞍缝':
            obj['运行时整理线段']=True
            obj['远景移除']=True

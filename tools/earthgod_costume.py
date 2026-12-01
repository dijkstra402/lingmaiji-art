"""为行脚土地裁制旧靛布短褂、补缀与四角系在胸前的行路包袱。"""
import math

import bmesh
import bpy
import numpy as np
from bpy_extras.mesh_utils import mesh_linked_uv_islands
from mathutils import Vector

from geometry import Surface,stroke
from human_topology import normalized,surface_projector


def fit_weave_pitch(obj,thread_counts,pitch_mm):
    """按各裁片的实长和面积中位数独立校准经纬重复，保留原来的 UV 接缝。"""
    mesh=obj.data
    mesh.calc_loop_triangles()
    uv=mesh.uv_layers.active.data
    triangles=[[] for face in mesh.polygons]
    for tri in mesh.loop_triangles:
        a,b,c=(uv[i].uv for i in tri.loops)
        ab,ac=b-a,c-a
        det=ab.cross(ac)
        if abs(det)<1e-10 or tri.area<1e-12:
            continue
        p,q,r=(mesh.vertices[i].co for i in tri.vertices)
        du=((q-p)*ac.y-(r-p)*ab.y)/det
        dv=((r-p)*ab.x-(q-p)*ac.x)/det
        triangles[tri.polygon_index].append((du.length,dv.length,tri.area))
    target=np.asarray(thread_counts)*np.asarray(pitch_mm)*.001
    for island in mesh_linked_uv_islands(mesh):
        samples=np.asarray([t for face in island for t in triangles[face]])
        if not len(samples):
            continue
        scale=[]
        for j in (0,1):
            ordered=samples[np.argsort(samples[:,j])]
            area=np.cumsum(ordered[:,2])
            scale.append(ordered[np.searchsorted(area,area[-1]*.5),j]/target[j])
        for face in island:
            for index in mesh.polygons[face].loop_indices:
                u,v=uv[index].uv
                uv[index].uv=(u*scale[0],v*scale[1])


def dyed_cloth(source,name,color,seed):
    mat=source.copy()
    mat.name='行脚布_'+name
    shader=mat.node_tree.nodes.get('Principled BSDF')
    rough,strength={'旧靛青':(.88,.28),'退色蓝灰':(.86,.26),'栗壳麻褐':(.91,.38),'原麻线':(.92,.19)}[name]
    shader.inputs['Roughness'].default_value=rough
    shader.inputs['Specular IOR Level'].default_value=.21
    shader.inputs['Normal'].links[0].from_node.inputs['Strength'].default_value=strength
    # glTF 从 Tint 导出实际绒光强度。把弱纤维反光写在颜色内，源件与游戏才能一致。
    shader.inputs['Sheen Weight'].default_value=1
    shader.inputs['Sheen Tint'].default_value=(*[.016+.24*v for v in color],1)
    shader.inputs['Sheen Roughness'].default_value=.80
    # 靛缸染色在布节上深浅不均；斜纹和平纹的切线法线仍共用原有织物图。
    y,x=np.mgrid[:128,:128]/128
    rng=np.random.default_rng(seed)
    ends=np.arange(128)//2
    warp=rng.normal(0,.046,(1,64))[:,ends]
    weft=rng.normal(0,.034,(64,1))[ends]
    slubs=warp*(.55+.45*np.cos(math.tau*y*2+x*5)**2)+weft*(.55+.45*np.sin(math.tau*x*3-y*3)**2)
    wear=.015*np.cos(math.tau*(2*x+y))+.012*np.sin(math.tau*(3*y-x))+.006*np.cos(math.tau*7*y)
    values=np.ones((128,128,4),dtype=np.float32)
    values[:,:,:3]=np.asarray(color)[None,None,:]**(1/2.2)*(1+wear+slubs)[:,:,None]
    image=bpy.data.images.new(mat.name+'_染布',128,128,alpha=False)
    image.pixels.foreach_set(values.ravel())
    image.pack()
    shader.inputs['Base Color'].links[0].from_node.image=image
    mat.diffuse_color=(*color,1)
    return mat


def finish_weave(c):
    for obj in c.objects:
        if obj.name=='守脉袍_交领上衣':
            fit_weave_pitch(obj,(64,64),(.39,.44))
        if obj.name.startswith('神将袍_贴合圆领') or '裁片厚度米' in obj:
            fit_weave_pitch(obj,(64,64),(.45,.52))
            if '裁片厚度米' in obj:
                rows,cols=obj['顺布行列']
                count=rows*cols
                for face in obj.data.polygons:
                    if min(face.vertices)<count<=max(face.vertices):
                        # 只切开两条折线，狭窄断面中相邻裁段仍共享法线与游戏顶点。
                        for i in face.loop_indices:
                            edge=obj.data.edges[obj.data.loops[i].edge_index]
                            if (edge.vertices[0]<count)==(edge.vertices[1]<count):
                                edge.use_edge_sharp=True
        if obj.name=='行脚衣_拼布扎口包袱':
            # 纵缝只在 UV 上分开，绕回第一根经线时继续上一段的相位。
            uv=obj.data.uv_layers.active.data
            for face in obj.data.polygons:
                us=[uv[i].uv.x for i in face.loop_indices]
                if len(face.vertices)==4 and max(us)-min(us)>4.5:
                    for i in face.loop_indices:
                        if uv[i].uv.x<.1:
                            uv[i].uv.x+=9
                if len(face.vertices)==3:
                    for i in face.loop_indices:
                        v=obj.data.vertices[obj.data.loops[i].vertex_index].co
                        uv[i].uv=(v.x/.034,v.y/.034)
            fit_weave_pitch(obj,(64,64),(.53,.60))


def finish(surf,name,c,mat,rig):
    obj=surf.build('行脚衣_'+name,c,mat,rig)
    bm=bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    bm.to_mesh(obj.data)
    bm.free()
    return obj


def lined_panel(name,c,rig,mat,sampler,rows,cols,thickness):
    surf=Surface()
    for lift in (0,thickness):
        for j in range(rows):
            for i in range(cols):
                t,u=j/(rows-1),i/(cols-1)*2-1
                p,n,w=sampler(t,u)
                surf.vertex(p+n*lift,w,((u+1)*1.4,t*6))
    stride=rows*cols
    for j in range(rows-1):
        for i in range(cols-1):
            k=j*cols+i
            face=(k,k+1,k+cols+1,k+cols)
            surf.faces.extend([face,tuple(v+stride for v in reversed(face))])
    boundary=[*range(cols),*[j*cols+cols-1 for j in range(1,rows)],*range(stride-2,stride-cols-1,-1),*[j*cols for j in range(rows-2,0,-1)]]
    for a,b in zip(boundary,boundary[1:]+boundary[:1]):
        surf.faces.append((a,b,b+stride,a+stride))
    obj=finish(surf,name,c,mat,rig)
    obj['裁片厚度米']=thickness
    obj['顺布行列']=[rows,cols]
    return obj


def gather_sleeves(c,rig,coat,shade,flax):
    body=next(o for o in c.objects if o.name.startswith('连续人体_'))
    body.data.calc_loop_triangles()
    rows=[{body.vertex_groups[g.group].name:g.weight for g in v.groups if body.vertex_groups[g.group].name in rig.data.bones} for v in body.data.vertices]
    project,skin=surface_projector(body,rows,[tuple(t.vertices) for t in body.data.loop_triangles])
    for obj in list(c.objects):
        if obj.name.startswith(('守脉袍_袖缘.','守脉袍_袖口缉线.','守脉袍_束腕.','守脉袍_腕箍.')):
            bpy.data.objects.remove(obj,do_unlink=True)
    coat.data.materials.append(flax)
    coat.data.materials.append(shade)
    bm=bmesh.new()
    bm.from_mesh(coat.data)
    weights=bm.verts.layers.deform.verify()
    uv=bm.loops.layers.uv.active
    for sign,side in [(1,'L'),(-1,'R')]:
        elbow=rig.data.bones['lowerarm01.'+side].head_local
        wrist=rig.data.bones['wrist.'+side].head_local
        axis=(wrist-elbow).normalized()
        length=(wrist-elbow).length
        up=(Vector((0,0,1))-axis*axis.z).normalized()
        cross=up.cross(axis)
        edge=[e for e in bm.edges if e.is_boundary and all(v.co.x*sign>.33 for v in e.verts)]
        ring=list({v for e in edge for v in e.verts})
        for v in bm.verts:
            if v.co.x*sign<.25:
                continue
            t=(v.co-elbow).dot(axis)/length
            radial=v.co-elbow-axis*(length*t)
            if radial.length>.13 or t<.30:
                continue
            blend=min(1,(t-.30)/.45)
            a=math.atan2(radial.dot(up),radial.dot(cross))
            v.co+=radial.normalized()*(-.020+.003*math.sin(10*a+1.3*t))*blend**2
        # 从现存开放边界延长经线。缝接点共用顶点，腕口是真实通孔。
        starts=[v.co.copy() for v in ring]
        start_weights=[{coat.vertex_groups[i].name:w for i,w in v[weights].items()} for v in ring]
        order={v:i for i,v in enumerate(ring)}
        pairs=[(order[e.link_loops[0].link_loop_next.vert],order[e.link_loops[0].vert]) for e in edge]
        levels=(.12,.23,.34,.45,.55,.64,.73,.78,.82,.88,.93,.98,1)
        previous=ring
        for t in levels:
            current=[]
            for i,base in enumerate(starts):
                l=(base-elbow).dot(axis)/length
                center=elbow+(wrist-elbow)*(l*(1-t)+1.004*t)
                radial=(base-elbow-axis*(l*length)).normalized()
                hit=skin.ray_cast(center,radial,.14)[0]
                if hit is None:
                    raise ValueError('袖口没有找到对应手腕皮肤')
                a=math.atan2(radial.dot(up),radial.dot(cross))
                ease=.0065+.004*(math.sin(t*math.pi)**.5)*(1+.7*math.sin(10*a+t*1.4))
                ease+=.0024*math.exp(-((t-.82)/.035)**2)+.0012*math.exp(-((t-.98)/.03)**2)
                gather=t*t*(3-2*t)
                radius=(base-elbow-axis*(l*length)).length*(1-gather)+((hit-center).length+ease)*gather
                v=bm.verts.new(center+radial*radius)
                row={k:w*(1-gather) for k,w in start_weights[i].items()}
                for k,w in project(hit).items():
                    row[k]=row.get(k,0)+gather*w
                for k,w in normalized(row).items():
                    group=coat.vertex_groups.get(k) or coat.vertex_groups.new(name=k)
                    v[weights][group.index]=w
                current.append(v)
            for i,j in pairs:
                face=bm.faces.new((previous[i],previous[j],current[j],current[i]))
                face.smooth=True
                face.material_index=2 if t>.78 else 0
                angles=[]
                for loop in face.loops:
                    delta=loop.vert.co-elbow
                    angles.append((math.atan2(delta.dot(up),delta.dot(cross))/math.tau)%1)
                for loop,a in zip(face.loops,angles):
                    if max(angles)-min(angles)>.5 and a<.5:
                        a+=1
                    loop[uv].uv=(a*11,(loop.vert.co-elbow).dot(axis)/.024)
            previous=current
    bm.to_mesh(coat.data)
    bm.free()
    coat.data.update()


def build_costume(c,rig):
    coat=c.objects['守脉袍_交领上衣']
    indigo=dyed_cloth(coat.data.materials[0],'旧靛青',(.024,.053,.072),311)
    shade=dyed_cloth(coat.data.materials[1],'退色蓝灰',(.064,.092,.102),315)
    flax=dyed_cloth(coat.data.materials[1],'栗壳麻褐',(.161,.103,.057),190)
    twine=dyed_cloth(coat.data.materials[1],'原麻线',(.378,.290,.175),114)
    for obj in c.objects:
        if obj.type!='MESH' or not obj.name.startswith(('守脉袍_','神将袍_','训练内衫与长裤_')):
            continue
        for i,mat in enumerate(obj.data.materials):
            if mat.name.endswith('月白绢'):
                obj.data.materials[i]=indigo if obj==coat else twine
            if mat.name.endswith('墨青内衫'):
                obj.data.materials[i]=shade if obj==coat else indigo
            if mat.name.endswith(('青黛绫','鞣革')):
                obj.data.materials[i]=flax
            if mat.name.endswith(('鎏金边','旧铜甲')):
                obj.data.materials[i]=twine if '缉线' in obj.name else shade
    trousers=next(o for o in c.objects if o.name.startswith('训练内衫与长裤_'))
    for v in trousers.data.vertices:
        x,y,z=v.co
        if not .29<z<.97:
            continue
        fullness=math.sin(math.pi*(z-.29)/.68)**.85*min(1,abs(x)/.082)
        ease=.025+.0038*math.sin(z*63+abs(x)*18)+.002*math.sin(z*106-y*8)
        v.co.x+=v.normal.x*fullness*ease
        v.co.y+=v.normal.y*fullness*ease
        # 后裆沿中缝留出坐围，双腿分开时不把裆缝拉进皮肤。
        v.co.y+=.024*math.exp(-(x/.036)**2-((z-.921)/.047)**2)*min(1,max(0,(y-.025)/.04))
        v.co.z-=.010*math.exp(-(x/.041)**2-((z-.855)/.040)**2)
    gather_sleeves(c,rig,coat,shade,flax)
    coat.data.calc_loop_triangles()
    rows=[{coat.vertex_groups[g.group].name:g.weight for g in v.groups} for v in coat.data.vertices]
    project,tree=surface_projector(coat,rows,[tuple(t.vertices) for t in coat.data.loop_triangles])
    stitches=Surface()

    def shell(origin,d,extra):
        p,n,_,_=tree.ray_cast(origin,d,.7)
        if p is None:
            raise ValueError('裁片射线越过衣面 '+str(tuple(origin))+' '+str(tuple(d)))
        if n.dot(d)>0:
            n=-n
        return p+n*extra,n,project(p)

    def front(x,z,h):
        return shell((x,-.48,z),(0,1,0),h)

    def sew(sampler,line,count,rad):
        for i in range(count):
            samples=[sampler(*line((i+f)/count)) for f in (.12,.47,.83)]
            stroke(stitches,[p+n*(.0018+(.0005 if k==1 else 0)) for k,(p,n,w) in enumerate(samples)],rad,lambda k:samples[k][2],5)

    # 胸腹的斜襟和菱格补缀沿实际衣褶裁成，袖肘补布随原肩肘权重弯折。
    def lapel(t,u):
        return front(-.051+.173*t+.016*math.sin(math.pi*t)+.013*u,1.536-.522*t+.004*u,.0022)
    lined_panel('斜襟包边',c,rig,shade,lapel,49,7,.0015)
    sew(lapel,lambda t:(t,-.75),36,.0007)
    for label,cx,cz,width,height,slant in [('左襟补布',-.086,1.093,.039,.047,-.012),('旧肘补布',-.341,1.286,.040,.035,.021),('胸袋贴布',-.112,1.345,.031,.042,-.003)]:
        def patch(t,u):
            edge=1-.14*abs(u)**4*abs(2*t-1)**4
            x=cx+width*u+slant*(t-.5)*2+.0012*math.sin(9*t)
            z=cz+height*(2*t-1)*edge+.003*u+.001*math.sin(5*u)
            pocket=.0048*t**3*(1-u*u) if label=='胸袋贴布' else 0
            return front(x,z-pocket*.56,.0027+pocket+.0006*math.cos(u*math.pi)*math.sin(t*math.pi))
        lined_panel(label,c,rig,flax if label=='左襟补布' else shade,patch,15,13,.0012)
        for side in (-.88,.88):
            sew(patch,lambda t:(.055+.89*t,side),10,.00075)
        for t0 in ((.075,) if label=='胸袋贴布' else (.075,.925)):
            sew(patch,lambda t:(t0,1.78*t-.89),10,.00075)
        if label!='胸袋贴布':
            for k in range(4):
                sew(patch,lambda t:(.19+k*.13+.07*t,-.64+1.28*t),5,.00075)
    for sign,side in [(1,'左'),(-1,'右')]:
        def upper(t,u):
            a=math.radians(-35+221*t)
            d=Vector((0,-math.cos(a),math.sin(a)))
            v=min(1,max(0,t/.46))
            x=sign*(.009+.104*v*v*(3-2*v)-.049*max(0,(t-.70)/.30)+u*(.010+.010*math.sin(math.pi*t)))
            p,n,w=shell(Vector((x,-.012,1.365))+d*.41,-d,.0038)
            lift=.0012*(1+math.cos(math.pi*u*2))*(.3+.7*math.sin(math.pi*t))+.047*max(0,(t-.84)/.16)**2
            lift+=.003*math.exp(-((t-.326)/.042)**2-((u-.5)/.65)**2)
            tuck=max(0,(t-.82)/.18)**2 if sign<0 else 0
            return p+n*lift+Vector((.014,.009,-.004))*tuck,n,w
        lined_panel('包袱过肩布角'+side,c,rig,flax,upper,81,9,.0016)
        sew(upper,lambda t:(t,.70),35,.00065)

        def lower(t,u):
            a=.06+2.57*t
            d=Vector((sign*math.sin(a),-math.cos(a),0))
            z=1.262-.110*math.sin(t*math.pi/2)+u*(.009+.008*math.sin(t*math.pi))
            p,n,_,_=tree.ray_cast((0,-.014,z),d,.30)
            if p is None:
                raise ValueError('包袱腰布角穿过衣口')
            if n.dot(d)<0:
                n=-n
            h=.004+.0012*math.cos(2*math.pi*u)+.025*max(0,(t-.88)/.12)**2
            tuck=max(0,(t-.86)/.14)**2 if sign<0 else 0
            return p+n*h+Vector((.004,.007,0))*tuck,n,project(p)
        lined_panel('包袱腰布角'+side,c,rig,flax,lower,65,7,.0016)

    def back(x,z):
        p,_,w=shell((x,.46,z),(0,-1,0),0)
        return p,w

    # 石青补片拼成上窄下宽的裹布，背面贴着实际背脊，袋口皱量收进绳下再翻出。
    profile=[(1.128,.024,.033),(1.131,.056,.067),(1.141,.090,.102),(1.163,.114,.131),(1.20,.134,.154),
             (1.245,.139,.164),(1.284,.136,.161),(1.322,.124,.146),(1.351,.098,.124),(1.375,.065,.093),
             (1.388,.038,.062),(1.393,.031,.052),(1.401,.039,.060),(1.415,.042,.060),(1.426,.032,.045)]
    def sack(j,a):
        h=int(j)
        frac=j-h
        z,rx,ry=[(1-frac)*axis+frac*other for axis,other in zip(profile[h],profile[min(h+1,len(profile)-1)])]
        t=j/(len(profile)-1)
        gather=.014+.042*max(0,2*t-1)+.043*(1-t)**3
        wave=gather*(math.cos(9*a+t*2)+.48*math.sin(5*a-t*3))
        x=.006+.008*math.sin(t*math.pi)+rx*math.cos(a)*(1+wave)
        z+=.012*max(0,(t-.73)/.27)**2*(math.cos(4*a+.2)+.23*math.sin(7*a))+.0022*math.sin(3*a)*math.sin(t*math.pi)
        p,w=back(x,z)
        cy=.011+.016*t+.045*max(0,2*t-1)**2
        face=.5+.5*math.sin(a)
        pleat=min(1,max(0,(t-.10)/.4))*min(1,max(0,(1-t)/.27))
        phase=7*a+1.6*t+.9*math.sin(a-3*t)
        fold=(.0035*math.cos(phase)-.016*math.exp(-((math.sin(phase/2))/.29)**2))*pleat*face
        return Vector((x,p.y+cy+ry*face*(1+wave)+fold,z)),w
    bag=Surface()
    segments=96
    stations=(len(profile)-1)*3+1
    for j in range(stations):
        for i in range(segments):
            a=math.tau*i/segments
            p,w=sack(j/3,a)
            bag.vertex(p,w,(i/segments*9,j/(stations-1)*7))
    for j in range(stations-1):
        for i in range(segments):
            k=j*segments+i
            q=j*segments+(i+1)%segments
            bag.faces.append((k,q,q+segments,k+segments))
    for j in (0,stations-1):
        center=sum((Vector(p) for p in bag.vertices[j*segments:(j+1)*segments]),Vector())/segments
        center.z+=-.002 if j==0 else -.013
        tip=bag.vertex(center,back(center.x,center.z)[1],(.5,.5))
        for i in range(segments):
            bag.faces.append((tip,j*segments+i,j*segments+(i+1)%segments))
    obj=finish(bag,'拼布扎口包袱',c,flax,rig)
    obj.data.materials.append(shade)
    obj.data.materials.append(indigo)
    for face in obj.data.polygons[:(stations-1)*segments]:
        j,i=divmod(face.index,segments)
        face.material_index=1 if 9<=j<30 and 11<=i<=28 else 2 if j in (4,5,33) else 0
    for index in (11,29):
        for j in range(3,10):
            a=index/segments*math.tau
            p,w=sack(j,a)
            q,v=sack(j+1,a)
            for k in range(3):
                f=(k+.12)/3
                g=(k+.83)/3
                offset=Vector((.0013*math.cos(a),.0018*math.sin(a),0))
                stroke(stitches,[p.lerp(q,f)+offset,p.lerp(q,g)+offset],.00085,lambda t:w if t==0 else v,5)
    # 补袋上的田垄纹用短长针纳成，跟随袋身折面，而非单贴一张平纹。
    for base in (4.1,4.9,5.7):
        for k in range(12):
            f,g=(k+.10)/12,(k+.74)/12
            samples=[]
            for t in (f,.5*(f+g),g):
                a=.87+.90*t
                p,w=sack(base+.8*math.sin(t*math.pi)+.42*t,a)
                samples.append((p+Vector((.0015*math.cos(a),.0015*math.sin(a),0)),w))
            stroke(stitches,[p for p,w in samples],.0008,lambda k:samples[k][1],5)
    cord=Surface()
    for j in (10,11):
        samples=[sack(j,i/96*math.tau) for i in range(97)]
        stroke(cord,[p for p,w in samples],.0031,lambda k:samples[k][1],7)
    for sign in (-1,1):
        p,w=sack(11,math.pi*.5)
        knots=[p+Vector((sign*x,y,z)) for x,y,z in [(0,.002,0),(.010,.010,-.003),(.018,.010,.010),(.011,.003,.018),(.004,0,.009),(0,.011,0),(.012,.015,-.018),(.018,.012,-.038),(.026,.004,-.051)]]
        stroke(cord,knots,.0028,lambda k:w,8)
    finish(cord,'包袱束口麻绳',c,twine,rig)
    frog=Surface()
    for z in (1.260,1.265,1.270):
        samples=[front(x,z+.004*math.sin((x+.024)/.048*math.pi),.0095) for x in np.linspace(-.021,.022,12)]
        stroke(frog,[p for p,n,w in samples],.0035,lambda k:samples[k][2],7)
    for sign in (-1,1):
        def tail(t,u):
            x=sign*(.009+.016*math.sin(math.pi*t)+.021*t+.007*(1-.65*t)*u)
            p,n,w=front(x,1.264-.046*t+.004*t*u,.010+.005*math.sin(math.pi*t))
            return p,n,w
        lined_panel('胸结垂头'+('左' if sign>0 else '右'),c,rig,flax,tail,13,5,.0013)
    for z in (1.43,1.375,1.17):
        t=(1.536-z)/.522
        x=-.051+.173*t+.016*math.sin(math.pi*t)
        for s in (-1,1):
            pts=[front(x+s*dx,z+dz,.0057) for dx,dz in [(0,0),(.007,.005),(.014,.006),(.020,.002),(.018,-.003),(.008,-.003),(0,0)]]
            stroke(frog,[p for p,n,w in pts],.0019,lambda k:pts[k][2],6)
    finish(frog,'布结与盘扣',c,twine,rig)
    finish(stitches,'补片与背带纳缝',c,twine,rig)
    finish_weave(c)

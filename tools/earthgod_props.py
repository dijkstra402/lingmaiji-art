"""行脚土地的曲木杖、绳缚葫芦和旧布小帽。"""
import math

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

from geometry import Surface,collection,stroke,tube,vertical_profile
from earthgod_costume import fit_weave_pitch


def prop_materials():
    mats={}
    size=256
    y,x=np.mgrid[:size,:size]/size
    rng=np.random.default_rng(619)
    for key,label,color,rough,metal in [
        ('wood','行脚_山枣木',(.16,.075,.027),.59,0),
        ('gourd','行脚_晒干葫芦',(.40,.198,.062),.47,0),
        ('cord','行脚_麻绳',(.28,.204,.11),.91,0),
        ('copper','行脚_磨旧黄铜',(.27,.15,.045),.45,.72),
        ('cap','行脚_烟褐粗毡',(.073,.051,.035),.9,0)]:
        mat=bpy.data.materials.new(label)
        mat.use_nodes=True
        mat.diffuse_color=(*color,1)
        shader=mat.node_tree.nodes.get('Principled BSDF')
        shader.inputs['Base Color'].default_value=(*color,1)
        shader.inputs['Roughness'].default_value=rough
        shader.inputs['Metallic'].default_value=metal
        phase=x*math.tau*69+1.25*np.sin(math.tau*y*2)+.35*np.sin(math.tau*y*5)
        height=.021*np.sin(phase)+.012*np.sin(phase*2.18)+rng.normal(0,.006,x.shape)
        grain=.05*np.sin(phase)+.027*np.cos(math.tau*(x*7+y))+.010*rng.normal(size=x.shape)
        if key=='cap':
            height=.03*np.sin(math.tau*x*92)*np.cos(math.tau*y*91)
            grain=.037*rng.normal(size=x.shape)
        if key in ['wood','gourd','cap']:
            for normal in (False,True):
                rgba=np.ones((size,size,4),dtype=np.float32)
                if normal:
                    vectors=np.stack((np.roll(height,1,axis=1)-np.roll(height,-1,axis=1),np.roll(height,1,axis=0)-np.roll(height,-1,axis=0),np.ones_like(x)),axis=2)
                    rgba[:,:,:3]=vectors/np.linalg.norm(vectors,axis=2)[:,:,None]*.5+.5
                if not normal:
                    rgba[:,:,:3]=np.clip(np.array(color)**(1/2.2)*(1+grain[:,:,None]),0,1)
                image=bpy.data.images.new(label+('_切线法线' if normal else '_底色'),size,size,alpha=False)
                image.colorspace_settings.name='Non-Color' if normal else 'sRGB'
                image.pixels.foreach_set(rgba.ravel())
                image.pack()
                texture=mat.node_tree.nodes.new('ShaderNodeTexImage')
                texture.image=image
                if normal:
                    node=mat.node_tree.nodes.new('ShaderNodeNormalMap')
                    node.inputs['Strength'].default_value=.5
                    mat.node_tree.links.new(texture.outputs['Color'],node.inputs['Color'])
                    mat.node_tree.links.new(node.outputs['Normal'],shader.inputs['Normal'])
                if not normal:
                    mat.node_tree.links.new(texture.outputs['Color'],shader.inputs['Base Color'])
        mats[key]=mat
    return mats


def make_staff(parent,mats):
    c=collection('WPN_ST_TD01',parent)
    c['名称']='山枣曲木杖'
    c['原点']='握区上缘，主杆朝正Z，柄芯半径九至十毫米'
    # 握区沿用已实测的手指夹持截面，天然弯曲从握区以外开始。
    surface=Surface()
    count=112
    for j in range(count+1):
        t=j/count
        z=-1.025+1.75*t
        grip=-.148<=z<=-.010
        envelope=max(0,min(1,(abs(z+.079)-.080)/.10))
        cx=envelope*(.008*math.sin(z*6.8)+.004*math.cos(z*12))
        cy=envelope*(.007*math.sin(z*5.1)+.003*math.sin(z*14))
        radius=.0095 if grip else .0105+.0022*math.sin(z*3+.8)+.0012*math.sin(z*8)
        top=max(0,(z-.60)/.125)
        radius+=.012*math.sin(top*math.pi/2)**2 if top>0 else 0
        for i in range(64):
            a=math.tau*i/64
            bark=0 if grip else .00032*math.sin(a*7+z*24)+.00018*math.sin(a*17-z*7)
            r=radius+bark
            surface.vertex((cx+r*math.cos(a),cy+r*math.sin(a),z),{},(i/64,t*4))
    surface.faces=[(j*64+i,j*64+(i+1)%64,(j+1)*64+(i+1)%64,(j+1)*64+i) for j in range(count) for i in range(64)]
    surface.faces.extend([tuple(reversed(range(64))),tuple(count*64+i for i in range(64))])
    obj=surface.build('山枣杖_连续曲木',c,mats['wood'])
    # 弯曲的头端以低曲率肉质木瘤收尾，避免平切圆柱。
    for v in obj.data.vertices:
        if v.co.z>.68:
            v.co.z-=.012*((v.co.z-.68)/.045)**3
    for z in [-1.024,-1.006,.012,.030]:
        vertical_profile('山枣杖_旧铜护箍',[(z,.0114,.0114,0,0),(z+.002,.0121,.0121,0,0),(z+.012,.0121,.0121,0,0),(z+.014,.0114,.0114,0,0)],mats['copper'],c,segments=40)
    wrap=Surface()
    for start,turns,radius in [(.052,11,.0115),(-.194,7,.0114)]:
        pts=[(radius*math.cos(i*math.tau/20),radius*math.sin(i*math.tau/20),start+.00225*i/20) for i in range(turns*20+1)]
        stroke(wrap,pts,.00130,lambda j:{},6)
    wrap.build('山枣杖_握区止滑麻缠',c,mats['cord'])
    for obj in c.objects:
        obj['资源标识']=c.name
        obj['部位']='武器'
    return c


def make_travel_props(c,rig,mats):
    center=Vector((.245,.075,1.075))
    rows=[
        (-.102,.002),(-.099,.015),(-.091,.027),(-.075,.035),(-.055,.037),
        (-.035,.033),(-.019,.024),(-.011,.017),(-.002,.015),(.006,.021),
        (.017,.029),(.032,.032),(.047,.027),(.059,.018),(.066,.010),
        (.074,.008),(.080,.008),(.084,.009),(.086,.008)]
    gourd=vertical_profile('行脚物_绳缚葫芦',[(center.z+z,r,r,center.x,center.y) for z,r in rows],mats['gourd'],c,rig,lambda j,a:{'spine03':1},segments=64)
    smooth=gourd.modifiers.new('葫芦自然转折','SUBSURF')
    smooth.levels=2
    for v in gourd.data.vertices:
        a=math.atan2(v.co.y-center.y,v.co.x-center.x)
        v.co.x+=.0006*math.sin(a*5)*(1-abs(v.co.z-center.z)/.106)
    vertical_profile('行脚物_葫芦木塞',[(center.z+.080,.0069,.0069,center.x,center.y),(center.z+.086,.0085,.0085,center.x,center.y),(center.z+.095,.0095,.0095,center.x,center.y),(center.z+.098,.0087,.0087,center.x,center.y)],mats['wood'],c,rig,lambda j,a:{'spine03':1},segments=32)
    ties=Surface()
    for z,r in [(-.012,.017),(.069,.011)]:
        for k in range(3):
            pts=[tuple(center+Vector((r*math.cos(a),r*math.sin(a),z+k*.002))) for a in np.linspace(0,math.tau,97)]
            stroke(ties,pts,.00125,lambda j:{'spine03':1},6)
    for a in [0,math.pi/2,math.pi,math.pi*1.5]:
        pts=[tuple(center+Vector(((r+.0016)*math.cos(a),(r+.0016)*math.sin(a),z))) for z,r in rows[:9]]
        stroke(ties,pts,.0014,lambda j:{'spine03':1},7)
    tube('行脚物_系绳挂耳',[(.15575,.02395,1.18123),(.190,.041,1.162),(.224,.059,1.149),(.245,.074,1.146)], [.0015]*4,mats['cord'],c,rig,lambda j,a:({'spine03':.6281,'spine02':.2661,'spine04':.0757,'spine01':.0301} if j==0 else {'spine03':.82,'spine02':.18} if j==1 else {'spine03':1}),segments=8)
    ties.build('行脚物_葫芦盘绳',c,mats['cord'],rig)
    # 布帽依头骨真实截面置顶，帽沿压在实心底发上，不覆盖耳朵和眉毛。
    head=next(o for o in c.objects if o.name.startswith('连续人体_'))
    coords=[v.co.copy() for v in head.data.vertices if v.co.z>1.75]
    center_y=(min(p.y for p in coords)+max(p.y for p in coords))/2
    top=max(p.z for p in coords)
    rows=[]
    for j in range(33):
        a=math.pi/2*(j/33)
        rx=.0835*math.cos(a)
        ry=.097*math.cos(a)
        rows.append((top-.055+.070*math.sin(a),rx,ry,0,center_y))
    evaluated=head.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh=evaluated.to_mesh()
    mesh.calc_loop_triangles()
    skull=BVHTree.FromPolygons([v.co for v in mesh.vertices],[tuple(t.vertices) for t in mesh.loop_triangles],all_triangles=True)
    evaluated.to_mesh_clear()

    def fit_cap(point,clearance=.0048):
        origin=Vector((0,center_y,point.z))
        outward=(point-origin).normalized()
        hit,_,_,distance=skull.ray_cast(origin,outward,.2)
        if hit is not None:
            point=origin+outward*max((point-origin).length,distance+clearance)
        return point

    cap=vertical_profile('行脚物_旧布小帽',rows,mats['cap'],c,rig,lambda j,a:{'head':1},segments=96)
    for v in cap.data.vertices:
        v.co=fit_cap(v.co)
    cap.data.update()
    opening=bmesh.new()
    opening.from_mesh(cap.data)
    bmesh.ops.delete(opening,geom=[face for face in opening.faces if len(face.verts)==96 and face.normal.z<-.9],context='FACES_ONLY')
    opening.to_mesh(cap.data)
    opening.free()
    # 六瓣帽片沿经线分岛，经向坐标按实物表面的累计弧长计算。
    points=np.array([v.co[:] for v in cap.data.vertices]).reshape(33,96,3)
    meridians=np.zeros((33,96))
    meridians[:-1]=np.cumsum(np.linalg.norm(np.diff(points,axis=0),axis=2)[::-1],axis=0)[::-1]
    uv=cap.data.uv_layers.active.data
    for face in cap.data.polygons:
        columns=[cap.data.loops[i].vertex_index%96 for i in face.loop_indices]
        sector=(95 if 0 in columns and 95 in columns else min(columns))//16
        angle=(sector+.5)*math.tau/6
        for index in face.loop_indices:
            vertex=cap.data.loops[index].vertex_index
            point=cap.data.vertices[vertex].co
            if face.loop_total>4:
                uv[index].uv=(point.x+2,point.y-center_y)
                continue
            uv[index].uv=(-point.x*math.sin(angle)+(point.y-center_y)*math.cos(angle)+sector*.25,meridians[vertex//96,vertex%96])
    fit_weave_pitch(cap,(92,91),(.55,.60))
    cap['裁片']='六瓣经向分岛'
    thickness=cap.modifiers.new('布帽双层厚度','SOLIDIFY')
    thickness.thickness=.0018
    thickness.offset=-1
    stitching=Surface()
    for k in range(6):
        a=k*math.tau/6
        pts=[]
        for j in range(25):
            phi=j/26*math.pi/2
            p=Vector((.0842*math.cos(phi)*math.cos(a),(center_y+.0977*math.cos(phi)*math.sin(a)),top-.055+.0707*math.sin(phi)))
            pts.append(fit_cap(p,.0056))
        stroke(stitching,pts,.00032,lambda j:{'head':1},5)
    stitching.build('行脚物_布帽六瓣缝',c,mats['cord'],rig)
    band=Surface()
    band.loft([((0,center_y,z),(.0843,0,0),(0,.0978,0)) for z in [top-.055,top-.046,top-.043]],lambda j,a:{'head':1},96,cap=False)
    obj=band.build('行脚物_帽口压边',c,mats['cap'],rig)
    for v in obj.data.vertices:
        v.co=fit_cap(v.co,.0055)
    points=np.array([v.co[:] for v in obj.data.vertices]).reshape(3,96,3)
    circumference=np.zeros((3,97))
    circumference[:,1:]=np.cumsum(np.linalg.norm(np.roll(points,-1,axis=1)-points,axis=2),axis=1)
    rise=np.zeros((3,96))
    rise[1:]=np.cumsum(np.linalg.norm(np.diff(points,axis=0),axis=2),axis=0)
    uv=obj.data.uv_layers.active.data
    for face in obj.data.polygons:
        columns=[obj.data.loops[i].vertex_index%96 for i in face.loop_indices]
        seam=0 in columns and 95 in columns
        for index in face.loop_indices:
            vertex=obj.data.loops[index].vertex_index
            row,column=divmod(vertex,96)
            uv[index].uv=(circumference[1,96 if seam and column==0 else column],rise[row,column])
    fit_weave_pitch(obj,(92,91),(.55,.60))
    obj['裁片']='帽口环向实长展开'
    thick=obj.modifiers.new('帽沿厚度','SOLIDIFY')
    thick.thickness=.0012
    thick.offset=0
    for obj in c.objects:
        if obj.name.startswith('行脚物_'):
            obj['部位']='行旅配件'

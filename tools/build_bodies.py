"""制作四体型连续人体、训练服、骨骼与基础动作资产。"""
import json
import math
import sys
from pathlib import Path

import bpy
import bmesh
import numpy as np
from mathutils import Quaternion,Vector

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from build_library import camera,instance,light,scene_settings
from geometry import Surface,box,collection,ribbon,tube,vertical_profile
from human_topology import bind_surface,load_data,make_body
from materials import create_materials

PROFILES=[('BODY_AdultMale','成男','male',1,1.82),('BODY_AdultFemale','成女','female',1,1.70),
          ('BODY_YouthMale','少年','male',.55,1.58),('BODY_YouthFemale','少女','female',.55,1.55)]


def garments(c,rig,body,project,points,height,mats,sex):
    coords=np.array([v.co[:] for v in body.data.vertices])
    torso=[]
    for vertex in body.data.vertices:
        weight=sum(g.weight for g in vertex.groups if body.vertex_groups[g.group].name.startswith(('spine','root','pelvis','breast','neck')))
        if weight>.45:
            torso.append(vertex.index)
    s=height/1.82
    hips=points['root____head'].z
    neck=points['neck01____head'].z
    rows=[]
    for z in [hips-.04*s,hips+.08*s,points['spine03____head'].z,points['spine02____head'].z,
              points['spine01____head'].z,neck-.06*s,neck+.01*s]:
        section=coords[torso][abs(coords[torso,2]-z)<.018*s]
        rx=np.max(np.abs(section[:,0]))+.018*s
        low,high=np.min(section[:,1]),np.max(section[:,1])
        rows.append((z,rx,(high-low)/2+.018*s,0,(high+low)/2))
    color=mats['jade_cloth'] if sex=='male' else mats['ivory']
    original_rows=rows
    rows=[(z,*[float(np.interp(z,[r[0] for r in original_rows],[r[k] for r in original_rows])) for k in range(1,5)])
          for z in np.linspace(original_rows[0][0],original_rows[-1][0],18)]
    coat=vertical_profile('训练服_交领上衣',rows,color,c,rig,segments=64)
    for v in coat.data.vertices:
        theta=math.atan2(v.co.y-np.interp(v.co.z,[r[0] for r in rows],[r[4] for r in rows]),v.co.x)
        envelope=math.exp(-((v.co.z-hips-.18*s)/(.2*s))**2)
        v.co.y+=.0035*s*math.sin(theta*18+v.co.z*5)*envelope
    bind_surface(coat,project)
    z,rx,ry,cx,cy=rows[0]
    skirt=[(hips-.035*s,rx,ry,0,cy),(hips-.15*s,rx+.035*s,ry+.02*s,0,cy),
           (hips-(.34 if sex=='male' else .43)*s,rx+.065*s,ry+.05*s,0,cy)]
    for side in [-1,1]:
        start,end=(-math.pi/2+.07,math.pi/2-.07) if side==1 else (math.pi/2+.07,3*math.pi/2-.07)
        panel_rows=[(z,*[float(np.interp(z,[r[0] for r in reversed(skirt)],[r[k] for r in reversed(skirt)])) for k in range(1,5)])
                    for z in np.linspace(skirt[0][0],skirt[-1][0],12)]
        panel=vertical_profile('训练服_开衩袍片',panel_rows,color,c,rig,segments=48,start=start,end=end)
        for v in panel.data.vertices:
            cy=panel_rows[0][4]
            theta=math.atan2(v.co.y-cy,v.co.x)
            if theta<start:
                theta+=math.tau
            taper=math.sin(math.pi*(theta-start)/(end-start))**2
            depth=(skirt[0][0]-v.co.z)/(skirt[0][0]-skirt[-1][0])
            fold=.007*s*math.sin(theta*14+depth*.8)*(.2+.8*depth)*taper
            v.co.x+=math.cos(theta)*fold
            v.co.y+=math.sin(theta)*fold
        bind_surface(panel,project)
        for a in [start,end]:
            edge=tube('训练服_袍边',[(r*math.cos(a),cy+ry*math.sin(a)-.002,z) for z,r,ry,x,cy in skirt],
                      [.0028*s]*3,mats['gold'],c,rig,segments=8)
            bind_surface(edge,project)
    for side in ['L','R']:
        shoulder=points['upperarm01.'+side+'____head']
        elbow=points['lowerarm01.'+side+'____head']
        wrist=points['wrist.'+side+'____head']
        start=shoulder.copy()
        start.x*=.74
        start.z+=.008*s
        centers=[start.lerp(elbow,j/8) if j<=8 else elbow.lerp(wrist,(j-8)/7*.77) for j in range(16)]
        radii=[float(np.interp(j/15,[0,.25,.55,.8,1],[.078,.087,.079,.092,.098]))*s+
               .003*s*math.sin(j*2.4)*math.exp(-((j/15-.55)/.25)**2) for j in range(16)]
        sleeve=tube('训练服_宽袖.'+side,centers,radii,color,c,rig,segments=40)
        bind_surface(sleeve,project)
        edge=tube('训练服_袖缘.'+side,[centers[-2].lerp(centers[-1],.7),centers[-1]],[.100*s,.101*s],mats['ivory'],c,rig,segments=32)
        bind_surface(edge,project)
        foot=points['foot.'+side+'____head']
        foot_vertices=[v.co for v in body.data.vertices if sum(g.weight for g in v.groups if body.vertex_groups[g.group].name.startswith(('foot.'+side,'toe')) and body.vertex_groups[g.group].name.endswith(side))>.5]
        front,back=min(v.y for v in foot_vertices),max(v.y for v in foot_vertices)
        bootrows=[(0,.060*s,(back-front)/2+.012*s,foot.x,(front+back)/2),
                  (.055*s,.063*s,(back-front)/2+.015*s,foot.x,(front+back)/2),
                  (.105*s,.051*s,.075*s,foot.x,foot.y),(.18*s,.047*s,.05*s,foot.x,foot.y),
                  (.29*s,.062*s,.060*s,foot.x,foot.y)]
        boot=vertical_profile('训练服_云履.'+side,bootrows,mats['leather'],c,rig,segments=32)
        bind_surface(boot,project)
    beltrows=[(z,float(np.interp(z,[r[0] for r in rows],[r[1] for r in rows]))+.004*s,
               float(np.interp(z,[r[0] for r in rows],[r[2] for r in rows]))+.005*s,
               0,float(np.interp(z,[r[0] for r in rows],[r[4] for r in rows])))
              for z in [hips+.04*s,hips+.10*s]]
    belt=vertical_profile('训练服_束腰',beltrows,mats['leather'],c,rig,segments=48)
    bind_surface(belt,project)
    def front(z,fraction):
        rx=np.interp(z,[r[0] for r in rows],[r[1] for r in rows])
        ry=np.interp(z,[r[0] for r in rows],[r[2] for r in rows])
        cy=np.interp(z,[r[0] for r in rows],[r[4] for r in rows])
        return (rx*fraction,cy-ry*math.sqrt(1-fraction*fraction)-.006*s,z)
    lapel_surface=Surface()
    trim=[]
    for j in range(25):
        z=(neck-.06*s)*(1-j/24)+(hips+.09*s)*j/24
        fraction=.6-1.2*j/24
        rx=np.interp(z,[r[0] for r in rows],[r[1] for r in rows])
        for k in range(5):
            point=front(z,fraction+(k-2)*.010*s/rx)
            lapel_surface.vertex(point,project(point),(k/4,j/24))
            if k==4:
                trim.append((point[0],point[1]-.002*s,point[2]))
    lapel_surface.faces=[(j*5+k,j*5+k+1,(j+1)*5+k+1,(j+1)*5+k) for j in range(24) for k in range(4)]
    lapel=lapel_surface.build('训练服_交领',c,mats['ivory'] if sex=='male' else mats['jade_cloth'],rig)
    bind_surface(lapel,project)
    edge=tube('训练服_领缘',trim,[.0016*s]*len(trim),mats['gold'],c,rig,segments=8)
    bind_surface(edge,project)
    buckle=box('训练服_玉扣',front(hips+.07*s,0),(.045*s,.018*s,.034*s),mats['jade'],c,.008*s,rig)
    bind_surface(buckle,project)
    under=next(o for o in c.objects if o.name.startswith('训练内衫与长裤_'))
    shoulder_z=points['upperarm01.L____head'].z
    shoulder_x=abs(points['upperarm01.L____head'].x)
    patches=[p for p in under.data.polygons if any(under.data.vertices[i].co.z>shoulder_z-.17*s and abs(under.data.vertices[i].co.x)<shoulder_x*1.7 for i in p.vertices)]
    indices=sorted({i for polygon in patches for i in polygon.vertices})
    remap={index:local for local,index in enumerate(indices)}
    uv={loop.vertex_index:under.data.uv_layers.active.data[loop.index].uv for loop in under.data.loops}
    surface=Surface()
    for index in indices:
        vertex=under.data.vertices[index]
        point=vertex.co+vertex.normal*.004*s
        surface.vertex(point,project(point),uv[index])
    surface.faces=[tuple(remap[i] for i in polygon.vertices) for polygon in patches]
    yoke=surface.build('训练服_肩部裁片',c,color,rig)
    bm=bmesh.new()
    bm.from_mesh(yoke.data)
    for point,normal in [((0,0,shoulder_z-.11*s),(0,0,1)),
                         ((shoulder_x*1.4,0,0),(-1,0,0)),((-shoulder_x*1.4,0,0),(1,0,0))]:
        bmesh.ops.bisect_plane(bm,geom=[*bm.verts,*bm.edges,*bm.faces],plane_co=point,plane_no=normal,clear_inner=True,dist=.00001)
    hem_edges=[(edge.verts[0].co.copy(),edge.verts[1].co.copy()) for edge in bm.edges if len(edge.link_faces)==1 and all(abs(v.co.z-(shoulder_z-.11*s))<.0001 for v in edge.verts)]
    bm.to_mesh(yoke.data)
    bm.free()
    yoke.vertex_groups.clear()
    bind_surface(yoke,project)
    seam=Surface()
    for a,b in hem_edges:
        tangent=(b-a).normalized()
        u=tangent.cross(Vector((0,0,1))).normalized()*.0018*s
        v=tangent.cross(u).normalized()*.0018*s
        seam.loft([(a,u,v),(b,u,v)],lambda j,angle:project(a if j==0 else b),8)
    seam.build('训练服_肩部压线',c,mats['gold'],rig)
    hem=skirt[-1][0]
    for obj in [body,under]:
        visible=[]
        for vertex in obj.data.vertices:
            groups=[obj.vertex_groups[g.group].name for g in vertex.groups if g.weight>.3]
            hand=any(name.startswith(('wrist','metacarpal','finger')) for name in groups)
            lower_arm=any(name.startswith('lowerarm02') for name in groups)
            head=vertex.co.z>neck+.012*s
            legs=vertex.co.z>.285*s and (vertex.co.z<hem+.015*s or (abs(vertex.co.x)<.028*s and vertex.co.z<hips-.04*s))
            keep=head or hand if obj==body else head or lower_arm or hand or legs
            if keep:
                visible.append(vertex.index)
        group=obj.vertex_groups.new(name='服装可见区域')
        group.add(visible,1,'REPLACE')
        mask=obj.modifiers.new('服装遮挡裁切','MASK')
        mask.vertex_group=group.name
        mask.use_smooth=True
        obj['编辑说明']='关闭服装遮挡裁切修改器可编辑完整原始人体或内衫，裁切组不参与蒙皮。'
    for obj in c.objects:
        if obj.name.startswith(('训练服_交领','训练服_开衩袍片','训练服_肩部裁片')):
            thickness=obj.modifiers.new('布料厚度','SOLIDIFY')
            thickness.thickness=.0015*s
            thickness.offset=0


def rotate_world(rig,name,axis,angle):
    b=rig.pose.bones[name]
    rest=b.bone.matrix_local.to_quaternion()
    b.rotation_mode='QUATERNION'
    b.rotation_quaternion=b.rotation_quaternion@(rest.inverted()@Quaternion(Vector(axis),angle)@rest)


def actions(rig):
    labels=['站立','行走','奔跑','挥剑','受击','倒地','关节检查','握拳']
    for label in labels:
        rig.animation_data_clear()
        keyed={'upperarm01.L','upperarm01.R','lowerarm01.L','lowerarm01.R','spine02'}
        if label in ['行走','奔跑']:
            keyed.update({'upperleg01.L','upperleg01.R','lowerleg01.L','lowerleg01.R'})
        if label=='受击':
            keyed.add('head')
        if label=='倒地':
            keyed.update({'root_motion','lowerleg01.L','lowerleg01.R','foot.L','foot.R'})
        if label=='关节检查':
            keyed.update({'lowerleg01.L','jaw','head'})
        if label=='握拳':
            keyed.update(f'finger{i}-{j}.{side}' for i in range(1,6) for j in range(1,4) for side in ['L','R'])
        for bone in rig.pose.bones:
            bone.rotation_mode='QUATERNION'
            bone.rotation_quaternion=(1,0,0,0)
            bone.location=(0,0,0)
        for frame in range(1,26,1 if label=='倒地' else 3):
            phase=(frame-1)/24*math.tau
            for name in keyed:
                bone=rig.pose.bones[name]
                bone.rotation_quaternion=(1,0,0,0)
                bone.location=(0,0,0)
            for sign,side in [(1,'L'),(-1,'R')]:
                rotate_world(rig,'upperarm01.'+side,(0,1,0),sign*math.radians(18))
                rotate_world(rig,'lowerarm01.'+side,(1,0,0),-.1)
                if label in ['行走','奔跑']:
                    stride=math.sin(phase)*sign
                    strength=1 if label=='行走' else 1.6
                    rotate_world(rig,'upperleg01.'+side,(1,0,0),stride*.32*strength)
                    rotate_world(rig,'lowerleg01.'+side,(1,0,0),max(0,-stride)*.65*strength)
                    rotate_world(rig,'upperarm01.'+side,(1,0,0),-stride*.25*strength)
            rotate_world(rig,'spine02',(1,0,0),math.sin(phase)*.012)
            if label=='挥剑':
                strength=math.sin((frame-1)/24*math.pi)
                rotate_world(rig,'upperarm01.R',(0,1,0),-strength*1.7)
                rotate_world(rig,'lowerarm01.R',(1,0,0),-strength*.9)
                rotate_world(rig,'spine02',(0,0,1),strength*.35)
            if label=='受击':
                strength=math.sin((frame-1)/24*math.pi)
                rotate_world(rig,'spine02',(1,0,0),strength*-.25)
                rotate_world(rig,'head',(1,0,0),strength*.12)
            if label=='倒地':
                strength=min(1,(frame-1)/18)
                rotate_world(rig,'root_motion',(1,0,0),strength*math.pi/2)
                for side in ['L','R']:
                    rotate_world(rig,'lowerarm01.'+side,(1,0,0),strength*1.1)
                    rotate_world(rig,'lowerleg01.'+side,(1,0,0),strength*.5)
                    rotate_world(rig,'foot.'+side,(1,0,0),strength*.4)
                bpy.context.view_layer.update()
                graph=bpy.context.evaluated_depsgraph_get()
                lowest=0
                for obj in rig.children:
                    evaluated=obj.evaluated_get(graph)
                    mesh=evaluated.to_mesh()
                    lowest=min(lowest,min((obj.matrix_world@v.co).z for v in mesh.vertices))
                    evaluated.to_mesh_clear()
                rig.pose.bones['root_motion'].location=rig.data.bones['root_motion'].matrix_local.to_3x3().inverted()@Vector((0,0,-lowest))
            if label=='关节检查':
                strength=math.sin((frame-1)/24*math.pi)
                rotate_world(rig,'lowerleg01.L',(1,0,0),strength*math.radians(65))
                rotate_world(rig,'lowerarm01.L',(1,0,0),-strength*math.radians(65))
                rotate_world(rig,'jaw',(1,0,0),strength*.12)
                rotate_world(rig,'head',(0,0,1),strength*.2)
            if label=='握拳':
                strength=math.sin((frame-1)/24*math.pi)
                for side in ['L','R']:
                    for finger in range(1,6):
                        for joint in range(1,4):
                            name=f'finger{finger}-{joint}.{side}'
                            direction=rig.data.bones[name].tail_local-rig.data.bones[name].head_local
                            axis=direction.normalized().cross(Vector((0,-1,0))).normalized()
                            rotate_world(rig,name,axis,strength*.9)
            for name in sorted(set(rig.pose.bones.keys()) if frame in [1,25] else keyed):
                bone=rig.pose.bones[name]
                bone.keyframe_insert('rotation_quaternion',frame=frame,group=bone.name)
                if bone.name=='root_motion':
                    bone.keyframe_insert('location',frame=frame,group=bone.name)
        action=rig.animation_data.action
        action.name=rig.name+'_'+label
        action.use_fake_user=True
    rig.animation_data_clear()
    for b in rig.pose.bones:
        b.rotation_quaternion=(1,0,0,0)
        b.location=(0,0,0)
    return labels


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version=0
    main_scene=bpy.context.scene
    main_scene.name='四体型展示'
    scene_settings(main_scene)
    root=collection('四体型_资产库')
    mats=create_materials()
    skin=bpy.data.materials.new('连续人体_顶点绘色')
    skin.use_nodes=True
    color=skin.node_tree.nodes.new('ShaderNodeVertexColor')
    color.layer_name='面部艺术色'
    bsdf=skin.node_tree.nodes.get('Principled BSDF')
    skin.node_tree.links.new(color.outputs['Color'],bsdf.inputs['Base Color'])
    bsdf.inputs['Roughness'].default_value=.55
    bsdf.inputs['Subsurface Weight'].default_value=.055
    mats['human_skin']=skin
    data=load_data()
    cached=ROOT/'.cache/brown_eye.png'
    cached.parent.mkdir(exist_ok=True)
    cached.write_bytes(data[0]['brown_eye.png'])
    image=bpy.data.images.load(str(cached))
    image.pack()
    image.filepath='//brown_eye.png'
    eye=bpy.data.materials.new('棕色眼球_CC0')
    eye.use_nodes=True
    node=eye.node_tree.nodes.new('ShaderNodeTexImage')
    node.image=image
    bsdf=eye.node_tree.nodes.get('Principled BSDF')
    eye.node_tree.links.new(node.outputs['Color'],bsdf.inputs['Base Color'])
    eye.node_tree.links.new(node.outputs['Alpha'],bsdf.inputs['Alpha'])
    eye.surface_render_method='DITHERED'
    bsdf.inputs['Roughness'].default_value=.23
    mats['human_eye']=eye
    for key,color,roughness in [('eyebrow',(.030,.018,.012),.48),('nail',(.68,.44,.37),.28)]:
        mat=bpy.data.materials.new(key)
        mat.use_nodes=True
        shader=mat.node_tree.nodes.get('Principled BSDF')
        shader.inputs['Base Color'].default_value=(*color,1)
        shader.inputs['Roughness'].default_value=roughness
        mats[key]=mat
    bodies=[]
    manifest=[]
    for key,label,sex,young,height in PROFILES:
        print('正在制作'+label+'的连续人体与服装。',flush=True)
        c,rig,body,project,points,height=make_body(key,label,sex,young,height,mats,data,root)
        garments(c,rig,body,project,points,height,mats,sex)
        action_names=actions(rig)
        print(label+'的骨骼、权重与基础动作已生成。',flush=True)
        bodies.append((c,rig))
        manifest.append({'标识':key,'名称':label,'身体高度米':height,'骨骼数':len(rig.data.bones),
                         '连续人体顶点数':len(body.data.vertices),'动作':action_names,'状态':'待可视与变形验收'})
    display=collection('四体型_展示')
    box('展示地面',(0,0,-.06),(20,20,.1),mats['leather'],display,.01)
    for j,(c,rig) in enumerate(bodies):
        instance(c,((j-1.5)*1.4,0,0),target=display)
    camera('四体型相机',(3,-7.5,2.8),(0,0,1.03),52)
    light('四体型主光',(-3,-4,6),750,(1,.85,.72),4)
    light('四体型补光',(3,-3,3),220,(.75,.86,1),4)
    light('四体型轮廓光',(2,4,5),1000,(.5,.75,1),3)
    main_scene.view_layers[0].layer_collection.children[root.name].exclude=True
    for name,index in [('成男近景',0),('成女近景',1),('手部近景',0),('手背近景',0)]:
        scene=bpy.data.scenes.new(name)
        bpy.context.window.scene=scene
        scene_settings(scene)
        display=collection(name+'_展示')
        c,rig=bodies[index]
        instance(c,(0,0,0),target=display)
        light(name+'_主光',(-2,-3,4),480,(1,.86,.72),3)
        light(name+'_轮廓光',(2,3,4),700,(.6,.8,1),3)
        eye=rig.data.bones['eye.L'].head_local.lerp(rig.data.bones['eye.R'].head_local,.5)
        if name in ['手部近景','手背近景']:
            target=rig.data.bones['wrist.L'].tail_local
            camera(name+'_相机',target+Vector((.35,-.65 if name=='手部近景' else .65,.23)),target,68)
        if name not in ['手部近景','手背近景']:
            camera(name+'_相机',(eye.x+.4,eye.y-1.1,eye.z+.06),eye+Vector((0,0,.02)),76)
    for c,rig in bodies:
        scene=bpy.data.scenes.new('编辑'+c['名称'])
        bpy.context.window.scene=scene
        scene_settings(scene)
        scene.collection.children.link(c)
        camera(c['名称']+'_编辑相机',(2,-3,2.0),(0,0,1.0),52)
    bpy.context.window.scene=main_scene
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                area.spaces.active.region_3d.view_perspective='CAMERA'
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'assets/灵脉纪_四体型.blend'),compress=True)
    (ROOT/'catalogs/bodies.json').write_text(json.dumps({'体型':manifest,'源数据版本':'a8bc2d54ff0ac92e78ff71431b1023eda42bf482'},ensure_ascii=False,indent=2)+'\n')
    print('已生成四种体型的连续人体、训练服、面部与肢体骨骼，以及八种基础动作。')


if __name__=='__main__':
    main()

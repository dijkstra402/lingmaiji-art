"""回读祝融眼球与睑裂，实测虹膜尺度、逐帧闭眼和转眼复位。"""
import argparse
import json
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.geometry import barycentric_transform

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from build_bodies import rotate_world
from guardian_playback import lod_meshes,play_action
from runtime_emei import apply_surface_modifiers,disconnect_fbx_bones,restore_blink
from zhurong_face import refine_identity
from zhurong_eyes import refine_orbits

parser=argparse.ArgumentParser(description='祝融真实虹膜与眼睑检查')
parser.add_argument('--format',choices=['source','glb','fbx'],default='source')
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
report={'格式':args.format,'蒙皮检查':[]}


def check_lid_profile(tree,head):
    direction=(head.to_3x3()@Vector((0,1,0))).normalized()
    residual=0.
    reverse=0.
    z=np.linspace(1.699,1.714,61)
    parameter=(z-z[0])/(z[-1]-z[0])
    for sign in [-1,1]:
        for x in [.022,.026,.030,.034,.038,.042]:
            origins=[head@Vector((sign*x,-.35,float(height))) for height in z]
            hits=[tree.ray_cast(origin,direction,.6)[0] for origin in origins]
            assert all(hit is not None for hit in hits),'上睑断面缺失真实皮肤'
            depths=np.array([(hit-origin).dot(direction) for hit,origin in zip(hits,origins)])
            fit=np.polyval(np.polyfit(parameter,depths,3),parameter)
            residual=max(residual,float(np.max(abs(depths-fit))))
            reverse=max(reverse,float(np.max(np.diff(depths))))
    assert residual<.00035 and reverse<.000065,'闭眼上睑存在鼓包或反向褶皱：'+str((residual,reverse))
    return {'断面数':12,'每断面采样数':61,'最大曲面残差毫米':round(residual*1000,4),'每四分之一毫米最大反向起伏毫米':round(reverse*1000,4)}


def check_orbit_profile(tree,head):
    direction=(head.to_3x3()@Vector((0,1,0))).normalized()
    residual=0.
    z=np.linspace(1.675,1.691,65)
    parameter=(z-z[0])/(z[-1]-z[0])
    for sign in [-1,1]:
        for x in [.022,.028,.034,.040,.046]:
            origins=[head@Vector((sign*x,-.35,float(height))) for height in z]
            hits=[tree.ray_cast(origin,direction,.6)[0] for origin in origins]
            assert all(hit is not None for hit in hits),'睑颊断面缺少实际皮肤'
            depths=np.array([(hit-origin).dot(direction) for hit,origin in zip(hits,origins)])
            fit=np.polyval(np.polyfit(parameter,depths,3),parameter)
            residual=max(residual,float(abs(depths-fit).max()))
    assert residual<.00020,'下睑团块或睑颊急折超过近景限值：'+str(residual)
    return {'断面数':10,'每断面采样数':65,'最大曲面残差毫米':round(residual*1000,4)}


if args.format=='source':
    bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/灵脉纪_镇脉神将.blend'))
    bpy.context.window.scene=bpy.data.scenes['镇脉神将_编辑']
    old=next(o for o in bpy.data.collections['GOD_ZM'].objects if o.name.startswith('连续人体_'))
    refine_identity(old)
    old_eyes=next(o for o in bpy.data.collections['GOD_ZM'].objects if o.name.startswith('双眼_'))
    old_rig=next(o for o in bpy.data.collections['GOD_ZM'].objects if o.type=='ARMATURE')
    old_rig.animation_data_clear()
    old_rig['合睑贴合']=0.
    for bone in old_rig.pose.bones:
        bone.matrix_basis.identity()
    bpy.context.view_layer.update()
    before=np.asarray([v.co[:] for v in old.data.vertices])
    before_normals=np.asarray([v.normal[:] for v in old.data.vertices])
    before_keys={k.name:np.asarray([v.co[:] for v in k.data]) for k in old.data.shape_keys.key_blocks}
    refine_orbits(old,old_eyes,old_rig)
    after=np.asarray([v.co[:] for v in old.data.vertices])
    after_keys={k.name:np.asarray([v.co[:] for v in k.data]) for k in old.data.shape_keys.key_blocks}
    shift=np.linalg.norm(after-before,axis=1)
    assert 150<int(np.count_nonzero(shift>1e-6))<400 and .0006<shift.max()<.002,'眼周没有实际修形或改动过量'
    protected=(before[:,2]<=1.672)|(before[:,2]>=1.723)|(abs(before[:,0])>=.070)|(before[:,1]>=-.130)|(before_normals[:,1]>.1)
    assert np.array_equal(before[protected],after[protected]),'静止眼周修形改动了身体、眉额或眼窝返折'
    assert all(np.max(abs((after_keys[name]-after)-(before_keys[name]-before)))<1e-6 for name in before_keys),'眼周静止修形改动了相对合睑差量'
    for recovered in [False,True]:
        saved_keys=after_keys if recovered else before_keys
        old.data.vertices.foreach_set('co',(after if recovered else before).astype(np.float32).ravel())
        for key in old.data.shape_keys.key_blocks:
            key.data.foreach_set('co',saved_keys[key.name].astype(np.float32).ravel())
        old.data.update()
        bpy.context.view_layer.update()
        tree=BVHTree.FromObject(old,bpy.context.evaluated_depsgraph_get())
        head=old_rig.pose.bones['head'].matrix@old_rig.data.bones['head'].matrix_local.inverted()
        if recovered:
            check_orbit_profile(tree,head)
            continue
        rejected=False
        try:
            check_orbit_profile(tree,head)
        except AssertionError as error:
            rejected='下睑团块' in str(error)
        assert rejected,'实际回退原下睑笼形没有被拒绝'
    report['下睑旧笼形拒绝与恢复']='通过'
    report['眼周静止修形']={'控制点数':int(np.count_nonzero(shift>1e-6)),'最大位移毫米':round(float(shift.max()*1000),4),'相对合睑差量保持':'通过'}
    old_base=np.array([v.co[:] for v in old.data.vertices])
    old_normals=np.array([v.normal[:] for v in old.data.vertices])
    old_peak=np.array([v.co[:] for v in old.data.shape_keys.key_blocks['合睑贴合'].data])
    old_eye_points=np.array([v.co[:] for v in old_eyes.data.vertices])
    old_uv=np.array([loop.uv[:] for loop in old_eyes.data.uv_layers.active.data])
    play_action(old_rig,[old],'眨眼','source')
    bpy.context.scene.frame_set(13)
    bpy.context.view_layer.update()
    old_head=old_rig.pose.bones['head'].matrix@old_rig.data.bones['head'].matrix_local.inverted()
    rejected=False
    try:
        check_lid_profile(BVHTree.FromObject(old,bpy.context.evaluated_depsgraph_get()),old_head)
    except AssertionError as error:
        rejected='鼓包' in str(error)
    assert rejected,'原始闭眼鼓包没有被独立断面检查拒绝'
    report['原始鼓包真实红基线']='已拒绝'
    bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/灵脉纪_祝融.blend'))
    bpy.context.window.scene=bpy.data.scenes['祝融_编辑']
    skin=next(o for o in bpy.data.collections['GOD_ZR'].objects if o.name.startswith('连续人体_'))
    eyes=next(o for o in bpy.data.collections['GOD_ZR'].objects if o.name.startswith('双眼_'))
    lining=bpy.data.objects['火祭眼_睑缘湿线']
    lashes=next(o for o in bpy.data.collections['GOD_ZR'].objects if o.name.startswith('剑修眼睑_'))
    rings=np.array([v.co[:] for v in lashes.data.vertices]).reshape(-1,6,6,3)
    centers=rings.mean(axis=2)
    root_diameters=np.linalg.norm(rings[:,0,0]-centers[:,0],axis=1)*2e6
    tip_diameters=np.linalg.norm(rings[:,-1,0]-centers[:,-1],axis=1)*2e6
    lengths=np.linalg.norm(np.diff(centers,axis=1),axis=2).sum(axis=1)*1000
    assert len(rings)==64 and root_diameters.min()>42 and root_diameters.max()<63,'上睫毛数量或根径过粗'
    assert tip_diameters.max()<6.5 and lengths.min()>.65 and lengths.max()<1.5,'睫毛缺少渐细梢端或长度失衡'
    bm=bmesh.new()
    bm.from_mesh(lashes.data)
    assert all(e.is_manifold for e in bm.edges) and bm.calc_volume(signed=True)>0,'睫毛实体缺少闭合外向体积'
    bm.free()
    report['睫毛实体']={'数量':len(rings),'根径微米':[round(float(root_diameters.min()),2),round(float(root_diameters.max()),2)],'最大梢径微米':round(float(tip_diameters.max()),2),'曲线长度毫米':[round(float(lengths.min()),3),round(float(lengths.max()),3)]}
    bm=bmesh.new()
    bm.from_mesh(lining.data)
    assert all(e.is_manifold for e in bm.edges) and bm.calc_volume(signed=True)>0,'睑缘湿线缺少闭合外向体积'
    bm.free()
    lining.data.calc_loop_triangles()
    assert all(t.area>1e-15 for t in lining.data.loop_triangles),'睑缘湿线含零面积面'
    assert lining.parent.name=='GOD_ZR_Rig' and lining.data.shape_keys,'睑缘湿线未绑定面部骨架与合睑矫正'
    change=np.linalg.norm(np.array([v.co[:] for v in skin.data.vertices])-old_base,axis=1)
    assert (change>.00001).sum()>20 and .0003<change.max()<.0015,'上睑没有实际收形或幅度过大'
    volume_change=np.linalg.norm(np.array([v.co[:] for v in skin.data.shape_keys.key_blocks['合睑贴合'].data])-old_peak,axis=1)
    assert 250<int(np.count_nonzero(volume_change>1e-6))<500 and .001<volume_change.max()<.0045,'闭眼外层修形缺失或过量'
    protected=(abs(old_base[:,0])<=.008)|(abs(old_base[:,0])>=.066)|(old_base[:,1]>=-.130)|(old_base[:,2]<=1.690)|(old_base[:,2]>=1.740)|(old_normals[:,1]>.1)
    assert np.all(volume_change[protected]==0),'闭眼外层修形改动了眼部以外或内侧返折的控制点'
    assert np.array_equal(old_eye_points,np.array([v.co[:] for v in eyes.data.vertices])),'虹膜制作改变了原眼球轮廓'
    assert np.array_equal(old_uv,np.array([loop.uv[:] for loop in eyes.data.uv_layers.active.data])),'虹膜制作改变了角膜采样 UV'
    assert np.all(change[old_base[:,2]<1.67]==0),'上睑修形改变了眼部以外的身体'
    report['上睑最大收形毫米']=round(float(change.max()*1000),4)
    for mod in list(skin.modifiers):
        if mod.type=='MASK':
            skin.modifiers.remove(mod)
if args.format!='source':
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if args.format=='glb':
        bpy.ops.import_scene.gltf(filepath=str(ROOT/'assets/runtime/gods/GOD_ZR.glb'),disable_bone_shape=True)
    if args.format=='fbx':
        bpy.ops.import_scene.fbx(filepath=str(ROOT/'exports/GOD_ZR/GOD_ZR.fbx'))
    scene=bpy.data.scenes.new('祝融眼部实际游戏回读')
    for obj in bpy.data.objects:
        if obj.type in ['ARMATURE','MESH']:
            scene.collection.objects.link(obj)
    bpy.context.window.scene=scene
rig=next(o for o in bpy.data.objects if o.type=='ARMATURE')
if args.format=='fbx':
    disconnect_fbx_bones(rig)
parts=[skin,eyes,lining,lashes] if args.format=='source' else lod_meshes([o for o in bpy.data.objects if o.type=='MESH'],args.format,'GOD_ZR')
levels=[(skin,eyes,lining)] if args.format=='source' else [(o,o,o) for o in parts]
shader=bpy.data.materials['祝融_赤金眼球'].node_tree.nodes.get('Principled BSDF')
color=shader.inputs['Base Color'].links[0].from_node.image
normal=shader.inputs['Normal'].links[0].from_node
image=normal.inputs['Color'].links[0].from_node.image
assert tuple(color.size)==tuple(image.size)==(1024,1024),'虹膜底色或法线尺寸不符'
assert image.colorspace_settings.name=='Non-Color' and normal.type=='NORMAL_MAP','虹膜法线未按非颜色切线数据读取'
pixels=np.array(color.pixels[:],dtype=np.float32).reshape(1024,1024,4)
vectors=np.array(image.pixels[:],dtype=np.float32).reshape(-1,4)[:,:3]*2-1
assert np.all(np.isfinite(vectors)) and np.max(abs(np.linalg.norm(vectors,axis=1)-1))<.02,'虹膜法线方向无效'
iris=(np.ptp(pixels[:,:,:3],axis=2)>.08)&(pixels[:,:,0]>pixels[:,:,1]*1.2)
assert .01<float(vectors.reshape(1024,1024,3)[iris,:2].std())<.2,'虹膜微纹为空白或过强'
assert shader.inputs['Emission Strength'].default_value==0,'赤金虹膜不应自发光'
if args.format=='source':
    assert color.packed_file and image.packed_file,'源文件缺少内嵌虹膜图片'
graph=bpy.context.evaluated_depsgraph_get()
if args.format=='source':
    peak=skin.data.shape_keys.key_blocks['合睑贴合']
    saved=np.array([v.co[:] for v in peak.data],dtype=np.float32)
    play_action(rig,parts,'眨眼','source')
    bpy.context.scene.frame_set(13)
    peak.data.foreach_set('co',old_peak.astype(np.float32).ravel())
    skin.data.update()
    bpy.context.view_layer.update()
    head=rig.pose.bones['head'].matrix@rig.data.bones['head'].matrix_local.inverted()
    rejected=False
    try:
        check_lid_profile(BVHTree.FromObject(skin,graph),head)
    except AssertionError as error:
        rejected='鼓包' in str(error)
    peak.data.foreach_set('co',saved.ravel())
    skin.data.update()
    bpy.context.view_layer.update()
    assert rejected,'真实回退旧合睑笼形没有被拒绝'
    check_lid_profile(BVHTree.FromObject(skin,graph),head)
    report['真实笼形回退拒绝与恢复']='通过'


def reset():
    motion=rig.animation_data_create()
    motion.action=None
    for track in motion.nla_tracks:
        track.mute=True
    rig['合睑贴合']=0.
    for bone in rig.pose.bones:
        bone.matrix_basis.identity()
    if args.format!='source':
        for obj in parts:
            animation=obj.data.shape_keys.animation_data_create()
            animation.action=None
            for track in animation.nla_tracks:
                track.mute=True
            for key in obj.data.shape_keys.key_blocks:
                key.value=0
    bpy.context.view_layer.update()


def coordinates(obj):
    evaluated=obj.evaluated_get(graph)
    mesh=evaluated.to_mesh()
    points=np.array([(obj.matrix_world@v.co)[:] for v in mesh.vertices])
    evaluated.to_mesh_clear()
    return points


for linear in ([False,True] if args.format=='source' else [True]):
    reset()
    if args.format=='source' and linear:
        for obj in parts:
            for mod in list(obj.modifiers):
                if mod.type=='ARMATURE':
                    obj.modifiers.remove(mod)
            bpy.context.view_layer.objects.active=obj
            apply_surface_modifiers(obj)
            restore_blink(obj,rig)
            for vertex in obj.data.vertices:
                row=sorted([(g.group,g.weight) for g in vertex.groups if obj.vertex_groups[g.group].name in rig.data.bones and g.weight>0],key=lambda item:-item[1])[:4]
                total=sum(w for _,w in row)
                for index in [g.group for g in vertex.groups]:
                    obj.vertex_groups[index].remove([vertex.index])
                for index,weight in row:
                    obj.vertex_groups[index].add([vertex.index],weight/total,'REPLACE')
            obj.modifiers.new('实际游戏四影响','ARMATURE').object=rig
    for level,(skin,eyes,lining) in enumerate(levels):
        reset()
        selections={}
        eye_uvs=[]
        orbit_faces=[]
        for kind,obj in [('skin',skin),('eye',eyes),('lining',lining)]+([('lash',lashes if args.format=='source' else skin)] if level==0 else []):
            evaluated=obj.evaluated_get(graph)
            mesh=evaluated.to_mesh()
            mesh.calc_loop_triangles()
            faces=[]
            transparent=0
            for tri in mesh.loop_triangles:
                points=[mesh.vertices[i].co for i in tri.vertices]
                material=obj.data.materials[tri.material_index].name
                if kind=='skin':
                    if args.format!='source' and material!='祝融_皮肤':
                        continue
                    orbit_faces.append(tuple(tri.vertices))
                    if min(p.x for p in points)<.074 and max(p.x for p in points)>-.074 and min(p.y for p in points)<-.102 and min(p.z for p in points)<1.738 and max(p.z for p in points)>1.668:
                        faces.append(tuple(tri.vertices))
                    continue
                if kind=='lining':
                    if args.format=='source' or material=='祝融_睑缘湿润':
                        faces.append(tuple(tri.vertices))
                    continue
                if kind=='lash':
                    if (args.format=='source' or material=='eyebrow') and all(abs(p.x)<.064 and p.y<-.105 and 1.690<p.z<1.719 for p in points):
                        faces.append(tuple(tri.vertices))
                    continue
                if args.format!='source' and material!='祝融_赤金眼球':
                    continue
                uvs=[mesh.uv_layers.active.data[i].uv.copy() for i in tri.loops]
                alpha=[pixels[min(1023,int(uv.y*1024)),min(1023,int(uv.x*1024)),3] for uv in uvs]
                if max(alpha)<.5:
                    transparent+=1
                    continue
                assert min(alpha)>.99,'实眼球和透明角膜混入同一面'
                faces.append(tuple(tri.vertices))
                eye_uvs.append([Vector((*uv,0)) for uv in uvs])
            assert len(faces)>(1000 if kind=='skin' else 100),'实际距离模型缺少眼部表面'
            if kind=='eye':
                assert transparent>100,'原角膜透明层未保留'
            ids,inverse=np.unique(faces,return_inverse=True)
            selections[kind]=(obj,ids,inverse.reshape(-1,3))
            evaluated.to_mesh_clear()
        rests={obj:coordinates(obj) for obj,_,_ in selections.values()}
        lash_roots=[]
        if level==0:
            obj,ids,_=selections['lash']
            skin_ids=selections['skin'][1]
            tree=BVHTree.FromPolygons(rests[skin][skin_ids],selections['skin'][2],all_triangles=True)
            lash_roots=[int(i) for i in ids if tree.find_nearest(Vector(rests[obj][i]))[3]<.00010]
            assert len(lash_roots)>200,'睫毛根部没有贴合真实上睑边缘：'+str(len(lash_roots))
        ids=selections['skin'][1]
        _,weld=np.unique(np.round(rests[skin][ids],7),axis=0,return_inverse=True)
        neighbours=[set(row) for row in weld[selections['skin'][2]]]
        # 中立睑颊读取完整皮肤，远景跨界三角面不受旧睑裂窗口裁切。
        orbit_ids,orbit_indices=np.unique(orbit_faces,return_inverse=True)
        orbit=BVHTree.FromPolygons(rests[skin][orbit_ids],orbit_indices.reshape(-1,3),all_triangles=True)
        head=rig.matrix_world@rig.pose.bones['head'].matrix@rig.data.bones['head'].matrix_local.inverted()@rig.matrix_world.inverted()
        orbit_profile=check_orbit_profile(orbit,head)
        eye_ids=selections['eye'][1]
        eye_faces=selections['eye'][2]
        eye_points=rests[eyes][eye_ids]
        globe=BVHTree.FromPolygons(eye_points,eye_faces,all_triangles=True)
        diameters={}
        for side in ['L','R']:
            center=rig.matrix_world@rig.data.bones['eye.'+side].head_local
            colored=[]
            for x in np.linspace(center.x-.014,center.x+.014,281):
                hit,_,face,_=globe.ray_cast((x,-.35,center.z-.0003),(0,1,0),.6)
                if hit is None:
                    continue
                a,b,c=eye_faces[face]
                uv=barycentric_transform(hit,Vector(eye_points[a]),Vector(eye_points[b]),Vector(eye_points[c]),*eye_uvs[face])
                rgb=pixels[min(1023,int(uv.y*1024)),min(1023,int(uv.x*1024)),:3]
                if rgb.max()-rgb.min()>.08 and rgb[0]>rgb[1]*1.2:
                    colored.append(float(x))
            diameter=(max(colored)-min(colored))*1000
            assert 8<diameter<14,'可见虹膜直径不符合眼球尺度：'+str(diameter)
            diameters[side]=round(diameter,3)
        gaze=coordinates(eyes)[eye_ids]
        for axis in [(1,0,0),(0,0,1)]:
            for side in ['L','R']:
                rotate_world(rig,'eye.'+side,axis,.16)
            bpy.context.view_layer.update()
            assert np.linalg.norm(coordinates(eyes)[eye_ids]-gaze,axis=1).max()>.001,'眼骨没有驱动实眼球'
            reset()
            assert np.max(abs(coordinates(eyes)[eye_ids]-gaze))<1e-6,'转眼后实眼球未复位'
        play_action(rig,parts,'眨眼',args.format)
        counts=[]
        outer_gap=0.
        frame_gaps=[]
        lash_gap=0.
        root_gap=0.
        lid_profile=None
        for frame in [1,*range(9,18),25]:
            bpy.context.scene.frame_set(frame)
            bpy.context.view_layer.update()
            posed={obj:coordinates(obj) for obj,_,_ in selections.values()}
            surfaces={kind:BVHTree.FromPolygons(posed[obj][ids],faces,all_triangles=True) for kind,(obj,ids,faces) in selections.items()}
            tree=surfaces['skin']
            if level==0:
                obj,ids,_=selections['lash']
                lash_gap=max(lash_gap,max(tree.find_nearest(Vector(posed[obj][i]))[3] for i in ids))
                root_gap=max(root_gap,max(tree.find_nearest(Vector(posed[obj][i]))[3] for i in lash_roots))
                assert lash_gap<.0016 and root_gap<.00015,'睫毛随眨眼悬离上睑：'+str((linear,frame,lash_gap,root_gap))
            frame_gap=0.
            for point in posed[lining][selections['lining'][1]]:
                nearest,normal,_,gap=tree.find_nearest(point)
                if (Vector(point)-nearest).dot(normal)>0:
                    frame_gap=max(frame_gap,gap)
            outer_gap=max(outer_gap,frame_gap)
            frame_gaps.append(round(frame_gap*1000,4))
            if frame==11:
                assert frame_gap<.00045,'半闭睑缘偏离皮肤形成起伏：'+str((linear,level,frame_gap))
            intersections=sum(a<b and neighbours[a].isdisjoint(neighbours[b]) for a,b in tree.overlap(tree))
            assert intersections==0,f'{args.format} {linear} {level} {frame} 眼睑自交'
            head=rig.matrix_world@rig.pose.bones['head'].matrix@rig.data.bones['head'].matrix_local.inverted()@rig.matrix_world.inverted()
            direction=(head.to_3x3()@Vector((0,1,0))).normalized()
            if frame==13:
                lid_profile=check_lid_profile(tree,head)
            visible=0
            exposed=[]
            for side in ['L','R']:
                center=rig.matrix_world@rig.data.bones['eye.'+side].head_local
                for x in np.linspace(center.x-.019,center.x+.019,65):
                    for z in np.linspace(center.z-.009,center.z+.009,45):
                        origin=head@Vector((x,-.35,z))
                        eye=surfaces['eye'].ray_cast(origin,direction,.6)[0]
                        flesh=tree.ray_cast(origin,direction,.6)[0]
                        rim=surfaces['lining'].ray_cast(origin,direction,.6)[0]
                        cover=min(((p-origin).dot(direction) for p in [flesh,rim] if p is not None),default=.6)
                        uncovered=eye is not None and (eye-origin).dot(direction)<cover-.0001
                        visible+=uncovered
                        if uncovered and frame==13:
                            exposed.append((side,round(float(x),6),round(float(z),6)))
            counts.append(int(visible))
            if frame==13 and exposed:
                print('四影响线性='+str(linear)+'，合睑外露位置：'+str(exposed),flush=True)
        assert counts[0]>300 and counts[5]==0,'睁眼未显露或闭眼仍露眼球：'+str((counts,outer_gap))
        assert counts[0]==counts[-1],'眨眼结束后睑裂未复位'
        assert max(np.diff(counts[1:6]))<=5 and min(np.diff(counts[5:10]))>=-5,'逐帧闭合过程反复露眼：'+str(counts)
        assert outer_gap<.001,'睑缘湿线明显悬离皮肤：'+str(outer_gap)
        expression_poses=0
        for label in ['微笑','凝神']:
            play_action(rig,parts,label,args.format)
            for frame in [1,7,13,19,25]:
                bpy.context.scene.frame_set(frame)
                bpy.context.view_layer.update()
                skin_ids=selections['skin'][1]
                face=BVHTree.FromPolygons(coordinates(skin)[skin_ids],selections['skin'][2],all_triangles=True)
                intersections=sum(a<b and neighbours[a].isdisjoint(neighbours[b]) for a,b in face.overlap(face))
                assert intersections==0,f'{args.format} {linear} {level} {label} {frame} 睑颊或外眼角自交'
                expression_poses+=1
            reset()
            assert np.max(abs(coordinates(skin)-rests[skin]))<1e-6,'眼周表情切回中立后没有复位'
        reset()
        assert np.max(abs(coordinates(eyes)[eye_ids]-gaze))<1e-6,'切回中立后眼球未复位'
        report['蒙皮检查'].append({'四影响线性':linear,'距离层级':level,'虹膜直径毫米':diameters,'眨眼逐帧可见采样':counts,'中立睑颊断面':orbit_profile,'闭眼上睑断面':lid_profile,'表情皮肤检查姿态':expression_poses,'眼睑自交':0,'睑缘外侧最大离肤毫米':round(outer_gap*1000,4),'睑缘逐帧离肤毫米':frame_gaps,'睫毛根部最大离肤毫米':round(root_gap*1000,4),'睫毛最大离肤毫米':round(lash_gap*1000,4),'转眼与复位':'通过'})
        print('已通过眼部蒙皮检查：'+str(report['蒙皮检查'][-1]),flush=True)
report['结果']='通过'
(ROOT/'docs'/('祝融眼部'+{'source':'源','glb':'GLB','fbx':'FBX'}[args.format]+'检查.json')).write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print('祝融虹膜、真实眼睑逐帧闭合、转眼与复位检查通过。',flush=True)

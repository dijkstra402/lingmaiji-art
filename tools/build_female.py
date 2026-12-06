"""沿同拓扑成女体型适配精修曲面，重新标定骨点与面部表情。"""
import json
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
from build_bodies import actions,rotate_world
from build_library import camera,light,scene_settings
from emei_head import add_expressions
from guardian_eyelids import bake_blink,calibrate_lids
from human_topology import surface_projector
from female_groom import groom
from female_skin import refine_skin
from zhurong_face import refine_brows


def fit_form(c,rig):
    with bpy.data.libraries.load(str(ROOT/'assets/灵脉纪_四体型.blend')) as (source,target):
        target.collections=['BODY_AdultMale','BODY_AdultFemale']
    male,female=[next(o for o in col.objects if o.name.startswith('连续人体_')) for col in target.collections]
    female_rig=next(o for o in target.collections[1].objects if o.type=='ARMATURE')
    original=np.array([v.co[:] for v in male.data.vertices])
    desired=np.array([v.co[:] for v in female.data.vertices])
    delta=[Vector(row) for row in desired-original]
    male.data.calc_loop_triangles()
    triangles=[tuple(t.vertices) for t in male.data.loop_triangles]
    tree=BVHTree.FromPolygons([v.co for v in male.data.vertices],triangles,all_triangles=True)

    def fit(point):
        hit,_,index,_=tree.find_nearest(point)
        a,b,d=triangles[index]
        # 以三角形首点为原点，避免微小眼口面片在全局米制坐标中损失精度。
        shift=barycentric_transform(hit-male.data.vertices[a].co,Vector(),
                                    male.data.vertices[b].co-male.data.vertices[a].co,
                                    male.data.vertices[d].co-male.data.vertices[a].co,
                                    delta[a],delta[b],delta[d])
        return point+shift

    body=next(o for o in c.objects if o.name.startswith('连续人体_'))
    sculpt=np.array([v.co[:] for v in body.data.vertices])
    male_mouth=(male.find_armature().data.bones['oris01'].head_local+male.find_armature().data.bones['oris05'].head_local)/2
    female_mouth=(female_rig.data.bones['oris01'].head_local+female_rig.data.bones['oris05'].head_local)/2
    adapted=desired+(sculpt-original)*1.70/1.82
    x,y,z=sculpt.T
    influence=np.ones(len(sculpt))
    for field in [(.045-abs(x))/.012,(.034-abs(z-male_mouth.z))/.012,(-.125-y)/.014]:
        t=np.clip(field,0,1)
        influence*=t*t*(3-2*t)
    # 体型目标的中立嘴形略张，闭唇核心沿真实口轮匝骨重定位，颊部仍保留成女基型。
    closed=np.array(female_mouth)+(sculpt-np.array(male_mouth))*1.70/1.82
    adapted=adapted*(1-influence[:,None])+closed*influence[:,None]
    body.data.vertices.foreach_set('co',adapted.astype(np.float32).ravel())
    body.data.update()
    body.name='连续人体_成女精修'
    for obj in [o for o in c.objects if o.type=='MESH' and o!=body]:
        transform=(lambda p:female_mouth+(p-male_mouth)*1.70/1.82) if obj.name.startswith('剑修口腔_') else fit
        obj.data.vertices.foreach_set('co',[axis for v in obj.data.vertices for axis in transform(v.co)])
        if obj.name.startswith('剑修口腔_') and ('上颌' in obj.name or '下颌' in obj.name):
            for vertex in obj.data.vertices:
                vertex.co.z-=.0045
        obj.data.update()
    positions={bone.name:(bone.head_local.copy(),bone.tail_local.copy(),bone.matrix_local.to_3x3().col[2].copy()) for bone in female_rig.data.bones}
    extra={bone.name:(fit(bone.head_local),fit(bone.tail_local),fit(bone.head_local+bone.matrix_local.to_3x3().col[2]*.01)-fit(bone.head_local)) for bone in rig.data.bones if bone.name not in positions}
    bpy.context.view_layer.objects.active=rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    for name,(head,tail,axis) in {**positions,**extra}.items():
        bone=rig.data.edit_bones[name]
        bone.head,bone.tail=head,tail
        bone.align_roll(axis)
    bpy.ops.object.mode_set(mode='OBJECT')
    rig.select_set(False)
    for obj in [o for o in c.objects if o.name.startswith('双眼_')]:
        bpy.data.objects.remove(obj,do_unlink=True)
    eyes=next(o for o in target.collections[1].objects if o.name.startswith('双眼_'))
    eyes=eyes.copy()
    eyes.data=eyes.data.copy()
    c.objects.link(eyes)
    eyes.name='双眼_成女精修'
    eyes.parent=rig
    for modifier in eyes.modifiers:
        if modifier.type=='ARMATURE':
            modifier.object=rig
    rig['眼睑高度偏移']=float(female_rig.data.bones['eye.L'].head_local.z-male.find_armature().data.bones['eye.L'].head_local.z)
    rig['眼睑深度偏移']=float(female_rig.data.bones['eye.L'].head_local.y-male.find_armature().data.bones['eye.L'].head_local.y)
    rig['口唇高度偏移']=float(female_mouth.z-male_mouth.z)
    rig['口唇深度偏移']=float(female_mouth.y-male_mouth.y)
    rig['体型']='成女，1.70米，保留原生面部与手指关节'
    body['适配方式']='原始同拓扑成女体型与已验证精修差量，附件沿既有重心插值适配'
    return body,eyes


def fit_lashes(c,rig,body):
    masks=[m for m in body.modifiers if m.type=='MASK']
    for modifier in masks:
        modifier.show_viewport=False
    bpy.context.view_layer.update()
    graph=bpy.context.evaluated_depsgraph_get()
    evaluated=body.evaluated_get(graph)
    mesh=evaluated.to_mesh()
    mesh.calc_loop_triangles()
    donor_data=bpy.data.meshes.new('成女睫缘参照')
    donor_data.from_pydata([v.co[:] for v in mesh.vertices],[],[tuple(t.vertices) for t in mesh.loop_triangles])
    donor=bpy.data.objects.new('成女睫缘参照',donor_data)
    rows=[{body.vertex_groups[g.group].name:g.weight for g in v.groups if body.vertex_groups[g.group].name in rig.data.bones} for v in mesh.vertices]
    project,tree=surface_projector(donor,rows,[tuple(t.vertices) for t in mesh.loop_triangles])
    evaluated.to_mesh_clear()
    lashes=next(o for o in c.objects if o.name.startswith('剑修眼睑_'))
    lashes.vertex_groups.clear()
    for vertex in lashes.data.vertices:
        p,n,_,_=tree.find_nearest(vertex.co)
        vertex.co=p+n*.00020
        for name,weight in project(p).items():
            group=lashes.vertex_groups.get(name) or lashes.vertex_groups.new(name=name)
            group.add([vertex.index],weight,'REPLACE')
    lashes.data.update()
    refine_brows(c,rig,tree,project,feminine=True)
    bpy.data.objects.remove(donor)
    bpy.data.meshes.remove(donor_data)
    for modifier in masks:
        modifier.show_viewport=True


def main():
    bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/灵脉纪_峨嵋剑修.blend'))
    bpy.context.preferences.filepaths.save_version=0
    bpy.context.window.scene=bpy.data.scenes['峨嵋剑修_编辑']
    c=bpy.data.collections['CHR_M01_EM01']
    rig=next(o for o in c.objects if o.type=='ARMATURE')
    rig.animation_data_clear()
    for bone in rig.pose.bones:
        bone.matrix_basis.identity()
    for obj in list(c.objects):
        if obj.name.startswith(('云岫剑_','背剑_')):
            bpy.data.objects.remove(obj,do_unlink=True)
    for action in list(bpy.data.actions):
        bpy.data.actions.remove(action)
    c.name='BODY_AdultFemaleRefined'
    c['名称']='成女精修底模'
    c['状态']='待近景与动作美术验收，后土造型制作中'
    rig.name=c.name+'_Rig'
    body,eyes=fit_form(c,rig)
    scene=bpy.context.scene
    scene.name='成女精修_编辑'
    for other in list(bpy.data.scenes):
        if other!=scene:
            bpy.data.scenes.remove(other)
    for obj in list(scene.objects):
        if obj.name not in c.objects:
            bpy.data.objects.remove(obj,do_unlink=True)
    groom(c,rig,body)
    print('成女连续人体、五官附件及真实骨点已适配。',flush=True)
    actions(rig)
    base=[a for a in bpy.data.actions if a.name.startswith(rig.name+'_')]
    for action in base:
        rig.animation_data_create()
        rig.animation_data.action=action
        rig.animation_data.action_slot=action.slots[0]
        for frame in range(1,26):
            scene.frame_set(frame)
            phase=(frame-1)/24*math.tau
            for side,sign in [('L',1),('R',-1)]:
                for region in ['front','back']:
                    bone=rig.pose.bones[f'cloth_{region}0.{side}']
                    bone.rotation_quaternion=(1,0,0,0)
                    if action.name.endswith(('行走','奔跑')):
                        rotate_world(rig,bone.name,(1,0,0),math.sin(phase)*sign*(.32 if action.name.endswith('行走') else .512))
                    bone.keyframe_insert('rotation_quaternion',frame=frame,group=bone.name)
    add_expressions(rig,base,scene)
    rig.animation_data_clear()
    for bone in rig.pose.bones:
        bone.matrix_basis.identity()
    scene.frame_set(1)
    for modifier in body.modifiers:
        if modifier.type=='MASK':
            modifier.show_viewport=False
    bpy.context.view_layer.update()
    calibrate_lids(body,eyes,rig)
    fit_lashes(c,rig,body)
    bake_blink(rig,scene)
    refine_skin(body,rig,scene)
    for modifier in body.modifiers:
        if modifier.type=='MASK':
            modifier.show_viewport=True
    scene_settings(scene)
    scene.render.resolution_x=960
    scene.render.resolution_y=1200
    camera('成女精修相机',(.28,-1.15,1.66),(0,-.04,1.58),80)
    light('成女主光',(-2,-3,4),450,(1,.89,.79),3)
    light('成女补光',(2,-2,2),100,(.76,.84,1),3)
    light('成女轮廓光',(1,2,3),500,(.67,.80,1),2)
    for obj in c.objects:
        if obj.type=='MESH':
            obj['资源标识']=c.name
    bpy.data.orphans_purge(do_recursive=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'assets/灵脉纪_成女精修.blend'),compress=True)
    catalog={'标识':c.name,'名称':'成女精修底模','身高米':1.70,'骨骼数':len(rig.data.bones),'连续人体控制点':len(body.data.vertices),
             '动作':[a.name.rsplit('_',1)[1] for a in bpy.data.actions if a.name.startswith(rig.name+'_')],
             '服装':'继承守脉袍作体型与动作参照，后土礼服另行制作','状态':c['状态']}
    (ROOT/'catalogs/female.json').write_text(json.dumps(catalog,ensure_ascii=False,indent=2)+'\n')
    print('成女精修源文件已保存，等待真实近景与动作检查。',flush=True)


if __name__=='__main__':
    main()

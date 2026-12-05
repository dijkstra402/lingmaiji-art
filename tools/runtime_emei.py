"""在导出进程内整理三级网格，不写回可编辑源文件。"""
import json
import struct
from pathlib import Path

import bmesh
import bpy
import numpy as np

from zhurong_hands import hand_frame


BLINK_KEY='合睑贴合'
BLINK_ATTRIBUTE='合睑细分偏移'
MOTION_ATTRIBUTE='动作形态偏移_'


def apply_surface_modifiers(obj):
    """先分别求值中立和矫正笼形，再以细分后差量穿过游戏减面。"""
    keys=obj.data.shape_keys
    shapes=[]
    if keys:
        keys.animation_data_clear()
        for key in keys.key_blocks[1:]:
            key.value=0
        for key in keys.key_blocks[1:]:
            key.value=1
            bpy.context.view_layer.update()
            posed=obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.vertices
            target=np.empty((len(posed),3),dtype=np.float32)
            posed.foreach_get('co',target.ravel())
            shapes.append((key.name,target))
            key.value=0
        obj.shape_key_clear()
    for modifier in list(obj.modifiers):
        bpy.ops.object.modifier_apply(modifier=modifier.name)
    if shapes:
        basis=np.empty((len(obj.data.vertices),3),dtype=np.float32)
        obj.data.vertices.foreach_get('co',basis.ravel())
        for name,target in shapes:
            delta=obj.data.attributes.new(BLINK_ATTRIBUTE if name==BLINK_KEY else MOTION_ATTRIBUTE+name,'FLOAT_VECTOR','POINT')
            delta.data.foreach_set('vector',(target-basis).ravel())


def restore_blink(obj,rig):
    attributes=sorted([attr.name for attr in obj.data.attributes if attr.name==BLINK_ATTRIBUTE or attr.name.startswith(MOTION_ATTRIBUTE)],key=lambda name:(name!=BLINK_ATTRIBUTE,name))
    if not attributes:
        return
    points=np.empty((len(obj.data.vertices),3),dtype=np.float32)
    delta=np.empty_like(points)
    obj.data.vertices.foreach_get('co',points.ravel())
    obj.shape_key_add(name='基形',from_mix=False)
    for attribute in attributes:
        name=BLINK_KEY if attribute==BLINK_ATTRIBUTE else attribute[len(MOTION_ATTRIBUTE):]
        attr=obj.data.attributes[attribute]
        attr.data.foreach_get('vector',delta.ravel())
        obj.data.attributes.remove(attr)
        key=obj.shape_key_add(name=name,from_mix=False)
        key.data.foreach_set('co',(points+delta).ravel())
        driver=key.driver_add('value').driver
        driver.type='SUM'
        control=driver.variables.new()
        control.type='SINGLE_PROP'
        control.targets[0].id=rig
        control.targets[0].data_path='["'+name+'"]'
    obj.data.update()
    rig.update_tag()


def triangulate_mesh(obj):
    bpy.context.view_layer.objects.active=obj
    modifier=obj.modifiers.new('统一三角化','TRIANGULATE')
    bpy.ops.object.modifier_apply(modifier=modifier.name)
    mesh=bmesh.new()
    mesh.from_mesh(obj.data)
    bmesh.ops.delete(mesh,geom=[face for face in mesh.faces if face.calc_area()==0],context='FACES')
    mesh.to_mesh(obj.data)
    mesh.free()
    obj.data.validate(clean_customdata=False)
    obj.data.calc_loop_triangles()


def prepare_runtime(c,rig):
    rig.animation_data_clear()
    for bone in rig.pose.bones:
        bone.matrix_basis.identity()
    bpy.context.view_layer.update()
    meshes=[o for o in c.objects if o.type=='MESH']
    for obj in meshes:
        bpy.ops.object.select_all(action='DESELECT')
        obj.select_set(True)
        bpy.context.view_layer.objects.active=obj
        for modifier in list(obj.modifiers):
            if modifier.type=='ARMATURE':
                obj.modifiers.remove(modifier)
        apply_surface_modifiers(obj)
        for group in list(obj.vertex_groups):
            if group.name not in rig.data.bones:
                obj.vertex_groups.remove(group)

    body=next(o for o in meshes if o.name.startswith('连续人体_'))
    material=body.data.materials[0]
    shader=material.node_tree.nodes.get('Principled BSDF')
    image=bpy.data.images.new('剑修_皮肤底色',2048,2048,alpha=False)
    texture=material.node_tree.nodes.new('ShaderNodeTexImage')
    texture.image=image
    material.node_tree.nodes.active=texture
    bpy.ops.object.select_all(action='DESELECT')
    body.select_set(True)
    bpy.context.view_layer.objects.active=body
    scene=bpy.context.scene
    scene.render.engine='CYCLES'
    scene.cycles.samples=1
    scene.render.bake.use_pass_direct=False
    scene.render.bake.use_pass_indirect=False
    scene.render.bake.use_pass_color=True
    scene.render.bake.margin=8
    bpy.ops.object.bake(type='DIFFUSE')
    material.node_tree.links.new(texture.outputs['Color'],shader.inputs['Base Color'])
    normal_nodes=[link.from_node for link in shader.inputs['Normal'].links]
    normal_images=[link.from_node for node in normal_nodes for link in node.inputs['Color'].links]
    roughness_images=[link.from_node for link in shader.inputs['Roughness'].links]
    for node in list(material.node_tree.nodes):
        if node not in [texture,shader,*normal_nodes,*normal_images,*roughness_images] and node.type!='OUTPUT_MATERIAL':
            material.node_tree.nodes.remove(node)
    material.name='剑修_皮肤'
    image.file_format='PNG'
    image.pack()
    for obj in meshes:
        # 合并时缺失的颜色属性会补黑，运行时全部使用烘焙底色。
        for attribute in list(obj.data.color_attributes):
            obj.data.color_attributes.remove(attribute)

    levels=[]
    for level in range(3):
        parts=[]
        for source in meshes:
            if level>0 and source.name.startswith(('分层束发_发际细丝','剑修束发_前发散丝','剑修眉形_细丝','剑修眼睑_睫缘细丝','神将须_近景细丝','神将甲_革带鞍缝.','行脚须_近景细丝','行脚髭_近景细丝','行脚鬓_耳前散丝','行脚鬓_发际绒丝')):
                continue
            if level==2 and (source.get('远景移除') or source.name.startswith(('剑修口腔_','守脉袍_云山绣纹','云岫剑_剑根铭纹','火祭衣_焰绣_','火祭衣_束腰鞍缝','火祭饰_带钩金错纹','火祭履_纳底针脚','火祭履_拼缝针脚','火祭履_压边','玄冥衣_水纹绣_','玄冥履_纳底针脚','玄冥履_拼缝针脚','玄冥履_压边'))):
                continue
            obj=source.copy()
            obj.data=source.data.copy()
            c.objects.link(obj)
            parts.append(obj)
            bpy.ops.object.select_all(action='DESELECT')
            obj.select_set(True)
            bpy.context.view_layer.objects.active=obj
            protected=source.name.startswith(('连续人体_','双眼_','剑修眉形_底色','神将须_毛簇卡片','行脚须_毛簇卡片'))
            layered=source.name in ['守脉袍_束腰','火祭眼_睑缘湿线'] or source.name.startswith(('守脉袍_交领上衣','守脉袍_双层交领','守脉袍_肩部裁片','守脉袍_后肩覆片','守脉袍_叠叶肩甲','火祭衣_前斜帛','火祭衣_背斜帛','火祭衣_过肩帛','火祭衣_裙片_'))
            layered=layered or source.name.startswith(('玄冥衣_交领上衣','玄冥衣_双层交领','玄冥衣_后肩覆片','玄冥衣_独立袍片_','玄冥衣_双飘带','玄冥衣_宽袖'))
            layered=layered or source.get('运行时保留薄层')
            ratio=.90 if level==2 and source.name.startswith('守脉袍_交领上衣') else .5 if level==2 and source.name=='守脉袍_束腰' else 1 if level==0 or layered else .75 if level==1 and source==body else 1 if level==1 and protected else .45 if level==1 else .35 if protected else .18
            if c.name=='CHR_M01_EM01' and level==2 and source==body:
                ratio=.18
            if source==body and ratio<1:
                # 内外睑缘的折返点相隔不足一毫米，塌缩其中一圈会在闭眼时穿过另一圈。
                bpy.ops.object.mode_set(mode='EDIT')
                bpy.ops.mesh.select_mode(type='FACE')
                bpy.ops.mesh.select_all(action='DESELECT')
                editable=bmesh.from_edit_mesh(obj.data)
                protected_vertices={v for v in editable.verts if c.name in ['GOD_ZM','GOD_TD','GOD_ZR','GOD_XM','GOD_JM','GOD_RS','GOD_HT','BODY_AdultFemaleRefined'] and abs(abs(v.co.x)-.033)<.023 and 1.682+rig.get('眼睑高度偏移',0.)<v.co.z<1.720+rig.get('眼睑高度偏移',0.) and v.co.y<-.125+rig.get('眼睑深度偏移',0.)}
                # 唇内返折也必须保留，塌缩会在微笑峰值把内层挤入外唇。
                protected_vertices.update(v for v in editable.verts if abs(v.co.x)<.050 and 1.590+rig.get('口唇高度偏移',0.)<v.co.z<1.650+rig.get('口唇高度偏移',0.) and v.co.y<-.120+rig.get('口唇深度偏移',0.))
                if c.name in ['GOD_ZR','GOD_XM','GOD_JM','GOD_RS']:
                    # 屈曲区的混合权重支撑圈塌缩后会在深弯时反折，刚性指段仍参与减面。
                    deform=editable.verts.layers.deform.active
                    finger_groups={g.index for g in obj.vertex_groups if g.name.startswith('finger')}
                    hand_groups={g.index for g in obj.vertex_groups if g.name.startswith(('wrist.','metacarpal','finger'))}
                    protected_vertices.update(v for v in editable.verts if sum(w for i,w in v[deform].items() if i in finger_groups)>.05 and sum(w>.02 for i,w in v[deform].items() if i in hand_groups)>1)
                    # 刚性指腹与掌面也承担贴合；仅保留关节圈仍会让远景接触间隙增大。
                    editable.normal_update()
                    for side in ['L','R']:
                        origin,_,forward,dorsal=hand_frame(rig,side)
                        length=(rig.data.bones['finger3-1.'+side].head_local-origin).length
                        palm_groups={g.index for g in obj.vertex_groups if g.name.startswith(('wrist.','metacarpal')) and g.name.endswith('.'+side)}
                        side_groups={g.index for g in obj.vertex_groups if g.name.startswith(('wrist.','metacarpal','finger')) and g.name.endswith('.'+side)}
                        hand_vertices=[v for v in editable.verts if sum(w for i,w in v[deform].items() if i in side_groups)>.1]
                        protected_vertices.update(v for v in hand_vertices if .005<(v.co-origin).dot(forward)<length*1.05 and sum(w for i,w in v[deform].items() if i in palm_groups)>.5 and v.normal.dot(-dorsal)>.4)
                        for finger in range(1,6):
                            bone=rig.data.bones[f'finger{finger}-3.'+side]
                            tangent=(bone.tail_local-bone.head_local).normalized()
                            normal=(dorsal-tangent*dorsal.dot(tangent)).normalized()
                            family={g.index for g in obj.vertex_groups if g.name.startswith(f'finger{finger}-') and g.name.endswith('.'+side)}
                            protected_vertices.update(v for v in hand_vertices if sum(w for i,w in v[deform].items() if i in family)>.6 and .5<(v.co-bone.head_local).dot(tangent)/bone.length<1.25 and v.normal.dot(-normal)>.25)
                for face in editable.faces:
                    if all(v not in protected_vertices for v in face.verts):
                        face.select_set(True)
                bmesh.update_edit_mesh(obj.data,loop_triangles=False,destructive=False)
                bpy.ops.mesh.decimate(ratio=ratio)
                bpy.ops.object.mode_set(mode='OBJECT')
            elif ratio<1 and source.get('运行时保留领肩高度'):
                bpy.ops.object.mode_set(mode='EDIT')
                bpy.ops.mesh.select_mode(type='FACE')
                bpy.ops.mesh.select_all(action='DESELECT')
                editable=bmesh.from_edit_mesh(obj.data)
                for face in editable.faces:
                    if all(v.co.z<source['运行时保留领肩高度'] for v in face.verts):
                        face.select_set(True)
                bmesh.update_edit_mesh(obj.data,loop_triangles=False,destructive=False)
                bpy.ops.mesh.decimate(ratio=ratio)
                bpy.ops.object.mode_set(mode='OBJECT')
            elif ratio<1 and len(obj.data.vertices)>64:
                modifier=obj.modifiers.new('距离减面','DECIMATE')
                modifier.ratio=ratio
                modifier.use_collapse_triangulate=True
                if source.get('运行时整理线段') or c.name in ['GOD_ZM','GOD_TD','GOD_ZR','GOD_XM'] and source.name.startswith(('神将盔_赤缨纤穗','神将盔_护翎脉纹_','神将甲_裙甲压线包边','守脉袍_袖口缉线.','神将袍_领口缉线','行脚物_布帽六瓣缝','行脚物_葫芦盘绳','山枣杖_握区止滑麻缠','火祭衣_裙边_','火祭衣_焰绣_','火祭衣_束腰鞍缝','火祭饰_带钩金错纹','火祭履_纳底针脚','火祭履_拼缝针脚','火祭衣_前斜帛_缉边','火祭衣_背斜帛_缉边','火祭饰_项珠绳','玄冥衣_袖口缉线','玄冥衣_领边金线','玄冥衣_云肩缉边','玄冥衣_袍片锁边','玄冥衣_飘带缉线','玄冥衣_束腰边嵌','玄冥衣_云履纳底针脚','玄冥衣_云履缉边','玄冥衣_云履卷云绣','玄冥衣_水纹绣_')):
                    # 极细端环不能塌缩；沿小转角合并以保留纤维和包边截面。
                    modifier.decimate_type='DISSOLVE'
                    modifier.angle_limit=.15 if level==1 else .3
                bpy.ops.object.modifier_apply(modifier=modifier.name)
            for vertex in obj.data.vertices:
                weights=sorted([(g.group,g.weight) for g in vertex.groups if g.weight>0],key=lambda pair:pair[1],reverse=True)
                total=sum(weight for _,weight in weights[:4])
                for index,_ in weights[4:]:
                    obj.vertex_groups[index].remove([vertex.index])
                for index,weight in weights[:4]:
                    obj.vertex_groups[index].add([vertex.index],weight/total,'REPLACE')
        bpy.ops.object.select_all(action='DESELECT')
        for obj in parts:
            obj.select_set(True)
        bpy.context.view_layer.objects.active=parts[0]
        bpy.ops.object.join()
        obj=parts[0]
        obj.name=c.name+'_LOD'+str(level)
        obj.parent=rig
        triangulate_mesh(obj)
        restore_blink(obj,rig)
        modifier=obj.modifiers.new('骨骼蒙皮','ARMATURE')
        modifier.object=rig
        modifier.use_deform_preserve_volume=False
        levels.append(obj)
        print('运行时层级'+str(level)+'：'+str(len(obj.data.loop_triangles))+' 三角面。',flush=True)
    for obj in meshes:
        bpy.data.objects.remove(obj,do_unlink=True)
    return levels


def disconnect_fbx_bones(rig):
    """释放原生回读按端点自动添加的连接锁定，保留 FBX 已有的位置曲线。"""
    bpy.ops.object.select_all(action='DESELECT')
    rig.select_set(True)
    bpy.context.view_layer.objects.active=rig
    bpy.ops.object.mode_set(mode='EDIT')
    for bone in rig.data.edit_bones:
        bone.use_connect=False
    bpy.ops.object.mode_set(mode='OBJECT')


def write_fbx_materials(levels,out):
    (out/'textures').mkdir(exist_ok=True)
    materials={m.name:m for obj in levels for m in obj.data.materials}
    images={n.image.name:n.image for mat in materials.values() for n in mat.node_tree.nodes if n.type=='TEX_IMAGE' and n.image}
    for index,image in enumerate(images.values()):
        # FBX 按绝对路径去重，程序生成的图片不能共用空路径。
        image.filepath_raw=str(out/'textures'/f'texture_{index:02}.png')
        image.file_format='PNG'
        image.save()
        image.pack()
    records=[]
    for mat in materials.values():
        shader=mat.node_tree.nodes.get('Principled BSDF')
        linked=shader.inputs['Base Color'].is_linked
        texture=shader.inputs['Base Color'].links[0].from_node if linked else None
        mapped=shader.inputs['Normal'].is_linked and shader.inputs['Normal'].links[0].from_node.type=='NORMAL_MAP'
        normal=shader.inputs['Normal'].links[0].from_node if mapped else None
        surface_texture=''
        if shader.inputs['Roughness'].is_linked:
            source=shader.inputs['Roughness'].links[0].from_node.image
            pixels=np.empty((source.size[1],source.size[0],4),dtype=np.float32)
            source.pixels.foreach_get(pixels.ravel())
            roughness=pixels[:,:,0].copy()
            pixels[:,:,:3]=shader.inputs['Metallic'].default_value if shader.inputs['Metallic'].default_value>0 else .08*shader.inputs['Specular IOR Level'].default_value
            pixels[:,:,3]=1-roughness
            packed=bpy.data.images.new('临时游戏表面图',source.size[0],source.size[1],alpha=True)
            packed.colorspace_settings.name='Non-Color'
            packed.pixels.foreach_set(pixels.ravel())
            surface_texture=f'surface_{len(records):02}.png'
            packed.filepath_raw=str(out/'textures'/surface_texture)
            packed.file_format='PNG'
            packed.save()
            bpy.data.images.remove(packed)
        records.append({'name':mat.name,'color':list(shader.inputs['Base Color'].default_value) if not linked else [1,1,1,1],
                        'texture':Path(texture.image.filepath).name if linked else '',
                        'normalTexture':Path(normal.inputs['Color'].links[0].from_node.image.filepath).name if mapped else '',
                        'normalScale':normal.inputs['Strength'].default_value if mapped else 0,
                        'surfaceTexture':surface_texture,
                        'metallic':shader.inputs['Metallic'].default_value,'roughness':shader.inputs['Roughness'].default_value,
                        'specular':shader.inputs['Specular IOR Level'].default_value,
                        'alphaMode':'MASK' if mat.get('透明方式')=='MASK' else 'BLEND' if shader.inputs['Alpha'].is_linked else 'OPAQUE'})
    (out/'materials.json').write_text(json.dumps({'materials':records,'triangles':[len(o.data.loop_triangles) for o in levels]},ensure_ascii=False,indent=2)+'\n')


def separate_lod_scenes(path,title='峨嵋剑修'):
    raw=path.read_bytes()
    length=struct.unpack_from('<I',raw,12)[0]
    data=json.loads(raw[20:20+length])
    nodes=[i for i,n in enumerate(data['nodes']) if 'mesh' in n]
    assert len(nodes)==3,'导出应只包含三个距离网格'
    roots=data['scenes'][0]['nodes']
    for node in data['nodes']:
        if 'children' in node:
            node['children']=[i for i in node['children'] if i not in nodes]
    # 网格局部变换为单位矩阵，解除父子关系后仍使用共享关节的世界空间蒙皮。
    data['scenes']=[{'name':title+'_LOD'+str(level),'nodes':[i for i in roots if i not in nodes]+[node]} for level,node in enumerate(sorted(nodes,key=lambda i:data['nodes'][i]['name']))]
    data['scene']=0
    chunk=json.dumps(data,ensure_ascii=False,separators=(',',':')).encode()
    chunk+=b' '*((-len(chunk))%4)
    binary=raw[20+length:]
    path.write_bytes(struct.pack('<4sII',b'glTF',2,20+len(chunk)+len(binary))+struct.pack('<I4s',len(chunk),b'JSON')+chunk+binary)

"""以完整人体、未裁切衣面与真实动作验证行脚土地的旅衣和包袱。"""
import argparse
import json
import struct
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from runtime_emei import apply_surface_modifiers,restore_blink

parser=argparse.ArgumentParser(description='实测土地旅衣和行路包袱')
parser.add_argument('--source',type=Path,default=ROOT/'assets/灵脉纪_行脚土地.blend')
parser.add_argument('--game',type=Path,help='可选的实际游戏 GLB，用于核对导出材质')
parser.add_argument('--report',type=Path)
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
bpy.ops.wm.open_mainfile(filepath=str(args.source))
scene=bpy.data.scenes['行脚土地_编辑']
bpy.context.window.scene=scene
c=bpy.data.collections['GOD_TD']
rig=next(o for o in c.objects if o.type=='ARMATURE')
coat=c.objects['守脉袍_交领上衣']
body=next(o for o in c.objects if o.name.startswith('连续人体_'))
bag=c.objects['行脚衣_拼布扎口包袱']
parts=[o for o in c.objects if o.name.startswith('行脚衣_')]
straps=[o for o in parts if '布角' in o.name]
panels=[o for o in parts if '裁片厚度米' in o]
patches=[o for o in panels if any(s in o.name for s in ('补布','贴布','斜襟'))]
assert len(straps)==4 and len(patches)>=4,'包袱缺少承托带或旅衣未补缀'
mats={m for o in parts for m in o.data.materials}
assert {m.name for m in mats}=={'行脚布_栗壳麻褐','行脚布_退色蓝灰','行脚布_旧靛青','行脚布_原麻线'},'缺少分工明确的麻、棉旧布'
normal_images=set()
fabric_values={}
for mat in mats:
    shader=mat.node_tree.nodes.get('Principled BSDF')
    tex=shader.inputs['Base Color'].links[0].from_node.image
    normal=shader.inputs['Normal'].links[0].from_node
    normal_images.add(normal.inputs['Color'].links[0].from_node.image)
    assert tex.packed_file and tuple(tex.size)==(128,128),'染布图尺寸或嵌入错误'
    rough=shader.inputs['Roughness'].default_value
    relief=normal.inputs['Strength'].default_value
    tint=tuple(shader.inputs['Sheen Tint'].default_value[:3])
    assert .84<rough<.94 and .17<relief<.41,mat.name+'的光泽或织纹浮雕强度超出实布范围'
    assert 0<min(tint)<max(tint)<.12 and shader.inputs['Sheen Weight'].default_value>0,mat.name+'的纤维反光失去染色'
    fabric_values[mat.name]={'粗糙度':round(rough,4),'织纹法线强度':round(relief,4),'绒光颜色':[round(x,6) for x in tint]}
assert len(normal_images)==1 and all(tex.name.startswith('织物_平纹') and tex.packed_file for tex in normal_images),'未共用既有平纹法线'

def measure_pitch(plane,space):
    """量取三角形沿纹理两轴的斜率，按实际布面面积求单纱间距。"""
    basis=plane[:,1:]-plane[:,:1]
    edges=space[:,1:]-space[:,:1]
    area=np.linalg.norm(np.cross(edges[:,0],edges[:,1]),axis=1)*.5
    valid=(np.abs(np.linalg.det(basis))>1e-10)&(area>1e-12)
    derivatives=np.linalg.solve(basis[valid],edges[valid])
    pitches=np.linalg.norm(derivatives,axis=2)*1000/64
    axes=[]
    for axis in (0,1):
        order=pitches[:,axis].argsort()
        cumul=np.cumsum(area[valid][order])
        axes.append(round(float(pitches[order[np.searchsorted(cumul,cumul[-1]*.5)],axis]),3))
    return axes


pitch_records={}
for obj in [coat,bag,*panels]:
    mesh=obj.data
    mesh.calc_loop_triangles()
    faces=[t for t in mesh.loop_triangles if mesh.materials[t.material_index] in mats]
    uv=mesh.uv_layers.active.data
    axes=measure_pitch(np.asarray([[uv[i].uv[:] for i in t.loops] for t in faces]),
                       np.asarray([[mesh.vertices[i].co[:] for i in t.vertices] for t in faces]))
    target=(.39,.44) if obj==coat else (.53,.60) if obj==bag else (.45,.52)
    assert np.allclose(axes,target,rtol=.15),f'{obj.name} 经纬实距为 {axes} 毫米'
    pitch_records[obj.name]=axes

game_values={}
game_pitches={}
if args.game:
    with args.game.open('rb') as file:
        file.seek(12)
        length,kind=struct.unpack('<I4s',file.read(8))
        assert kind==b'JSON','游戏文件缺少 glTF 元数据'
        game=json.loads(file.read(length))
        length,kind=struct.unpack('<I4s',file.read(8))
        assert kind==b'BIN\x00','游戏文件缺少二进制网格块'
        binary=np.memmap(args.game,dtype='u1',mode='r',offset=file.tell(),shape=(length,))

    def read_values(index,width):
        a=game['accessors'][index]
        view=game['bufferViews'][a['bufferView']]
        dtype=np.dtype({5123:'<u2',5125:'<u4',5126:'<f4'}[a['componentType']])
        return np.ndarray((a['count'],width),dtype,binary,view.get('byteOffset',0)+a.get('byteOffset',0),
                          (view.get('byteStride',dtype.itemsize*width),dtype.itemsize))

    # 游戏网格已按材质合并。在静置姿态的肩胸、袋背凸面取样，避开同色裤装与线绳。
    lod=next(m for m in game['meshes'] if m['name']=='GOD_TD_LOD0')
    for primitive in lod['primitives']:
        name=game['materials'][primitive['material']]['name']
        if name not in {'行脚布_旧靛青','行脚布_退色蓝灰','行脚布_栗壳麻褐'}:
            continue
        xyz=read_values(primitive['attributes']['POSITION'],3)
        uv=read_values(primitive['attributes']['TEXCOORD_0'],2)
        indices=read_values(primitive['indices'],1).reshape(-1,3)
        x,height,front=xyz[indices].mean(axis=1).T
        chest=name=='行脚布_旧靛青'
        region=((np.abs(x)<.14)&(height>1.24)&(height<1.48)&(front>.075) if chest
                else (front<-.242)&(height>1.12)&(height<1.41))
        tris=indices[region]
        assert len(tris)>150,name+'游戏布面采样不足'
        measured=measure_pitch(uv[tris],xyz[tris])
        target=(.39,.44) if chest else (.53,.60)
        assert np.allclose(measured,target,rtol=.15 if chest else .35),name+'游戏局部纱线节距异常'
        game_pitches[name]={'采样部位':'前胸' if chest else '袋背','三角面数':len(tris),'经纬中位间距毫米':measured}
    assert len(game_pitches)==3,'游戏成衣缺少可测的胸襟或袋背布面'
    for material in game['materials']:
        name=material['name']
        if name not in fabric_values:
            continue
        sheen=material['extensions']['KHR_materials_sheen']
        tex=material['normalTexture']
        normal_image=game['images'][game['textures'][tex['index']]['source']]
        assert normal_image['name']==next(iter(normal_images)).name and 'bufferView' in normal_image,name+'游戏法线未嵌入'
        assert np.isclose(tex['scale'],fabric_values[name]['织纹法线强度']),name+'游戏凹凸强度与源件不符'
        assert np.isclose(material['pbrMetallicRoughness']['roughnessFactor'],fabric_values[name]['粗糙度']),name+'游戏粗糙度与源件不符'
        assert np.allclose(sheen['sheenColorFactor'],fabric_values[name]['绒光颜色'],atol=1e-6),name+'游戏边缘反光与源件不符'
        assert np.isclose(sheen['sheenRoughnessFactor'],.80),name+'绒光未保持漫散射'
        game_values[name]={
            '粗糙度':round(material['pbrMetallicRoughness']['roughnessFactor'],4),
            '织纹法线强度':round(tex['scale'],4),
            '法线贴图':normal_image['name'],
            '镜面反射系数':round(material['extensions']['KHR_materials_specular']['specularFactor'],4),
            '绒光颜色':[round(x,6) for x in sheen['sheenColorFactor']],
            '绒光粗糙度':round(sheen['sheenRoughnessFactor'],4)}
    assert game_values.keys()==fabric_values.keys(),'游戏中织物材质数量不符'
bm=bmesh.new()
bm.from_mesh(coat.data)
edges={e for e in bm.edges if e.is_boundary}
mouths=0
openings=[]
while edges:
    todo=[edges.pop()]
    rim=set()
    while todo:
        for v in todo.pop().verts:
            rim.add(v.index)
            for edge in v.link_edges:
                if edge in edges:
                    edges.remove(edge)
                    todo.append(edge)
    mouths+=1
    openings.append(rim)
bm.free()
assert mouths==4,'改作旅衣后原四处衣口被封闭或出现破洞'
for side,sign in [('L',1),('R',-1)]:
    wrist=rig.data.bones['wrist.'+side].head_local
    end=next(r for r in openings if all(coat.data.vertices[i].co.x*sign>.33 for i in r))
    center=sum((coat.data.vertices[i].co for i in end),Vector())/len(end)
    assert (center-wrist).length<.012,'收褶袖口未延至手腕'
    assert all(len([g for g in coat.data.vertices[i].groups if g.weight>0])<=4 and abs(sum(g.weight for g in coat.data.vertices[i].groups)-1)<1e-5 for i in end),'接腕袖口权重超出四影响或未归一'
assert not any(o.name.startswith(('守脉袍_腕箍.','守脉袍_袖缘.')) for o in c.objects),'旧硬筒残留在袖口'
for obj in parts:
    assert all(0<len(v.groups)<=4 and abs(sum(g.weight for g in v.groups)-1)<1e-5 for v in obj.data.vertices),obj.name+'存在无绑定、超四影响或权重未归一'
    bm=bmesh.new()
    bm.from_mesh(obj.data)
    assert all(e.is_manifold for e in bm.edges) and bm.calc_volume(signed=True)>0,obj.name+'的布料、线绳或包袱破面'
    bm.free()
for obj in panels:
    n,m=obj['顺布行列']
    thickness=[(obj.data.vertices[k+n*m].co-obj.data.vertices[k].co).length for k in range(n*m)]
    assert min(thickness)>.0008 and max(thickness)<.003,'补布或软带厚度异常'
    sides=[p for p in obj.data.polygons if min(p.vertices)<n*m<=max(p.vertices)]
    assert len(sides)==2*(n+m)-4 and all(p.use_smooth for p in sides),obj.name+'窄断面未保持连续'
    assert sum(e.use_edge_sharp for e in obj.data.edges)==2*len(sides),obj.name+'两侧折边未独立着光'
for mod in body.modifiers:
    if mod.type=='MASK':
        mod.show_viewport=False
graph=bpy.context.evaluated_depsgraph_get()
trousers=next(o for o in c.objects if o.name.startswith('训练内衫与长裤_')).copy()
trousers.data=trousers.data.copy()
c.objects.link(trousers)
for mod in list(trousers.modifiers):
    if mod.type!='ARMATURE':
        trousers.modifiers.remove(mod)
bm=bmesh.new()
bm.from_mesh(trousers.data)
bmesh.ops.delete(bm,geom=[v for v in bm.verts if not .31<v.co.z<.95],context='VERTS')
bm.to_mesh(trousers.data)
bm.free()

def collision(obj):
    mesh=obj.evaluated_get(graph).data
    mesh.calc_loop_triangles()
    points=[v.co.copy() for v in mesh.vertices]
    return BVHTree.FromPolygons(points,[tuple(t.vertices) for t in mesh.loop_triangles],all_triangles=True),points


modes=[]
failures=[]
labels=['站立','行走','奔跑','挥杖','受击','关节检查','缩地','招财','土遁']
for linear in [False,True]:
    if linear:
        # 按运行时导出的次序将皮肤细分、衣物厚度固化，然后限制每点至四骨。
        for obj in (body,coat,trousers):
            for mod in list(obj.modifiers):
                if mod.type in ('ARMATURE','MASK'):
                    obj.modifiers.remove(mod)
            bpy.context.view_layer.objects.active=obj
            apply_surface_modifiers(obj)
            restore_blink(obj,rig)
            for g in list(obj.vertex_groups):
                if g.name not in rig.data.bones:
                    obj.vertex_groups.remove(g)
            for v in obj.data.vertices:
                row=sorted([(g.group,g.weight) for g in v.groups if g.weight>0],key=lambda p:-p[1])
                total=sum(w for i,w in row[:4])
                for i,w in row[4:]:
                    obj.vertex_groups[i].remove([v.index])
                for i,w in row[:4]:
                    obj.vertex_groups[i].add([v.index],w/total,'REPLACE')
            obj.modifiers.new('四影响游戏蒙皮','ARMATURE').object=rig
    for obj in [*parts,coat,body,trousers]:
        next(m for m in obj.modifiers if m.type=='ARMATURE').use_deform_preserve_volume=not linear
    worst_patch=0
    worst_pack_gap=0
    deepest_pack_seat=0
    worst_strap=0
    for label in labels:
        rig.animation_data_create().action=bpy.data.actions[rig.name+'_'+label]
        rig.animation_data.action_slot=rig.animation_data.action.slots[0]
        for frame in (1,7,13,19,25):
            scene.frame_set(frame)
            skin,_=collision(body)
            garment,_=collision(coat)
            evaluated={o:collision(o) for o in parts}
            pocket=next(o for o in patches if '胸袋' in o.name)
            if any(evaluated[pocket][0].overlap(evaluated[o][0]) for o in straps if '过肩' in o.name):
                failures.append((label,frame,int(linear),pocket.name,'袋口穿入过肩布角'))
            for name,tree in [('接腕褶袖旅衣',garment),('放量裤腿',collision(trousers)[0])]:
                hits=len(tree.overlap(skin))
                if hits:
                    failures.append((label,frame,int(linear),name,'与完整皮肤交面',hits))
            pack=evaluated[bag][0]
            for obj in parts:
                tree,points=evaluated[obj]
                skin_hits=len(tree.overlap(skin))
                coat_hits=len(tree.overlap(garment))
                if skin_hits or coat_hits:
                    failures.append((label,frame,int(linear),obj.name,'人体和衣面交面',skin_hits,coat_hits))
                if obj in patches:
                    n,m=obj['顺布行列']
                    worst_patch=max(worst_patch,max(garment.find_nearest(points[k])[3] for k in range(0,n*m,5)))
                if obj in straps:
                    n,m=obj['顺布行列']
                    worst_strap=max(worst_strap,max(garment.find_nearest(points[j*m+m//2])[3] for j in range(2,round(n*.77),2)))
                    foot=points[(n-1)*m+m//2]
                    near,normal,_,dist=pack.find_nearest(foot)
                    inside=(foot-near).dot(normal)<0
                    worst_pack_gap=max(worst_pack_gap,0 if inside else dist)
                    deepest_pack_seat=max(deepest_pack_seat,dist if inside else 0)
                    if not tree.overlap(pack) or (not inside and dist>.002):
                        failures.append((label,frame,int(linear),obj.name,'脱离包袱',round(dist,5)))
    modes.append({'蒙皮':'游戏四影响线性' if linear else '源保体积','姿态数':45,'补片最大贴合间距毫米':round(worst_patch*1000,3),
                  '四带中段最大贴衣间距毫米':round(worst_strap*1000,3),'布角末端最大外露毫米':round(worst_pack_gap*1000,3),
                  '布角藏入包袱最大深度毫米':round(deepest_pack_seat*1000,3)})
    if worst_patch>.011:
        failures.append(('补片悬离衣面',worst_patch))
    if worst_strap>.020:
        failures.append(('布角悬离肩腰',worst_strap))
print('动作测量',modes,flush=True)
if failures:
    print('异常总数',len(failures),'各部件首例',list({(v[3],v[4]):v for v in reversed(failures) if len(v)>3}.values()),flush=True)
assert not failures,'旅衣或包袱动作未通过 '+str(failures[:5])
report={'原衣口数':mouths,'新增布料部件数':len(parts),'共用经纬法线数':len(normal_images),'包袱承重布角':len(straps),'动作抽样':modes,'结果':'通过'}
report.update({'经纬实测中位间距毫米':pitch_records,'源织物表面':fabric_values})
# 首版正式源的独立测量作为历史对照，当前值由上方三角面面积计权计算。
report['调整前留存实测经纬中位间距毫米']={'守脉袍_交领上衣':[5.752,5.580],'行脚衣_拼布扎口包袱':[1.166,1.225]}
if args.game:
    report['游戏织物材质回读']=game_values
    report['游戏近景网格纹距回读']=game_pitches
if args.report:
    args.report.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False),flush=True)

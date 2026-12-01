"""实测觉醒通宝及弦线的实体、穿孔和行脚葫芦吊耳随腰带的动作。"""
import argparse
import json
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from guardian_playback import lod_meshes,play_action


def parts_geometry(objects):
    points,triangles=[],[]
    for obj in objects:
        obj.data.calc_loop_triangles()
        start=len(points)
        triangles.extend(tuple(start+i for i in tr.vertices) for tr in obj.data.loop_triangles)
        points.extend(tuple(obj.matrix_world@v.co) for v in obj.data.vertices)
    return points,triangles


def wheel(points,triangles):
    # 只在测量副本合并 UV 及硬边拆点，保留游戏三角面的真实绕序。
    mesh=bpy.data.meshes.new('钱轮临时测量')
    mesh.from_pydata(points,[],triangles)
    mesh.update()
    bm=bmesh.new()
    bm.from_mesh(mesh)
    bpy.data.meshes.remove(mesh)
    bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=1e-7)
    remaining=set(bm.verts)
    coins=[]
    strings=[]
    while remaining:
        start=remaining.pop()
        component={start}
        stack=[start]
        while stack:
            for edge in stack.pop().link_edges:
                for v in edge.verts:
                    if v in remaining:
                        remaining.remove(v)
                        component.add(v)
                        stack.append(v)
        faces={f for v in component for f in v.link_faces}
        edges={e for v in component for e in v.link_edges}
        assert all(e.is_manifold and e.is_contiguous for e in edges),'钱轮或铜钱表面存在断边或相邻面反向'
        assert len(component)-len(edges)+len(faces)==0,'钱轮或铜钱未形成连续穿孔实体'
        pos=[v.co.copy() for v in component]
        center=Vector([(max(p[a] for p in pos)+min(p[a] for p in pos))/2 for a in range(3)])
        index={v:i for i,v in enumerate(component)}
        tris=[tuple(index[v] for v in f.verts) for f in faces]
        volume=sum((pos[a]-center).dot((pos[b]-center).cross(pos[c]-center))/6 for a,b,c in tris)
        assert volume>0,'钱轮或铜钱的整体法线朝内'
        if max(p.x for p in pos)-min(p.x for p in pos)>.2:
            strings.append(round(volume*1e6,4))
            continue
        tree=BVHTree.FromPolygons(pos,tris,all_triangles=True)
        depth=Vector((0,1,0))
        for x,z in [(0,0),(.009,.009),(-.009,.009),(.009,-.009),(-.009,-.009)]:
            for side in (-1,1):
                origin=center+Vector((x,.06*side,z))
                assert tree.ray_cast(origin,-side*depth,.12)[0] is None,'铜钱的中心或方孔角被遮挡'
        for d in [Vector((1,0,0)),Vector((-1,0,0)),Vector((0,0,1)),Vector((0,0,-1))]:
            hit,normal,_,dist=tree.ray_cast(center,d,.05)
            assert hit is not None and .0108<dist<.0112 and normal.dot(d)<-.98,'铜钱内孔壁的法线或方孔尺寸错误'
            h=[tree.ray_cast(center+d*.023+depth*.06*s,-depth*s,.12) for s in (-1,1)]
            assert all(p[0] is not None and p[1].dot(depth)*s>.98 for p,s in zip(h,(-1,1))),'铜钱正反面方向错误或钱肉缺失'
            thickness=abs(h[1][0].y-h[0][0].y)
            assert .0048<thickness<.0052,'铜钱正反面的间距异常'
        coins.append(round(volume*1e6,4))
    bm.free()
    assert len(coins)==8 and len(strings)==2,'觉醒外观中通宝与弦线数量错误'
    return {'八枚通宝有向体积立方厘米':sorted(coins),'两道弦线有向体积立方厘米':sorted(strings),
            '方孔两面通行射线数':len(coins)*10,'内壁与正反面方向':'通过','每件欧拉特征':0}


def reference(points):
    tree=KDTree(len(points))
    for i,p in enumerate(points):
        tree.insert(p,i)
    tree.balance()
    return tree


def flask(trees,tip):
    container,stopper,sling,lash=trees
    seat,normal,_,dist=container.find_nearest(tip)
    assert (tip-seat).dot(normal)<0 and .003<dist<.012,'挂耳下端未穿进葫芦颈部'
    contacts=[len(a.overlap(b)) for a,b in [(container,stopper),(container,sling),(sling,lash),(container,lash)]]
    assert all(contacts),'木塞、挂耳、壶颈或盘绳缺少实际咬合 '+str(contacts)
    return {'绳端埋入壶颈毫米':round(dist*1000,4),'壶与木塞交面数':contacts[0],'壶与吊绳交面数':contacts[1],
            '吊绳与盘绳交面数':contacts[2],'盘绳与壶交面数':contacts[3]}


def hang(label,rig,model,cord,belt,ring,faces,hook_faces):
    scene=bpy.context.scene
    graph=bpy.context.evaluated_depsgraph_get()
    vertices=sorted(set(i for face in faces for i in face))
    remap={v:i for i,v in enumerate(vertices)}
    tris=[tuple(remap[v] for v in tr) for tr in faces]
    hook_vertices=sorted(set(i for f in hook_faces for i in f))
    hook_index={v:i for i,v in enumerate(hook_vertices)}
    hook_tris=[tuple(hook_index[v] for v in f) for f in hook_faces]
    distances=[]
    positions=[]
    contacts=[]
    for clip in ['站立','行走','奔跑','挥杖','受击','关节检查','缩地','招财','土遁']:
        play_action(rig,[],clip,model)
        for frame in (1,7,13,19,25):
            scene.frame_set(frame)
            bpy.context.view_layer.update()
            mesh=cord.evaluated_get(graph).data
            p=sum((cord.matrix_world@mesh.vertices[i].co for i in ring),Vector())/len(ring)
            hook=BVHTree.FromPolygons([cord.matrix_world@mesh.vertices[i].co for i in hook_vertices],hook_tris,all_triangles=True)
            m=belt.evaluated_get(graph).data
            tree=BVHTree.FromPolygons([belt.matrix_world@m.vertices[i].co for i in vertices],tris,all_triangles=True)
            distances.append(tree.find_nearest(p)[3]*1000)
            positions.append(p)
            contacts.append(len(tree.overlap(hook)))
    assert max(distances)<2 and min(contacts)>0,label+'的吊耳首环未挂牢布带外表面 '+str((max(distances),min(contacts)))
    assert max((p-positions[0]).length for p in positions)>.01,label+'的挂点未随动作运动'
    return {'姿态数':len(distances),'吊耳首环中心至腰带外面最小毫米':round(min(distances),4),
            '吊耳首环中心至腰带外面最大毫米':round(max(distances),4),'绳端与布带正面每姿态最少交面数':min(contacts)},positions


parser=argparse.ArgumentParser(description='检查行脚土地的钱轮与葫芦挂接')
parser.add_argument('--source',type=Path,default=ROOT/'assets/灵脉纪_行脚土地.blend')
parser.add_argument('--game',type=Path,default=ROOT/'assets/runtime/gods/GOD_TD.glb')
parser.add_argument('--report',type=Path,default=ROOT/'docs/行脚土地装配检查.json')
parser.add_argument('--source-only',action='store_true',help='游戏导出前只测源件并打印源结果')
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
bpy.ops.wm.open_mainfile(filepath=str(args.source))
bpy.context.window.scene=bpy.data.scenes['行脚土地_编辑']
c=bpy.data.collections['GOD_TD']
rig=next(o for o in c.objects if o.type=='ARMATURE')
cord=c.objects['行脚物_系绳挂耳']
belt=c.objects['行脚衣_包袱腰布角左']
n,m=belt['顺布行列']
ring=list(range(8))
ring_coords=[(cord.matrix_world@cord.data.vertices[i].co).copy() for i in ring]
cord_coords=[(cord.matrix_world@v.co).copy() for v in cord.data.vertices]
cord_ref=reference(cord_coords)
tip=sum(cord_coords[-8:],Vector())/8
belt.data.calc_loop_triangles()
faces=[tuple(t.vertices) for t in belt.data.loop_triangles if all(i>=n*m for i in t.vertices)]
assert len(faces)==(n-1)*(m-1)*2,'没有取到布带单侧完整外表面'
face_count=len(faces)
outer_ref=reference([belt.matrix_world@belt.data.vertices[i].co for i in sorted(set(i for f in faces for i in f))])
cord.data.calc_loop_triangles()
hook_faces=[tuple(t.vertices) for t in cord.data.loop_triangles if all(i<16 for i in t.vertices)]
report={}
rig.data.pose_position='REST'
bpy.context.view_layer.update()
graph=bpy.context.evaluated_depsgraph_get()
report['源葫芦装配']=flask([BVHTree.FromPolygons(*parts_geometry([c.objects[name].evaluated_get(graph)]),all_triangles=True)
                    for name in ('行脚物_绳缚葫芦','行脚物_葫芦木塞','行脚物_系绳挂耳','行脚物_葫芦盘绳')],tip)
rig.data.pose_position='POSE'
report['可编辑源悬挂'],original=hang('源件',rig,'source',cord,belt,ring,faces,hook_faces)
print('正式源挂点测量',report['可编辑源悬挂'],flush=True)
report['可编辑源钱轮']=wheel(*parts_geometry(bpy.data.collections['GOD_TD_AWK'].objects))
if args.source_only:
    print(json.dumps(report,ensure_ascii=False),flush=True)
    sys.exit(0)
# 源人物采用保体积，GLB 采用线性蒙皮。格式保真度仅比较同一蒙皮算法。
for obj in (cord,belt):
    next(m for m in obj.modifiers if m.type=='ARMATURE').use_deform_preserve_volume=False
_,linear_source=hang('源四影响线性',rig,'source',cord,belt,ring,faces,hook_faces)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(args.game))
objects=[o for o in bpy.data.objects if o.type=='MESH']
lod=lod_meshes(objects,'glb','GOD_TD')[0]
rig=next(o for o in bpy.data.objects if o.type=='ARMATURE')
aura=next(o for o in objects if o.name.startswith('GOD_TD_AWKFX'))
report['实际GLB钱轮']=wheel(*parts_geometry([aura]))
scene=bpy.data.scenes.new('实际游戏配件姿态')
scene.collection.objects.link(rig)
scene.collection.objects.link(lod)
bpy.context.window.scene=scene
lod.data.calc_loop_triangles()
ids={mat.name:i for i,mat in enumerate(lod.data.materials)}
cord_ids=set()
faces=[]
flask_faces=[[],[],[],[]]
positions=[lod.matrix_world@v.co for v in lod.data.vertices]
for t in lod.data.loop_triangles:
    if t.material_index==ids['行脚_晒干葫芦']:
        flask_faces[0].append(tuple(t.vertices))
    if t.material_index==ids['行脚_山枣木'] and all(.21<positions[i].x<.28 and 1.14<positions[i].z<1.19 for i in t.vertices):
        flask_faces[1].append(tuple(t.vertices))
    if t.material_index==ids['行脚_麻绳']:
        cord_ids.update(t.vertices)
        if all(cord_ref.find(positions[i])[2]<.000015 for i in t.vertices):
            flask_faces[2].append(tuple(t.vertices))
        elif all(.19<positions[i].x<.30 and .96<positions[i].z<1.17 for i in t.vertices):
            flask_faces[3].append(tuple(t.vertices))
    if t.material_index==ids['行脚布_栗壳麻褐']:
        coords=[positions[i] for i in t.vertices]
        if all(outer_ref.find(p)[2]<.000015 for p in coords):
            faces.append(tuple(t.vertices))
# 游戏三角化可能改换四边形对角线。只认回读中属于这块外表的实际顶点与面。
assert len(faces)==face_count,'游戏近景网格无法重建左腰带外表面 '+str((len(faces),face_count))
ring=[]
for point in ring_coords:
    index=min(cord_ids,key=lambda i:(lod.matrix_world@lod.data.vertices[i].co-point).length_squared)
    assert (lod.matrix_world@lod.data.vertices[index].co-point).length<.000005,'游戏挂耳首圈顶点偏离源件'
    ring.append(index)
assert len(set(ring))==8,'游戏回读挂耳首圈不完整'
terminal=[min(cord_ids,key=lambda i:(positions[i]-p).length_squared) for p in cord_coords[-8:]]
assert len(set(terminal))==8 and all((positions[i]-p).length<.000005 for i,p in zip(terminal,cord_coords[-8:])),'游戏回读的壶颈绳端不完整'
report['实际GLB葫芦装配']=flask([BVHTree.FromPolygons(positions,tri,all_triangles=True) for tri in flask_faces],
                          sum((positions[i] for i in terminal),Vector())/8)
hook_faces=[f for f in flask_faces[2] if all(cord_ref.find(positions[i])[1]<16 for i in f)]
report['实际GLB悬挂'],game_positions=hang('游戏模型',rig,'glb',lod,lod,ring,faces,hook_faces)
errors=[(a-b).length for a,b in zip(linear_source,game_positions)]
error=max(errors)
assert error<.0001,'原生线性与游戏回读的挂点轨迹不符 '+str((errors.index(error),error))
report['源保体积与游戏首环最大位置差毫米']=round(max((a-b).length for a,b in zip(original,game_positions))*1000,4)
report['同为线性时源与游戏首环最大位置偏差毫米']=round(error*1000,4)
report['结果']='通过'
args.report.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False),flush=True)

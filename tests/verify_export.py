"""实际回读首批角色与场景，检查独立内容、材质、网格及米制尺寸。"""
import argparse
import json
import math
import shutil
import struct
import sys
from pathlib import Path

import bpy

ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser()
parser.add_argument('--format',choices=['glb','fbx'],default='glb')
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/灵脉纪_首批资产.blend'))
bpy.context.window.scene=bpy.data.scenes['青云庭院']
root=bpy.data.collections['灵脉纪_资产库']
bpy.context.scene.view_layers[0].layer_collection.children[root.name].exclude=False
bpy.context.scene.frame_set(1)
manifest=json.loads((ROOT/'catalogs/batch01.json').read_text())['资产']
assert len(manifest)==30 and sum(row['骨骼数']==0 for row in manifest)==26,'首批应有四个角色和二十六项场景模块'
reference={}
graph=bpy.context.evaluated_depsgraph_get()
for row in manifest:
    if row['骨骼数']:
        continue
    c=bpy.data.collections[row['标识']]
    meshes=[o for o in c.objects if o.type=='MESH']
    points=[]
    triangles=0
    for obj in meshes:
        evaluated=obj.evaluated_get(graph)
        mesh=evaluated.to_mesh()
        mesh.calc_loop_triangles()
        used={i for triangle in mesh.loop_triangles if triangle.area>0 for i in triangle.vertices}
        triangles+=sum(triangle.area>0 for triangle in mesh.loop_triangles)
        points.extend([(obj.matrix_world@mesh.vertices[i].co)[:] for i in used])
        evaluated.to_mesh_clear()
    reference[c.name]={'网格':{o.name for o in meshes},'三角面':triangles,'尺寸':[[min(p[axis] for p in points),max(p[axis] for p in points)] for axis in range(3)]}
rows=[row for row in manifest if args.format=='glb' or row['骨骼数']==0]
paths=[ROOT/'assets/runtime'/(row['标识']+'.glb') if row['骨骼数'] else ROOT/'assets/runtime/environment'/(row['标识']+'.glb') for row in rows] if args.format=='glb' else [ROOT/'exports/environment'/row['标识']/(row['标识']+'.fbx') for row in rows]
assert all(path.is_file() for path in paths),'首批角色或场景的游戏文件缺失，请先完整导出'
if args.format=='glb':
    actual={*list((ROOT/'assets/runtime').glob('*.glb')),*list((ROOT/'assets/runtime/environment').glob('*.glb'))}
    assert actual==set(paths),'首批游戏文件与清单不一致，存在缺失或过时文件'
results=[]
for row,path in zip(rows,paths):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if args.format=='glb':
        raw=path.read_bytes()
        assert raw[:4]==b'glTF','导出文件缺少 GLB 文件头'
        size,kind=struct.unpack_from('<II',raw,12)
        data=json.loads(raw[20:20+size])
        assert all('bufferView' in image for image in data.get('images',[])),'材质贴图没有内嵌'
        assert all('NORMAL' in p['attributes'] for mesh in data['meshes'] for p in mesh['primitives']),'游戏模型缺少法线'
        if row['骨骼数']:
            assert len(data['skins'])==1 and len(data['skins'][0]['joints'])==row['骨骼数'],'角色导出的骨架不完整'
            assert len(data.get('animations',[]))==3 and data.get('images'),'角色缺少检查动作或贴图'
        if row['骨骼数']==0:
            assert not data.get('skins') and not data.get('animations'),'场景模块混入了角色骨架或动作'
        bpy.ops.import_scene.gltf(filepath=str(path))
    if args.format=='fbx':
        spec=json.loads((path.parent/'materials.json').read_text())
        for material in spec['materials']:
            for key in ['texture','normalTexture']:
                if material[key]:
                    assert (path.parent/'textures'/material[key]).is_file(),'FBX 独立贴图缺失'
        bpy.ops.import_scene.fbx(filepath=str(path))
        assert not bpy.data.actions,'静态场景模块混入了动画'
        assert all(image.packed_file and image.size[0]>0 for image in bpy.data.images),'FBX 图片没有正确内嵌'
    rigs=[o for o in bpy.context.scene.objects if o.type=='ARMATURE']
    assert sum(len(o.data.bones) for o in rigs)==row['骨骼数'],'实际回读的骨骼数量不一致'
    meshes=[bpy.data.objects[n['name']] for n in data['nodes'] if 'mesh' in n] if args.format=='glb' else [o for o in bpy.context.scene.objects if o.type=='MESH']
    assert meshes,'实际回读没有网格'
    points=[]
    triangles=0
    for obj in meshes:
        assert obj.data.materials and obj.data.uv_layers,obj.name+'缺少材质或 UV'
        assert all(math.isfinite(value) for v in obj.data.vertices for value in v.co),obj.name+'存在非有限坐标'
        assert all(abs(n.vector.length-1)<.0005 for n in obj.data.corner_normals),obj.name+'法线不是单位向量'
        obj.data.calc_loop_triangles()
        triangles+=len(obj.data.loop_triangles)
        points.extend([(obj.matrix_world@v.co)[:] for v in obj.data.vertices])
        if row['骨骼数']:
            assert any(m.type=='ARMATURE' and m.object==rigs[0] for m in obj.modifiers),obj.name+'回读后蒙皮绑定丢失'
        if row['骨骼数']==0:
            assert all(t.area>0 for t in obj.data.loop_triangles),obj.name+'含零面积三角面'
    dimensions={}
    if row['骨骼数']==0:
        assert {o.name for o in meshes}==reference[row['标识']]['网格'],'场景模块混入其他资产或遗漏部件'
        assert triangles==reference[row['标识']]['三角面'],row['名称']+'实际回读面数与源文件不一致'
        bounds=[[min(p[axis] for p in points),max(p[axis] for p in points)] for axis in range(3)]
        error=max(abs(bounds[axis][end]-reference[row['标识']]['尺寸'][axis][end]) for axis in range(3) for end in range(2))
        assert error<.0001,row['名称']+'回读尺寸与源文件不一致：'+str(error)
        dimensions={'尺寸最大误差米':round(error,8),'源三角面':reference[row['标识']]['三角面']}
    if args.format=='fbx':
        assert triangles==sum(spec['triangles']),'FBX 实际三角面与说明不一致'
        unpacked=path.with_suffix('.fbm')
        if unpacked.exists():
            shutil.rmtree(unpacked)
    results.append({'文件':str(path.relative_to(ROOT)),'类型':row['类型'],'骨骼数':row['骨骼数'],'网格数':len(meshes),'三角面':triangles,
                    **dimensions,'法线':'单位向量','大小字节':path.stat().st_size,'结果':'实际回读检查通过'})
report='导出检查.json' if args.format=='glb' else '场景FBX检查.json'
(ROOT/'docs'/report).write_text(json.dumps(results,ensure_ascii=False,indent=2)+'\n')
print('首批'+str(len(results))+'项'+args.format.upper()+'实际回读、部件隔离、尺寸与网格检查通过。')

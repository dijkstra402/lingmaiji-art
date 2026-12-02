"""在真实胸盾铸坯上量取浮雕深浅，并检查标准材质的锻磨图片。"""
import argparse
import json
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix,Vector
from mathutils.bvhtree import BVHTree

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from rushou_relief import relief_height
from guardian_playback import lod_meshes

parser=argparse.ArgumentParser(description='检查蓐收连续浮雕和锻磨表面')
parser.add_argument('--format',choices=['source','glb','fbx'],default='source')
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/灵脉纪_蓐收.blend'))
records=[]
probes=[('鼻梁',0,.008),('鼻头',0,-.015),('鼻孔',.011,-.017),('鼻孔上缘',.011,-.012),('眉弓',.044,.043),('眼窝',.045,.020),('口缝',0,-.041),('下唇',0,-.047),('边界',.08316,.02277)]
for name in ['蓐收饰_胸前兽面_连续铸金兽面','守衡盾_兽面_连续铸金兽面']:
    obj=bpy.data.objects[name]
    matrix=Matrix(obj['局部变换'])
    inverse=matrix.inverted()
    mesh=obj.data
    mesh.calc_loop_triangles()
    tree=BVHTree.FromPolygons([inverse@v.co for v in mesh.vertices],[tuple(t.vertices) for t in mesh.loop_triangles],all_triangles=True)
    depth={}
    for label,x,z in probes:
        hit,_,_,_=tree.ray_cast((x,-.15,z),(0,1,0),.20)
        assert hit is not None,name+'缺少实际表面：'+label
        depth[label]=float(-hit.y-.007)
        if label!='边界':
            assert abs(depth[label]-float(relief_height(x,z)))<.0012,name+'实际曲面丢失浮雕：'+label
    assert depth['眉弓']-depth['眼窝']>.007,name+'眉弓和眼窝没有实物层次'
    assert depth['鼻孔上缘']-depth['鼻孔']>.001,name+'鼻孔没有实际凹刻'
    assert depth['下唇']-depth['口缝']>.001,name+'口缝没有实际凹刻'
    assert abs(depth['边界'])<.0005,name+'铸坯边界未收平'
    inlay=bpy.data.objects[name.replace('_连续铸金兽面','_鼻孔口缝玄铁镶刻')]
    fits=[]
    for i in range(0,len(inlay.data.vertices),10):
        center=sum((inverse@v.co for v in inlay.data.vertices[i:i+10]),Vector((0,0,0)))/10
        hit,_,_,_=tree.ray_cast((center.x,-.15,center.z),(0,1,0),.20)
        assert hit is not None,name+'镶线离开实际铸坯'
        fits.append(hit.y-center.y)
    assert min(fits)>-.0003 and max(fits)<.00085,name+f'镶线埋入过深或悬空：{min(fits)*1000:.4f}～{max(fits)*1000:.4f}毫米'
    records.append({'名称':name,'实例比例':float(matrix.to_scale().x),'局部实测深度毫米':{k:v*1000 for k,v in depth.items()},
                    '实际深度毫米':{k:v*1000*matrix.to_scale().x for k,v in depth.items()},'镶线中心相对表面毫米':[min(fits)*1000,max(fits)*1000]})
chest_inverse=Matrix(bpy.data.objects['蓐收饰_胸前兽面_连续铸金兽面']['局部变换']).inverted()


def roughness_pixels(mat):
    socket=mat.node_tree.nodes.get('Principled BSDF').inputs['Roughness']
    assert socket.is_linked and socket.links[0].from_node.type=='TEX_IMAGE',mat.name+'没有标准粗糙度图片'
    image=socket.links[0].from_node.image
    assert tuple(image.size)==(512,512) and image.colorspace_settings.name=='Non-Color',mat.name+'图片尺寸或色彩空间错误'
    pixels=np.asarray(image.pixels[:],dtype=np.float32).reshape(512,512,4)
    assert np.isfinite(pixels).all() and .02<float(pixels[:,:,0].std())<.06,mat.name+'表面变化失效'
    assert float(pixels[:,:,0].min())>=.25 and float(pixels[:,:,0].max())<=.65,mat.name+'反光层次超出本批范围'
    return image,pixels


surfaces=[]
for name in ['蓐收_锻金甲','蓐收_浅鎏金','蓐收_玄铁深槽']:
    mat=bpy.data.materials[name]
    image,pixels=roughness_pixels(mat)
    surfaces.append({'材质':name,'粗糙度范围':[float(pixels[:,:,0].min()),float(pixels[:,:,0].max())],'图片尺寸':list(image.size)})
    image.pixels.foreach_set(np.full(pixels.size,.5,dtype=np.float32))
    rejected=False
    try:
        roughness_pixels(mat)
    except AssertionError:
        rejected=True
    assert rejected,name+'真实损坏图片未被拒绝'
    image.pixels.foreach_set(pixels.ravel())
    roughness_pixels(mat)
runtime=[]
if args.format!='source':
    bpy.ops.wm.read_factory_settings(use_empty=True)
    path=ROOT/'assets/runtime/gods/GOD_RS.glb' if args.format=='glb' else ROOT/'exports/GOD_RS/GOD_RS.fbx'
    if args.format=='glb':
        bpy.ops.import_scene.gltf(filepath=str(path))
    if args.format=='fbx':
        bpy.ops.import_scene.fbx(filepath=str(path))
        spec=json.loads((path.parent/'materials.json').read_text())
        for row in surfaces:
            record=next(m for m in spec['materials'] if m['name']==row['材质'])
            assert record['surfaceTexture'],row['材质']+'没有写出实际游戏表面图'
            image=bpy.data.images.load(str(path.parent/'textures'/record['surfaceTexture']))
            pixels=np.asarray(image.pixels[:],dtype=np.float32).reshape(image.size[1],image.size[0],4)
            assert .02<float(pixels[:,:,3].std())<.06,row['材质']+'游戏光滑度图丢失变化'
    for obj in lod_meshes(list(bpy.data.objects),args.format,'GOD_RS'):
        obj.data.calc_loop_triangles()
        faces=[tuple(t.vertices) for t in obj.data.loop_triangles if obj.data.materials[t.material_index].name.split('.')[0]=='蓐收_锻金甲']
        ids=sorted({v for f in faces for v in f})
        indices={v:i for i,v in enumerate(ids)}
        transform=chest_inverse@obj.matrix_world
        tree=BVHTree.FromPolygons([transform@obj.data.vertices[i].co for i in ids],[tuple(indices[v] for v in f) for f in faces],all_triangles=True)
        errors=[]
        for label,x,z in probes:
            hit,_,_,_=tree.ray_cast((x,-.15,z),(0,1,0),.20)
            assert hit is not None,obj.name+'丢失浮雕表面：'+label
            errors.append(abs((-hit.y-.007)*1000-records[0]['局部实测深度毫米'][label]))
        assert max(errors)<.002,obj.name+'距离整理或导出改变实际浮雕分面'
        runtime.append({'网格':obj.name,'最大深度误差毫米':max(errors)})
suffix='' if args.format=='source' else args.format.upper()
(ROOT/'docs'/('蓐收兽面'+suffix+'检查.json')).write_text(json.dumps({'浮雕实测':records,'锻磨表面':surfaces,'实际距离网格':runtime,'损坏恢复':'三张真实粗糙度图片置平后均被拒绝，恢复后通过','美术状态':'仍待整体近景与动作验收'},ensure_ascii=False,indent=2)+'\n')
print('胸盾连续浮雕深浅、标准锻磨图片与真实损坏恢复检查通过。',flush=True)

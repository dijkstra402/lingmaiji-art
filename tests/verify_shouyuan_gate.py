"""检查相对链接迁移、驻守落地、通道净空及独立游戏模块。"""
import json
import math
import shutil
import struct
import tempfile
from pathlib import Path

import bpy
from mathutils import Vector

ROOT=Path(__file__).resolve().parents[1]
assets=ROOT/'assets'
source=assets/'灵脉纪_守渊关关前.blend'
runtime=assets/'runtime/environment/SM_ShouyuanPass.glb'
manifest=json.loads((ROOT/'catalogs/shouyuan_gate.json').read_text())
report={}
bpy.ops.wm.open_mainfile(filepath=str(source))
libraries=[l.filepath for l in bpy.data.libraries]
assert set(libraries)=={'//灵脉纪_首批资产.blend','//灵脉纪_镇脉神将.blend'},'外部源文件未使用相对路径'
with tempfile.TemporaryDirectory(prefix='灵脉纪关隘-') as tmp:
    moved=Path(tmp)/source.name
    shutil.copyfile(source,moved)
    for path in libraries:
        (Path(tmp)/path[2:]).symlink_to(assets/path[2:])
    bpy.ops.wm.open_mainfile(filepath=str(moved))
    assert all(not lib.is_missing for lib in bpy.data.libraries),'移动目录后未加载实际关联库'
    group=bpy.data.collections['关前_青云模块与驻守神将']
    assert len(group.objects)==len(manifest['外部实例']),'场景实例数量与游戏清单不符'
    for record in manifest['外部实例']:
        obj=group.objects[record['名称']]
        assert obj.instance_collection.library and obj.instance_collection.name==record['模块'],'共享模型没有通过链接实例加载'
        assert (obj.location-Vector(record['位置'])).length<.0001 and (obj.scale-Vector(record['缩放'])).length<.0001,'实例位姿不能由清单恢复'
        assert abs(obj.rotation_euler.z-math.radians(record['绕竖轴角度']))<.0001,'实例朝向与摆放表不符'
        folder=manifest['神将目录'] if record['模块']=='GOD_ZM' else manifest['共享环境目录']
        assert (assets/'runtime'/folder/(record['模块']+'.glb')).is_file(),'清单引用的现有游戏模块缺失'
    assert len(bpy.data.collections['GOD_ZM'].objects)>100,'迁移后神将集合未实际加载'
    scene=bpy.context.scene
    dep=bpy.context.evaluated_depsgraph_get()
    planted=[]
    for entry in dep.object_instances:
        obj=entry.object
        if obj.name.startswith('守脉袍_云履纳底.'):
            sole=min((entry.matrix_world@v.co for v in obj.data.vertices),key=lambda p:p.z)
            planted.append(sole)
    assert len(planted)==2,'未核实两侧脚掌的实际蒙皮位置'
    for name in ['关前全景','神将值守近景']:
        camera=bpy.data.objects[name]
        target=group.objects['镇脉神将关前驻守'].matrix_world@Vector((0,-.13,1.685))
        hit,_,_,_,obj,_=scene.ray_cast(dep,camera.location,(target-camera.location).normalized(),distance=30)
        assert hit and obj.library and obj.library.filepath.endswith('镇脉神将.blend'),'镜头内的神将头部被遮挡'
    report['相对链接移动重开']='通过'
    report['外部实例数']=len(group.objects)


raw=runtime.read_bytes()
data=json.loads(raw[20:20+struct.unpack_from('<I',raw,12)[0]])
assert not data.get('skins') and not data.get('animations'),'独立关隘重复嵌入了神将'
assert all('bufferView' in i and 'uri' not in i for i in data['images']),'独立游戏模块含外部图片依赖'
names=[node['name'] for node in data['nodes']]
for prefix in ['守关石道','关体错缝青石','拱券与拱脚石','守脉盟_垂幡','关额_守渊关','幡绸金线','关外远山']:
    assert any(n.startswith(prefix) for n in names),'独立模块缺失'+prefix
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(runtime))
scene=bpy.context.scene
dep=bpy.context.evaluated_depsgraph_get()
gaps=[]
for sole in planted:
    hit,p,_,_,obj,_=scene.ray_cast(dep,sole+Vector((0,0,.20)),Vector((0,0,-1)),distance=.40)
    assert hit and obj.name.startswith('守关石道') and abs(sole.z-p.z)<.009,'靴底与独立游戏石道未接触'
    gaps.append(round(sole.z-p.z,6))
report['双侧靴底与石道间隙米']=gaps
for x in (-1.55,-.75,.35,1.55):
    for z in (.15,1.0,2.15):
        hit,*_=scene.ray_cast(dep,Vector((x,-.72,z)),Vector((0,1,0)),distance=5)
        assert not hit,'进关路线被实体占用'
    for y in (-6.7,-2.21,.15,2.11,4.86,7.63):
        hit,p,_,_,obj,_=scene.ray_cast(dep,Vector((x,y,.50)),Vector((0,0,-1)),distance=.75)
        assert hit and obj.name.startswith('守关石道') and abs(p.z)<.012,'铺道断开或塔板高差过大'
hit,p,_,_,obj,_=scene.ray_cast(dep,Vector((.02,2.04,2.0)),Vector((0,0,1)),distance=3)
assert hit and obj.name.startswith('拱券') and 3.98<p.z<4.12,'门券净高和游戏文件形体不符'
report['实际门洞净高米']=round(p.z,4)
report['抽查通道净宽米']=3.10
report['游戏三角面']=sum(data['accessors'][p['indices']]['count']//3 for mesh in data['meshes'] for p in mesh['primitives'])
report['源文件字节']=source.stat().st_size
report['独立模块字节']=runtime.stat().st_size
report['游戏模块回读']='通过'
(ROOT/'docs/守渊关关前检查.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False),flush=True)

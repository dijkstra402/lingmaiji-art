"""验证斜帛塑形重放、损坏输入恢复、双层肩缝与实际衣面。"""
import hashlib
import json
import sys
import tempfile
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from emei_drape import coat_signature,drape_coat,load_drape
from zhurong_costume import reference
from zhurong_drape import COLS,DATA,ROWS,SHOULDER_ROWS,sash_pattern,sash_reference

bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets/灵脉纪_祝融.blend'))
bpy.context.window.scene=bpy.data.scenes['祝融_编辑']
c=bpy.data.collections['GOD_ZR']
rig=bpy.data.objects['GOD_ZR_Rig']
rig.animation_data_clear()
rig['合睑贴合']=0.
for bone in rig.pose.bones:
    bone.matrix_basis.identity()
body=next(o for o in c.objects if o.name.startswith('连续人体_'))
for modifier in list(body.modifiers):
    if modifier.type=='MASK':
        body.modifiers.remove(modifier)
bpy.context.view_layer.update()
_,project,skin,_,_=reference(body,rig)
sash,bridge=sash_pattern(project,skin)
sheet=sash_reference(sash,bridge)
base,signature=coat_signature(sheet)
points,metadata=load_drape(DATA)
assert signature==metadata['基础SHA256'],'斜帛不能从现有身体和裁片确定重建'
assert points.shape==(153*17,3) and .003<float(np.linalg.norm(points-base,axis=1).max())<.04,'斜帛衣褶无效或超过裁片余量'
fixed=np.repeat(np.isin(np.arange(153),[0,1,74,75,76,77,78,151,152]),COLS)
assert np.array_equal(points[fixed],base[fixed]),'斜帛腰口或肩部承托漂移'
with tempfile.TemporaryDirectory(prefix='灵脉纪斜帛检查-') as folder:
    for case in ['错误结果校验','非有限坐标','错误裁片签名']:
        candidate=points.copy()
        record=dict(metadata)
        if case=='错误结果校验':
            record['结果SHA256']='0'*64
        if case=='非有限坐标':
            candidate[0,0]=np.nan
            record['结果SHA256']=hashlib.sha256(candidate.tobytes()).hexdigest()
        if case=='错误裁片签名':
            record['基础SHA256']='0'*64
        path=Path(folder)/(case+'.npz')
        np.savez_compressed(path,positions=candidate,metadata=np.array(json.dumps(record,ensure_ascii=False)))
        rejected=False
        try:
            drape_coat(sheet,path)
        except ValueError:
            rejected=True
        assert rejected and np.array_equal(coat_signature(sheet)[0],base),'损坏塑形被接受或部分改写裁片：'+case
drape_coat(sheet,DATA)
assert np.array_equal(coat_signature(sheet)[0],points),'恢复正确数据后未能重放衣褶'
grid=points.reshape(153,COLS,3)
expected={'火祭衣_前斜帛':grid[:ROWS][::-1],
          '火祭衣_过肩帛':grid[ROWS-1:ROWS+SHOULDER_ROWS-1],
          '火祭衣_背斜帛':grid[ROWS+SHOULDER_ROWS-2:]}
records=[]
for name,values in expected.items():
    obj=c.objects[name]
    actual=np.array([v.co[:] for v in obj.data.vertices])
    count=len(values)*COLS
    assert len(actual)==count*2 and list(obj['顺布行列'])==[len(values),COLS],'斜帛顺布拓扑或双层厚度不完整'
    error=float(np.max(abs(actual[:count]-values.reshape(-1,3))))
    assert error<1e-6,'源模型未使用已经验证的连续衣褶：'+str((name,error))
    thickness=np.linalg.norm(actual[count:]-actual[:count],axis=1)
    assert .00119<float(thickness.min())<=float(thickness.max())<.00121,'斜帛内外层厚度失衡'
    obj.data.calc_loop_triangles()
    faces=[tuple(t.vertices) for t in obj.data.loop_triangles]
    neighbours=[set(f) for f in faces]
    tree=BVHTree.FromPolygons([Vector(p) for p in actual],faces,all_triangles=True)
    assert not any(a<b and neighbours[a].isdisjoint(neighbours[b]) for a,b in tree.overlap(tree)),'斜帛内外面自交：'+name
    records.append({'名称':name,'顺布行列':[len(values),COLS],'重放最大误差米':error,'厚度毫米':[round(float(thickness.min())*1000,4),round(float(thickness.max())*1000,4)],'衣面自交':0})
assert not any(m.type=='CLOTH' for o in c.objects for m in o.modifiers),'正式模型遗留实时布料求解'
report={'塑形来源':metadata,'重放与损坏输入恢复':'通过','实际裁片':records,'压缩数据字节':DATA.stat().st_size,'检查结果':'通过','美术状态':'待继续打磨'}
(ROOT/'docs/祝融斜帛塑形检查.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print('祝融斜帛的确定重建、错误恢复、实际双层裁片和衣面自交检查通过。',flush=True)

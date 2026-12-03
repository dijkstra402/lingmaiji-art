"""实测已登记神灵的合睑属性与形态是否按原关键帧连续求值。"""
import json
import sys
from pathlib import Path

import bpy

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from god_assets import GODS

records=[]
errors=[]
for god in GODS.values():
    bpy.ops.wm.open_mainfile(filepath=str(ROOT/'assets'/('灵脉纪_'+god['title']+'.blend')))
    bpy.context.window.scene=bpy.data.scenes[god['title']+'_编辑']
    rig=bpy.data.objects[god['id']+'_Rig']
    blink=bpy.data.actions[rig.name+'_眨眼']
    curve=next(f for layer in blink.layers for strip in layer.strips for f in strip.channelbag(blink.slots[0]).fcurves if f.data_path=='["合睑贴合"]')
    authored={int(point.co.x):float(point.co.y) for point in curve.keyframe_points}
    meshes=[o for o in bpy.data.collections[god['id']].objects if o.type=='MESH' and o.data.shape_keys and '合睑贴合' in o.data.shape_keys.key_blocks]
    assert len(meshes)>=2,'缺少实际眼睑形态'
    rig.animation_data_create().action=blink
    rig.animation_data.action_slot=blink.slots[0]
    samples=[]
    for frame in [1,9,10,11,12,13,14,15,16,17,25,16,11,1]:
        bpy.context.scene.frame_set(frame)
        bpy.context.view_layer.update()
        expected=authored[frame]
        actual=float(rig['合睑贴合'])
        weights=[float(o.data.shape_keys.key_blocks['合睑贴合'].value) for o in meshes]
        if max([abs(actual-expected),*[abs(v-expected) for v in weights]])>1e-6:
            errors.append((god['title'],frame,expected,actual,weights))
        samples.append({'帧':frame,'原关键帧值':expected,'实际属性值':actual,'实际形态权重':weights})
    for label,frame,expected in [('站立',1,0.),('眨眼',11,.5),('站立',1,0.)]:
        action=bpy.data.actions[rig.name+'_'+label]
        rig.animation_data.action=action
        rig.animation_data.action_slot=action.slots[0]
        bpy.context.scene.frame_set(frame)
        bpy.context.view_layer.update()
        if abs(float(rig['合睑贴合'])-expected)>1e-6:
            errors.append((god['title'],'动作切换',label,frame,float(rig['合睑贴合'])))
    records.append({'角色':god['title'],'正反播放采样':samples,'动作切换复位':'通过'})
assert not errors,'小数合睑权重被取整或未正确驱动：'+str(errors[:12])
(ROOT/'docs/合睑连续控制检查.json').write_text(json.dumps(records,ensure_ascii=False,indent=2)+'\n')
print('已登记神灵的连续合睑、形态驱动与切换复位检查通过。',flush=True)

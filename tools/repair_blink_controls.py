"""更新现有神灵源文件的合睑浮点曲线，不改变关键帧与模型几何。"""
import json
import sys
from pathlib import Path

import bpy

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from god_assets import GODS
from guardian_eyelids import normalize_blink_control

records=[]
for god in GODS.values():
    path=ROOT/'assets'/('灵脉纪_'+god['title']+'.blend')
    bpy.ops.wm.open_mainfile(filepath=str(path))
    bpy.context.preferences.filepaths.save_version=0
    count=normalize_blink_control(bpy.data.objects[god['id']+'_Rig'])
    bpy.context.scene.frame_set(bpy.context.scene.frame_current)
    bpy.ops.wm.save_as_mainfile(filepath=str(path),compress=True)
    records.append({'角色':god['title'],'已更新合睑曲线':count,'修改范围':'浮点求值标志，关键帧与几何保留'})
(ROOT/'docs/合睑曲线迁移.json').write_text(json.dumps(records,ensure_ascii=False,indent=2)+'\n')
print('三位神灵的现有合睑曲线已更新为浮点求值。',flush=True)

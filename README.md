# 灵脉纪原创美术资产

面向 Unity 2022.3.62f3c1 的国风仙侠模型工程。美术方向为蜀地竹林、青灰石阶、深色木构和青金服饰，坠星区域使用蓝紫晶体。

模型通过 Blender 制作，保留可编辑网格、骨骼、权重和材质。人物首先完成身体比例、头脸、服装与关节，再扩展门派和剧情角色。场景通过独立建筑、植被、山石和道具模块搭建。

## 本地制作

```sh
../.tools/Blender.app/Contents/MacOS/Blender --background --factory-startup --python tools/build_library.py
../.tools/Blender.app/Contents/MacOS/Blender --background --python tests/verify_library.py
../.tools/Blender.app/Contents/MacOS/Blender --background --python tools/export_batch.py
../.tools/Blender.app/Contents/MacOS/Blender --background --python tests/verify_export.py
```

预览与游戏导出按脚本参数生成，均在本地运行。临时预览不提交，角色与场景材质共享以控制空间。每批的实际检查结果记录到 `docs/进度.md`。

默认游戏导出使用 GLB，包含骨骼、蒙皮、检查动作及内嵌贴图，可在支持 glTF 的工具中读取。Unity 需要直接导入 FBX 时，运行 `tools/export_batch.py -- --format fbx`，输出到忽略提交的 `exports` 目录。FBX 当前导出绑定姿势与蒙皮，动作保留在 Blender 和 GLB 中。

## 完整范围

四种玩家体型、六门派服装、NPC 与怪物首领、十五位神灵及觉醒外观、服装配件武器、坐骑宠物，以及策划地图所需场景模块。当前正在制作首批，不代表全量完成。

原游戏策划来自 `dijkstra402/xianxia-online` 的 `94c86439` 版本。NPC 怪物首领约 200 个为策划合计目标，坐骑 143 与文末 65 存在冲突，详细内容目录仍需逐项细化。当前世界配置 56 个区域，不等于所有策划场景已经制作完成。

# 灵脉纪美术资产

面向 Unity 2022.3.62f3c1 的国风仙侠模型工程。美术方向为蜀地竹林、青灰石阶、深色木构和青金服饰，坠星区域使用蓝紫晶体。

模型通过 Blender 制作，保留可编辑网格、骨骼、权重和材质。人物首先完成身体比例、头脸、服装与关节，再扩展门派和剧情角色。场景通过独立建筑、植被、山石和道具模块搭建。

成女精修底模保存在 `assets/灵脉纪_成女精修.blend`，采用真实 1.70 米成女体型与 187 根骨骼，包含独立盘发、闭唇口腔和十一种动作，作为后土与后续成女造型的制作基础。衣装沿用守脉袍进行体型适配。后土在独立文件继续制作礼服、觉醒与三种神技，底模验收不能代替角色验收。结构检查通过后仍保留待美术验收状态。

重建使用 `tools/build_female.py`，源检查使用 `tests/verify_female.py`。通过 `tools/export_emei.py -- --asset female --format glb` 生成三级游戏模型，使用 `tests/verify_female_exports.py` 实际回读。需要 Unity 时将格式改为 `fbx`，再运行 `python3 tools/preview_unity.py --asset female`；检查使用本机 Unity 2022.3.62f3c1，静音运行，成功后自动清除一次性工程。

成女与后土共用匹配原UV的官方CC0女性皮肤底图，原图和校验记录位于 `vendor/makehuman/female`。`tools/female_skin.py` 随成女重建生成一张1024像素粗糙度，区分额鼻、眼周、脸颊和唇部，并覆盖后土领口露出的完整颈前。用Blender运行 `tests/verify_female_skin.py -- --asset female --format source`，将角色改为 `houtu`、格式改为 `glb` 或 `fbx` 可分别检查真实源与三级导出。皮肤改动后先重建成女，再重建后土；Unity近景另通过均匀表面图对照确认分区参与实际着色。

后土源文件为 `assets/灵脉纪_后土.blend`，编辑场景为“后土_编辑”。独立赭金礼服包含四合云肩与山河细绣、原生布料塑形的赤褐长褶裙、双垂帛、透雕山冠和闭合链环组佩；六峰岩嶂作为可开关的觉醒附加层，与人物共用204根骨骼。厚德、地动、归土三段神技连同基础动作和表情共十四段。人物仍待近景与动作美术验收，当前体型、衣料层次、冠饰雕刻和法相造型都可以继续编辑。

使用 `tools/build_houtu.py` 重建；更改原始裙片时加 `-- --sculpt-cloth` 重新求解；改动人体、裙片或腿部动作后，加 `-- --sculpt-motion` 重新制作行走、奔跑、弯膝与倒地的逐帧修形。动作修形使用标准形态键，静态原生衣褶与固定裙腰保留，游戏端播放已制作的动作。`tests/verify_houtu.py` 检查两种蒙皮共380姿态、实际衣装皮肤间隙、冠佩与岩体实体；`tests/verify_female.py -- --asset houtu` 独立检查真实成女骨点、眼口与发际。游戏导出使用 `tools/export_guardian.py -- --asset houtu --format glb`，实际回读使用 `tests/verify_female_exports.py -- --asset houtu`；本机Unity先导出同版FBX，再运行 `python3 tools/preview_unity.py --asset houtu`。正常与觉醒各三个距离场景，共用身体、骨架、动作和图片。 在Blender选中 `GOD_HT_Rig`，可在动作编辑器选择十四段动作；裙摆形态可以在对应衣装对象的形态键面板继续编辑。

Unity 导入器已修正创建材质、重导入纹理时丢失模型映射的问题。已有工程请重新运行“灵脉纪”菜单下对应角色的导入命令，更新实际材质绑定和预制体。

后土绢带与悬佩另有 `tests/verify_houtu_waist.py`，使用 `-- --format source`、`glb` 或 `fbx` 检查源与实际三级游戏模型。检查真实闭合绢带、删面后的拒绝与恢复、衣装之间的交面和悬佩复位，十四段动作各取第1、7、9、13、17、19、25帧；第9与17帧覆盖悬佩的正负摆动峰值。源检查两种蒙皮，游戏格式检查实际四影响线性结果。正常领袖、头脸及任意新增动作仍需各自验收。

领口与斜襟由 `tools/houtu_collar.py` 随后土重建，保留原有环向可编辑拓扑及颈肩权重。`tests/verify_houtu_collar.py` 采用同样的三种格式参数，检查领内皮肤完整、双层衣片的实体与实际游戏薄层保留，并回读七类动作的五个关键帧。完整源回归另将新包边、斜襟和金线纳入380姿态检查。本机Unity包含正面、斜侧与背面的领肩近景。

后土五岳山冠由 `tools/houtu_crown.py` 制作，可直接用 Blender 后台执行该脚本重建冠饰，也随 `tools/build_houtu.py` 整体生成。中岳65毫米、左右各48与35毫米，山片1.4毫米厚，曲面冠座1.6毫米厚，五枚玉心各有真实镶口和连接杆。`tests/verify_houtu_crown.py` 通过 `-- --format source`、`glb`、`fbx` 分别检查36个实体、15个通孔采样、30处壁厚探针、实际镶托连接、正负转头及复位。源另验证封孔损坏拒绝恢复、发肤间隙和重复重建一致性。

后土发型由 `tools/houtu_groom.py` 随角色整体重建。72束顺梳发片、320根渐细发际丝、双侧各四束耳侧发，以及24束扁椭圆盘髻共用原有两张1024×512图集；玉簪按新盘髻收短。`tests/verify_houtu_hair.py` 使用 `-- --format source`、`glb`、`fbx` 检查实际图集、发际覆盖、盘髻实体与动作穿肤；源两种蒙皮共70姿态，两种游戏格式各三级105姿态。Unity另保留耳侧发际与后盘髻特写。数值检查不能代替发丝层次、五官和整套服装的最终近景验收。

## 本地制作

```sh
../.tools/Blender.app/Contents/MacOS/Blender --background --factory-startup --python-exit-code 1 --python tools/build_library.py
../.tools/Blender.app/Contents/MacOS/Blender --background --python-exit-code 1 --python tests/verify_library.py
../.tools/Blender.app/Contents/MacOS/Blender --background --python-exit-code 1 --python tools/export_batch.py
../.tools/Blender.app/Contents/MacOS/Blender --background --python-exit-code 1 --python tests/verify_export.py
```

预览与游戏导出按脚本参数生成，均在本地运行。临时预览不提交，角色与场景材质共享以控制空间。每批的实际检查结果记录到 `docs/进度.md`。

首批默认导出三十项 GLB：四位旧人物保存在 `assets/runtime`，包含骨骼、蒙皮、三个检查动作及内嵌贴图；二十六项独立场景模块保存在 `assets/runtime/environment`，不包含骨骼或动作。导出会应用场景修改器并清理无效面，不修改可编辑源文件。

只生成场景可用 `tools/export_batch.py -- --category environment`。增加 `--assets SM_RockLarge SM_Cave` 只更新指定资产，其他文件保留原字节；与类别冲突时在读取源文件前报错。Unity 需要 FBX 时，增加 `--format fbx`，场景输出到忽略提交的 `exports/environment/模型标识`，包含内嵌图片、独立贴图和材质说明。首批角色 FBX 当前保留绑定姿势与蒙皮，动作保存在 Blender 和 GLB 中。

运行 `tests/verify_export.py` 实际回读全部 GLB；增加 `-- --format fbx` 回读二十六项场景 FBX。检查独立部件、源文件尺寸、UV、材质、法线与三角面。运行 `tools/render_environment.py -- --asset SM_Roof` 从实际 GLB 静音预览，增加 `--format fbx` 改看 FBX；缺文件时先明确报错，重新导出后可恢复。

## 青云建筑屋面

首批源文件中的屋顶、山门、亭子和石灯使用分片板瓦、筒瓦、圆瓦当、滴水、卷云脊饰及檐下椽檩。陶瓦与老木共用四张 512 像素底色和切线法线图片，保留可编辑的独立构件；木构按望板、椽、檩和博缝板合并，避免逐根木条生成独立对象。石灯屋顶按自身宽度调整高度和铺瓦密度，总高约 1.33 米。

```sh
../.tools/Blender.app/Contents/MacOS/Blender --background --python-exit-code 1 --python tests/verify_architecture.py
../.tools/Blender.app/Contents/MacOS/Blender --background --python-exit-code 1 --python tools/render_environment.py -- --view eave
../.tools/Blender.app/Contents/MacOS/Blender --background --python-exit-code 1 --python tools/render_environment.py -- --asset SM_Pavilion --view underside
```

板瓦、筒瓦、滴水和瓦当检查闭合拓扑、正向体积与完整表面自交，另检查小比例边界和可导出材质。搭接区域使用相同采样和固定对角线，不能随意改回独立非平面四边形，以免薄层穿插。源文件与游戏文件的最新检查见 `docs/青云建筑检查.json`。当前屋顶、山门、亭子、石灯分别约 17.0、8.9、21.1、3.9 万三角面，仍需距离层级及游戏场景性能调校；木构、柱础与整院搭建也继续保留待打磨状态。

## 青云山石

大、中、小岩石，以及崖壁、河岸、洞口共使用二十六块独立岩体。原生凸包确定主要断面，体素重构提供均匀雕刻网格，再整理风化层和岩层起伏。网格使用局部原点，组合中的倾斜岩石仍按最低点对齐基准高度，便于继续调整摆放与雕刻。

各模块内部共享一套烘焙底色和切线法线。大岩石、崖壁、河岸、洞口底色为 2048 像素，中、小岩石底色为 1024 像素，法线均为 1024 像素。原始材质“青云山石_离线塑形材质”保留在源文件中供重烘焙；游戏材质直接使用图片，不依赖程序化凹凸或逐面苔藓材质切换。

```sh
../.tools/Blender.app/Contents/MacOS/Blender --background --python-exit-code 1 --python tests/verify_rocks.py
python3 tests/verify_export_selection.py
../.tools/Blender.app/Contents/MacOS/Blender --background --python-exit-code 1 --python tools/render_environment.py -- --asset SM_Cave --view front
```

回归检查完整岩体的闭合、自交、尺寸、UV 重叠、已占用像素及法线方向；会实际制造 UV 重叠再恢复。洞口另外检查人物通行净空。源文件检查见 `docs/青云山石检查.json`，GLB 与 FBX 回读还比较源文件的有效三角面数量。预览支持 `--normal-off` 关闭图片法线，用于区分着色问题和几何问题。

继续手工编辑可直接选择这些独立网格；运行 `build_library.py` 会重建源文件，因此手工调整应先保存或回写制作参数。当前山石保留近景雕刻细节，运行时距离层级、碰撞代理与完整地形拼接仍需继续制作。

## 青云草木

草簇、灌木、两组竹丛和乔木使用独立叶型、闭合薄叶、叶柄与分级枝条。叶片保留尖端、曲率和中脉起伏，竹节并入秆体轮廓，竹梢逐渐收细。乔木主干与七根主枝通过原生 Skin 构造、体素重构与曲面整理形成连续网格，根颈扩展并以平面落地；侧枝从真实主枝表面接入。

五类共用叶脉、木皮和竹青纤维三套底色与切线法线，共六张图片。叶脉图为 1024 像素，木皮与竹青为 512 像素；按 RGBA8 完整 mip 估算约 16 MiB，实际平台压缩由游戏导入设置决定。叶型与明暗变体复用图集分区，枝条环缝与端面分别整理 UV。叶片使用实体厚度，不依赖透明裁切。

```sh
../.tools/Blender.app/Contents/MacOS/Blender --background --python-exit-code 1 --python tests/verify_plants.py
../.tools/Blender.app/Contents/MacOS/Blender --background --python-exit-code 1 --python tools/render_environment.py -- --asset SM_Tree --view foliage
../.tools/Blender.app/Contents/MacOS/Blender --background --python-exit-code 1 --python tools/render_environment.py -- --asset SM_BambooA --view foliage
```

检查覆盖每片叶子的闭合、正体积、自交和图集范围，叶根须进入实际叶柄内部；草根须落地，乔木主枝须连续、闭合且无非邻面自交。另移动真实叶根制造悬空，再复位检查恢复。报告见 `docs/青云草木检查.json`，游戏文件另做 GLB 与 FBX 实际回读。

当前保留近景制作密度，距离层级、碰撞与游戏风动仍待制作；独立草木模块不代表竹海或完整地图已经完成。所有细节可在源文件中继续编辑，运行制作脚本会按参数重建。

## 四体型连续人体

`assets/灵脉纪_四体型.blend` 保存成男、成女、少年、少女四种独立比例。人体使用固定版本的 MakeHuman CC0 图形数据，配有面部、手指、脚趾和肢体分段骨骼；来源与完整许可见 [第三方资产来源](docs/第三方资产来源.md)。每个体型有 164 根骨骼、四影响蒙皮和八种基础动作。训练服、发髻、眉毛和指甲单独保留可编辑网格。模型仍在美术打磨阶段。

```sh
../.tools/Blender.app/Contents/MacOS/Blender --background --python-exit-code 1 --python tests/verify_human_data.py
../.tools/Blender.app/Contents/MacOS/Blender --background --factory-startup --python-exit-code 1 --python tools/build_bodies.py
../.tools/Blender.app/Contents/MacOS/Blender --background --python-exit-code 1 --python tests/verify_bodies.py
../.tools/Blender.app/Contents/MacOS/Blender --background --python-exit-code 1 --python tools/render_preview.py -- bodies
../.tools/Blender.app/Contents/MacOS/Blender --background --python-exit-code 1 --python tools/render_preview.py -- male-face
../.tools/Blender.app/Contents/MacOS/Blender --background --python-exit-code 1 --python tools/export_bodies.py
../.tools/Blender.app/Contents/MacOS/Blender --background --python-exit-code 1 --python tests/verify_body_exports.py
```

直接编辑时切换到“编辑成男”“编辑成女”“编辑少年”或“编辑少女”场景，选择实际骨架进入姿态模式。展示场景使用集合实例节省空间。身体和内衫的“服装遮挡裁切”修改器隐藏衣内表面；关闭它可编辑完整人体，“服装可见区域”组只控制显示，不参与骨骼权重。

预览还支持 `female-face`、`hand`、`hand-back` 和 `bodies-pose`。源文件与 GLB 内嵌眼球贴图，透明通道必须保留，否则外层角膜会遮住眼白。四体型 GLB 保存在 `assets/runtime/bodies`，与首批 61 骨骼人物分别保存，不能直接混用动作骨骼名称。

## 峨嵋门派外观

`assets/灵脉纪_峨嵋剑修.blend` 保存成男守脉剑修与独立云岫剑。月白守脉袍包含单侧交领、云山织锦、护山剑纹、叠叶肩甲、玉腰牌、独立前后袍片和双飘带。保留 164 根基础骨骼，增加 16 根服装与武器挂点骨骼（含左右袖肘支撑）、7 根发束骨骼，共 187 根；前后袍骨对应实际髋膝位置。

头脸保留连续拓扑与原始 UV，增加收细眉形、侧扫前发、长发、上下各 16 颗牙齿、牙龈和舌部。眼睑、眉部与嘴角复用固定版本 CC0 面部姿态，提供眨眼、微笑、凝神三种表情，连同八种基础动作一并保存在源文件和游戏导出中。

中立唇形采用同一原生闭唇姿态校准，人体与口腔基础坐标共同调整，仍能通过下颌关节张嘴。眉毛使用 512×128 细丝裁切图并共享原材质，保留实体眉丝与睫毛，不增加材质分段。

手部保留连续人体原有的甲床、UV 和权重，分别绘制十指自然甲色、半月与游离缘，移除叠放甲片；右手握姿按实际掌面和指腹接触调校。青黛云履包含开放靴口、朝内衬层、独立纳底、侧襟、缉边、针脚和卷云绣，仍使用原有脚踝关节和共享材质。

皮肤使用匹配原始 UV 的官方 CC0 青年底色，保留唇色、关节暖色与甲床绘色；来源校验见 `vendor/makehuman/皮肤来源.json`。人体增加一档“近景皮肤曲面”修改器，关闭即可编辑原始 13,380 顶点结构。游戏端应用曲面并重新截取四影响权重，底色合成为一张 2048 像素图片。

```sh
../.tools/Blender.app/Contents/MacOS/Blender --background --factory-startup --python-exit-code 1 --python tools/build_emei.py
../.tools/Blender.app/Contents/MacOS/Blender --background --python-exit-code 1 --python tests/verify_emei.py
../.tools/Blender.app/Contents/MacOS/Blender --background --python-exit-code 1 --python tests/verify_emei_head.py
../.tools/Blender.app/Contents/MacOS/Blender --background --python-exit-code 1 --python tests/verify_emei_skin.py
../.tools/Blender.app/Contents/MacOS/Blender --background --python-exit-code 1 --python tests/verify_emei_fabrics.py
../.tools/Blender.app/Contents/MacOS/Blender --background --python-exit-code 1 --python tests/verify_emei_finish.py
../.tools/Blender.app/Contents/MacOS/Blender --background --python-exit-code 1 --python tests/verify_emei_tailoring.py
../.tools/Blender.app/Contents/MacOS/Blender --background --python-exit-code 1 --python tests/verify_emei_drape.py
../.tools/Blender.app/Contents/MacOS/Blender --background --python-exit-code 1 --python tests/verify_emei_waist.py
../.tools/Blender.app/Contents/MacOS/Blender --background --python-exit-code 1 --python tests/verify_emei_limbs.py
../.tools/Blender.app/Contents/MacOS/Blender --background --python-exit-code 1 --python tests/verify_emei_bracers.py
../.tools/Blender.app/Contents/MacOS/Blender --background --python-exit-code 1 --python tools/render_preview.py -- emei-front
../.tools/Blender.app/Contents/MacOS/Blender --background --python-exit-code 1 --python tools/export_emei.py
../.tools/Blender.app/Contents/MacOS/Blender --background --python-exit-code 1 --python tests/verify_emei_exports.py
```

预览支持 `emei-front`、`emei-back`、`emei-detail`、`emei-hem`、`emei-pose`、`emei-sword`，以及手背、握剑、云履近景 `emei-hand`、`emei-grip`、`emei-boots`。直接编辑使用“峨嵋剑修_编辑”与“云岫剑_编辑”场景。角色 GLB 位于 `assets/runtime/characters`；原点在剑格中心、剑尖朝正 Z 的独立武器位于 `assets/runtime/weapons`。

头脸预览支持 `emei-face`、`emei-profile`、`emei-blink`、`emei-smile`、`emei-focus`。使用 `hair_tail0` 至 `hair_tail2` 调整后发，使用 `hair_fringe0.L/R` 与 `hair_fringe1.L/R` 调整前发。发束已经绑定并检查变形，实时物理仍需游戏端配置。

内袖末段贴合人体，使用“内袖在护腕内收口”修改器和“内袖收口”组平滑裁切，袖口藏在护腕内。该组只控制显示，不参与骨骼权重；关闭修改器可编辑完整内衫，原有躯干和裤腿遮挡规则独立保留。

月白绢和内衫共用平纹法线，青黛绫使用斜纹法线，均为可导出的 512 像素图片，并区分三种粗糙度。布料首套 UV 按实际尺寸调整经纬密度，袖面纵向采用实际弧长，闭合环缝保持完整重复周期；人体皮肤原始 UV 保留。修改裁片尺寸后需要重新运行制作脚本，避免沿用旧织纹密度。

肩甲在厚度之后使用 Blender 原生面积加权法线，避免窄侧面拉偏外表面高光；可在源文件中关闭“甲片面积加权法线”对照，几何位置保持一致。Unity 导入器保留 FBX 原始法线，重复导入会恢复该设置。

袖筒统一跟随臂部关节，肘部使用半角骨骼、局部裁剪余量与固化的曲面整理；交领和云肩采用躯干与锁骨权重，避免抬臂牵拉领肩。四体型和门派角色的挥剑均从右肩外侧抬臂，源文件与游戏回读检查实际关节位置。肩袖回归同时检查完整袖面自交和肘前后每圈的全部顶点。

前发采用二十六束错长窄束和五十二根近景散丝，沿原头皮与实际发层接出。根、侧缘与梢端共用原图集裁切，避免宽发片的硬接缝。`tests/verify_emei_groom.py -- --format source|glb|fbx` 可检查真实尺寸、层间接缝、图集、穿肤和复位。游戏放大预览可用 `tools/render_runtime.py -- --view hairline` 或 `--view profile`。

底发保留实心承托，外层发际在边缘加密后渐隐；前发和鬓发使用同图另一分区的侧缘裁切。发根为闭合发量，束发绦采用约六毫米宽的开放薄环，随 `hair_tail0` 转动；其余发束关节与原有动画保持一致。

束腰上下开放并保留向内厚度，双飘带上缘藏入带内并固定于腰骨。四片长袍与飘带共用约十一点五厘米的腰部过渡，飘带沿用前袍片的髋膝方向与基础动作，保留独立编辑和摆动；行走与奔跑另有逐帧烘焙的位置修正。

胸腰衣褶通过 Blender 原生 Cloth 离线塑形，领肩、交领和腰口固定，腋侧另留活动余量；交领、绣线和腰带重新贴合塑形后的衣面。源文件重放 `assets/sculpts/峨嵋上衣塑形.npz`，不保留模拟缓存或运行时布料求解。改动原始成男裁片后，先运行 `tools/sculpt_emei_coat.py` 重新塑形，再运行 `tools/build_emei.py`；基础签名不一致时制作脚本会明确拒绝沿用旧数据。

当前仅制作成男外观，仍需人物定型、其他体型和布料物理。骨骼动作与抽样穿插检查均在本地运行，不能代替最终美术验收。

### 运行时距离层级与 Unity

角色 GLB 使用三个标准场景共享一套骨架、材质、贴图与十一种动作，默认场景只显示 LOD0。每级合为一个蒙皮网格，仍分别有 18、18、15 个材质分段，不能把一个网格误认为一次绘制；最新实际面数记录在 `catalogs/emei.json`。近景保留原有细节，只清理无效面；中远景逐级减少细丝、口腔内件和皮肤面数，并保留贴近叠放的衣片，避免露出内层。皮肤和局部艺术色合成为 2048 像素底色，源文件保留原图与顶点绘色。墨发共用一对 1024×512 双区底色与切线法线，分开处理发际和前发侧缘裁切；云肩门徽逐段贴合实际外层，避免长线穿过弧面。

```sh
../.tools/Blender.app/Contents/MacOS/Blender --background --python-exit-code 1 --python tools/export_emei.py -- --format fbx
../.tools/Blender.app/Contents/MacOS/Blender --background --python-exit-code 1 --python tests/verify_emei_fbx.py
../.tools/Blender.app/Contents/MacOS/Blender --background --python-exit-code 1 --python tools/render_runtime.py -- --lod 0 --view face
python3 tools/preview_unity.py
```

FBX、独立 PNG 和材质描述输出到 `exports/CHR_M01_EM01`，不重复提交二进制。把该完整文件夹复制到 Unity 工程的 `Assets/LingMaiJi/CHR_M01_EM01`，并把 `unity/Editor` 下两份脚本放到 `Assets/Editor`；安装并启用 URP 14 后，执行“灵脉纪 → 导入峨嵋守脉剑修”。导入器建立 URP 材质、保留方向法线、发际裁切、眼球透明与十一种 Generic 动作，生成三级 LOD 预制体。当前骨架包含两根袖肘辅助骨，使用 Blender 标准局部半角旋转约束维持体积，导出时逐帧烘焙；飘带绑定位置与腰部动作也已更新，旧角色包需要整包重新生成，旧动作不能单独替换新骨架。袖筒两端开放，包含向内厚度与独立内衬；袖缘与缉线跟随同一袖圈权重。屏幕高度阈值为 60%、25%、3%；可在目标游戏场景继续调校。当前材质说明使用 `alphaMode` 区分不透明、裁切和混合；旧导出包需用当前脚本重新生成完整目录，不能只替换导入器。

本地 Unity 检查脚本使用已安装的 2022.3.62f3c1 与 URP 14.0.12，实际检查重复导入、缺失材质描述后的恢复、网格与权重、材质贴图、动作变形与复位，并静音渲染三个层级及挥剑、屈肘、侧脸、胸腰衣褶和奔跑腰线等近景，共十三个视角。织物另做近景与法线开关对照，证明图片参与实际着色。另核对行走与奔跑的实际飘带骨骼位移。成功后删除一次性工程缓存，保留 JSON 报告和最新预览。可用 `--unity` 指定编辑器路径；全过程不使用云端 CI。

## 镇脉神将

`assets/灵脉纪_镇脉神将.blend` 保存土系守脉盟神灵、独立镇关长戟和觉醒附加外观。复用精修连续成男人体、内衫与云履，重新缝合连续武服，外层制作玄漆胸背甲、腹部札片、八十片裙甲、三叠肩甲、胫甲、兜鍪护翎和赤缨。胸肩根据实际衣面与完整皮肤拟合，盔壳根据头部凸包拟合，腿部截面按骨骼权重筛选，不能混入同高度的手部顶点。

近景保留胸盔如意云纹、甲缘包金、裙甲压线、铆接、四条盔脊、护翎脉纹与七十二束实体赤缨；胫甲具有起伏中脊，月牙刃使用连续曲线轮廓。赤缨、细裙甲包边与袖口缉线在距离模型中使用原生有限平面简化，保留截面，避免常规塌缩产生回读零法线。材质与图片在各距离层级复用。

头脸在原连续拓扑上细化眉骨、颧弓和下颌，重做剑眉与三片连续短须，沿用原有面部关节。髭须沿唇峰向嘴角梳开，颏须沿下颌收尖。眉毛、睫毛、髭须与颏须共用一张 512×512 裁切图集，近景保留渐细须丝。脸上沿额肌、眉间与鼻唇沟塑造浅纹，须根和颊部保留细微色差。微肌理和局部皮纹共同烘入一张 2048 像素切线法线，原始皮肤 UV 可继续编辑。

骨架共 209 根关节，包含两根武服肩部支撑与二十处腰甲铰链。每片首排札甲以上缘为支点，使用 Blender 原生旋转复制与角度限制，只随同侧腿向体外开启；前后甲片分别响应，保持刚性与腰口连接。三种独立神技演示为破阵、军魂、守关，连同八种基础动作及三种面部表情共十四段。动作演示不包含游戏中的伤害、护盾或服务器规则。

两条承重革带从前胸跨过衣肩落至背甲，采用鞣革、反革衬底、铜扣和贯穿调节孔。铆脚嵌入前后硬甲，鞍缝留在近景。

武服以原生精确布尔连接衣身和双袖，清除短边后以固定种子的 QuadriFlow 重布为连续四边面，保留领、腰和双袖口。原生 Cloth 离线塑形四十八帧，仅保留压缩坐标与校验值；肩颈和肘部另留渐进活动松量，圆领与缉线重新贴合。颈侧、腋下和肘部单独整理权重，两根辅助肩骨在前摆时渐进支撑衣料，十四段动作均保存实际关键帧。源文件和游戏文件都不需要运行时 Cloth。

原始裁片变化后使用 `tools/build_guardian.py -- --sculpt-cloth` 重新生成塑形；正常重建会严格校验 `assets/sculpts/镇脉武服塑形.npz` 的基型与结果，拒绝损坏或不匹配的数据。

```sh
../.tools/Blender.app/Contents/MacOS/Blender --background --python-exit-code 1 --python tools/build_guardian.py
../.tools/Blender.app/Contents/MacOS/Blender --background --python-exit-code 1 --python tests/verify_guardian.py
../.tools/Blender.app/Contents/MacOS/Blender --background --python-exit-code 1 --python tests/verify_guardian_face.py
../.tools/Blender.app/Contents/MacOS/Blender --background --python-exit-code 1 --python tests/verify_guardian_skin_detail.py
../.tools/Blender.app/Contents/MacOS/Blender --background --python-exit-code 1 --python tests/verify_guardian_tailoring.py
../.tools/Blender.app/Contents/MacOS/Blender --background --python-exit-code 1 --python tests/verify_guardian_harness.py -- --report docs/镇脉神将革带检查.json
../.tools/Blender.app/Contents/MacOS/Blender --background --python-exit-code 1 --python tests/verify_guardian_clearance.py
../.tools/Blender.app/Contents/MacOS/Blender --background --python-exit-code 1 --python tools/export_guardian.py
../.tools/Blender.app/Contents/MacOS/Blender --background --python-exit-code 1 --python tests/verify_guardian_exports.py
```

增加 `-- --format fbx` 导出或检查 FBX。角色 GLB 位于 `assets/runtime/gods/GOD_ZM.glb`，正常与觉醒各三级场景，共用同一组身体网格、骨架、动作和图片；觉醒只增加神环与镇印网格。独立武器位于 `assets/runtime/weapons/WPN_JI_ZM01.glb`。FBX 和独立贴图按需生成到 `exports/GOD_ZM` 与 `exports/WPN_JI_ZM01`，材质说明包含距离网格、觉醒网格和发光参数。

Unity 将完整神将 FBX 目录复制到 `Assets/LingMaiJi/GOD_ZM`，复制 `unity/Editor` 下两份脚本到 `Assets/Editor` 后使用“灵脉纪/导入镇脉神将”。预制体默认关闭 `GOD_ZM_AWKFX`，启用该对象即可切换觉醒，身体与关节保持共用。`python3 tools/preview_unity.py --asset guardian` 在本机版本中执行静音检查，成功后删除一次性工程与缓存。

`tools/render_guardian.py` 默认读取源文件静音预览；可选 `--format glb` 或 `--format fbx`，`--view` 支持正面 front、背面 back、头盔 face、面部 portrait、侧脸 profile、胸甲 armor、持握 grip、独立长戟 weapon 和觉醒 awakening。使用 `--pose 破阵 --frame 13` 查看动作峰值；面部近景可用 `--pose 眨眼`、`微笑` 或 `凝神`，加 `--skin-normal off` 对照关闭肤质法线的实际着色。直接编辑使用“镇脉神将_编辑”和“镇关长戟_编辑”场景，正常与觉醒共用身体，不能将两者当作两个独立基础角色。

眨眼按实测眼球弧面制作，内外眼角渐停，眉弓位移在头骨局部空间检查。人体和睫缘的“合睑贴合”相对形态键让上睑沿角膜外壳落下，源文件保留可编辑笼形。导出时分别细分中立与矫正形状，再在三级成品网格上恢复稀疏位移和动作。眼窝返折处保留连续的睑缘拓扑。Blender 回读 FBX 时会自动连接重合端点，预览与检查脚本解除该锁定以回放原有睑骨位置曲线。Unity 本地预览读取头脸检查报告，逐骨核对闭眼峰值转角和位移。重制头脸后先运行头脸检查和 FBX 导出，再运行 Unity 预览。

实体检查验证甲片厚度、闭合、体积、关节与动作恢复；动作间隙检查在两种蒙皮下取九种动作的五个关键帧，共九十姿态，使用未隐藏的完整皮肤，不能靠衣内裁切隐藏穿插。游戏文件另实际回读，检查图片、单位法线、四影响蒙皮、六个场景和真实动作变形。当前仍需继续美术定型、实时表现及游戏场景性能调校；完整神灵进度见后续章节与 `docs/进度.md`。

## 行脚土地

`assets/灵脉纪_行脚土地.blend` 保存土系中立神、独立山枣曲木杖和“八路通商”觉醒钱轮。造型采用行商老者的灰白须发、补缀旅衣、四角背囊、旧布小帽和绳缚葫芦。可以分别编辑人物、木杖与觉醒外观。人物保留 209 根骨骼，包含手指、面部和服装辅助关节。缩地、招财、土遁为本批制作的三段神技演示动作。

```sh
../.tools/Blender.app/Contents/MacOS/Blender --background -noaudio --factory-startup --python-exit-code 1 --python tools/build_earthgod.py
../.tools/Blender.app/Contents/MacOS/Blender --background -noaudio --factory-startup --python-exit-code 1 --python tools/export_guardian.py -- --asset earthgod
../.tools/Blender.app/Contents/MacOS/Blender --background -noaudio --factory-startup --python-exit-code 1 --python tools/export_guardian.py -- --asset earthgod --format fbx
../.tools/Blender.app/Contents/MacOS/Blender --background -noaudio --factory-startup --python-exit-code 1 --python tests/verify_guardian_exports.py -- --asset earthgod
python3 tools/preview_unity.py --asset earthgod
```

共用口唇检查使用 `tests/verify_lips.py -- --asset emei|guardian|earthgod|zhurong --format source|glb|fbx`，覆盖真实四影响、三级导出、下颌张口、表情过渡、嘴角抬升和复位。峨嵋游戏近景可用 `tools/render_runtime.py -- --view face --pose 微笑 --frame 13` 本地静音生成。

独立检验入口为 `tests/verify_earthgod_face.py`、`verify_earthgod_costume.py`、`verify_earthgod_props.py`、`verify_earthgod_assembly.py` 与 `verify_earthgod_cap.py`。实际游戏文件的近景可通过 `tools/render_guardian.py -- --asset earthgod --format glb --view portrait` 生成。Unity 使用“灵脉纪/导入行脚土地”菜单，所需完整 FBX 包按需生成到 `exports/GOD_TD`。头脸已收薄唇体并修复唇内返折，旅衣与布帽按实际毫米尺度校准纤维。实际地图里的整体风格与同屏性能仍需联调。

## 祝融

`assets/灵脉纪_祝融.blend` 保存火系输出神的身体、火祭衣冠与“焚天真身”三重焰翼，觉醒保留十八片分层焰羽和金焰火芯。按主线 C3 神迹的五方神选择制作。露臂斜帛、朱黑分片祭衣、赤铜护臂、七焰冠、额心丹焰与丹髓项珠均为独立可编辑部件；胸前火脉按静止坐标绘制并烘入游戏皮肤底色。火冠保留鎏钉与细脉，布料使用约0.38／0.42毫米的经纬纹距。

斜帛以连续前、肩、后中面进行原生Cloth离线塑形，再拆成65×17、25×17、65×17的双层可编辑裁片；腰口渐收，缉边贴合实际衣褶。连续权重整理后两层共用四影响蒙皮，原生三角化在变形前固定薄层分面。普通重建严格重放压缩塑形数据，不保留实时布料或物理缓存；改变裁片后用 `tools/build_zhurong.py -- --sculpt` 重新求解。

祝融的头发保留两张既有1024×512图集，重梳64束低起伏发片、320根渐细发际丝与双侧共八束鬓发；盘髻底部按实际头皮整理，保持原骨架与材质。`tests/verify_zhurong_hair.py` 检查真实根梢尺寸、图集与UV损坏后的拒绝及恢复、底发边缘覆盖和两种源蒙皮；加 `-- --format glb` 或 `-- --format fbx` 回读三级完整头发，检查穿肤和动作复位。

护臂使用背侧开放的1.8毫米弧面薄甲、伸出甲口的革衬、两道带孔扣带、圆角双扣和三片镂空焰纹；焰纹复用七焰冠轮廓。源文件每侧四个可编辑部件，仍共用原有前臂关节和铜、鎏金、皮革材质。`tests/verify_zhurong_bracer.py` 检查壁厚、闭合结构、真实孔位和实际封孔后的拒绝与恢复，加 `-- --format glb` 或 `-- --format fbx` 检查三级游戏模型及五种动作的穿肤和复位。近景入口为 `tools/render_guardian.py -- --asset zhurong --view bracer` 或 `--view bracer-back`，游戏文件加 `--format glb`。

束腰采用双层叠合革鞓、鞍缝、贴缝革袢和镂空火纹带钩，四条调节孔轴真正贯穿两层皮革；钩首穿孔后在内侧回勾。带下裙片固定到腰骨，下方按整圈一致的权重过渡到两段袍骨；双层厚度和分面在变形前形成，再共同蒙皮。源回归检查两种蒙皮共260个姿态，游戏回读另检查四片完整裙面在三级行走、奔跑、倒地和关节检查中的自交。`tests/verify_zhurong_belt.py` 检查真实孔壁、叠合间隙、钩首接触、封孔损坏后的拒绝与恢复，以及完整皮肤和衣料的动作分层；加 `-- --format glb` 或 `-- --format fbx` 回读三级游戏文件。静音近景为 `tools/render_guardian.py -- --asset zhurong --view belt-clasp`，腰围可用 `--view belt` 或 `--view belt-back`，游戏文件加 `--format glb`。

火祭履每侧保留炭布靴身、千层纳底、皮包头、朱绢后襟、折口、压边及两组实体针脚。长裤在靴口内真实收口，覆盖区共用小腿承托；鞋底按完整下足包络制作，纳底针脚实际嵌入外沿。`tests/verify_zhurong_footwear.py` 检查薄壁、真实靴口封堵后的拒绝与恢复、鞋头覆盖、针脚接触及两种源蒙皮共80个姿态；加 `-- --format glb` 或 `-- --format fbx` 回读三级鞋履与完整长裤。近景入口为 `tools/render_guardian.py -- --asset zhurong --view footwear` 或 `--view footwear-back`，游戏文件加 `--format glb`。

祝融在同一连续拓扑上独立整理下颌和颧颊，眉形中线降低1.8毫米、宽度主幅增至7毫米，肤色沿用原图并调整为暖麦色。`tests/verify_zhurong_identity.py` 对照真实原始拓扑、UV、全部笼形差量和艺术色，覆盖合睑损坏后的拒绝与恢复、五种表情及0／10／20度张口；加 `-- --format glb` 或 `-- --format fbx` 回读三级实际下颌轮廓与表情自交。骨相和眉形检查通过后，闭眼上睑的外观仍保留待打磨状态。

七焰冠采用1.1毫米薄壁与真实镂空，金丝在焰尖前收口，额心丹焰保留刻面石体和闭合镶口；十二枚鎏钉贴合冠箍外表面。五件冠饰共用原有头骨和材质，三档距离模型均检查通孔、闭合结构及转头复位。源和实际游戏近景可用 `tools/render_guardian.py -- --asset zhurong --view crown`，游戏文件加 `--format glb`。

在共用人物骨架上增加 `fx_palm.L`、`fx_palm.R`，合计211根骨骼。双掌施法，不附加策划未指定的独立武器。炎爆、火环、焚天为三段施法动作，连同基础动作和表情共十四段；游戏技能逻辑与实时粒子另由游戏工程负责。觉醒只追加焰翼网格，共用身体与关节，火莲足迹属于独立奖励，没有并入永久觉醒外观。

```sh
../.tools/Blender.app/Contents/MacOS/Blender --background -noaudio --factory-startup --python-exit-code 1 --python tools/build_zhurong.py
../.tools/Blender.app/Contents/MacOS/Blender --background -noaudio --factory-startup --python-exit-code 1 --python tests/verify_zhurong_drape.py
../.tools/Blender.app/Contents/MacOS/Blender --background -noaudio --factory-startup --python-exit-code 1 --python tests/verify_zhurong_crown.py
../.tools/Blender.app/Contents/MacOS/Blender --background -noaudio --factory-startup --python-exit-code 1 --python tests/verify_zhurong_bracer.py
../.tools/Blender.app/Contents/MacOS/Blender --background -noaudio --factory-startup --python-exit-code 1 --python tests/verify_zhurong_belt.py
../.tools/Blender.app/Contents/MacOS/Blender --background -noaudio --factory-startup --python-exit-code 1 --python tests/verify_zhurong_footwear.py
../.tools/Blender.app/Contents/MacOS/Blender --background -noaudio --factory-startup --python-exit-code 1 --python tests/verify_zhurong.py
../.tools/Blender.app/Contents/MacOS/Blender --background -noaudio --factory-startup --python-exit-code 1 --python tests/verify_zhurong_groom.py
../.tools/Blender.app/Contents/MacOS/Blender --background -noaudio --factory-startup --python-exit-code 1 --python tests/verify_zhurong_hair.py
../.tools/Blender.app/Contents/MacOS/Blender --background -noaudio --factory-startup --python-exit-code 1 --python tests/verify_zhurong_eyes.py
../.tools/Blender.app/Contents/MacOS/Blender --background -noaudio --factory-startup --python-exit-code 1 --python tests/verify_zhurong_identity.py
../.tools/Blender.app/Contents/MacOS/Blender --background -noaudio --factory-startup --python-exit-code 1 --python tests/verify_zhurong_skin.py
../.tools/Blender.app/Contents/MacOS/Blender --background -noaudio --factory-startup --python-exit-code 1 --python tests/verify_zhurong_hand_fit.py
../.tools/Blender.app/Contents/MacOS/Blender --background -noaudio --factory-startup --python-exit-code 1 --python tests/verify_zhurong_hand_shape.py
../.tools/Blender.app/Contents/MacOS/Blender --background -noaudio --factory-startup --python-exit-code 1 --python tests/verify_zhurong_fist.py
../.tools/Blender.app/Contents/MacOS/Blender --background -noaudio --factory-startup --python-exit-code 1 --python tools/export_guardian.py -- --asset zhurong --format glb
../.tools/Blender.app/Contents/MacOS/Blender --background -noaudio --factory-startup --python-exit-code 1 --python tools/export_guardian.py -- --asset zhurong --format fbx
python3 tools/preview_unity.py --asset zhurong
```

冠饰回读可运行 `tests/verify_zhurong_crown.py -- --format glb` 或 `--format fbx`；FBX需先按上述命令按需导出。检查报告分别保存为 `祝融冠饰源检查.json`、`祝融冠饰GLB检查.json`、`祝融冠饰FBX检查.json`。

正式游戏文件为 `assets/runtime/gods/GOD_ZR.glb`。本机预览用 `tools/render_guardian.py -- --asset zhurong --format glb --view face`，施法可加 `--pose 焚天 --frame 13`。FBX按需生成至 `exports/GOD_ZR`，Unity菜单为“灵脉纪/导入祝融”；预制体默认关闭 `GOD_ZR_AWKFX`。此角色仍待整体造型、场景配色及同屏表现的最终美术验收，不能把骨骼与导出检查当作商业美术终稿。

眉毛另按真实眉骨梳理，176根渐细实体丝的根径约46～70微米；眉头、眉身和眉尾改变生长方向，曲面较陡的眉尾按实际长度收短。眉底、实体丝与睫缘共用一张512×256裁切图，中远景移除实体细丝。`tests/verify_zhurong_groom.py` 默认检查源文件，也支持 `-- --format glb` 或 `-- --format fbx` 检查三级游戏网格；分别报告真实直径、裁切覆盖、五种动作各五帧的皮肤交面与切回复位。

赤金虹膜使用一对1024×1024底色与切线法线图，包含放射细纹、虹膜缘、瞳孔收边及低对比巩膜血管；原双层眼球拓扑与UV保留。中立眼周先整理下睑至颧颊和外眼角尖折，再沿原眼球弧面收窄上睑轮廓；实际闭眼外层另作体积整理并逆蒙皮回同一个合睑键；闭合缝、眼窝返折和眼球保持原有对应关系。上下睑湿润内缘具有闭合实体截面、面部蒙皮及随皮肤求值的合睑矫正，三级游戏网格均保留这处接触结构。`tests/verify_zhurong_eyes.py` 默认检查两种源蒙皮，也支持 `-- --format glb` 或 `-- --format fbx`，覆盖真实虹膜尺度、逐帧闭合、自交、离肤距离、转眼与复位，并以十条中立睑颊断面、十二条闭眼上睑断面检查体积过渡，微笑和凝神另逐帧检查眼眶邻面；源回归实际回退旧笼形验证拒绝和恢复。专用近景可用 `tools/render_guardian.py -- --asset zhurong --format glb --view eyes`，半闭和闭眼可加 `--pose 眨眼 --frame 11` 或 `--frame 13`。

上睫毛由64根独立渐细实体组成，根径约44～60微米、梢径不超过5.4微米，曲线长度约0.69～1.35毫米。根部直接贴合实际上睑边缘，随同一三角形的皮肤位置与方向闭合；复用既有面部骨架、眉丝材质和单个合睑控制，仅近景保留。眼部回归另检查真实根梢尺寸、闭合外向体积和逐帧根部贴合。

三位神灵的合睑控制按浮点数求值，`tests/verify_blink_control.py` 直接对照原关键帧检查四分之一、半闭、四分之三和切换复位。已有旧源文件可运行 `tools/repair_blink_controls.py` 更新曲线标志，随后重新导出 GLB／FBX；不修改原关键帧或角色几何。祝融睑缘使用局部三角形坐标贴肤，避免微小面片的全局坐标计算放大误差；继续使用单个合睑修形。

Unity合睑法线与切线在导入阶段按实际闭眼姿态离线标定，再逆蒙皮写回同一个形态。静止部位保留源方向，运行时无需烘焙重算。已有Unity工程需同时更新 `LingMaiJiImport.cs` 和 `LingMaiJiBlinkNormals.cs` 后重新执行角色导入菜单；实际方向误差与静止区域分别由本机检查验证。

合睑方向参照会在临时网格中连接同源且同姿态的连续拆点，正式拓扑与UV保持原样，保留原有硬边与接触层。Unity检查分别报告连续区域方向误差和拆点法线跳变，避免UV边界出现细硬线；已有工程重新执行同一导入菜单即可更新。

祝融皮肤另使用一张1024像素分区粗糙度，沿用原皮肤UV、底色和法线。`tests/verify_zhurong_skin.py` 默认检查源文件，也支持 `-- --format glb` 或 `-- --format fbx`，实测额鼻、眼周、脸颊、唇部与颈部的实际通道。FBX材质说明增加必需的 `surfaceTexture` 字段；旧导出包需用当前脚本重新生成完整目录，再更新Unity导入器。表面图RGB保存反射率或金属度，A保存光滑度，三个距离层级共用；运行时使用URP标准表面图，不增加专用着色器。

掌指细纹沿实际腕骨与指关节绘制，烘入同一张2048像素法线；三条渐细掌纹与掌背指节浅褶不增加模型面数。十枚连续甲床在既有粗糙度图中保留甲根、主体和游离缘的反射差异。肤质检查另覆盖真实掌指UV、原法线替换后的拒绝与恢复，以及额颊眼周原法线保留；Unity增加掌心和手背近景。Blender可用 `--view hand-palm` 或 `--view hand-back`，游戏文件加 `--format glb`。

祝融指骨关节按实际皮肤截面重新定位，逐指整理原骨链与近端承托的权重。`tests/verify_zhurong_hand_fit.py` 检查制作前后的控制点、UV、面部修形、非手部骨架及权重边界，并检查真实关节中心、四指深屈曲和复位；也支持 `-- --format glb` 或 `-- --format fbx` 回读三级游戏模型。

手背在关节拟合后沿真实掌指骨补足低幅指节与渐隐肌腱，直接修改原连续控制笼形，不叠加独立零件；甲床、非手部、UV、权重、骨架及面部相对差量保留。`tests/verify_zhurong_hand_shape.py` 检查两侧三十二处真实表面、实际回退细节后的拒绝与恢复，以及源文件和三级游戏回读；同样支持 `-- --format glb` 或 `-- --format fbx`。手工调整掌背后需重新烘焙原有皮肤图并完整导出。

完整收握在原三十处指关节及尺侧掌骨上烘焙四指收拢、拇指覆盖及逆序松开，双手按真实静止骨架镜像，全部掌骨首尾及切回站立复位。`tests/verify_zhurong_fist.py` 对源双蒙皮及实际游戏三级模型逐半帧检查完整双手自交、指腹潜入、贴掌与相邻指身间隙、拇指近节贴合、掌骨参与、首尾和切换复位；也支持 `-- --format glb` 或 `-- --format fbx`。先运行源检查生成十处末节关节相对腕骨的位移参照，再导出、运行游戏回读和Unity静音预览。Unity另核对源姿态与实际动作，提供握合手背、掌侧和中途三处近景。更紧的攥握体积及角色整体比例、场景效果仍需最终美术验收。

## 仙府青瓷盖碗

`assets/灵脉纪_青瓷盖碗.blend` 可编辑莲瓣碗、盏托、钮盖、茶汤与茶叶。游戏文件为 `assets/runtime/environment/SM_CeladonGaiwan.glb`。盖子的局部原点位于盖钮下方，可以单独提起。空碗摆设可以隐藏茶汤和三片茶叶。釉色与缠枝莲纹内嵌于游戏文件。茶汤使用标准 glTF 透射、折射率和体积扩展，具体折光外观取决于游戏渲染器对这些扩展的支持。

```sh
../.tools/Blender.app/Contents/MacOS/Blender --background -noaudio --factory-startup --python-exit-code 1 --python tools/build_gaiwan.py -- --render
../.tools/Blender.app/Contents/MacOS/Blender --background -noaudio --factory-startup --python-exit-code 1 --python tests/verify_gaiwan.py
```

合盖与揭盖近景均从重新导入的游戏文件渲染。验收报告见 `docs/青瓷盖碗检查.json`。

## 玄冥

`assets/灵脉纪_玄冥.blend` 保存水系控制神的连续身体、玄青交领长袍、霜白束发、五重镂冰冠、三叠银肩和水滴青玉佩。原策划指定冰封、寒潮、冰狱三种神技；“沧溟寒轮”为美术命名，觉醒只追加双重寒轮和八枚寒玉，共享身体和217根骨骼。当前保留十四段完整动作，整体造型仍待进一步美术精修。

交领与细缉线按实际连续衣面重裁，织纹约0.38／0.42毫米。冰肩共用同一承托面，逐层留出五毫米间距；冠片、玉石、胸腰银托均为有厚度的独立闭合网格。人物遮挡保留完整颈部与掌骨区域，不能用衣内裁切掩盖裸露处缺口。

```sh
../.tools/Blender.app/Contents/MacOS/Blender --background -noaudio --factory-startup --python-exit-code 1 --python tools/build_xuanming.py
../.tools/Blender.app/Contents/MacOS/Blender --background -noaudio --factory-startup --python-exit-code 1 --python tests/verify_xuanming.py
../.tools/Blender.app/Contents/MacOS/Blender --background -noaudio --factory-startup --python-exit-code 1 --python tools/export_guardian.py -- --asset xuanming --format glb
../.tools/Blender.app/Contents/MacOS/Blender --background -noaudio --factory-startup --python-exit-code 1 --python tests/verify_guardian_exports.py -- --asset xuanming --format glb
../.tools/Blender.app/Contents/MacOS/Blender --background -noaudio --factory-startup --python-exit-code 1 --python tools/export_guardian.py -- --asset xuanming --format fbx
../.tools/Blender.app/Contents/MacOS/Blender --background -noaudio --factory-startup --python-exit-code 1 --python tests/verify_guardian_exports.py -- --asset xuanming --format fbx
python3 tools/preview_unity.py --asset xuanming
```

正式游戏文件为 `assets/runtime/gods/GOD_XM.glb`，正常和觉醒各有三级标准场景。Unity菜单为“灵脉纪/导入玄冥”，预制体默认隐藏觉醒附加网格。FBX与独立图片只按需生成，检查后清理；不保存一次性Unity工程或云端流水线。源检查包含真实冠饰破损拒绝与恢复、颈口48条射线及裁切恢复、两种蒙皮和完整皮肤动作间隙；靴底内部包覆隐藏足底，不作零交面判定。

## 句芒

`assets/灵脉纪_句芒.blend` 保存木系治疗神的春木衣冠、栗墨束发、双藤五枝冠、叠叶肩饰和“万木羽相”觉醒外观。万木生、藤甲、枝缠来自原策划；觉醒名称与枝羽造型为本库美术设计。源文件有225根骨骼、十四段动作，正常与觉醒共享连续身体。

觉醒包含48片长飞羽、144片短覆羽、48根羽轴和八段翼根承托。每侧四个翼关节有独立父子链；基础动作显式复位翼骨，支持从神技峰值直接切回站立。长飞羽单独细分，短覆羽分三行错排；两张1024像素羽枝图在整套羽翼中共用。枝冠和肩饰沿用草木库的闭合叶型与标准图片，并保留可编辑控制点。

```sh
../.tools/Blender.app/Contents/MacOS/Blender --background -noaudio --factory-startup --python-exit-code 1 --python tools/build_jumang.py
../.tools/Blender.app/Contents/MacOS/Blender --background -noaudio --factory-startup --python-exit-code 1 --python tests/verify_jumang.py
../.tools/Blender.app/Contents/MacOS/Blender --background -noaudio --factory-startup --python-exit-code 1 --python tools/export_guardian.py -- --asset jumang --format glb
../.tools/Blender.app/Contents/MacOS/Blender --background -noaudio --factory-startup --python-exit-code 1 --python tests/verify_guardian_exports.py -- --asset jumang --format glb
../.tools/Blender.app/Contents/MacOS/Blender --background -noaudio --factory-startup --python-exit-code 1 --python tools/export_guardian.py -- --asset jumang --format fbx
../.tools/Blender.app/Contents/MacOS/Blender --background -noaudio --factory-startup --python-exit-code 1 --python tests/verify_guardian_exports.py -- --asset jumang --format fbx
python3 tools/preview_unity.py --asset jumang
```

正式游戏文件为 `assets/runtime/gods/GOD_JM.glb`，Unity菜单为“灵脉纪/导入句芒”。源检查实测实体闭合、部件内部自交、破损叶片拒绝与恢复、翼骨运动及两种蒙皮的260个姿态；游戏回读另验证三档共45片冠肩叶均闭合。本机Unity实际烘出觉醒顶点检查运动和复位，预览始终静音。当前已通过本批结构与游戏回读，整体美术仍须继续精修；手工改模后需保存源文件并将必要调整同步回制作参数。

## 蓐收

源文件为 `assets/灵脉纪_蓐收.blend`，含金系防御神灵、独立前臂盾和共享身体的悬衡觉醒。复用连续人体、实际承重革带与二十处腰甲铰链；新增兽面锻甲、兽耳冠、玄铁鎏金盾与三处悬衡关节。神技按原策划为“金身、反锋、天秤”；“玄衡金身”是觉醒外观的美术命名。当前仍待近景与动作美术验收。

```sh
../.tools/Blender.app/Contents/MacOS/Blender --background -noaudio --factory-startup --python-exit-code 1 --python tools/build_rushou.py
../.tools/Blender.app/Contents/MacOS/Blender --background -noaudio --factory-startup --python-exit-code 1 --python tests/verify_rushou.py
../.tools/Blender.app/Contents/MacOS/Blender --background -noaudio --factory-startup --python-exit-code 1 --python tests/verify_rushou_belt.py
../.tools/Blender.app/Contents/MacOS/Blender --background -noaudio --factory-startup --python-exit-code 1 --python tools/export_guardian.py -- --asset rushou --format glb
../.tools/Blender.app/Contents/MacOS/Blender --background -noaudio --factory-startup --python-exit-code 1 --python tests/verify_guardian_exports.py -- --asset rushou --format glb
../.tools/Blender.app/Contents/MacOS/Blender --background -noaudio --factory-startup --python-exit-code 1 --python tools/export_guardian.py -- --asset rushou --format fbx
../.tools/Blender.app/Contents/MacOS/Blender --background -noaudio --factory-startup --python-exit-code 1 --python tests/verify_guardian_exports.py -- --asset rushou --format fbx
python3 tools/preview_unity.py --asset rushou
```

正式游戏文件为 `assets/runtime/gods/GOD_RS.glb` 和 `assets/runtime/weapons/WPN_SH_RS01.glb`，Unity菜单为“灵脉纪/导入蓐收”。盾面及束臂带的实体、实际破损拒绝与恢复、悬衡平衡和切回复位分别检查；`--structure-only` 可快速验证近景几何，不能替代完整动作扫描。

腰带按实际衣甲裁制，包含贯穿叠层的三组调节孔、扣针、革袢、鞍缝和二十片吊甲革袢。第一排裙甲与铰根同步收整，四十个固定端分别跟随腰骨及对应裙甲关节；独立检查两种蒙皮的140个关键姿态、完整衣甲交面、内壁余量和实物端部接触。实际GLB／FBX回读另外验证三档腰带实体与贯穿叠层孔。Unity提供17个静音视角，含正背腰线、扣合和奔跑近景。Blender动作近景可用 `tools/render_guardian.py -- --asset rushou --view belt --pose 奔跑 --frame 7`，同样通过本地Blender运行。

## 完整范围

四种玩家体型、六门派服装、NPC 与怪物首领、十五位神灵及觉醒外观、服装配件武器、坐骑宠物，以及策划地图所需场景模块。当前已生成首批模块及四体型基础，不代表全量完成。

原游戏策划来自 `dijkstra402/xianxia-online` 的 `94c86439` 版本。NPC 怪物首领约 200 个为策划合计目标，坐骑 143 与文末 65 存在冲突，详细内容目录仍需逐项细化。当前世界配置 56 个区域，不等于所有策划场景已经制作完成。

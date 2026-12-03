"""建立一次性本地 URP 检查工程，成功后删除工程缓存。"""
import argparse
import fcntl
import json
import os
import shutil
import subprocess
from pathlib import Path

from god_assets import GODS

ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser()
parser.add_argument('--unity',type=Path,default=Path('/Applications/Unity/Hub/Editor/2022.3.62f3c1/Unity.app/Contents/MacOS/Unity'))
parser.add_argument('--asset',choices=['emei','female',*GODS],default='emei')
args=parser.parse_args()
asset={'emei':'CHR_M01_EM01','female':'BODY_AdultFemaleRefined'}[args.asset] if args.asset in ['emei','female'] else GODS[args.asset]['id']
title={'emei':'峨嵋','female':'成女精修'}[args.asset] if args.asset in ['emei','female'] else GODS[args.asset]['title']
checker={'emei':'VerifyEmei','female':'VerifyFemale'}[args.asset] if args.asset in ['emei','female'] else 'VerifyGuardian'
if args.asset=='houtu':
    checker='VerifyFemale'
source=ROOT/'exports'/asset
if not args.unity.is_file() or not (source/(asset+'.fbx')).is_file():
    parser.error('需要已安装的 Unity 和对应导出脚本生成的完整 FBX。')
# 多资产回读共用一次性工程，原生 Unity 预览必须串行使用同一目录。
preview_lock=(ROOT/'exports/.unity-preview.lock').open('w')
fcntl.flock(preview_lock,fcntl.LOCK_EX)
project=ROOT/'exports/UnityPreview'
(project/'Packages').mkdir(parents=True,exist_ok=True)
(project/'ProjectSettings').mkdir(exist_ok=True)
(project/'Assets/Editor').mkdir(parents=True,exist_ok=True)
(project/'Packages/manifest.json').write_text(json.dumps({'registry':'https://packages.unity.cn','dependencies':{'com.unity.render-pipelines.universal':'14.0.12'}},indent=2)+'\n')
(project/'ProjectSettings/ProjectVersion.txt').write_text('m_EditorVersion: 2022.3.62f3c1\n')
target=project/'Assets/LingMaiJi'/asset
if target.exists():
    shutil.rmtree(target)
target.mkdir(parents=True)
for name in [asset+'.fbx','materials.json']:
    shutil.copy2(source/name,target/name)
shutil.copytree(source/'textures',target/'textures')
for name in ['LingMaiJiImport.cs','LingMaiJiBlinkNormals.cs']:
    shutil.copy2(ROOT/'unity/Editor'/name,project/'Assets/Editor')
shutil.copy2(ROOT/'tests/unity'/(checker+'.cs'),project/'Assets/Editor')
preview=ROOT/'preview'
preview.mkdir(exist_ok=True)
report=preview/(title+'Unity检查.json')
report.unlink(missing_ok=True)
log=project.parent/'unity-preview.log'
env=dict(os.environ,LINGMAIJI_PREVIEW_OUT=str(preview),LINGMAIJI_ASSET=asset)
if args.asset in GODS and args.asset!='houtu':
    refs=json.loads((ROOT/'docs'/(title+'头脸检查.json')).read_text())['眨眼关节峰值']
    for bone,pose in refs.items():
        env['LINGMAIJI_BLINK_'+bone]=str(pose['局部转角度'])+','+str(pose['轴心位移米'])
if args.asset=='zhurong':
    refs=json.loads((ROOT/'docs/祝融握拳源检查.json').read_text())['末节关节相对腕骨位移米']
    for bone,distance in refs.items():
        env['LINGMAIJI_FIST_'+bone]=str(distance)
print('正在使用本机 Unity 静音检查三级模型、材质和动作。',flush=True)
subprocess.run([str(args.unity),'-batchmode','-quit','-projectPath',str(project),'-executeMethod',checker+'.Run','-logFile',str(log)],env=env,check=True)
data=json.loads(report.read_text())
assert data['检查结果']=='通过','Unity 没有完成全部实际检查'
shutil.copy2(report,ROOT/'docs'/report.name)
shutil.rmtree(project)
log.unlink()
print('Unity 本地检查通过，一次性工程和缓存已清理。')

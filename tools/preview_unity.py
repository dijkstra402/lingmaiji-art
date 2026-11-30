"""建立一次性本地 URP 检查工程，成功后删除工程缓存。"""
import argparse
import json
import os
import shutil
import subprocess
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser()
parser.add_argument('--unity',type=Path,default=Path('/Applications/Unity/Hub/Editor/2022.3.62f3c1/Unity.app/Contents/MacOS/Unity'))
args=parser.parse_args()
source=ROOT/'exports/CHR_M01_EM01'
if not args.unity.is_file() or not (source/'CHR_M01_EM01.fbx').is_file():
    parser.error('需要已安装的 Unity 和 tools/export_emei.py 生成的完整 FBX。')
project=ROOT/'exports/UnityPreview'
(project/'Packages').mkdir(parents=True,exist_ok=True)
(project/'ProjectSettings').mkdir(exist_ok=True)
(project/'Assets/Editor').mkdir(parents=True,exist_ok=True)
(project/'Packages/manifest.json').write_text(json.dumps({'registry':'https://packages.unity.cn','dependencies':{'com.unity.render-pipelines.universal':'14.0.12'}},indent=2)+'\n')
(project/'ProjectSettings/ProjectVersion.txt').write_text('m_EditorVersion: 2022.3.62f3c1\n')
target=project/'Assets/LingMaiJi/CHR_M01_EM01'
if target.exists():
    shutil.rmtree(target)
target.mkdir(parents=True)
for name in ['CHR_M01_EM01.fbx','materials.json']:
    shutil.copy2(source/name,target/name)
shutil.copytree(source/'textures',target/'textures')
shutil.copy2(ROOT/'unity/Editor/LingMaiJiImport.cs',project/'Assets/Editor')
shutil.copy2(ROOT/'tests/unity/VerifyEmei.cs',project/'Assets/Editor')
preview=ROOT/'preview'
preview.mkdir(exist_ok=True)
report=preview/'峨嵋Unity检查.json'
report.unlink(missing_ok=True)
log=project.parent/'unity-preview.log'
env=dict(os.environ,LINGMAIJI_PREVIEW_OUT=str(preview))
print('正在使用本机 Unity 静音检查三级模型、材质和动作。',flush=True)
subprocess.run([str(args.unity),'-batchmode','-quit','-projectPath',str(project),'-executeMethod','VerifyEmei.Run','-logFile',str(log)],env=env,check=True)
data=json.loads(report.read_text())
assert data['检查结果']=='通过','Unity 没有完成全部实际检查'
shutil.copy2(report,ROOT/'docs'/report.name)
shutil.rmtree(project)
log.unlink()
print('Unity 本地检查通过，一次性工程和缓存已清理。')

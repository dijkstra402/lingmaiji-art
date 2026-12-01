"""实际检查指定资产导出、错误类别及缺失游戏文件的恢复。"""
import hashlib
import subprocess
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
BLENDER=ROOT.parent/'.tools/Blender.app/Contents/MacOS/Blender'
command=[str(BLENDER),'--background','--factory-startup','--python-exit-code','1','--python','tools/export_batch.py','--']
folder=ROOT/'assets/runtime/environment'
before={path:hashlib.sha256(path.read_bytes()).hexdigest() for path in folder.glob('*.glb')}
invalid=subprocess.run(command+['--category','characters','--assets','SM_RockLarge'],cwd=ROOT,capture_output=True,text=True)
assert invalid.returncode!=0 and '指定资产与导出类别不一致' in invalid.stderr+invalid.stdout,'类别冲突没有明确拒绝'
assert before=={path:hashlib.sha256(path.read_bytes()).hexdigest() for path in folder.glob('*.glb')},'拒绝类别冲突时仍改动了游戏文件'
missing=folder/'SM_Cave.glb'
original=missing.read_bytes()
missing.unlink()
# 缺失恢复用例会移除生成文件，未能重新生成时还原原件。
try:
    valid=subprocess.run(command+['--category','environment','--assets','SM_RockLarge','SM_Cave'],cwd=ROOT,capture_output=True,text=True)
    assert valid.returncode==0,'指定资产导出失败：\n'+valid.stderr+valid.stdout
    assert missing.is_file() and missing.read_bytes()[:4]==b'glTF','指定资产导出没有恢复缺失游戏文件'
finally:
    if not missing.exists():
        missing.write_bytes(original)
for path,digest in before.items():
    if path.stem in ['SM_RockLarge','SM_Cave']:
        continue
    assert hashlib.sha256(path.read_bytes()).hexdigest()==digest,'指定资产导出改动了无关文件：'+path.stem
print('指定资产导出、类别冲突拒绝、缺失文件恢复及其他文件逐字节保留检查通过。')

"""获取固定版本的 CC0 人体资产并压缩保存原始来源。"""
import gzip
import hashlib
import io
import json
import tarfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import urlopen

ROOT=Path(__file__).resolve().parents[1]
REVISION='a8bc2d54ff0ac92e78ff71431b1023eda42bf482'
BASE=f'https://raw.githubusercontent.com/makehumancommunity/makehuman/{REVISION}/'
FILES={
    'base.obj':'makehuman/data/3dobjs/base.obj',
    'rig.json':'makehuman/data/rigs/default.mhskel',
    'weights.json':'makehuman/data/rigs/default_weights.mhw',
    'eyes.obj':'makehuman/data/eyes/high-poly/high-poly.obj',
    'eyes.mhclo':'makehuman/data/eyes/high-poly/high-poly.mhclo',
    'brown_eye.png':'makehuman/data/eyes/materials/brown_eye.png',
    'face-poseunits.bvh':'makehuman/data/poseunits/face-poseunits.bvh',
    'face-poseunits.json':'makehuman/data/poseunits/face-poseunits.json',
    'LICENSE.md':'LICENSE.md',
    'LICENSE.ASSETS.md':'LICENSE.ASSETS.md',
}
for sex in ['male','female']:
    for age in ['young','child']:
        for name in [f'asian-{sex}-{age}.target',f'universal-{sex}-{age}-averagemuscle-averageweight.target']:
            FILES[name]='makehuman/data/targets/macrodetails/'+name
for side in ['l','r']:
    for section in [1,2,3]:
        name=f'{side}-eye-height{section}-incr.target'
        FILES[name]='makehuman/data/targets/eyes/'+name


def fetch(item):
    name,path=item
    with urlopen(BASE+path,timeout=60) as response:
        data=response.read()
    return name,path,data


if __name__=='__main__':
    out=ROOT/'vendor/makehuman'
    out.mkdir(parents=True,exist_ok=True)
    files=sorted(ThreadPoolExecutor(max_workers=4).map(fetch,FILES.items()))
    assert b'CC0' in dict((name,data) for name,path,data in files)['base.obj'],'基础网格未明确声明 CC0'
    records=[]
    with (out/'人体基础数据.tar.gz').open('wb') as raw:
        with gzip.GzipFile(filename='',mode='wb',fileobj=raw,mtime=0) as compressed:
            with tarfile.open(fileobj=compressed,mode='w') as archive:
                for name,path,data in files:
                    info=tarfile.TarInfo(name)
                    info.size=len(data)
                    archive.addfile(info,io.BytesIO(data))
                    records.append({'文件':name,'来源':BASE+path,'SHA256':hashlib.sha256(data).hexdigest(),'原始字节数':len(data)})
    (out/'来源.json').write_text(json.dumps({'项目':'MakeHuman','版本':REVISION,'许可':'CC0 1.0','文件':records},ensure_ascii=False,indent=2)+'\n')
    print(f'已保存 {len(records)} 项官方资产，压缩后 {(out/"人体基础数据.tar.gz").stat().st_size} 字节。')

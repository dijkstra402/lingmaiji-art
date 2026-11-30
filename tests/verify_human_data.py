"""验证源数据完整性、错误定位和恢复读取。"""
import json
import os
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
from human_topology import load_data

source=ROOT/'vendor/makehuman'
normal=load_data()
assert len(normal[1])==19158,'基础网格顶点数量不一致'
with tempfile.TemporaryDirectory(prefix='lingmai-data-check-') as directory:
    bad=Path(directory)
    os.link(source/'人体基础数据.tar.gz',bad/'人体基础数据.tar.gz')
    record=json.loads((source/'来源.json').read_text())
    record['文件'][0]['SHA256']='0'*64
    (bad/'来源.json').write_text(json.dumps(record,ensure_ascii=False))
    with unittest.TestCase().assertRaisesRegex(ValueError,re.escape(record['文件'][0]['文件'])):
        load_data(bad)
assert len(load_data()[1])==19158,'拒绝错误源数据后无法恢复正常读取'
print('源数据正常读取、错误定位与恢复读取检查通过。')

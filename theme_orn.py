# -*- coding: utf-8 -*-
"""theme_orn.py — 主题的「边缘小景」（第 568 / 569 项）。

图案是画好的位图（透明底 webp），不是代码现画的矢量：第一版用 SVG 手搓麦穗，
缩到 160px 就成了几根黄棍子，糊得没法看。

两套图，各管一种版面：
  * 竖版（lake/wheat/doodle/star，360px 高，宽 276~542）—— 给窄高的框用，
    比如主窗详情栏空态那一枚；
  * 横版（tail_*，200px 高，宽 446~924）—— 给宽扁的框用，比如详情栏栏脚、
    侧栏脚、快搜窗页脚。横版直接拿竖版去铺会裁掉麦芒，缩到 24px 又糊，
    所以单独留了一套。

走过两轮弯路，别再回去：
  * 整张插画铺满 + 同底色半透明遮罩 —— 用户原话「等于自定义了个图片，然后改了下
    透明度」，不是设计；
  * 为图案单开一条（详情栏 104px 条带 / 快搜窗 72px 窗尾）—— 窗口按内容长高，
    多一条就是从列表里抢一条，用户原话「你咋又弄了一行出来就为了单独显示你的图案？」。
    第 569 项再提图案时，做法是把图塞进**已有的**行（侧栏脚、详情栏正文列末、
    快搜窗页脚），一像素高度都不加。

约定：
  * id 就是配色 id（lake / wheat / doodle / star），前后端必须一致；
  * 只在这些配色里露面，别的配色返回 None（基础三档没有图）。
"""
from pathlib import Path

ORN_IDS = ('lake', 'wheat', 'doodle', 'star')

#: 配色 id → 文件名（webp 带 alpha，360px 高）
ORN_FILES = {i: i + '.webp' for i in ORN_IDS}

#: 配色 id → 横版文件名（webp 带 alpha，200px 高，3.7~4.6:1）
TAIL_FILES = {i: 'tail_' + i + '.webp' for i in ORN_IDS}


def asset_dir():
    """小景图所在目录：源码跑是 !/assets/orn，打包后是 _internal/assets/orn ——
    __file__ 在两种情况下都已经指向那个根（brain.py 读 icon/donate 也是这么找的）。"""
    return Path(__file__).resolve().parent / 'assets' / 'orn'


def _resolve(files, orn_id):
    name = files.get(orn_id)
    if not name:
        return None
    p = asset_dir() / name
    return p if p.is_file() else None


def path_of(orn_id):
    """给一个配色 id，返回竖版小景的路径；没有这套返回 None（基础三档就是 None）。"""
    return _resolve(ORN_FILES, orn_id)


def tail_path_of(orn_id):
    """给一个配色 id，返回横版小景的路径；没有这套返回 None。"""
    return _resolve(TAIL_FILES, orn_id)

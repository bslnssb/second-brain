/**
 * 第 568/569 项：主题的「边缘小景」。
 *
 * 走过的弯路，别再回去：
 * 1. 「整张插画铺满 + 压一层同色半透明」—— 用户原话「等于自定义了个图片，然后改了下
 *    透明度，不是很好看」。铺满的图把界面变成壁纸，压暗以后既不像设计也不像照片。
 * 2. 「手写 SVG 麦穗」—— 缩到 160px 就散成几根黄棍子，细节全糊。
 * 3. 「只放在空状态」—— 主窗一进来就铺 200 条最近结果，空状态根本不出现，图一次都看不到。
 * 4. 「为它单开一条」—— 详情栏底部塞 104px 条带、快搜窗尾部塞 72px 条带，用户原话
 *    「你咋又弄了一行出来就为了单独显示你的图案？」。窗口是按内容长高的，多一条就是
 *    从列表里抢一条；快搜窗默认只显示 2 条最近记录，一条图案的份量比结果还大。
 * 5. 「只挂一枚小印章」—— 第 569 项用户看完说「设计还是太少了」，还把早先发的参考图
 *    重新点了一遍：图要成画（场景感），不是贴纸。
 *
 * 现在的做法：图只往**已有的面**上贴，一像素固定高度都不加。
 *   · 详情栏：正文列最后一块，列 min-h-full，内容短时 mt-auto 顶到栏底（横版成画）；
 *   · 侧栏：类型/时间列表下面、设置上面的空档，横版小画钉在栏脚；
 *   · 快搜窗：页脚行里的一枚横版小景（页脚本来就有 36px，不额外占行）。
 * 内容长、窗口矮的时候图是被挤走或跟着滚，永远不压字、不被切半截、也不从列表里抠行。
 * 竖版只留给「详情栏没选中文件」的空态那一枚。
 */

import type { ReactElement } from 'react'

import lakeUrl from '../assets/orn/lake.webp'
import wheatUrl from '../assets/orn/wheat.webp'
import doodleUrl from '../assets/orn/doodle.webp'
import starUrl from '../assets/orn/star.webp'
import lakeTailUrl from '../assets/orn/tail_lake.webp'
import wheatTailUrl from '../assets/orn/tail_wheat.webp'
import doodleTailUrl from '../assets/orn/tail_doodle.webp'
import starTailUrl from '../assets/orn/tail_star.webp'

export const ORN_IDS = ['lake', 'wheat', 'doodle', 'star'] as const
export type OrnId = (typeof ORN_IDS)[number]

const URLS: Record<OrnId, string> = {
  lake: lakeUrl,
  wheat: wheatUrl,
  doodle: doodleUrl,
  star: starUrl,
}

const TAIL_URLS: Record<OrnId, string> = {
  lake: lakeTailUrl,
  wheat: wheatTailUrl,
  doodle: doodleTailUrl,
  star: starTailUrl,
}

export function hasOrn(id: string): id is OrnId {
  return (ORN_IDS as readonly string[]).includes(id)
}

/** 竖版小景（窄而高的框）。尺寸交给外面的容器；align=center 时居中靠底（详情栏成画），
 *  默认贴右下角（小印记）。 */
export function ThemeOrn({ id, align = 'right' }: { id: string; align?: 'right' | 'center' }): ReactElement | null {
  if (!hasOrn(id)) return null
  return (
    <img
      src={URLS[id]}
      alt=""
      aria-hidden
      draggable={false}
      className={`h-full w-full select-none object-contain object-bottom ${
        align === 'center' ? 'object-center' : 'object-right-bottom'
      }`}
    />
  )
}

/** 横版小景（宽而扁的框：详情栏栏脚、侧栏脚、快搜窗页脚）。 */
export function ThemeOrnTail({ id }: { id: string }): ReactElement | null {
  if (!hasOrn(id)) return null
  return (
    <img
      src={TAIL_URLS[id]}
      alt=""
      aria-hidden
      draggable={false}
      className="h-full w-full select-none object-contain object-right-bottom"
    />
  )
}

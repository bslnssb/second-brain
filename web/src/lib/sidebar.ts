/**
 * 左栏类型按钮的「点第二次收回」规则（第 331 项）。
 *
 * 用户原话：「左侧栏点击『文档』后应该要再次点击『文档』就能收回，而不是点击左侧栏
 * 其他的才能收回。」—— 以前只做了「点另一个类型」才换，同一个类型再点是空操作，
 * 子分类（PDF/Word/Excel…）就一直摊在那儿，只能靠点别的类型把它挤掉。
 *
 * 为什么抽成纯函数：这块逻辑将来还会加「点空白处收回」「Esc 收回」，
 * 单独一条规则 + 打表测试比在 JSX 里写 if 稳。
 */
export type Kind = 'all' | 'dir' | 'doc' | 'img' | 'video' | 'audio' | 'zip' | 'app'

/** 点当前已选中的类型 → 收回成「全部」；点别的类型 → 换成它。 */
export function nextKind(cur: Kind, clicked: Kind): Kind {
  if (clicked === 'all') return 'all'
  return cur === clicked ? 'all' : clicked
}

/* ------------------------------------------------------------------ 大小筛选（第 565 项）
 *
 * 用户原话：「有必要在左栏这里增加一个筛选文件大小的嘛？这样可以筛选视频图片，
 * 压缩包等等的大小。反正可以做成模块，用户可以自行开启。」
 *
 * 设计取舍：
 * - 四档就够用：<1MB / 1–100MB / 100MB–1GB / >1GB。区间按「找东西清理磁盘」的实际
 *   需求划（一个 1080p 视频 ≈ 1–4GB，一张照片几百 KB，一个安装包 50–500MB），
 *   再细分只是让人多读两行字。
 * - 区间**左闭右开**，和 `size:1m-100m` 在后端的口径一致，免得同一份边界两处各说一套。
 * - 目录、正文命中没有大小 → 选了档位就不进结果（和类型筛选里「选图片就没有文件夹」同款）。
 * - 老规矩：再点一次已选中的档位 = 取消。
 */
export type SizeBucket = '' | 'lt1m' | 'm1_100' | 'g100_1' | 'gt1g'

/** 左栏「大小」这组怎么写字（第 565 项返工，用户要求三种形态自己选）：
 *  'range' 只写区间（＜1 MB / 1–100 MB …）
 *  'word'  只写短词（小 / 中 / 大 / 超大）
 *  'both'  短词在左、区间灰色小字靠右 —— 默认，既不参差也不含糊 */
export type SizeStyle = 'range' | 'word' | 'both'

const MB = 1024 * 1024

export const SIZE_BUCKETS: { k: SizeBucket; lo: number | null; hi: number | null }[] = [
  { k: '', lo: null, hi: null },
  { k: 'lt1m', lo: null, hi: MB },
  { k: 'm1_100', lo: MB, hi: 100 * MB },
  { k: 'g100_1', lo: 100 * MB, hi: 1024 * MB },
  { k: 'gt1g', lo: 1024 * MB, hi: null },
]

/** 这条结果落不落在档位里。没有大小（目录 / 正文命中）一律不进区间。 */
export function inSizeBucket(bytes: number | null | undefined, k: SizeBucket): boolean {
  const b = SIZE_BUCKETS.find((x) => x.k === k)
  if (!b || (b.lo == null && b.hi == null)) return true
  if (bytes == null || !Number.isFinite(bytes)) return false
  if (b.lo != null && bytes < b.lo) return false
  if (b.hi != null && bytes >= b.hi) return false
  return true
}

/** 档位 → 后端 `size:` 语法。交给后端筛才有意义：前 200 条里挑出来的「大文件」
 *  只是「命中的前 200 条里的大文件」，不是真正最大的那些。 */
export function sizeClause(k: SizeBucket): string {
  switch (k) {
    case 'lt1m':
      return 'size:<1m'
    case 'm1_100':
      return 'size:1m-100m'
    case 'g100_1':
      return 'size:100m-1g'
    case 'gt1g':
      return 'size:>1g'
    default:
      return ''
  }
}

/** 点已选中的档位 → 取消（回到不限）。 */
export function nextSize(cur: SizeBucket, clicked: SizeBucket): SizeBucket {
  if (clicked === '') return ''
  return cur === clicked ? '' : clicked
}

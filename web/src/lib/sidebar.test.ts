import { describe, expect, it } from 'vitest'
import { inSizeBucket, nextKind, nextSize, sizeClause } from './sidebar'

describe('nextKind（第 331 项：点第二次收回）', () => {
  it('点已选中的类型 → 收回成「全部」', () => {
    expect(nextKind('doc', 'doc')).toBe('all')
    expect(nextKind('img', 'img')).toBe('all')
    expect(nextKind('dir', 'dir')).toBe('all')
  })

  it('点别的类型 → 换成它', () => {
    expect(nextKind('all', 'doc')).toBe('doc')
    expect(nextKind('doc', 'img')).toBe('img')
    expect(nextKind('img', 'dir')).toBe('dir')
  })

  it('「全部」自己再点还是「全部」，不会变成空筛选', () => {
    expect(nextKind('all', 'all')).toBe('all')
    expect(nextKind('doc', 'all')).toBe('all')
  })
})

describe('大小筛选（第 565 项）', () => {
  const MB = 1024 * 1024
  const GB = 1024 * MB

  it('区间左闭右开，边界不重叠也不留缝', () => {
    expect(inSizeBucket(MB - 1, 'lt1m')).toBe(true)
    expect(inSizeBucket(MB, 'lt1m')).toBe(false)
    expect(inSizeBucket(MB, 'm1_100')).toBe(true)
    expect(inSizeBucket(100 * MB - 1, 'm1_100')).toBe(true)
    expect(inSizeBucket(100 * MB, 'm1_100')).toBe(false)
    expect(inSizeBucket(100 * MB, 'g100_1')).toBe(true)
    expect(inSizeBucket(GB - 1, 'g100_1')).toBe(true)
    expect(inSizeBucket(GB, 'g100_1')).toBe(false)
    expect(inSizeBucket(GB, 'gt1g')).toBe(true)
    expect(inSizeBucket(50 * GB, 'gt1g')).toBe(true)
  })

  it('不限档位时谁都进；没有大小的（目录 / 正文命中）进不了任何档位', () => {
    expect(inSizeBucket(undefined, '')).toBe(true)
    expect(inSizeBucket(undefined, 'gt1g')).toBe(false)
    expect(inSizeBucket(undefined, 'lt1m')).toBe(false)
    expect(inSizeBucket(null, 'm1_100')).toBe(false)
    // 0 字节的真实文件属于「小于 1MB」
    expect(inSizeBucket(0, 'lt1m')).toBe(true)
  })

  it('档位翻成后端能解析的 size: 语法', () => {
    expect(sizeClause('')).toBe('')
    expect(sizeClause('lt1m')).toBe('size:<1m')
    expect(sizeClause('m1_100')).toBe('size:1m-100m')
    expect(sizeClause('g100_1')).toBe('size:100m-1g')
    expect(sizeClause('gt1g')).toBe('size:>1g')
  })

  it('点已选中的档位取消，点「全部」永远回到不限', () => {
    expect(nextSize('gt1g', 'gt1g')).toBe('')
    expect(nextSize('gt1g', 'lt1m')).toBe('lt1m')
    expect(nextSize('lt1m', '')).toBe('')
  })
})

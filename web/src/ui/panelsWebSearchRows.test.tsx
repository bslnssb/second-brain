/**
 * 第 547 项：网络搜索改成「一行一个引擎，点开才编辑」。
 *
 * 用户原话：「网络搜索这一页太拥挤了，把网站隐藏起来，点击展开再展开或者比如需要
 * 编辑百度，点百度那一行，然后显示在下面才可以看到具体的网」。所以这里钉住四条：
 *   1. 首屏不出现网址输入框（12 行 × 4 个框 = 一堵墙，就是「拥挤」的来源）；
 *   2. 点一行，这一行的三个输入框出现在它下面；
 *   3. 再点另一行，上一行自动收起（手风琴，一次只开一行）；
 *   4. 行尾的勾选 / 删除不触发展开 —— 关掉一个引擎不该顺手把编辑区打开。
 */
import { useState } from 'react'
import { afterEach, describe, expect, it } from 'vitest'
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { t } from '../lib/i18n'
import { WebSearchSection } from './panels'

type Eng = { key: string; title: string; url: string; enabled?: boolean }

const ENGINES: Eng[] = [
  { key: 'b', title: 'Baidu', url: 'https://www.baidu.com/s?wd={query}', enabled: true },
  { key: 'g', title: 'Google', url: 'https://www.google.com/search?q={query}', enabled: true },
]

function Harness({ init = ENGINES }: { init?: Eng[] }) {
  const [v, setV] = useState<Eng[]>(init)
  return <WebSearchSection engines={v} onChange={setV} />
}

const BAIDU_URL = 'https://www.baidu.com/s?wd={query}'
const GOOGLE_URL = 'https://www.google.com/search?q={query}'

describe('WebSearchSection / 第 547 项 行内展开', () => {
  afterEach(cleanup)

  it('首屏只露标题，不露网址输入框', () => {
    render(<Harness />)
    expect(screen.getByText('Baidu')).toBeTruthy()
    expect(screen.getByText('Google')).toBeTruthy()
    expect(screen.queryByDisplayValue(BAIDU_URL)).toBeNull()
    expect(screen.queryByDisplayValue(GOOGLE_URL)).toBeNull()
    // 提示语有，否则用户不知道行能点
    expect(screen.getByText(t('web_search_row_hint'))).toBeTruthy()
  })

  it('点一行才在下面展开它的三个字段', () => {
    render(<Harness />)
    fireEvent.click(screen.getByText('Baidu'))
    expect(screen.getByDisplayValue(BAIDU_URL)).toBeTruthy()
    // 关键字和标题的输入框也出来了（标题框的值就是 Baidu）
    expect(screen.getAllByDisplayValue('Baidu').length).toBeGreaterThan(0)
    expect(screen.getByDisplayValue('b')).toBeTruthy()
    // 没点的那行仍然收着
    expect(screen.queryByDisplayValue(GOOGLE_URL)).toBeNull()
  })

  it('点另一行，上一行自动收起（手风琴）', () => {
    render(<Harness />)
    fireEvent.click(screen.getByText('Baidu'))
    expect(screen.getByDisplayValue(BAIDU_URL)).toBeTruthy()
    fireEvent.click(screen.getByText('Google'))
    expect(screen.getByDisplayValue(GOOGLE_URL)).toBeTruthy()
    expect(screen.queryByDisplayValue(BAIDU_URL)).toBeNull()
  })

  it('再点同一行收起', () => {
    render(<Harness />)
    fireEvent.click(screen.getByText('Baidu'))
    expect(screen.getByDisplayValue(BAIDU_URL)).toBeTruthy()
    fireEvent.click(screen.getByText('Baidu'))
    expect(screen.queryByDisplayValue(BAIDU_URL)).toBeNull()
  })

  it('勾选不触发展开', () => {
    render(<Harness />)
    const boxes = screen.getAllByRole('checkbox') as HTMLInputElement[]
    fireEvent.click(boxes[0])
    expect(boxes[0].checked).toBe(false)
    expect(screen.queryByDisplayValue(BAIDU_URL)).toBeNull()
  })

  it('删除只删这一行，不展开别的', () => {
    render(<Harness />)
    const dels = screen.getAllByTitle(t('web_search_del'))
    fireEvent.click(dels[0])
    expect(screen.queryByText('Baidu')).toBeNull()
    expect(screen.getByText('Google')).toBeTruthy()
    expect(screen.queryByDisplayValue(GOOGLE_URL)).toBeNull()
  })

  it('添加引擎后新行直接展开', () => {
    render(<Harness init={[]} />)
    expect(screen.queryByText(t('web_search_untitled'))).toBeNull()
    fireEvent.click(screen.getByText(new RegExp(t('web_search_add'))))
    // 新行标题为空，回落到「未命名引擎」
    expect(screen.getByText(t('web_search_untitled'))).toBeTruthy()
    // 三个输入框都在（空值不会进 getByDisplayValue，改查占位符）
    expect(screen.getByPlaceholderText('https://example.com/s?q={query}')).toBeTruthy()
    expect(screen.getByPlaceholderText('Baidu')).toBeTruthy()
  })
})

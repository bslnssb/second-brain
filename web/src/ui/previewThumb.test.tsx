/**
 * 第 312 项：详情面板「看图 / 看正文」两套预览。
 *
 * 用户原话「在查看图片，pdf，word，excel 的时候，'详情'应该能够显示出来」。
 * 图片/PDF → 预览图；Word/Excel/PPT → 进面板自动拉正文首段（本机 WPS
 * 没注册 Shell 缩略图处理器，出图只会是空白破图）。
 */
import { afterEach, describe, expect, it, vi } from 'vitest'
import { act, cleanup, fireEvent, render, waitFor } from '@testing-library/react'
import { setLang, t } from '../lib/i18n'
import { Preview } from './panels'

/** 第 474 项：文案改成 i18n 后，这些断言仍按中文措辞核对，先把语言钉在中文。 */
setLang('zh')

const noop = () => {}

/** 第 327 项补测修：详情面板里第一个带 title 的按钮已经不是缩略图了（第 325 项把
 *  「展开」也做成了带 title 的按钮，排在前面），所以按「包着 img 的那个按钮」取。 */
function thumbButton(container: HTMLElement) {
  return (container.querySelector('img')?.closest('button') || null) as HTMLButtonElement | null
}

function draw(p: string, e: string, t = 'file') {
  return render(
    <Preview row={{ p, e, t }} q="" onClose={noop} onOpen={noop} onReveal={noop} onCopy={noop} />,
  )
}

describe('Preview 详情面板的预览（第 312 项）', () => {
  afterEach(() => {
    cleanup()
    vi.unstubAllGlobals()
  })

  it('图片行渲染 /api/thumb 预览图', () => {
    const { container } = draw('D:\\pics\\a.JPG', 'JPG')
    const img = container.querySelector('img')
    expect(img).toBeTruthy()
    expect(img!.getAttribute('src')).toContain('/api/thumb?p=')
    /* 第 413 项：每个预览请求都带诊断编号 */
    expect(img!.getAttribute('src')).toContain('&pid=pv-')
  })

  it('第 317 项：详情栏与灯箱都取大图（big=1），否则 PDF 首页看不清', () => {
    const { container } = draw('D:\\doc\\合同.PDF', 'PDF')
    const img = container.querySelector('img') as HTMLImageElement
    expect(img.getAttribute('src')).toContain('&big=1')
    fireEvent.click(thumbButton(container) as HTMLButtonElement)
    const dlg = container.querySelector('[role="dialog"]') as HTMLElement
    expect(dlg).toBeTruthy()
    const big = dlg.querySelector('img') as HTMLImageElement
    expect(big.getAttribute('src')).toContain('&big=1')
    // 灯箱不再压高度（压了就又缩成邮票）
    expect(big.className).not.toContain('max-h-')
  })

  it('PDF 行渲染预览图（取首页）', () => {
    const { container } = draw('D:\\doc\\合同.PDF', 'PDF')
    expect(container.querySelector('img')).toBeTruthy()
  })

  it('第 385 项：Word / PPT 选中就出页图，不用再点「预览版面」', () => {
    // 后端先用本机 Office/WPS 转 PDF，再和 PDF 共用「页图 + 翻页」这一套
    for (const [p, e] of [
      ['D:\\doc\\方案.docx', 'docx'],
      ['D:\\doc\\汇报.pptx', 'pptx'],
    ] as const) {
      cleanup()
      const { container } = draw(p, e)
      const img = container.querySelector('img') as HTMLImageElement
      expect(img, p).toBeTruthy()
      expect(img.getAttribute('src'), p).toContain('/api/thumb?p=')
      expect(img.getAttribute('src'), p).toContain('pg=1')
    }
  })

  it('第 385 项：Excel 走单元格表格，不印页图（宽表印出来只有一小块）', async () => {
    const { container } = draw('D:\\doc\\台账.xlsx', 'xlsx')
    expect(container.querySelector('img')).toBeNull()
    expect(container.textContent).toContain('表格预览')
    // 表格标题里能认出来源文件，且不出现「读一段正文看看」这种兜底按钮
    expect(container.textContent).toContain('台账.xlsx')
  })

  it('第 385/387 项：页图第一次取不到先自动重试（Office 要在后台转 PDF）', () => {
    vi.useFakeTimers()
    try {
      const { container } = draw('D:\\doc\\方案.docx', 'docx')
      const img = container.querySelector('img') as HTMLImageElement
      fireEvent.error(img)
      // 不能一失败就判死：图还在、给「正在排版」的提示
      expect(container.querySelector('img')).toBeTruthy()
      expect(container.textContent).toContain('排版')
      expect(container.textContent).not.toContain('版面预览')
    } finally {
      vi.useRealTimers()
    }
  })

  it('第 387 项：重试到上限才回落成纯前端版面预览（真的没 Office/WPS）', () => {
    vi.useFakeTimers()
    try {
      const { container } = draw('D:\\doc\\方案.docx', 'docx')
      for (let i = 0; i < 32; i++) {
        const im = container.querySelector('img') as HTMLImageElement | null
        if (im) fireEvent.error(im)
        act(() => {
          vi.advanceTimersByTime(3000)
        })
      }
      expect(container.textContent).toContain('版面预览')
    } finally {
      vi.useRealTimers()
    }
  })

  it('第 416 项：Office 导出失败要说「导不出来」，不能只说排版失败', async () => {
    vi.useFakeTimers()
    try {
      vi.stubGlobal('fetch', vi.fn(async () => ({
        ok: true, status: 200,
        json: async () => ({
          ok: true,
          diag: {
            pid: 'pv-office-export', at: 1, name: '大文档.docx', page: 1,
            code: 'OFFICE_EXPORT', reason: 'Open.ExportAsFixedFormat',
            permanent: false, ttl: 300, status: 'failed', dur_ms: 25000,
            attempts: 1, retry_status: 'failed',
          },
        }),
      })))
      const { container } = draw('D:\\doc\\大文档.docx', 'docx')
      for (let i = 0; i < 32; i++) {
        const im = container.querySelector('img') as HTMLImageElement | null
        if (im) fireEvent.error(im)
        act(() => { vi.advanceTimersByTime(3000) })
      }
      await act(async () => { await Promise.resolve() })
      expect(container.textContent).toContain(t('preview_fail_office_export'))
      expect(container.textContent).not.toContain(t('preview_fail_office'))
    } finally {
      vi.useRealTimers()
    }
  })

  it('第 388 项：页数要轮询 —— 头一份先出图，页数稍后才记下', async () => {
    // 第一次 pdfmeta 回 0（还在转），第二次才有 180 —— 翻页器必须自己等到它
    let n = 0
    vi.stubGlobal('fetch', vi.fn(async () => {
      n++
      return { ok: true, status: 200, json: async () => ({ pages: n === 1 ? 0 : 180 }) }
    }))
    const { container } = draw('D:\\doc\\方案.docx', 'docx')
    await waitFor(() => expect(container.querySelector('img')).toBeTruthy())
    await waitFor(() => expect(container.textContent).toContain('/ 180'), { timeout: 6000 })
  })

  it('第 390 项：Office 页图带 q —— 后端要靠它在 Word 里定出命中页', () => {
    const { container } = render(
      <Preview row={{ p: 'D:\\doc\\方案.docx', e: 'docx', t: 'file' }} q="安全 等保"
        onClose={noop} onOpen={noop} onReveal={noop} onCopy={noop} />,
    )
    const img = container.querySelector('img') as HTMLImageElement
    expect(img.getAttribute('src')).toContain('&q=')
    expect(decodeURIComponent(img.getAttribute('src')!)).toContain('安全 等保')
  })

  it('第 390 项：页数一到就停在关键词命中页，而不是第 1 页', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => ({
      ok: true, status: 200, json: async () => ({ pages: 180, hit: 8, done: true }),
    })))
    const { container } = render(
      <Preview row={{ p: 'D:\\doc\\方案.docx', e: 'docx', t: 'file' }} q="安全"
        onClose={noop} onOpen={noop} onReveal={noop} onCopy={noop} />,
    )
    await waitFor(() => expect(
      (container.querySelector('img') as HTMLImageElement).getAttribute('src'),
    ).toContain('pg=8'), { timeout: 4000 })
    expect(container.textContent).toContain('/ 180')
    expect(container.textContent).toContain('命中页')
  })

  it('第 390 项：换了关键词还没算好（done=false）就接着等，算好了再跳', async () => {
    let n = 0
    vi.stubGlobal('fetch', vi.fn(async () => {
      n++
      return {
        ok: true,
        status: 200,
        json: async () => ({ pages: 180, hit: n === 2 ? 42 : 0, done: n >= 2 }),
      }
    }))
    const { container } = render(
      <Preview row={{ p: 'D:\\doc\\方案.docx', e: 'docx', t: 'file' }} q="等保"
        onClose={noop} onOpen={noop} onReveal={noop} onCopy={noop} />,
    )
    await waitFor(() => expect(
      (container.querySelector('img') as HTMLImageElement).getAttribute('src'),
    ).toContain('pg=42'), { timeout: 6000 })
  })

  it('第 390 项：用户自己翻走后不再被拽回，但可以点「命中 8」跳回去', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => ({
      ok: true, status: 200, json: async () => ({ pages: 180, hit: 8, done: true }),
    })))
    const { container } = render(
      <Preview row={{ p: 'D:\\doc\\方案.docx', e: 'docx', t: 'file' }} q="安全"
        onClose={noop} onOpen={noop} onReveal={noop} onCopy={noop} />,
    )
    await waitFor(() => expect(container.textContent).toContain('/ 180'), { timeout: 4000 })
    const next = () => Array.from(container.querySelectorAll('button'))
      .find((b) => (b.textContent || '').trim() === '›')
    fireEvent.click(next()!)
    await waitFor(() => expect(container.textContent).toContain('9 / 180'))
    const jump = Array.from(container.querySelectorAll('button'))
      .find((b) => (b.textContent || '').trim() === '命中 8')
    expect(jump).toBeTruthy()
    fireEvent.click(jump!)
    await waitFor(() => expect(container.textContent).toContain('8 / 180'))
  })

  it('第 391/417 项：后台说转不出来就停重试，并直接给出诊断原因', async () => {
    vi.stubGlobal('fetch', vi.fn(async (u: string) => {
      if (String(u).includes('/api/pdfmeta')) {
        return { ok: true, status: 200, json: async () => ({ pages: 0, hit: 0, done: false, state: 'failed' }) }
      }
      return {
        ok: true, status: 200,
        json: async () => ({
          ok: true,
          diag: {
            pid: 'pv-state-failed', at: 1, name: '手册.docx', page: 1,
            code: 'OFFICE_EXPORT', reason: 'Open.ExportAsFixedFormat',
            permanent: false, ttl: 300, status: 'failed', dur_ms: 25000,
            attempts: 1, retry_status: 'failed',
          },
        }),
      }
    }))
    const { container } = draw('D:\\doc\\手册.docx', 'docx')
    await waitFor(() => expect(container.textContent).toContain(t('preview_fail_office_export')),
      { timeout: 4000 })
    // 不再转圈：图块收起，给出「打开看原件」的说明
    expect(container.querySelector('img')).toBeNull()
    expect(container.textContent).toMatch(/Open|打开/)
  })

  it('exe / 音频 / 文件夹：既不画图也不自动读正文', () => {
    for (const [p, e, t] of [
      ['D:\\a.exe', 'exe', 'file'],
      ['D:\\a.mp3', 'mp3', 'file'],
      ['D:\\dir', '', 'dir'],
    ] as const) {
      cleanup()
      const { container } = draw(p, e, t)
      expect(container.querySelector('img'), p).toBeNull()
    }
  })

  it('图片取不到（onError）后显示失败卡：可重试、可打开原件、可复制诊断编号', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => ({
      ok: true, status: 200, json: async () => ({ ok: false, diag: null }),
    })))
    const { container } = draw('D:\\pics\\a.png', 'png')
    const img = container.querySelector('img') as HTMLImageElement
    expect(img).toBeTruthy()
    fireEvent.error(img)
    await waitFor(() => expect(container.querySelector('button[title] img')).toBeNull())
    await waitFor(() => expect(container.textContent).toMatch(/Retry|重试/))
    expect(container.textContent).toMatch(/Open original|打开原件/)
    expect(container.textContent).toMatch(/Copy diagnostic ID|复制诊断编号/)
    expect(container.textContent).toContain('pv-')
  })

  /* 第 415 项（P2）：预览状态机故障注入。
     204 空图、诊断接口 500/断网、看门狗超时、加密文件、请求被中断后恢复，
     五种真实故障都要落到同一个可操作状态，不能再出现无限转圈或纯白。 */
  it('故障注入 204：空图进失败卡，点重试后恢复', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => ({
      ok: true, status: 200,
      json: async () => ({
        ok: true,
        diag: { pid: 'pv-fault204', at: 1, name: 'empty.png', page: 1, code: 'PREVIEW_FORMAT', reason: '预览文件是空的', permanent: true, ttl: 300, status: 'failed', dur_ms: 5, attempts: 1, retry_status: 'failed' },
      }),
    })))
    const { container } = draw('D:\\pics\\empty.png', 'png')
    fireEvent.error(container.querySelector('img') as HTMLImageElement)
    await waitFor(() => expect(container.textContent).toContain(t('preview_retry')))
    await waitFor(() => expect(container.textContent).toContain('PREVIEW_FORMAT'))

    const retry = Array.from(container.querySelectorAll('button'))
      .find((b) => (b.textContent || '').trim() === t('preview_retry'))
    fireEvent.click(retry!)
    const again = container.querySelector('img') as HTMLImageElement
    expect(again).toBeTruthy()
    expect(again.getAttribute('src')).toContain('force=1')
    fireEvent.load(again)
    await waitFor(() => expect(container.textContent).not.toContain(t('preview_retry')))
    expect((container.querySelector('img') as HTMLImageElement).className).toContain('block')
  })

  it('故障注入 500/断网：诊断查不到也不能把失败卡弄没', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => { throw new Error('500') }))
    const { container } = draw('D:\\pics\\bad.png', 'png')
    fireEvent.error(container.querySelector('img') as HTMLImageElement)
    await waitFor(() => expect(container.textContent).toContain(t('preview_retry')))
    expect(container.textContent).toContain(t('preview_diag_label'))
    expect(container.innerHTML).not.toContain('undefined')
  })

  it('故障注入超时：30 秒没出图自动转失败卡，不无限转圈', () => {
    vi.useFakeTimers()
    try {
      vi.stubGlobal('fetch', vi.fn(async () => ({ ok: true, status: 200, json: async () => ({ ok: false, diag: null }) })))
      const { container } = draw('D:\\pics\\slow.png', 'png')
      expect(container.textContent).not.toContain(t('preview_retry'))
      act(() => { vi.advanceTimersByTime(29999) })
      expect(container.textContent).not.toContain(t('preview_retry'))
      act(() => { vi.advanceTimersByTime(1) })
      expect(container.textContent).toContain(t('preview_retry'))
    } finally {
      vi.useRealTimers()
    }
  })

  it('Office 看门狗：45 秒从打开文件算起，不被自动重试重置', async () => {
    vi.useFakeTimers()
    try {
      vi.stubGlobal('fetch', vi.fn(async () => ({ ok: true, status: 200, json: async () => ({ ok: false, diag: null }) })))
      const { container } = draw('D:\\doc\\slow.docx', 'docx')
      // 第一次失败会安排 1.2 秒后自动重试；旧逻辑把 pgTry 放进依赖里，
      // 每重试一次就重置 45 秒看门狗，实际会拖到 90 秒。
      await act(async () => {
        fireEvent.error(container.querySelector('img') as HTMLImageElement)
        await vi.advanceTimersByTimeAsync(1200)
      })
      await act(async () => { await vi.advanceTimersByTimeAsync(43800) })
      expect(container.textContent).toContain(t('preview_retry'))
    } finally {
      vi.useRealTimers()
    }
  })

  it('故障注入加密：诊断说 ENCRYPTED，失败卡给人话而不是猜「中断」', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => ({
      ok: true, status: 200,
      json: async () => ({
        ok: true,
        diag: { pid: 'pv-faultenc', at: 1, name: 'locked.pdf', page: 1, code: 'ENCRYPTED', reason: '文件有密码', permanent: true, ttl: 300, status: 'failed', dur_ms: 9, attempts: 1, retry_status: 'failed' },
      }),
    })))
    const { container } = draw('D:\\doc\\locked.pdf', 'pdf')
    // PDF 的自动重试间隔 1.2 秒；真计时推进两次，第三次失败才落到失败卡。
    for (let i = 0; i < 3; i++) {
      const im = container.querySelector('img') as HTMLImageElement
      fireEvent.error(im)
      if (i < 2) await act(async () => { await new Promise((r) => setTimeout(r, 1300)) })
    }
    await waitFor(() => expect(container.textContent).toContain(t('preview_fail_encrypted')))
    expect(container.textContent).toContain('ENCRYPTED')
  })

  it('故障注入中断：PDF 第一次 204，自动重发成功后图正常显示', () => {
    vi.useFakeTimers()
    try {
      vi.stubGlobal('fetch', vi.fn(() => new Promise<never>(() => {})))
      const { container } = draw('D:\\doc\\one.pdf', 'pdf')
      const img = container.querySelector('img') as HTMLImageElement
      fireEvent.error(img)
      expect(container.textContent).toContain(t('preview_loading_pdf').replace('{n}', '1'))
      act(() => { vi.advanceTimersByTime(1200) })
      const again = container.querySelector('img') as HTMLImageElement
      expect(again.getAttribute('src')).toContain('force=1')
      fireEvent.load(again)
      expect(container.textContent).not.toContain(t('preview_retry'))
      expect(again.className).toContain('block')
    } finally {
      vi.useRealTimers()
    }
  })

  it('点缩略图只放大（灯箱），不启动外部程序（第 314 项）', async () => {
    const onOpen = vi.fn()
    const { container } = render(
      <Preview
        row={{ p: 'D:\\pics\\a.png', e: 'png', t: 'file' }}
        q=""
        onClose={noop}
        onOpen={onOpen}
        onReveal={noop}
        onCopy={noop}
      />,
    )
    const thumbBtn = thumbButton(container) as HTMLButtonElement
    expect(thumbBtn).toBeTruthy()
    fireEvent.click(thumbBtn)
    await waitFor(() => expect(container.querySelector('[role="dialog"]')).toBeTruthy())
    expect(onOpen).not.toHaveBeenCalled()
    // 点灯箱空白关掉
    fireEvent.click(container.querySelector('[role="dialog"]')!)
    await waitFor(() => expect(container.querySelector('[role="dialog"]')).toBeNull())
  })

  it('第 332 项：PDF 灯箱里 → 先翻页，翻到最后一页才换下一个文件', async () => {
    const onStep = vi.fn()
    vi.stubGlobal('fetch', vi.fn(async () => ({
      ok: true,
      status: 200,
      json: async () => ({ pages: 3 }),
    })))
    const { container } = render(
      <Preview
        row={{ p: 'D:\\doc\\手册.pdf', e: 'pdf', t: 'file' }}
        q=""
        onClose={noop}
        onOpen={noop}
        onReveal={noop}
        onCopy={noop}
        onStep={onStep}
      />,
    )
    fireEvent.click(thumbButton(container) as HTMLButtonElement)
    const dlg = () => container.querySelector('[role="dialog"]') as HTMLElement
    await waitFor(() => expect(dlg()).toBeTruthy())
    // 等 /api/pdfmeta 回来，才有「3 页」可翻
    await waitFor(() => expect(dlg().querySelector('img')!.getAttribute('src')).toContain('pg=1'))

    const img = () => dlg().querySelector('img') as HTMLImageElement
    fireEvent.keyDown(window, { key: 'ArrowRight' })
    await waitFor(() => expect(img().getAttribute('src')).toContain('pg=2'))
    expect(onStep).not.toHaveBeenCalled()

    fireEvent.keyDown(window, { key: 'ArrowRight' })
    await waitFor(() => expect(img().getAttribute('src')).toContain('pg=3'))
    expect(onStep).not.toHaveBeenCalled()

    // 已经是最后一页 → 这一次才换文件
    fireEvent.keyDown(window, { key: 'ArrowRight' })
    await waitFor(() => expect(onStep).toHaveBeenCalledWith(1))
  })

  it('第 332 项：PDF 在第一页按 ← 才换上一个文件', async () => {
    const onStep = vi.fn()
    vi.stubGlobal('fetch', vi.fn(async () => ({
      ok: true,
      status: 200,
      json: async () => ({ pages: 4 }),
    })))
    const { container } = render(
      <Preview
        row={{ p: 'D:\\doc\\手册.pdf', e: 'pdf', t: 'file' }}
        q=""
        onClose={noop}
        onOpen={noop}
        onReveal={noop}
        onCopy={noop}
        onStep={onStep}
      />,
    )
    fireEvent.click(thumbButton(container) as HTMLButtonElement)
    await waitFor(() => expect(container.querySelector('[role="dialog"]')).toBeTruthy())
    await waitFor(() => expect(
      (container.querySelector('[role="dialog"] img') as HTMLImageElement).getAttribute('src'),
    ).toContain('pg=1'))

    fireEvent.keyDown(window, { key: 'ArrowRight' })
    await waitFor(() => expect(
      (container.querySelector('[role="dialog"] img') as HTMLImageElement).getAttribute('src'),
    ).toContain('pg=2'))

    // 退回第 1 页
    fireEvent.keyDown(window, { key: 'ArrowLeft' })
    await waitFor(() => expect(
      (container.querySelector('[role="dialog"] img') as HTMLImageElement).getAttribute('src'),
    ).toContain('pg=1'))
    expect(onStep).not.toHaveBeenCalled()

    // 第 1 页再按 ← → 换上一个文件
    fireEvent.keyDown(window, { key: 'ArrowLeft' })
    await waitFor(() => expect(onStep).toHaveBeenCalledWith(-1))
  })
})

describe('详情栏默认展开（第 386 项）', () => {
  afterEach(() => {
    cleanup()
    vi.unstubAllGlobals()
  })

  const draw = (defaultExpand?: boolean) =>
    render(
      <Preview
        row={{ p: 'D:\\doc\\方案.docx', e: 'docx', t: 'file' }}
        q=""
        defaultExpand={defaultExpand}
        onClose={noop}
        onOpen={noop}
        onReveal={noop}
        onCopy={noop}
      />,
    )

  it('不传 / 传 false 时保持窄栏（老行为不变）', () => {
    for (const v of [undefined, false]) {
      const { container } = draw(v)
      const aside = container.querySelector('aside') as HTMLElement
      expect(aside.className).toContain('w-[340px]')
      expect(aside.className).not.toContain('w-[560px]')
      cleanup()
    }
  })

  it('打开设置后选中文件就是大栏', () => {
    const { container } = draw(true)
    const aside = container.querySelector('aside') as HTMLElement
    expect(aside.className).toContain('w-[560px]')
  })

  it('点「收起」还能自己缩回去（设置只管初始值）', () => {
    const { container } = draw(true)
    const aside = container.querySelector('aside') as HTMLElement
    const btn = Array.from(container.querySelectorAll('button')).find((b) =>
      /collapse|收起|Collapse/i.test(b.textContent || ''),
    )
    expect(btn).toBeTruthy()
    fireEvent.click(btn!)
    expect(aside.className).toContain('w-[340px]')
  })
})

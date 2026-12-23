import { describe, it, expect, vi, afterEach } from 'vitest'
import { cleanup, render, screen } from '@testing-library/react'
import { SettingsDrawer, type SecId } from './panels'

function reply(body: unknown): Response {
  return { ok: true, status: 200, json: async () => body } as unknown as Response
}

function stubFetch() {
  vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL) => {
    const u = String(input)
    if (u.includes('/api/config')) {
      return reply({ exists: true, include_dirs: [], exclude_dirs: [], docs: 0, scope: null })
    }
    if (u.includes('/api/stats')) return reply({ files: 10, docs: 3 })
    return reply({})
  }))
}

function renderSettings(sec: SecId) {
  render(
    <SettingsDrawer
      open
      startSec={sec}
      onClose={() => {}}
      palette='auto'
      onPalette={() => {}}
      wall={{ on: false, opacity: 80, blur: 0, pos_x: 50, pos_y: 50, zoom: 100, scope_main: true, scope_settings: true, scope_mini: true }}
      onWall={() => {}}
    />,
  )
}

/**
 * 第 356 项：用户「这些用法要在设置里面写出来，不然用户不知道我也不知道」。
 * 命令表和搜索语法是没有开关、只能靠记的东西；第 515 项之后命令表在「命令」页、
 * 搜索语法在「帮助」页，各留一份。这里锁住两页真的渲染出对应内容，
 * 只断言代码存在会假绿（201/202 的教训）。界面语言是英文，断言英文文案。
 */
describe('第 356 项：设置里的命令与语法说明', () => {
  afterEach(() => {
    cleanup()
    vi.unstubAllGlobals()
  })

  it('命令页列出可执行命令与不可开关的两条说明', async () => {
    stubFetch()
    renderSettings('commands')
    expect((await screen.findAllByText('Commands')).length).toBeGreaterThan(0)
    expect(document.querySelector('[data-cmd-row="cmd"]')).toBeTruthy()
    expect(screen.getAllByText(/shot/).length).toBeGreaterThan(0)
    expect(screen.getAllByText(/verify/).length).toBeGreaterThan(0)
  })

  it('帮助页保留搜索语法说明', async () => {
    stubFetch()
    renderSettings('help')
    expect((await screen.findAllByText('Type directly in the box')).length).toBeGreaterThan(0)
    expect(screen.getAllByText('ext:pdf').length).toBeGreaterThan(0)
    expect(screen.getAllByText('size:>10m').length).toBeGreaterThan(0)
    expect(screen.getAllByText(/Only this folder/).length).toBeGreaterThan(0)
  })
})
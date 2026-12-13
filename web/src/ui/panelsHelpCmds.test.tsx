import { describe, it, expect, vi } from 'vitest'
import { render, screen } from '@testing-library/react'
import { SettingsDrawer } from './panels'
import { t } from '../lib/i18n'
import { COMMANDS } from '../lib/commands'

/**
 * 第 515 项：用户「使用帮助这里面的命令，设置里已经有命令的专门的地方了，没必要在这里又写」。
 *
 * 断言（真渲染，不 grep）：
 * 1. 帮助页有手册入口、搜索语法、「几个顺手的操作」、排错入口；
 * 2. 帮助页**不再有**命令表 —— 除 shot/verify 之外的命令关键字一个都不该出现，
 *    否则又变成「命令」页的第二份拷贝；
 * 3. 命令页仍然是唯一一份命令表（14 条 + shot/verify 的归属说明）；
 * 4. 帮助页没有快捷键表。
 */
const props = {
  open: true,
  onClose: () => {},
  palette: 'auto',
  onPalette: () => {},
  wall: { on: false, opacity: 80, blur: 0, pos_x: 50, pos_y: 50, zoom: 100, scope_main: true, scope_settings: true, scope_mini: true },
  onWall: () => {},
}

vi.stubGlobal('fetch', vi.fn(async (input: RequestInfo | URL) => {
  const u = String(input)
  const body = u.includes('/api/stats') ? { files: 10, docs: 3 } : {}
  return { ok: true, json: async () => body } as unknown as Response
}))

describe('使用帮助（第 515 项去重）', () => {
  it('保留手册、语法、顺手操作、排错，不再抄命令表', async () => {
    render(<SettingsDrawer {...props} startSec="help" />)
    expect(await screen.findByText(t('help_manual'))).toBeTruthy()
    expect(screen.getByText(t('help_qs'))).toBeTruthy()
    expect(screen.getByText(t('help_more'))).toBeTruthy()
    expect(screen.getByText(t('help_problem'))).toBeTruthy()
    expect(screen.getByText(t('help_why'))).toBeTruthy()
    expect(screen.getByText(t('help_tour'))).toBeTruthy()

    // 命令关键字不该再出现在帮助页（cmd / psh / shutdown / hosts 这些只属于命令页）
    for (const id of ['cmd', 'psh', 'shutdown', 'hosts', 'rebuild', 'uninstall']) {
      expect(screen.queryByText(id)).toBeNull()
    }
    expect(screen.queryByText(t('help_cmd_moved'))).toBeTruthy()
    // 快捷键表仍然只在「热键」页
    expect(screen.queryByText(t('kb3'))).toBeNull()
    expect(screen.getByText(t('help_kb_hint'))).toBeTruthy()
  })

  it('命令页是唯一一份表，并说明 shot / verify 没有开关', async () => {
    render(<SettingsDrawer {...props} startSec="commands" />)
    for (const c of COMMANDS) {
      expect(await screen.findByText(c.id)).toBeTruthy()
    }
    expect(screen.getByText(t('cmd_extra'))).toBeTruthy()
  })
})

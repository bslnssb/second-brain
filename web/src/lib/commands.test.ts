import { beforeEach, describe, expect, it } from 'vitest'
import {
  cleanArg,
  COMMANDS,
  disabledCommands,
  parseCommand,
  parseEnabledCommand,
  setCommandEnabled,
  visibleCommands,
} from './commands'

beforeEach(() => {
  window.localStorage.clear()
})

describe('Listary 关键字命令（第 493 项）', () => {
  it('覆盖截图里的 14 条命令', () => {
    expect(COMMANDS.map((c) => c.id)).toEqual([
      'opt', 'rebuild', '..', 'mkdir', 'touch',
      'cmd', 'cmda', 'psh', 'psha',
      'shutdown', 'reboot', 'uninstall', 'connections', 'hosts',
    ])
  })

  it('只认完整关键字，不做前缀补全', () => {
    expect(parseCommand('cmd')?.def.id).toBe('cmd')
    expect(parseCommand('cm')).toBeNull()
    expect(parseCommand('shut')).toBeNull()
    expect(parseCommand('c')).toBeNull()
    expect(parseCommand('s')).toBeNull()
  })

  it('关键字后面可以带参数', () => {
    expect(parseCommand('mkdir 新文件夹')).toMatchObject({ arg: '新文件夹' })
    expect(parseCommand('psh  D:\\项目 ')).toMatchObject({ arg: 'D:\\项目' })
    expect(parseCommand('..')).toMatchObject({ arg: '' })
  })

  it('普通搜索词不会被当成命令', () => {
    expect(parseCommand('cmdline.txt')).toBeNull()
    expect(parseCommand('my cmd')).toBeNull()
    expect(parseCommand('重建索引')).toBeNull()
  })

  it('清掉用户手打的引号', () => {
    expect(cleanArg('"D:\\项目"')).toBe('D:\\项目')
    expect(cleanArg('  D:\\项目  ')).toBe('D:\\项目')
  })

  it('单条命令可以停用，停用后不再命中命令（第 506 项）', () => {
    setCommandEnabled('cmda', false)
    expect(disabledCommands().has('cmda')).toBe(true)
    expect(parseCommand('cmda')?.def.id).toBe('cmda')
    expect(parseEnabledCommand('cmda')).toBeNull()
    // 只停这一条，其他命令不受影响
    expect(parseEnabledCommand('cmd')?.def.id).toBe('cmd')

    setCommandEnabled('cmda', true)
    expect(parseEnabledCommand('cmda')?.def.id).toBe('cmda')
  })

  it('停用记录坏掉时按全部启用处理（第 506 项）', () => {
    window.localStorage.setItem('sb_cmd_disabled', '{bad json')
    expect(disabledCommands().size).toBe(0)
    expect(parseEnabledCommand('hosts')?.def.id).toBe('hosts')
  })

  it('macOS 上隐藏 Windows 专属命令，其余命令照常解析', () => {
    const macIds = visibleCommands(true).map((c) => c.id)
    expect(macIds).toEqual([
      'opt', 'rebuild', '..', 'mkdir', 'touch',
      'cmd',
      'shutdown', 'reboot', 'uninstall', 'connections', 'hosts',
    ])
    expect(parseCommand('cmda', true)).toBeNull()
    expect(parseCommand('psh', true)).toBeNull()
    expect(parseCommand('psha', true)).toBeNull()
    expect(parseCommand('cmd /tmp', true)).toMatchObject({ def: { id: 'cmd' }, arg: '/tmp' })
    expect(parseCommand('cmda')).toMatchObject({ def: { id: 'cmda' } })
    expect(visibleCommands(false)).toHaveLength(14)
  })
})

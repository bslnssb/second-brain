import { describe, expect, it } from 'vitest'
import { cleanArg, COMMANDS, parseCommand } from './commands'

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
})

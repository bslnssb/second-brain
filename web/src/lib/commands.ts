/**
 * 第 493 项：Listary「命令」页的 14 条关键字。
 *
 * 主窗口和设置页共用这一份表 —— 设置里能看到哪些，搜索框就认哪些，
 * 不再出现「帮助页写了 4 条、代码里又藏了几条」的情况。
 */
export type CmdGroup = 'file' | 'shell' | 'system'

export type CmdDef = {
  /** 搜索框里输入的关键字（`..` 也是关键字） */
  id: string
  group: CmdGroup
  /** 说明文案的 i18n 键 */
  desc: string
  /** macOS 上覆盖说明文案（Windows 专属措辞换成 Mac 对应的动作） */
  descMac?: string
  /** 仅 Windows 有对应物（cmd 管理员版 / PowerShell），Mac 上不展示也不解析 */
  winOnly?: boolean
  /** 用法示例；参数名走 i18n 时用 `{arg}` */
  usage: string
  /** 需要用户在关键字后面再给一个名字/路径 */
  arg?: 'name' | 'dir'
  /** 会改系统状态，执行前必须确认 */
  confirm?: 'shutdown' | 'reboot' | 'uninstall' | 'hosts'
}

export const COMMANDS: CmdDef[] = [
  { id: 'opt', group: 'file', desc: 'cmd_desc_opt', usage: 'opt' },
  { id: 'rebuild', group: 'file', desc: 'cmd_desc_rebuild', usage: 'rebuild' },
  { id: '..', group: 'file', desc: 'cmd_desc_up', usage: '..' },
  { id: 'mkdir', group: 'file', desc: 'cmd_desc_mkdir', usage: 'mkdir <name>', arg: 'name' },
  { id: 'touch', group: 'file', desc: 'cmd_desc_touch', usage: 'touch <file>', arg: 'name' },
  { id: 'cmd', group: 'shell', desc: 'cmd_desc_cmd', descMac: 'cmd_desc_mac_cmd', usage: 'cmd <folder>', arg: 'dir' },
  { id: 'cmda', group: 'shell', desc: 'cmd_desc_cmda', usage: 'cmda <folder>', arg: 'dir', winOnly: true },
  { id: 'psh', group: 'shell', desc: 'cmd_desc_psh', usage: 'psh <folder>', arg: 'dir', winOnly: true },
  { id: 'psha', group: 'shell', desc: 'cmd_desc_psha', usage: 'psha <folder>', arg: 'dir', winOnly: true },
  { id: 'shutdown', group: 'system', desc: 'cmd_desc_shutdown', usage: 'shutdown', confirm: 'shutdown' },
  { id: 'reboot', group: 'system', desc: 'cmd_desc_reboot', usage: 'reboot', confirm: 'reboot' },
  { id: 'uninstall', group: 'system', desc: 'cmd_desc_uninstall', descMac: 'cmd_desc_mac_uninstall', usage: 'uninstall', confirm: 'uninstall' },
  { id: 'connections', group: 'system', desc: 'cmd_desc_connections', descMac: 'cmd_desc_mac_connections', usage: 'connections' },
  { id: 'hosts', group: 'system', desc: 'cmd_desc_hosts', descMac: 'cmd_desc_mac_hosts', usage: 'hosts', confirm: 'hosts' },
]

export const CMD_GROUP_LABEL: Record<CmdGroup, string> = {
  file: 'cmd_group_file',
  shell: 'cmd_group_shell',
  system: 'cmd_group_system',
}

export type ParsedCmd = { def: CmdDef; arg: string }

/* ---------------------- 第 506 项：单条命令启停 ---------------------- */

const CMD_OFF_KEY = 'sb_cmd_disabled'
export const CMD_CHANGED_EVENT = 'memex-commands-changed'

/** 停用的命令 id。存 localStorage，坏了就当全部启用，不能因为一条脏数据把命令锁死。 */
export function disabledCommands(): Set<string> {
  try {
    if (typeof window === 'undefined') return new Set()
    const raw = window.localStorage.getItem(CMD_OFF_KEY)
    const arr = raw ? JSON.parse(raw) : []
    const known = new Set(COMMANDS.map((c) => c.id))
    return new Set(
      (Array.isArray(arr) ? arr : []).filter(
        (x): x is string => typeof x === 'string' && known.has(x),
      ),
    )
  } catch {
    return new Set()
  }
}

export function isCommandEnabled(id: string): boolean {
  return !disabledCommands().has(id)
}

/** 设置页勾选框：关掉后同一关键字不再被当成命令，会退回普通文件搜索。 */
export function setCommandEnabled(id: string, on: boolean): void {
  const off = disabledCommands()
  if (on) off.delete(id)
  else off.add(id)
  try {
    window.localStorage.setItem(CMD_OFF_KEY, JSON.stringify([...off].sort()))
  } catch {
    /* 隐私模式/存储满：本次仍生效，只是下次打开恢复启用 */
  }
  try {
    window.dispatchEvent(new Event(CMD_CHANGED_EVENT))
  } catch {
    /* 非浏览器环境（测试）没有 window 事件，不影响解析 */
  }
}

/** 当前平台能用的命令表：设置页展示、搜索框解析都走这一份。 */
export function visibleCommands(isMac: boolean): CmdDef[] {
  return isMac ? COMMANDS.filter((c) => !c.winOnly) : COMMANDS
}

/** 主窗用这个：停用的关键字不弹命令条，按普通搜索词处理。 */
export function parseEnabledCommand(q: string, isMac = false): ParsedCmd | null {
  const p = parseCommand(q, isMac)
  return p && isCommandEnabled(p.def.id) ? p : null
}

/**
 * 只认「完整关键字」或「完整关键字 + 空格 + 参数」。
 * 不做前缀补全：输入 `s` 时列表里不会突然冒出 shutdown，避免误按回车关机。
 */
export function parseCommand(q: string, isMac = false): ParsedCmd | null {
  const s = String(q || '').trim()
  if (!s) return null
  for (const def of visibleCommands(isMac)) {
    if (s === def.id) return { def, arg: '' }
    if (s.startsWith(def.id + ' ') || s.startsWith(def.id + '\t')) {
      return { def, arg: s.slice(def.id.length).trim() }
    }
  }
  return null
}

/** 命令参数是路径时，去掉用户手打的引号 */
export function cleanArg(s: string): string {
  return String(s || '').trim().replace(/^"(.*)"$/, '$1')
}
